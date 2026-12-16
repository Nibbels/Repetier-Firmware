#!/usr/bin/env python3
"""RF2000-X44. Require the pinned guard cut AND a separate expiry cut.

Run with the meter from g1_rx_joint.py, the original ZIP and a fresh work
directory. Reassemble runs 8, 11, 14 or 23 with --original pointing at its stall trace.
The historical sticky-flag check is unchanged. The second input starts
exactly one character later and must pass it, with all seven controls.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile
import zlib

BOARD = 'RF2000-X44'


@dataclass(frozen=True)
class Witness:
    sha: str
    elf: str
    raw: str
    feed: int
    pc: int
    first: int
    left: int
    pin: int
    nested: bool


CASES = {
    '8bcda73196f3eb0cb155a06a962a6f66f074bda0468a05bc5d0924e5d166686a': Witness(
        '62115e89f74edacb18c2c168c252a8ee9bed7c9c',
        '813826c0d66b136d7ff518e56584484cb7cfef606f9a4e5fd2a560ebcfc76185',
        'eb743cf97be073be6f03b8e3ec646a3e3b977986bb3cadb448978ef439b110b9',
        150, 0xc0d2, 4829355, 3, 4829390, True),
    '518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c': Witness(
        'b9137506e93b537b9f9953c8eebf504b9a688bee',
        '683d19d1b17faefb3184c2e609307cd07a053c37470368d279770cc1c2c759cf',
        'fb13adfd6c5c636016a2ecb5e4c2a5e6c012b512c4d49cb8cd9aa387f2575e97',
        150, 0x13e7e, 4829354, 3, 4829389, True),
    'e8c7656184bd803b5251983ee5704b4b8ea49f931e200daebd09f767b061bc3f': Witness(
        'd0c32793471d2a6393b3570d657b9ae65271dae9',
        '85e1b00a99d4490df20c3eaa45907f0e841c8518d7d60c9d233e93382b210159',
        'fcaae80e99ea9a0742558172f264876af2a665a2bb0779cda7f90a7e4ee8525f',
        75, 0x24d60, 4829353, 0, 4829388, False),
    # Run 23, RF2000-X44. COMPB is nested in Timer1 at Timer5
    # equality. Nesting does not imply a positive number of ticks left.
    '1b1532cba8ddfe4c213a7f2939004dffdfbbcb4d24264f7a1c039a5a779face3': Witness(
        '0f8ac32cd52b52998bd0e13bfa983a2b27639865',
        '9291f6f8d3d723bacfb9a9cb32bd84d7689b9c19c2361a588ef0034157d71c03',
        'c7934da38359040b84fad6be53352053fd9e28f4835244562c4a7f2accf6340b',
        150, 0x2400e, 4835441, 0, 4835476, True),
}


def guarded(p, stall, reads, case, edge):
    # Reconstruct the coherent OCR5A and TCNT5 samples, including both bus
    # cycles of each LDS. No match or rollover occurs between read and cut.
    assert len(reads)==4
    for i,(addr,start,end,pc,value,flags,counter,compare,vector) in enumerate(reads):
        assert addr==(0x128,0x129,0x124,0x125)[i] and pc==case.pc+4*i
        assert start==case.first+2*i and end==start+1 and vector==22
        assert counter==start//256==end//256==p['timer5']
        assert compare==p['deadline5'] and flags==p['flag5'] and not flags&2
        assert 0<=value<=255
    deadline=reads[0][4]+256*reads[1][4]
    timer=reads[2][4]+256*reads[3][4]
    assert p['timer3']==p['timer5']==p['clock']//256==timer
    assert deadline==p['deadline5']==p['watchdog'][0]['deadline']==p['deadlines'][0]['value']
    assert 0<=deadline-timer==case.left<=4
    assert len(p['grants'])==2 and len(p['watchdog'])==len(p['deadlines'])==1
    assert not p['flag3']&2 and p['deadline3']==p['grants'][-1]['deadline']>timer+4
    assert (p['vector'],p['mask'],p['attempt'],p['fault'],p['duty'])==(22,2,0,1,0)
    assert 'Extruder::manageTemperatures()' in p['active']
    assert (stall['mask'],stall['duty'])==(2,255)
    high,low=p['heaterEdges']
    assert high[1] and not low[1] and high[0]<low[0]
    assert low[0]==case.pin
    assert (deadline-4)*256<=reads[2][1]<reads[3][2]<low[0]<p['clock']
    # NormalTimer raises OCF5A on the edge following equality. The guard
    # may already cut while TCNT5 == OCR5A. No extra CPU cycle is allowed
    # on either frozen path. Also pin next_flag(2) from the live timer.
    assert edge==(deadline+1)*256
    if case.left:
        assert p['clock']<deadline*256
    else:
        assert deadline*256<=reads[0][1] and p['clock']<edge
    wdr=p['watchdog'][0]['cycle']
    assert 199*16000 < deadline*256-wdr <= 200*16000
    assert wdr<p['grants'][-1]['cycle']<=stall['start']<reads[0][1]
    assert sum(b-max(a,stall['start']) for a,b in p['foreground'] if b>stall['start'])==2*stall['idlePairs']>0
    start=(deadline-12500)*256
    spans=p['irqSpans']
    live=[v for v in spans if v.get('partial')]
    shape=[(17,False),(22,True)] if case.nested else [(22,False)]
    assert [(v['vector'],v['nested']) for v in live]==shape
    assert live[0]['start']==p['foreground'][-1][1]
    if len(live)>1:assert live[0]['start']<live[1]['start']
    assert live[-1]['start']<reads[0][1]
    assert all(v['end']==p['clock'] for v in live)
    intervals=p['foreground']+[[s['start'],s['end']] for s in spans if not s['nested']]
    # No time beyond Cut is observable. Account through the actual endpoint.
    cursor=start
    for a,b in sorted(intervals):
        if b>start:
            assert max(a,start)==cursor<b
            cursor=b
    assert cursor==p['clock']
    return dict(sample=reads[2][1],ticksLeft=deadline-timer,compare=deadline*256,
                pinLow=low[0],early=deadline*256-low[0],observed=cursor-start)


def replay(meter, archive, evidence, work, original=None):
    import g1_progress_stall as st
    from peripheral_fixture import linked_watchdog_guard
    case=CASES[sha256(archive.read_bytes()).hexdigest()]
    assert st.SHA==case.sha and CASES[st.DIGEST]==case
    setup=st.Stalled.setup
    reads=[]
    edges=[]
    def observe(self,fg,*args):
        setup(self,fg,*args)
        per=fg.peripherals
        rd=per.read
        def read(addr,now,end,operation=None,pc=None):
            value=rd(addr,now,end,operation,pc)
            if now>=4828211 and addr in (0x124,0x125,0x128,0x129,0x3a):
                reads.append([addr,now,end,pc,value,per.t5.flags,per.t5.counter,per.t5.ocr[0],per.current['vector']])
                if addr==0x124:
                    assert linked_watchdog_guard(fg.c.img,pc)==case.pc
                    edges.append(per.t5.next_flag(2))
            return value
        per.read=read
    path=work/'guard.z'
    st.Stalled.setup=observe
    try:
        st.run(archive,evidence,BOARD,path,case.feed)
    except AssertionError as error:
        # Only the documented old sticky-flag assertion is a negative witness.
        import traceback
        frame=traceback.extract_tb(error.__traceback__)[-1]
        assert frame.name=='cutoff' and frame.line=="assert not p['flag3']&2 and p['flag5']&2"
    else:
        raise AssertionError('missing frozen early cut')
    finally:
        st.Stalled.setup=setup
    data=zlib.decompress(path.read_bytes())
    assert sha256(data).hexdigest()==case.raw
    if original is not None:assert data==zlib.decompress(original.read_bytes())
    doc=json.loads(data)
    assert (doc['board'],doc['feed'],doc['elf'])==(BOARD,case.feed,case.elf)
    p,s=doc['cut'],doc['stall']
    assert len(edges)==1
    def check():return guarded(p,s,reads,case,edges[0])
    result=check()
    mutants=[(p,'duty',255),(p,'flag5',p['flag5']|2),(p,'flag3',p['flag3']|2),
             (p,'fault',0),(p,'heaterEdges',p['heaterEdges'][:1]+[[reads[2][1],False]]),
             (p,'watchdog',p['watchdog']*2),(s,'idlePairs',s['idlePairs']+1),
             (reads[2],4,reads[2][4]-2),(reads[0],4,reads[0][4]+2),
             (reads[2],3,reads[2][3]+2),(reads[2],1,reads[2][1]+1),
             (p,'irqSpans',p['irqSpans'][:-1]),(p,'foreground',p['foreground'][:-1])]
    assert len(mutants)==13
    if not case.left:
        mutants.extend([(edges,0,edges[0]-256),(p,'clock',edges[0]),
                        (p['heaterEdges'][1],0,case.pin+1),(p,'timer5',p['timer5']-1)])
    if case.nested and not case.left:
        # The zero-ticks-left branch alone cannot tell whether Timer1
        # was interrupted. Require both the parent and child vector.
        spans=p['irqSpans']
        mutants.extend([(spans[-1],'nested',False),(spans[-2],'nested',True),
                        (p,'irqSpans',spans[:-2]+[dict(spans[-2],vector=22),spans[-1]])])
    assert sum(st.reject(check,*x) for x in mutants)==len(mutants) and check()==result
    source=Path(st.__file__).read_text()
    assert source.count('start=65536, finish')==1
    shifted=work/'shifted.py'
    shifted.write_text(source.replace('start=65536, finish','start=66176, finish'))
    spec=importlib.util.spec_from_file_location('shifted',shifted)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    late=module.run(archive,evidence,BOARD,work/'sticky.z',case.feed)
    assert late['rejected']==7 and late['elf']==case.elf
    if not case.left:
        # An equality cut is after the start of the compare plateau.
        result['pastCompare']=-result.pop('early')
        result['beforeFlag']=edges[0]-result['pinLow']
    return dict(guard=result,reads=reads,guardRejected=len(mutants),frozen=case.raw,
                shiftedBy=640,expiry=late,releaseProof=False)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    arg=ArgumentParser(description=__doc__)
    for name in ('meter','archive','work'):arg.add_argument(name,type=Path)
    arg.add_argument('--original',type=Path)
    a=arg.parse_args()
    sys.path.insert(0,str((a.meter/'tools/task0032').resolve()))
    a.work.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp,ZipFile(a.archive) as z:
        assert sha256(a.archive.read_bytes()).hexdigest() in CASES
        # Do not unpack unrelated reports (over 700 MB on 2913).
        for name in z.namelist():
            if (name in ('summary.json','task0032/linked-transport.json','task0032/irq-cpu.json')
                    or name.endswith('/build/Repetier.ino.elf')
                    or '/build/sketch/' in name and name.endswith(('.h','.cpp','.ino','.hpp','.S'))):
                z.extract(name,tmp)
        r=replay(a.meter,a.archive,Path(tmp),a.work,a.original)
    (a.work/'guard-check.json').write_text(json.dumps(r,indent=2))
    print(r['guard'],r['expiry']['cut'],flush=True)
