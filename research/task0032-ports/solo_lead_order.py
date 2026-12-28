"""Order of the base booking, X, nested E pulse and lead decision in the 32 X44 prints."""
from bisect import bisect_right
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch
import solo_clock_feed_check as feed


def demand(d):
    # Both linked programs share these sites. Match each signed update to its
    # actual owner. The enclosing suite also reconstructs the independent E ledger.
    rows=[r for r in d['eLog']['writes'] if 0xa35<=r[2]<=0xa38]
    lead=q=0
    history={}
    for hi,lo in zip(rows[::2],rows[1::2],strict=True):
        t,pc,address,low,mask,irq=lo
        assert hi[0]+2==t and hi[2]==address+1 and hi[4:]==lo[4:] and not mask
        assert t not in history
        value=int.from_bytes(bytes([low,hi[3]]),'little',signed=True)
        if address==0xa37:
            assert (pc,irq)==(0x2ee90,17)
            lead=value
        else:
            assert address==0xa35
            if irq==21:
                assert pc==0xda4a and abs(value-q)==1
            elif pc==0x2d454:
                assert irq==17 and value==q+1
            else:
                assert irq==17 and pc==0x2eea4
            q=value
        history[t]=(pc,q,lead)
    assert not lead and not q
    return history


def pattern(t,x,rate,end,lead,speed,gain,updates,pulses,irq):
    assert t<x<rate<end
    floor,frac=divmod(speed*gain,65536)
    assert floor+1==lead and frac>0
    if pulses:
        assert len(pulses)==len(updates)==1
        (edge,sign),=pulses
        (at,pc,q,l),=updates
        assert (pc,q,l)==(0xda4a,0,lead) and sign==1 and edge+4==at
        assert t<irq[1]<edge<at<irq[2]<rate and edge!=x
        return 'before X' if edge<x else 'after X'
    assert irq is None and len(updates)==2
    (change,pc,q,l),(at,site,rest,final)=updates
    assert (pc,q,l,site,rest,final)==(0x2ee90,1,floor,0x2eea4,0,floor)
    assert rate<change<at<end and at==change+10
    return 'absorbed'


def scan(d):
    timer=d['rows']['17']
    calls=[start for _,start,_ in timer]
    comp=d['rows']['21']
    service=[start for _,start,_ in comp]
    rates=d['rates']
    entries=[r[0] for r in rates]
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    edges=[(t,sign) for t,sign,rise,_ in d['extruder'] if rise]
    times=[t for t,_ in edges]
    assert len(x)==9174 and times==[t for t,b,_ in d['controls'][1:] if b&16]
    history=demand(d)
    events=list(history)
    assert events==sorted(events)
    bases=[t for t,(pc,_,_) in history.items() if pc==0x2d454]
    assert len(bases)==896
    seen={}
    stats=Counter()
    for t in bases:
        j=bisect_right(calls,t)-1
        k=bisect_right(entries,t)
        rate,speed,ptr,gain=rates[k]
        end=min(timer[j][2],entries[k+1]) if k+1<len(entries) else timer[j][2]
        assert j>=0 and calls[j]<t<rate<end
        step=x[bisect_right(x,t)]
        assert t<step<rate
        _,q,lead=history[t]
        floor,frac=divmod(speed*gain,65536)
        if not (q==1 and floor+1==lead and frac):
            continue
        updates=[(u,*history[u]) for u in events[bisect_right(events,t):bisect_right(events,end-1)]]
        pulses=edges[bisect_right(times,t):bisect_right(times,end-1)]
        irq=comp[bisect_right(service,pulses[0][0])-1] if pulses else None
        case=(t,step,rate,end,lead,speed,gain,updates,pulses,irq)
        category=pattern(*case)
        stats[category]+=1
        assert (lead,gain)!=(10,152)
        seen.setdefault(category,case)
    assert set(seen)=={'before X','after X','absorbed'}
    return stats,seen


def controls(samples):
    count=0
    for label,case in samples.items():
        t,x,entry,end,lead,v,gain,updates,pulses,irq=case
        faults={1:entry,4:lead+1,6:0,7:[]}
        if label!='absorbed':
            edge,sign=pulses[0]
            faults.update({8:[(edge,-sign)],9:[irq[0],edge,irq[2]]})
        else:
            faults[7]=updates[::-1]
            faults[3]=updates[-1][0]
        for field,value in faults.items():
            broken=list(case)
            broken[field]=value
            try:
                pattern(*broken)
            except AssertionError:
                count+=1
                continue
            raise AssertionError((label,field))
    assert count==17
    return count


def verify(objdump,folder,name,records,prior,booking):
    inspect=feed.inspect
    total=Counter()
    witnesses={}
    rejected=0
    def capture(ticks,raw,*args):
        nonlocal rejected
        result=inspect(ticks,raw,*args)
        stats,seen=scan(json.loads(raw))
        assert ticks not in witnesses
        witnesses[ticks]=seen
        total.update(stats)
        rejected+=controls(seen)
        return result
    with patch.object(feed,'inspect',capture),redirect_stdout(StringIO()):
        result=feed.suite(objdump,folder,name,records,prior,booking)
    assert len(witnesses)==16 and rejected==272
    assert [total[k] for k in ('before X','after X','absorbed')]=={
        'reference':[2180,3503,75],'half':[1370,2037,31]}[name]
    print(name,'base',896*len(witnesses),dict(total),'rejected',rejected,flush=True)
    for label,sample in witnesses[feed.DELAY].items():
        print(name,label,sample)
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply OBJDUMP reference-build half-build reference-runs half-runs clock booking.json')
    objdump,original,half,ref,candidate,clock,booking=(Path(x).resolve() for x in sys.argv[1:])
    previous=feed.witnesses(clock)
    feed.compare(verify(objdump,original,'reference',ref,previous,booking),
                 verify(objdump,half,'half',candidate,previous,booking))
    print('32 complete runs, 544 rejected changes, releaseProof=False')
