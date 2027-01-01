"""Join the last E pulse, queue drain and two possible RX arrivals on X44.

Inputs: firmware checkout, D at 9ba1fcd3, --pilot X44_DIR or
--pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip. Optionally add
--trace PATH SHA256 once per compared complete contour, with independent pins.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

D='b83c0804baf9bf45c7ad2566eb491ff23daebfebfc2e5303f1dc5f6ef1a5d615'
PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
B='RF2000-X44'
OWNERS=[
    (0x31242,0x1a6d2,124,'StepExecutor::updateAdvanceSteps('),
    (0x2cfa6,0x369d0,594,'StepExecutor::finishQueuedSegment('),
    (0xe5ba,0x2be32,1910,'__vector_17'),
    (0x28454,0x31e7e,54,'MoveQueue::retireFront()'),
    (0x2c970,0x3639a,228,'StepExecutor::finishMove('),
    (0x24572,0x2df9c,26,'isAnyScanRunning()'),
    (0x29f64,0x3398e,110,'__vector_25'),
]


def transfer(source,partner,a,n):
    # Only the immutable graph and arithmetic functions. Recompute the
    # graphs, paths and instruction times from the newly bound machines.
    path=partner/'before_current.py'
    raw=path.read_bytes()
    assert sha256(raw).hexdigest()==D
    body=raw.decode().split('def check(source,arduino,native):')[0]
    assert body.count('from parallel.d import current')==1
    body=body.replace('from parallel.d import current','')
    for z in (a,n):
        symbols=z.read(B+'/symbols.txt').decode()
        for _,addr,size,owner in OWNERS:
            assert len(re.findall(rf'^{addr:08x} {size:08x} [Tt] {re.escape(owner)}',symbols,re.M))==1
        assert re.search(r'^00800c6b 00000a2d [Bb] PrintLine::queue$',symbols,re.M)
    seen=set()
    def move(match):
        value=int(match[0],16)
        if value==0xc6:
            return match[0]
        if value==0x168f:
            return '0x1697'
        home,=[(old,start) for old,start,size,_ in OWNERS if old<=value<old+size]
        seen.add(home[0])
        return hex(home[1]+value-home[0])
    body=re.sub('0x[0-9a-f]{3,}',move,body)
    assert seen=={r[0] for r in OWNERS}
    ns={}
    exec(compile(body,str(path),'exec'),ns)
    result=ns['linked'](source,a,n)
    assert result['own']==dict(lock=71,opened=36,to_zero=25,to_return=235,
                              fresh=207,low_rx=66,high_rx=82,read=33)
    return result


def launch(args):
    if args.pilot:
        class Image:
            def read(self,name):
                assert name.startswith(B+'/')
                return (args.pilot/name[len(B)+1:]).read_bytes()
        img=Image()
        assert sha256(img.read(B+'/build/Repetier.ino.elf')).hexdigest()==PILOT
        # A single graph in diagnostic mode. No native comparison.
        return dict(transfer(args.source,args.partner,img,img),pilot=PILOT)
    build,pa,pn,left,right=args.pair
    assert pa!=pn
    with ZipFile(left) as a,ZipFile(right) as n:
        for path,z,pin in ((left,a,pa),(right,n,pn)):
            assert sha256(Path(path).read_bytes()).hexdigest()==pin
            assert len(z.namelist())==len(set(z.namelist()))
            m=json.loads(z.read('summary.json'))
            assert m['sha']==build and not m['failures']
            assert m['targets'][B]['elf_sha256']==sha256(z.read(B+'/build/Repetier.ino.elf')).hexdigest()
        assert json.loads(n.read('build-comparison.json'))['arduinoSha256']==pa
        eids={pin:sha256(z.read(B+'/build/Repetier.ino.elf')).hexdigest() for pin,z in ((pa,a),(pn,n))}
        return dict(transfer(args.source,args.partner,a,n),build=build,images=eids)


def drain(data,graph):
    # Times measured against the actual store that retires the last line.
    # No RX byte may be pending before the proposed first completion.
    name=data['focus']
    assert name in ('pause','aligned','ack','gap')
    queue,=[r for r in data['retired'][:-1] if r[1]==0]
    t=queue[0]
    assert queue[6:8]==[-1,0] and queue[5]-1==sum(r[0]<=t for r in data['book'])
    assert not any(state['loss'] or state['terminal'] for state in data['states'])
    wire=data['packets'][43][1] if name in ('pause','aligned') else data['waits'][1]+640
    earlier=[u for end,u,_ in data['reads'] if end<t]
    later=[end for end,u,_ in data['reads'] if end>=t]
    assert max(earlier)<t-771 and min(later)==wire+640 and wire>t+4000
    assert not any(s<t<=e for _,s,e in data['rows']['25'])
    rise=[p[0] for p in data['pulses'] if p[3] and p[0]<=t]
    prev,last=rise[-2:]
    def call(edge):
        row,=[r for r in data['rows']['17'] if r[1]<edge<r[-1]]
        return row
    prior=call(prev)
    final=call(last)
    assert prior[2]<final[1] and final[1]<t-131<t<final[2]
    # Even charging all remaining work through the penultimate RETI,
    # including the previous lead publication, leaves this much time.
    available=last-prior[2]
    assert available>=26508
    assert final[2]-t>=graph['own']['to_return']
    assert not any(prev<=r[0]<wire for r in data['book'])
    pulses=[r for r in data['extruder'] if prev<=r[0]<wire and r[2]]
    assert len(pulses)==2 and all(r[1]==-1 for r in pulses)
    previous,one=[r[0] for r in pulses]
    assert previous<last<t<one
    services=[(due,s,e) for due,s,e in data['rows']['21'] if previous<=e<wire]
    before,idle,active,off=services
    assert before[1]<previous<before[2]<idle[1]<idle[2]<last
    due,selected,ret=active
    assert 0<due-t<=selected-t<=graph['limits']['requireABy']
    assert selected<one<ret and ret-selected==231
    assert ret<off[1]<off[2] and off[2]-off[1]==145
    # RX that first changes selection must win strictly before COMPA.
    # The unmodified receiver is empty, the service is non-nesting.
    start=graph['limits']['firstCompletion']
    by=selected-t-1
    read=by+graph['own']['read']
    reti=by+graph['own']['high_rx']
    next_end=start+640
    assert reti<next_end and read-start<1280
    return dict(name=name,drained=t,confirmedTime=available,startFrom=start-640,
                originalStart=wire-t,flag=due-t,select=selected-t,pulse=one-t,
                finished=ret-t,emptyDone=off[2]-t,ageIfChanged=read-start,
                firstGapIfChanged=next_end-reti,z=queue[-1],releaseProof=False)


def controls(data,graph):
    t,=[r[0] for r in data['retired'][:-1] if r[1]==0]
    queue,=[r for r in data['retired'] if r[0]==t]
    active,=[r for r in data['rows']['21'] if t<r[1]<=t+401]
    # Check that a different tail, an old incoming byte or an unsupported
    # compare phase cannot inherit the single-pulse conclusion.
    for row,index,value in ((queue,6,-2),(queue,7,1),(active,1,t+402),
                            (active,0,t-1),(data['states'][-1],'loss',8)):
        old=row[index]
        assert old!=value
        row[index]=value
        try:
            drain(data,graph)
        except AssertionError:
            pass
        else:
            raise AssertionError('mutant accepted')
        finally:
            row[index]=old
    try:
        drain(dict(data,reads=data['reads']+[[t-200,t-140,0]]),graph)
    except AssertionError:
        return 6
    raise AssertionError('earlier byte accepted')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('partner',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',type=Path)
    mode.add_argument('--pair',nargs=5)
    parser.add_argument('--trace',nargs=2,action='append',default=[])
    if not __debug__:
        raise RuntimeError('Assertions required')
    args=parser.parse_args()
    graph=launch(args)
    print(json.dumps(graph,sort_keys=True),flush=True)
    for path,pin in args.trace:
        f=Path(path)
        raw=f.read_bytes()
        manifest=json.loads(f.with_suffix('.capture.json').read_bytes())
        assert sha256(raw).hexdigest()==pin==manifest['profiles'][f.name][f.name]
        assert manifest['map']['observers']['0x28484']=='0x31eae'
        if args.pilot:
            assert manifest['kind']=='pilot' and manifest['image']['ELF']==PILOT
        else:
            assert manifest['kind']=='candidate' and manifest['input']['BUILD']==graph['build']
            assert manifest['image']['ELF']==graph['images'][manifest['input']['ARCHIVE']]
        data=json.loads(raw)
        assert f.name==data['focus']
        row=drain(data,graph)
        row['controls']=controls(data,graph)
        print(json.dumps(row,sort_keys=True),flush=True)


if __name__=='__main__':
    main()
