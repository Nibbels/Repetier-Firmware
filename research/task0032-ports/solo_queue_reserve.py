"""Reconcile remaining X travel, linked lookahead and foreground time around N238."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from solo_joint_cpu import PINS,partition


def path(n):
    # N15 starts at X9.4 and reverses to X0.2. Count travel, not displacement.
    endpoint=lambda m:(7619*(m-14)+125)//250
    return 1432-endpoint(15)+endpoint(n)-endpoint(15)


def queue(d):
    cmd=d['commands']
    assert len(cmd)==266 and d['checkpoints'][6][2:]==[1432,0,256,0,0]
    x=[(t,s) for t,a,s,r,p,k in d['pulses'] if t>cmd[7] and a==0 and r]
    assert [s for t,s in x]==[False]*1402+[True]*7772
    pos=[t for t,s in x]
    assert pos==sorted(pos) and len(pos)==path(270)==9174
    slots=d['depths']
    depth=last=0
    pubs={n:[] for n in range(15,271)}
    retired=[]
    for t,old,new,pc in slots:
        assert t>last and old==depth and 0<=new<=40 and abs(new-old)==1
        if new>old:
            assert pc==0x1707a
            n=bisect_right(cmd,t)+7
            assert 15<=n<=270
            pubs[n].append(t)
        else:
            assert pc==0x28484
            retired.append((t,new))
        last,depth=t,new
    assert depth==0
    # Match each physical retirement to its actual X position. Resolve
    # repeats from their combined displacement and warmups from zero travel.
    n=15
    end={}
    repeated=[]
    starts=[]
    ordered=[]
    for (number,entries) in pubs.items():
        assert len(entries) in (0,1,5)
        if len(entries)==5:
            starts.append(number)
            ordered.extend((t,None) for t in entries[:-1])
        if entries:
            ordered.append((entries[-1],number))
    drained=[]
    for (pub,number),(ret,left) in zip(ordered,retired,strict=True):
        assert pub<ret
        prior=path(n-1) if n>15 else 0
        count=bisect_right(pos,ret)
        if number is None:
            assert count==prior
            continue
        assert number==n and pub<pos[prior]
        if count==path(n+1):
            assert not pubs[n+1]
            n+=1
            repeated.append(n)
        assert count==path(n)
        end[n]=ret
        if not left:
            drained.append(n)
        n+=1
    assert n==271 and drained[-1]==270
    assert starts==[15]+[n+1 for n in drained[:-1]]
    assert repeated[:2]==[57,223]
    return pos,pubs,end,drained[:-1]


def clocks(rows,start,stop):
    totals=Counter()
    for a,b,v in partition(rows,start,stop):
        totals[v]+=b-a
    assert sum(totals.values())==stop-start
    return [totals[v] for v in (0,17,21,22,23,25,26)]


def inspect(d,dose,probe):
    pos,pubs,end,drained=queue(d)
    raw=d['before']
    assert raw==143621339
    stamps=d['depths']
    def depth(t):
        return next(v for at,_,v,pc in reversed(stamps) if at<=t)
    def remaining(t):
        return path(237)-bisect_right(pos,t)
    n,sent,wire=d['packets'][223]
    assert n==238 and sent==raw+dose and wire==sent+22*640
    packet=d['reads'][4974:4996]
    assert [due for due,read,b in packet]==list(range(sent+640,wire+1,640))
    read=packet[-1][1]
    command=d['commands'][230]
    published=pubs[238][-1]
    assert wire<read<command<published
    k=path(237)
    assert pos[k-1]<end[237]<pos[k] and published<pos[k]
    assert end[191]<raw<end[192] and pubs[232][-1]<raw<pubs[233][-1]
    assert d['commands'][225]<raw<d['commands'][226]
    assert d['packets'][222][2]<d['reads'][4973][1]<raw
    assert d['acknowledgements'][218]==[233,raw-640]
    assert depth(raw)==40 and bisect_right(pos,raw)==6792
    assert path(192)-6792==5 and path(232)-6792==1224 and remaining(raw)==1376
    assert pubs[237][-1]<published
    # N233 through N237 arrived before the pause, even if not yet published.
    assert all(len(pubs[n])==1 and raw<pubs[n][0]<published for n in range(233,238))
    assert drained==([237] if dose==8000000 else [])
    at={key:[t-sent,depth(t),remaining(t)] for key,t in
        [('start',sent),('read',read),('dispatch',command),('beforePublish',published-1)]}
    assert remaining(published)==remaining(published-1)
    report=dict(at=at,sendToPublish=published-sent,slack=end[237]-published,
                gap=pos[k]-pos[k-1],queueAtPublish=depth(published),
                reachesTail=end[237]-sent,retire235=end[235]-sent,
                first238=pos[k]-sent,readToDispatch=command-read,
                baseToPublish=published-raw,
                cpu=clocks(d['rows'],command,published),delay=dose)
    if sent<end[235]<published:
        report['beforeProtection']=clocks(d['rows'],command,end[235])
        report['afterProtection']=clocks(d['rows'],end[235],published)
    events=[e for e in probe if e[1]==238]
    pcs=[e[2] for e in events]
    tests=[]
    last=command
    for t,n,pc,q,r24,exit,z,interrupts in events:
        assert last<t<published and q==depth(t) and interrupts==0
        if pc in (0x170ee,0x175e4):
            tests.append([t-sent,q,remaining(t),clocks(d['rows'],command,t)[0]])
        if pc in (0x170f2,0x175e8):
            assert t==last+2 and r24==q
        last=t
    assert pcs[:2]==[0x170ee,0x170f2]
    first=events[0][0]
    if len(pubs[238])>1:
        assert first>pubs[238][-2]
    if tests[0][1]<3 or len(pubs[238])>1:
        assert pcs[2:]==[0x171f4]
        report['result']='warmup' if len(pubs[238])>1 else 'protected'
    else:
        assert pcs[2:4]==[0x175e4,0x175e8]
        if tests[1][1]<3:
            assert pcs[4:]==[0x17600,0x17604]
            report['result']='discard'
        else:
            assert pcs[4:]==[0x175ec] and events[-1][5]>0
            report['result']='join'
            report['exit']=events[-1][5]
    if dose==4400000:
        assert report['result']=='protected' and depth(command)==3
        assert tests==[[104340,2,55,20303]] and first-end[235]==25505
        assert report['beforeProtection'][0]==13873 and depth(published)==3
    elif dose==8000000:
        assert report['result']=='warmup' and tests[0][1]==4
    else:
        assert report['result']=='join' and report['exit']==3703
        assert tests[0][1]==tests[1][1] and tests[1][0]<end[235]-sent
    report['tests']=tests
    report['checkVs235']=first-end[235]
    return report


def reject_changes(d,dose,probe):
    a=next(j for j,e in enumerate(probe) if e[1]==238)
    for row,column in [(a,3),(a+1,4),(a+1,0),(a+2,2)]:
        changed=probe[:]
        changed[row]=probe[row][:]
        changed[row][column]^=1
        try:
            inspect(d,dose,changed)
        except AssertionError:
            continue
        raise AssertionError('accepted corrupted event')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply RX root and probe directory')
    root,folder=map(Path,sys.argv[1:])
    for dose in sorted(PINS):
        peak={1986084:200,3690019:275}.get(dose)
        src=root/'peaks'/f'peak{peak}.json' if peak else root/f'stop{dose//16000}.json'
        raw=src.read_bytes()
        assert sha256(raw).hexdigest()==PINS[dose]
        d=json.loads(raw)
        probe=json.loads((folder/f'probe{dose}.json').read_bytes())
        report=inspect(d,dose,probe)
        reject_changes(d,dose,probe)
        print(dose,json.dumps(report))
