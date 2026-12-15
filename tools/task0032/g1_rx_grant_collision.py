#!/usr/bin/env python3
"""Replay two UART coincidences at an identical heater grant entry state.

At the positive grant CLI, branch the original simulation. In each child
execute one alternative, linked grant through SREG restore. Map only two
named, read-only LDS operands if needed. Back on the reference image use
the alternative SEI/NOPs/CLI sequence once, at the first Timer1 admission.
No edit to live register values, stack, SRAM data, inputs or clock. Measure
through the target UDR read and inspect the containing Timer1 through RETI.

Arguments: baseline bound meter directory, ZIP, extracted directory,
checked .p12000.z capture, then optional build ZIPs (each extracted under
its stem). POSIX only. This hybrid diagnostic isolates timing at two
specific states. Full-image qualification requires unmodified replays.
"""
import json
import os
from pathlib import Path
import re
import sys
import traceback
from hashlib import sha256
from types import SimpleNamespace
from zipfile import ZipFile
from zlib import decompress

from g1_rx_mask_owner import CASES, account

BOARD = 'RF2000'
SYMBOL = 'HAL::setHeaterDuty(unsigned char, unsigned char, HAL::HeaterSample*)'


class Collected(Exception):
    pass


def data_layout(img):
    return sorted((re.sub(r'\.lto_priv\.\d+', '', n), addr, img.sizes[n])
                  for n, addr in img.symbols.items() if 0x800000 <= addr < 0x810000)


def signature(img, start, end):
    return [(pc-start, img.code[pc][:3]) for pc in range(start, end, 2) if pc in img.code]


def gate_binding(img):
    start=img.symbols['__vector_17']
    limit=start+img.sizes['__vector_17']
    target=next(p for p in range(start,limit,2) if img.code.get(p,(0,''))[1]=='sei')
    assert target==start+0x1e6
    ending=bytes.fromhex('f8 94 00 90 6e 00 01 fe 05 c0 a9 9b 03 c0 78 94 00 00 f8 94')
    width,=[i for i in (1,3) if img.flash[target:target+2+2*i+len(ending)]==
            bytes.fromhex('78 94')+bytes(2*i)+ending]
    addresses=list(range(target,target+2*(width+2),2))
    assert all(p in img._helperAuthenticatedCode for p in addresses)
    assert [img.code[p][:3] for p in addresses]==[(2,op,()) for op in ['sei']+['nop']*width+['cli']]
    return target,[img.code[p] for p in addresses]


def gate_probe(irq,c,clock,bnd,other,hits):
    # Execute just the authenticated sequence at the original gate location.
    # No relative operands. After CLI resume at the original verified recheck.
    original=c.img
    gate,old=gate_binding(original)
    alt,ops=gate_binding(other)
    assert len(old)==3 and gate==int(irq['17']['pendingAdvanceGate']['gateEntry'],16)
    stop=gate+2*len(ops)
    saved=original.code
    relocated=saved.copy()
    relocated.update({gate+2*i:entry for i,entry in enumerate(ops)})
    def observe(pc):
        if pc==gate:
            assert not hits and not c.flag(7) and clock.vector==17
            assert not c.mem[0x6f]&2 and c.get(0x88,2)==61000
            hits.append(dict(start=clock.now(),gate=hex(alt),slots=len(ops)-2))
            original.code=relocated
        elif pc==stop and original.code is relocated:
            assert clock.vector==17 and not c.flag(7)
            original.code=saved
            hits[-1]['end']=clock.now()
            c.boundary=bnd
            c.pc=pc=gate+6
        bnd(pc)
    return observe


def run(meter, archive, evidence, trace, *candidates):
    sys.path.insert(0, str(meter/'tools/task0032'))
    import g1_combined_sweep as sw
    from g1_helper_profile import authenticate_image
    doc=json.loads(decompress(trace.read_bytes()))
    observed=json.dumps([doc['work'],doc['rows']],sort_keys=True,separators=(',',':'))
    feed, old_gap, index, shift, cli, costs=CASES[sha256(observed.encode()).hexdigest()]
    assert doc['testedMerge'] == sw.SHA and doc['archiveSha256']==sw.DIGEST==sha256(archive.read_bytes()).hexdigest()
    mod,image,summary,irq,link,_=sw.load_inputs(evidence,archive,BOARD)
    assert doc['elf']==summary['targets'][BOARD]['elf_sha256']
    row,=doc['rows']
    reads=row['actualRx']['byteReads']
    a=reads[index]['complete']
    start=a-shift
    assert (old_gap,index)==min((c['complete']-x['readComplete'],i) for i,(x,c) in enumerate(zip(reads,reads[2:])))
    assert account(row,a,reads[index]['readComplete'],start,start+370)==costs
    assert reads[index+2]['complete']==a+1280
    base=image.symbols[SYMBOL]
    assert cli==base+98 and image.code[cli][:2]==(2,'cli')
    assert image.code[cli+28][:3]==(2,'out',('0x3f','r10'))
    assert image.code[cli+30][:2]==(2,'rjmp')
    del doc, row, observed

    class Probe(sw.Sweep):
        def setup(self,fg,spans,pulses,publications):
            super().setup(fg,spans,pulses,publications)
            c,clock=fg.c,fg.clock
            lease=fg.peripherals.power
            original=c.img
            bnd,step=c.boundary,fg.run_until_interrupt
            assert lease.set_start==base
            fixed_bounds=lease.set_start,lease.set_end

            def prepare(path):
                if path is None:
                    return original, summary['targets'][BOARD]['elf_sha256']
                other=mod.Image(path,BOARD)
                with ZipFile(path) as z:
                    manifest=json.loads(z.read('summary.json'))
                    assert not manifest['failures']
                    elf=sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest()
                    assert elf==manifest['targets'][BOARD]['elf_sha256']
                authenticate_image(path,BOARD,other,manifest,path.with_suffix(""))
                alt=other.symbols[SYMBOL]
                # Equal preamble (except the zero-demand call, skipped here), SREG
                # restore and exit jump. No live register, stack or clock edits.
                assert signature(original,base,base+48)==signature(other,alt,alt+48)
                assert signature(original,base+52,cli+2)==signature(other,alt+52,alt+100)
                assert signature(original,cli+28,cli+32)==signature(other,alt+126,alt+130)
                return other,elf

            def trial(path):
                other,elf=prepare(path)
                alt=other.symbols[SYMBOL]
                events=[]
                hits=[]
                assert c.pc==cli and c.flag(7) and c.r[17]==0 and c.r[11]==255
                assert c.pair(14) and c.mem[c.pair(14)]==0
                assert c.mem[lease.duty]==255 and c.mem[lease.state]&31==31
                assert c.r[10]==c.sreg
                depth,sp=len(c.return_stack),c.sp
                grants=len(lease.grants)
                xyz=fg.planner.physical_edges
                initial=(len(pulses),len(publications),len(xyz))
                # Reject shifted writes and every shifted read except the two
                # safety predicates, which are bound by SRAM symbol identity.
                moved={}
                for x,y in zip(data_layout(other),data_layout(original),strict=True):
                    name,adr,n=x
                    assert name==y[0] and n==y[2]
                    if adr!=y[1]:
                        for j in range(n):
                            assert (adr&65535)+j not in moved
                            moved[(adr&65535)+j]=(name,(y[1]&65535)+j)
                remapped=[]
                read,write=c.read,c.write
                def access(addr):
                    if addr in moved:
                        name,dest=moved[addr]
                        assert name in ('Printer::flag0','_ZN12_GLOBAL__N_115outputsAdmittedE')
                        assert clock.instruction[1]=='lds'
                        remapped.append((name,addr,dest))
                        addr=dest
                    return read(addr)
                def store(addr,value):
                    assert addr not in moved
                    write(addr,value)
                c.read,c.write=access,store
                c.img=other
                lease.set_start,lease.set_end=alt,alt+other.sizes[SYMBOL]
                c.pc=alt+98
                def collect(pc):
                    t=clock.now()
                    assert clock.vector is None and pc==c.pc and t<start+1000
                    if t>=start and c.flag(7):
                        assert pc==alt+128 and events[-1]==(t-1,alt+126,'out')
                        assert (len(c.return_stack),c.sp)==(depth,sp)
                        assert len(lease.grants)==grants+1 and lease.grants[-1]['duty']==255
                        assert lease.grants[-1]['maskCycle']<t
                        assert lease.deadlines[-1]['ticket']['consumedState'] & 31==5
                        c.img=original
                        c.read,c.write=read,write
                        lease.set_start,lease.set_end=fixed_bounds
                        c.pc=cli+30
                        c.boundary=gate_probe(irq,c,clock,bnd,other,hits)
                        c.boundary(c.pc)
                    else:
                        assert pc in c.img._helperAuthenticatedCode
                        events.append((t,pc,c.img.code[pc][1]))
                        bnd(pc)
                c.boundary=collect
                def finish(*args):
                    if len(clock.rx.reads)<=index:
                        assert clock.now()<=start+2500
                        return step(*args)
                    assert clock.rx.reads[:index]==reads[:index]
                    assert [x['complete'] for x in clock.rx.frames[index:index+3]]==[a,a+640,a+1280]
                    target=clock.rx.reads[index]
                    assert target['id']==index and target['complete']==a and not clock.rx.dropped
                    end=events[-1][0]+1
                    assert (start,end) in fg.masked_intervals
                    partial={'irqSpans':spans,'actualForeground':{'foregroundSlices':fg.slices}}
                    got=account(partial,a,target['readComplete'],start,end)
                    gap=a+1280-target['readComplete']
                    assert sum(got)+gap==1280 and len(hits)==1 and hits[0]["end"]>hits[0]["start"]
                    assert initial==(len(pulses),len(publications),len(xyz)-2)
                    rise,fall=xyz[-2:]
                    assert rise['axis']==fall['axis']=='X' and (rise['value'],fall['value'])==(1,0)
                    assert rise['generation']==fall['generation'] and fall['cycle']-rise['cycle']==174
                    if path is None:
                        assert (gap,got,end-start,len(events)-1)==(old_gap,costs,370,223)
                    else:
                        assert (end-start,len(events)-1)==(352,213)
                    # IRQ accounting is measured before applying the oracle.
                    # At three slots the RX follows COMPB and OVF (ramp)
                    # or just OVF (fixed) in the initial Timer1 opening.
                    timer=costs[3] if hits[0]['slots']==1 else {60:143,75:142}[feed]
                    assert got==(end-a,costs[1],340,timer,80,33)
                    assert (hits[0]['start'] < target['readComplete'] < hits[0]['end'])==(hits[0]['slots']==3)
                    interrupts=sorted((s for s in spans if start<=s['start']<target['readComplete']),
                                      key=lambda s:s['start'])
                    expected=[17,22,23,25] if feed==60 else [22,17,23,25]
                    assert [s['vector'] for s in interrupts]==expected
                    assert [s['nested'] for s in interrupts]==[False,feed==60,True,True]
                    print(json.dumps(dict(baseline=summary['targets'][BOARD]['elf_sha256'],grant=elf,
                        feed=feed,index=index,cli=hex(alt+98),start=start,displacement=shift,
                        duration=end-start,instructions=len(events)-1,cycles=got,gap=gap,relocations=remapped,gate=hits[0],
                        order=interrupts,xRise=rise["cycle"],xFall=fall["cycle"],noEPulseOrPublication=True,
                        releaseProof=False)),flush=True)
                    raise Collected
                fg.run_until_interrupt=finish
                collect(c.pc)

            def observe(pc):
                if pc!=cli or clock.now()!=start-1:
                    bnd(pc)
                    return
                assert c.pc==pc and clock.vector is None and fg.t1_due>start-1
                for path in candidates:
                    pid=os.fork()
                    if pid==0:
                        try:
                            trial(path)
                        except BaseException:
                            traceback.print_exc()
                            os._exit(1)
                        return
                    result=os.waitpid(pid,0)
                    assert result==(pid,0), (str(path), result)
                trial(None)
            c.boundary=observe

    def capture(tx):
        work=Probe(SimpleNamespace(offset=12000,advance='on',feed=feed))
        sw.trial(mod,image,irq,link,work.name,tx,workload=work)
        raise AssertionError('target not reached')
    try:
        sw.replay_store_orders(capture)
    except Collected:
        return
    raise AssertionError('target not reached')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(*map(Path,sys.argv[1:]))
