"""Finite joint sliding-window inventory. Run after the #2995 Solo RX auditor."""
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from hashlib import sha256
from pathlib import Path
import sys
from solo_route_check import clocks

VECTORS=(17,21,22,23,25,26)
PINS={
    0:'5f4dd754cd21fa868c82b450ec66e3b16e01e89384b90acdaba5bbfef103c7d2',
    3200000:'be6522dc7da35d092ad62b5c2aba06ef061356af3c146f3184ebb2778cb689b3',
    4400000:'65add6fe911466b64634099d9385c07fe2ad864ab11fecad79fa955ab025edd3',
    8000000:'c8b59a22accff4e214001854fafb30106e6547ec226b8c252f78b763cf4980c1',
    1986084:'4c0d7427753fc558cae97018a9712d3ca62a445b9d75247f78dff049679bf0bb',
    3690019:'6ebc8989d49fb6b20c50a2ee1403f906b7fede051eff55c951288e89860e3582',
}


def partition(rows,lo,hi):
    # A nested vector preempts Timer1. Charge its duration exactly once.
    assert sorted(map(int,rows))==list(VECTORS) and lo<hi
    stamps=[]
    for key,calls in rows.items():
        v=int(key)
        for due,start,*_,end in calls:
            assert due<=start<end
            if end>lo and start<hi:
                stamps.extend(((max(start,lo),1,v),(min(end,hi),-1,-v)))
    stack=[]
    edge=lo
    for at,kind,tag in sorted(stamps):
        if at>edge:
            yield edge,at,stack[-1] if stack else 0
            edge=at
        if kind==1:
            assert not stack or (stack==[17] and tag!=17)
            stack.append(tag)
        else:
            assert stack and stack[-1]==-tag
            stack.pop()
    assert not stack
    if edge<hi:
        yield edge,hi,0


def minimum(pieces,width):
    # Free-time integral F is piecewise linear. Between changes of F(t)
    # or F(t+w), F(t+w)-F(t) is linear as well. Test both sets of knots.
    a,b=pieces[0][0],pieces[-1][1]
    assert 0<width<=b-a
    start=[a]
    free=[0]
    for left,right,v in pieces:
        assert left==start[-1] and right>left
        start.append(right)
        free.append(free[-1]+(right-left if not v else 0))
    def total(at):
        j=bisect_right(start,at)-1
        return free[j]+(at-start[j] if j<len(pieces) and not pieces[j][2] else 0)
    count,t=min((total(x+width)-total(x),x) for k in start for x in (k,k-width) if a<=x<=b-width)
    return t,count


def witness(rows,t,width,free):
    # Independent cut on original, inclusive vector intervals. It must
    # reproduce each total even when the window opens inside nested work.
    totals=Counter()
    carry=[]
    for key,calls in rows.items():
        v=int(key)
        for _,s,*_,e in calls:
            if s>=t+width:
                break
            if e<=t:
                continue
            if s<t:
                carry.append(v)
            totals[v]+=min(t+width,e)-max(t,s)
    pieces=list(partition(rows,t,t+width))
    actual=Counter()
    for s,e,v in pieces:
        actual[v]+=e-s
    assert free==actual[0] and sum(actual.values())==width
    assert all(totals[v]==actual[v] for v in VECTORS if v!=17)
    assert totals[17]>=actual[17]
    return dict(at=t,free=free,carry=sorted(carry),own=[actual[v] for v in VECTORS],
                inside=totals[17]-actual[17])


def scan(d,*,expected_bytes=5734):
    assert not d['adcLost'] and d['adc13']==107
    ovf=clocks(d)
    rows=d['rows']
    assert len(d['commands'])==266 and len(d['reads'])==expected_bytes
    for key,calls in rows.items():
        assert all(a[-1]<=b[1] for a,b in zip(calls,calls[1:]))
    for (due,s,e),(done,read,value),wire in zip(rows['25'],d['reads'],d['received'],strict=True):
        assert [done,value]==wire and due==done and s+33==read<e and read-due<1280
    lo,hi=d['commands'][7],d['commands'][-2]
    pieces=list(partition(rows,lo,hi))
    busy=[]
    for s,e,v in pieces:
        if v:
            if busy and busy[-1][1]==s:
                busy[-1][1]=e
            else:
                busy.append([s,e])
    outside=sum(e-s for s,e,v in pieces if not v)
    assert hi-lo-outside==sum(e-s for s,e in busy)
    windows={}
    for width in (640,4096,16384,160000):
        t,count=minimum(pieces,width)
        w=witness(rows,t,width,count)
        for name,events in [('rx',d['received']),('adc',[(p,) for _,p,_,_ in d['published']]),
                            ('e',[ev for ev in d['extruder'] if ev[2]])]:
            times=[ev[0] for ev in events]
            assert times==sorted(times)
            w[name]=bisect_left(times,t+width)-bisect_left(times,t)
        windows[width]=w
    return dict(span=hi-lo,outside=outside,longest=max((e-s,s) for s,e in busy),
                windows=windows,rx=max(r-t for t,r,v in d['reads']),ack=ovf,
                pwm=max(w-due for due,s,w,e in rows['22']),adc=len(d['published']))


def dense(d,result):
    """Independent check, one cell per CPU clock, all integer starts."""
    import numpy as np
    lo,hi=d['commands'][7],d['commands'][-2]
    grid=np.zeros(hi-lo,dtype=np.uint8)
    for v in VECTORS:
        for _,s,*_,e in d['rows'][str(v)]:
            if e>lo and s<hi:
                grid[max(lo,s)-lo:min(e,hi)-lo]=v
    prefix=np.empty(hi-lo+1,dtype=np.int32)
    prefix[0]=0
    np.cumsum(grid==0,out=prefix[1:],dtype=np.int32)
    assert prefix[-1]==result['outside']
    for w,row in result['windows'].items():
        counts=prefix[w:]-prefix[:-w]
        j=int(np.argmin(counts))
        assert lo+j==row['at'] and counts[j]==row['free']
        bins=np.bincount(grid[j:j+w],minlength=27)
        assert [int(bins[v]) for v in VECTORS]==row['own']
    t=result['longest'][1]
    result['longestMix']=witness(d['rows'],t,result['longest'][0],0)


def controls():
    # Exhaustive short reference with both ends allowed to split an IRQ.
    rows={str(v):[] for v in VECTORS}
    rows['17']=[[0,1,18],[22,22,31]]
    rows['25']=[[2,3,8],[33,33,38]]
    rows['22']=[[14,14,16,17]]
    rows['21']=[[17,18,21]]
    for lo,hi in ((0,40),(4,36),(5,7),(9,18)):
        parts=list(partition(rows,lo,hi))
        free=[int(not any(r[1]<=t<r[-1] for calls in rows.values() for r in calls)) for t in range(lo,hi)]
        for width in range(1,len(free)+1):
            t,n=minimum(parts,width)
            assert (n,t)==min((sum(free[k:k+width]),lo+k) for k in range(len(free)-width+1))
            witness(rows,t,width,n)
    for v,entry in (('21',[4,4,10]),('17',[9,9,13]),('23',[11,6,9])):
        try:
            list(partition({**rows,v:[entry]+rows[v]},0,40))
        except AssertionError:
            continue
        raise AssertionError('accepted invalid nesting or timestamp')


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4) or sys.argv[3:] not in ([],['--dense']):
        raise SystemExit('Supply RX trace root and RX peaks directory after solo_rx_audit.py, optionally --dense')
    controls()
    root,peaks=map(Path,sys.argv[1:3])
    paths=[root/f'stop{n}.json' for n in (0,200,275,500)]+[peaks/f'peak{n}.json' for n in (200,275)]
    for p,pause in zip(paths,PINS,strict=True):
        raw=p.read_bytes()
        assert sha256(raw).hexdigest()==PINS[pause]
        d=json.loads(raw)
        assert d['packets'][223][1]==d['before']+pause
        report=scan(d)
        if sys.argv[3:]:
            dense(d,report)
        print(pause,json.dumps(report),flush=True)
