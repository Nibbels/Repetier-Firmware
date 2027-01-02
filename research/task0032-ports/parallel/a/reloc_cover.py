"""X44 Single. Signed coverage and actual COMPA arm times on the six V1 traces.
Run after reloc_bound and reloc_endings. First argument is the pilot folder.
Pass --native DIR to compare raw histories and include the .arms captures.
No release assertion and no additional motion runs.
"""
from argparse import ArgumentParser
from bisect import bisect_left as left,bisect_right as right
from hashlib import sha256
from itertools import accumulate,pairwise
import json
from pathlib import Path
from unittest.mock import patch

import contour_check as cc
import reloc_arms_check as arms
from reloc_17_profiles import CAPTURE,ELF

BUILD='f37aed6bc53913fe7100cc0869e352e302e53b6a'
ARDUINO='5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb'
NATIVE='ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73'
NATIVE_ELF='5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297'



def pulses(d):
    # Reconstruct both STEP edges and direction from the actual control port.
    at,net,width=cc.motor(d)
    assert width==31 and net[-1]==842
    assert all(v-u==31 for u,v in zip(at[::2],at[1::2],strict=True))
    rises=at[::2]
    spacing=min(v-u for u,v in pairwise(rises))
    assert spacing>=36*64+1
    setup,hold=[],[]
    for (_,v,_),(t,w,_) in pairwise(d['controls']):
        if (v^w)&64:
            assert not (v|w)&16
            j=left(rises,t)
            assert j<len(rises)
            setup.append(rises[j]-t)
            if j:hold.append(t-at[2*j-1])
    assert min(setup)>=31 and min(hold)>=31
    service=d['rows']['21']
    assert all(a[-1]<=b[0] for a,b in pairwise(service))
    assert all(f<=s<e and s-f<=3963 and e-s<=262 for f,s,e in service)
    return dict(pulses=len(rises),directionChanges=len(setup),spacing=spacing,
                setup=min(setup),hold=min(hold),calls=len(service),
                selection=max(s-f for f,s,e in service),response=max(e-f for f,s,e in service))


def cover(d,*,early=None):
    # For every positive booked amount k the final upward crossing to k is
    # the earliest point from which the motor can never fall below k again.
    base,extra=cc.bookings(d['book'],0x36e7e,0x36f22,False)
    assert (len(base),len(extra))==(840,2)
    book=sorted(base+extra)
    events=sorted([(t,1,0) for t in book]+[(t,0,s) for t,s,high,_ in d['extruder'] if high])
    assert all(a[0]<b[0] for a,b in pairwise(events))
    up={}
    b=net=0
    q=[]
    for t,add,s in events:
        b+=add
        net+=s
        if s==1:up[net]=t
        q.append(b-net)
    assert b==net==842 and min(q)>=-9 and max(q)<=1
    pending=[(t,up[k]) for k,t in enumerate(book,1) if t<up[k]]
    # Independently recompute from the suffix minima used in solo_finish.
    v=list(accumulate(s for _,_,s in events))
    suffix=list(accumulate(reversed(v),min))[::-1]
    assert all(up[k]==events[left(suffix,k)][0] for k in range(1,843))
    # reloc_endings identifies these as the layer ends and any extra stop.
    stops=[row[0] for row in d['retired'] if row[6:8]==[-1,0]]
    if early is not None:
        # A layer's final reverse pulse can precede queue retirement.
        row,=[r for r in d['retired'] if r[0]==early]
        assert row[6:8]==[0,0] and row[1]>0 and row[5]==right(book,early)
        stops=sorted(stops+[early])
    assert len(stops)==16+int(d['focus'] not in ('steady','fault'))
    assert stops[-1]==d['retired'][-1][0]
    starts=[d['states'][4]['at'],*stops[:-1]]
    assert [t for t,u in pending]==[book[right(book,start)] for start in starts]
    xy=[t for t,k,_,rise,*_ in d['pulses'] if k<2 and rise]
    for t,u in pending:
        assert t<u<book[right(book,t)] and right(xy,u)-right(xy,t)==2
    return pending,dict(coveredAtBooking=len(book)-len(pending),waiting=len(pending),
        q=[min(q),max(q)],maxDelay=max(u-t for t,u in pending),
        minSlack=min(book[right(book,t)]-u for t,u in pending))


def observed(d,raw,pending):
    windows=arms.audit(d,json.loads(raw))
    changes=[w['t'] for w in windows]
    xy=[t for t,k,_,rise,*_ in d['pulses'] if k<2 and rise]
    before,after,tails,gaps=[],[],[],[]
    t1=d['rows']['17']
    step=[s for _,s,_ in t1]
    service=d['rows']['21']
    selected=[s for _,s,_ in service]
    rises=[t for t,_,high,_ in d['extruder'] if high]
    # If still continuously eligible, one fresh two-tick guard (or an
    # earlier old target) and the 40-tick direction delay suffice.
    R=3963+262+9
    first=3*64+R
    turn=42*64+R
    bound=first+turn+1
    assert bound==11349
    for t,u in pending:
        j=right(changes,t)
        w=windows[j]
        a=w['t']
        assert t<a<u<a+w['disable'] and (not j or changes[j-1]+windows[j-1]['disable']<t)
        assert w['p']==2 and w['h']==1 and w['dir']<=0
        assert right(xy,a)-right(xy,t)==2
        # Signal ordering and headroom on the actual timer deadlines.
        k=right(step,a)-1
        ret=t1[k][2]
        due=t1[k+1][0]
        i=right(selected,a)
        f,s,e=service[i]
        g,v,b=service[i+1]
        assert a<f<=s<e<=g<=v<u<b<due
        assert e-a<=first and b-e<=turn
        assert rises[right(rises,t)]==u
        assert ret<due-bound
        tails.append(ret-a)
        gaps.append(due-ret)
        before.append(a-t)
        after.append(u-a)
    assert max(after)<bound
    return dict(bookToArm=max(before),armToPulse=max(after),
                maxArmToRETI=max(tails),minRETIToNextFlag=min(gaps),
                minPostRETIReserve=min(gaps)-bound,arms=sha256(raw).hexdigest())


def finish(d):
    # N229 M400 and N230 M114 are command dispatches. The old CLI,
    # drain and return observers are absent in the current captures.
    q=d['retired'][-1]
    last=d['pulses'][-2][0]
    pulse=d['extruder'][-2][0]
    wait,read=d['commands'][-4:-2]
    flag,selection,off=d['rows']['21'][-1]
    assert d['pulses'][-2][1:4]==[1,False,True] and d['extruder'][-2][1:]==[-1,True,222]
    assert q[1:8]==[0,5054,194,2560,843,-1,0] and q[0]==last+602
    assert wait<last<q[0]<pulse<flag<=selection<off<read
    assert d['checkpoints'][-3][1:6]==[read,5054,194,2560,842]
    return dict(lastE=pulse-last,cooldownEnd=off-last,m114=read-last)


def main(args):
    raw=(args.pilot/'capture.json').read_bytes()
    assert sha256(raw).hexdigest()==CAPTURE
    meta=json.loads(raw)
    assert meta['image']['ELF']==ELF and meta['kind']=='pilot' and not meta['releaseProof']
    assert set(meta['profiles'])==set(arms.PROFILES)
    for name in arms.PROFILES:
        raw=(args.pilot/name).read_bytes()
        assert sha256(raw).hexdigest()==meta['profiles'][name][name]
        d=json.loads(raw)
        assert d['focus']==name and d['states'][4]['at']==meta['origin']
        pending,r=cover(d)
        r.update(pulses(d))
        r.update(finish(d))
        if args.native:
            file,=args.native.rglob(name+'.arms')
            other=file.parent
            assert not other.samefile(args.pilot) and raw==(other/name).read_bytes()
            native=json.loads((other/(name+'.capture.json')).read_bytes())
            assert native['kind']=='candidate' and native['releaseProof'] is False
            assert native['origin']==meta['origin'] and native['map']['pilotOnly'] is False
            assert native['input']==dict(BUILD=BUILD,ARCHIVE=NATIVE)
            assert native['report']==ARDUINO and native['image']['ELF']==NATIVE_ELF
            assert native['profiles'][name][name]==sha256(raw).hexdigest()
            r.update(observed(d,file.read_bytes(),pending))
        if args.reference:
            from advance import solo_finish as old
            def ledger(rows):return cc.bookings(rows,0x36e7e,0x36f22,False)
            with patch.object(cc.layers.xyz,'START',meta['origin']),patch.object(cc.layers.flow,'bookings',ledger):
                assert old.contour(d)==pending
        print(name,json.dumps(r,sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('pilot',type=Path)
    arg.add_argument('--native',type=Path)
    arg.add_argument('--reference',action='store_true')
    main(arg.parse_args())
