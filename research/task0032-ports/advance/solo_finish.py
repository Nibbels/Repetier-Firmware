"""X44 #3000. H1 across six credited V1 contours, from boot through M400."""
from bisect import bisect_left
from hashlib import sha256
from itertools import accumulate,pairwise
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_window_check as lost
from solo_signed_service import eligible

PINS = lost.sections.cpu.PINS | lost.PINS


def contour(d):
    """Cover denotes reaching a signed threshold and never falling below it again."""
    start = d['states'][4]['at']
    job = dict(d,case='mesh',pulses=[p for p in d['pulses'] if p[0]>start],
               checkpoints=d['checkpoints'][:-1])
    corners = lost.warm.layers.xyz.check(job)
    lost.sections.layers(d,corners)
    e = lost.warm.layers.flow.check(job,corners)
    assert (e['base'],e['extra'],e['net'])==(840,2,842)

    books = [t for t,*_ in d['book']]
    rises = [(t,s) for t,s,high,_ in d['extruder'] if high]
    events = sorted([(t,1,0) for t in books]+[(t,0,s) for t,s in rises])
    assert all(x[0]<y[0] for x,y in pairwise(events))
    net = list(accumulate(s for t,a,s in events))
    suffix = list(accumulate(reversed(net),min))[::-1]
    pending = []
    booked = 0
    for j,(t,a,s) in enumerate(events):
        booked += a
        assert -9<=booked-net[j]<=1
        if a and suffix[j]<booked:
            assert booked-net[j]==1
            cover = events[bisect_left(suffix,booked,j)][0]
            assert t<cover<books[booked]
            pending.append((t,cover))
    # Exactly the first booking of each layer and of each additional restart.
    starts = [start]+[r[0] for r in corners[3:-1:4]]
    starts.extend(row[0] for row in d['retired'][:-1] if not row[1])
    assert [t for t,end in pending]==[books[bisect_left(books,t)] for t in sorted(starts)]
    return pending


def service(d,samples):
    """Every published eligible balance must have a matching COMPA service."""
    rows = d['rows']['21']
    assert all(a[-1]<=b[0] for a,b in pairwise(rows))
    assert all(f<=t<end and t-f<=3963 and end-t<=262 for f,t,end in rows)
    starts = [t for _,t,_ in rows]
    books = [r[0] for r in d['book']]
    rises = [t for t,_,high,_ in d['extruder'] if high]
    motor = list(accumulate((s for t,s,high,_ in d['extruder'] if high),initial=0))
    seen = set()
    assert all(a[0]<b[0] for a,b in pairwise(samples))
    for t,pc,p,h,i,w,direction,draining,advance,mask,due,net,booked in samples:
        assert booked==bisect_left(books,t) and net==motor[bisect_left(rises,t)]
        assert p-h==booked-net and 0<=h<=9 and advance==1 and mask in (5,7)
        assert i==36 and w in (0,i) and direction in (-1,0,1)
        if mask==7:
            j = bisect_left(starts,t)
            assert j<len(rows) and rows[j][0]==due and due-t<=42*64
            seen.add(j)
        else:
            assert not eligible(p,direction,draining)
    assert len(seen)==len(rows)
    return dict(calls=len(rows),selection=max(t-f for f,t,end in rows),
                response=max(end-f for f,t,end in rows))


def activation(d,samples,pending):
    """First published balance after a cold start or a settled layer, up to its pulse."""
    at = [r[0] for r in samples]
    xy = [(t,k) for t,k,sign,high,*_ in d['pulses'] if k<2 and high]
    held,active = [],[]
    for t,end in pending:
        group = samples[bisect_left(at,t):bisect_left(at,end)]
        assert group[0][2:4]==[1,0] and group[0][6]<=0 and group[0][9]==5
        first = next(r for r in group if eligible(r[2],r[6],r[7]))
        assert first[1:4]==[0x3131a,2,1] and first[9]==7
        path = xy[bisect_left(xy,(t,)):bisect_left(xy,(end,))]
        assert len(path)==2 and path[0][1]==path[1][1] and path[1][0]<first[0]
        assert all(eligible(r[2],r[6],r[7]) for r in group if r[0]>=first[0])
        held.append(first[0]-t)
        active.append(end-first[0])
    assert max(active)<=19585
    return dict(initial=len(pending),cover=max(u-t for t,u in pending),
                untilActive=max(held),fromActive=max(active))


def finish(d,wait):
    """Actual M400 entry, settled CLI, drain call, result and successful branch."""
    assert [r[1] for r in wait]==[0xb346,0x9fe0,0xa046,0x2eeb0,0xa04a,0xb352,0xb358]
    branch,cli,call,drain,result,ret,success = [r[0] for r in wait]
    assert wait[0][2] and all(r[2:5]==[0,0,0] and r[5]==r[6] for r in wait[1:])
    assert all(r[7]==1 for r in wait[-3:]) and drain-cli==89 and result-drain==53
    irqs = [(v,r[-1]-r[1]) for v,rows in d['rows'].items() for r in rows if drain<=r[1]<ret]
    assert irqs==([('17',622)] if d['focus']=='fault' else [])
    assert ret-drain==199+sum(cost for _,cost in irqs)
    last = d['pulses'][-2][0]
    assert d['pulses'][-2][1:4]==[1,False,True]
    retirement = d['retired'][-1]
    pulse = d['extruder'][-2][0]
    m400,m114 = d['commands'][-4:-2]
    assert retirement[0]-last==602 and retirement[1]==0 and retirement[5:8]==[843,-1,0]
    assert d['extruder'][-2][1:]==[-1,True,222]
    assert m400<branch<last<retirement[0]<pulse<cli<call<drain<result<ret<success<m114
    assert d['checkpoints'][-3][1:6]==[m114,5054,194,2560,842]
    flag,entry,off = d['rows']['21'][-1]
    assert pulse<flag<=entry<off<m114
    assert (ret<off)==(d['focus']=='gap')
    assert wait[3][8]==wait[-2][8]==(7 if ret<off else 5)
    return dict(retirement=retirement[0]-last,step=pulse-last,
                drain=drain-last,waitDone=ret-last,cooldownEnd=off-last,m114=m114-last)


def verify(d,wait,samples):
    pending = contour(d)
    return dict(service(d,samples),**activation(d,samples,pending),end=finish(d,wait))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the output directory from advance.solo_finish_run')
    root = Path(sys.argv[1])
    for name,pin in PINS.items():
        raw = (root/name).read_bytes()
        assert sha256(raw).hexdigest()==pin
        traced = json.loads((root/(name+'.e')).read_bytes())
        print(name,json.dumps(verify(json.loads(raw),*traced),sort_keys=True))
