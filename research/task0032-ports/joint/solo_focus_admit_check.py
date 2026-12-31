"""Audit gaps between global and RX-eligible boundaries on the checked X44 jobs."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint.solo_focus_cpu import PINS

HIGH=(17,21,22,23)


def grid(h,selected,reads,rx):
    lo,hi=h['origin'],h['last'][0]
    hist={int(k):v for k,v in h['hist'].items()}
    assert min(hist)>0 and min(hist.values())>0
    assert sum(k*v for k,v in hist.items())==hi-lo
    considered={t:v for t,v in selected.items() if not rx or v not in HIGH}
    maxima={int(k):row for k,row in h['maxima'].items()}
    assert set(maxima)=={0}|{v for t,v in considered.items() if lo<=t<hi}
    choices=sorted(considered)
    def interval(a,b,oldpc,pc,choice,after,n):
        assert lo<=a<b<=hi and b-a in hist and oldpc%2==pc%2==0
        assert selected.get(a,0)==choice and selected.get(b,0)==after
        assert considered.get(a,0)==choice and considered.get(b,0)==after
        i=bisect_right(choices,a)
        assert i==len(choices) or choices[i]>=b
        assert n==bisect_right(reads,b)
    for v,row in maxima.items():
        assert row[0]==row[2]-row[1] and row[5]==v
        interval(*row[1:])
    peak=max(maxima.values())
    assert peak[0]==max(hist)
    wide=h['wide']
    assert Counter(row[1]-row[0] for row in wide)=={k:v for k,v in hist.items() if k+32>=1280}
    assert all(a[1]<=b[0] for a,b in zip(wide,wide[1:]))
    for row in wide:
        interval(*row)
    return dict(count=1+sum(hist.values()),peak=peak,wide=len(wide))


def upper(h,lo,hi):
    """First changed byte on the intact prefix, with an initially free receiver."""
    assert h['origin']<lo<=hi<=h['last'][0]
    # The histogram covers every gap. Clip every potentially late one to the
    # queried interval. For smaller gaps even the unclipped bound suffices.
    safe=max([0]+[int(w)+32 for w in h['hist'] if int(w)+32<1280])
    for a,b,*_ in h['wide']:
        first=max(a+1,lo)
        if first<=min(b,hi):
            safe=max(safe,b+33-first)
    return safe


def first_poll(d,h):
    n,_,before=d['packets'][42]
    poll,start,end=d['packets'][43]
    ack,lf=d['acks'][38]
    assert (n,poll,ack)==(57,58,53) and before<lf
    assert start==lf+640+32000000 and end-start==7*640
    lo,hi=lf+1280,start+640
    rows=[row for row in d['reads'] if before<=row[0]<=hi]
    assert len(rows)==2 and rows[0][0]==before and rows[0][1]<lo
    assert rows[-1][0]==hi and rows[-1][2]==0x83
    age=upper(h,lo,hi)
    assert rows[-1][1]-hi<=age<1280
    return dict(earliest=lo,latest=hi,positions=hi-lo+1,ageBound=age)


def check(d,h):
    g,r=h['globalIrq'],h['rxIrq']
    lo,hi=g['origin'],g['last'][0]
    assert (lo,hi)==(r['origin'],r['last'][0])
    assert lo==d['states'][4]['at']<d['packets'][0][1]<d['acks'][-1][1]<hi
    assert hi<d['states'][-1]['at']
    selected={t:int(v) for v,calls in d['rows'].items() for _,t,*_ in calls}
    assert len(selected)==sum(map(len,d['rows'].values()))
    reads=[t for _,t,_ in d['reads']]
    assert h['status']==sum(lo<=t<=hi for t in reads)
    assert h['status']==sum(v==25 and lo<=t<=hi for t,v in selected.items())
    global_irq=grid(g,selected,reads,False)
    rx=grid(r,selected,reads,True)
    assert global_irq['count']-rx['count']==sum(v in HIGH and lo<=t<=hi for t,v in selected.items())
    assert all(t-u==33 for (_,u,_),t in zip(d['rows']['25'],reads,strict=True))
    result=dict(allIrq=global_irq,rxIrq=rx,rawAgeBound=rx['peak'][0]+32)
    if d['focus']=='pause':
        result['N58']=first_poll(d,r)
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace and histogram directory with assertions enabled')
    root=Path(sys.argv[1])
    for name,pin in PINS.items():
        raw=(root/name).read_bytes()
        assert sha256(raw).hexdigest()==pin
        print(name,json.dumps(check(json.loads(raw),json.loads((root/(name+'.gaps')).read_bytes())),
                              sort_keys=True))
