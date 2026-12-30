"""Audit the scope of the mixed service hypothesis on the pinned X44 replays."""
from bisect import bisect_left
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual

# Period, per-service price excluding nested IRQs, count carry.
MODEL = {17:(3001,1570,2),21:(2470,231,2),22:(4096,740,2),
         23:(16384,85,2),25:(640,82,4)}


def carry(starts,period):
    """Minimum b with count <= b + floor(span / period) for every closed interval."""
    if not starts or period<=0 or any(x>=y for x,y in zip(starts,starts[1:])):
        raise ValueError('Expected ordered selection times and positive period')
    low = (-starts[0],0)
    worst = (0,0,0)
    for i,t in enumerate(starts):
        w = i*period-t
        low = min(low,(w,i))
        worst = max(worst,(w-low[0],low[1],i))
    diff,j,i = worst
    b = 1+(diff+period-1)//period
    assert b==i-j+1-(starts[i]-starts[j])//period
    return b, [starts[j],starts[i],i-j+1]


def own(rows,nested):
    if set(rows)!=set(MODEL)|{26}:
        raise ValueError('Unexpected interrupt sources')
    other = sorted((r[1],r[-1]) for k,v in rows.items() if k!=17 for r in v)
    timers = [(t,u) for _,t,u in rows[17]]
    for seq in (other,timers):
        if any(t>=u for t,u in seq) or any(x[1]>y[0] for x,y in zip(seq,seq[1:])):
            raise ValueError('Inconsistent IRQ intervals')
    starts = [t for t,u in other]
    result = {}
    seen = set()
    for t,u in timers:
        i,j = bisect_left(starts,t),bisect_left(starts,u)
        if i and other[i-1][1]>t or j>i and other[j-1][1]>u:
            raise ValueError('Partial overlap')
        result[t] = u-t-sum(b-a for a,b in other[i:j])
        assert result[t]>0
        seen.update(starts[i:j])
    seen.intersection_update(r[1] for r in rows[26])
    if len(seen)!=len(nested) or seen!={r[0] for r in nested}:
        raise ValueError('Nesting record disagrees')
    return result


def audit(data):
    rows = {int(k):v for k,v in data['rows'].items()}
    times = own(rows,data['nested'])
    begin,stop = data['packets'][0][1],data['acknowledgements'][-1][1]
    result = {}
    for k,(period,price,b) in MODEL.items():
        events = [(r[1],times[r[1]] if k==17 else r[-1]-r[1])
                  for r in rows[k] if begin<=r[1]<stop]
        starts = [t for t,d in events]
        m,w = carry(starts,period)
        d,t = max((d,t) for t,d in events)
        if k==17:
            assert d>price+146 and m>b
        else:
            assert d<=price and m<=b
        result[k] = dict(count=len(events),peak=d,at=t,above=sum(c>price for _,c in events),
                         carry=m,witness=w)
    return result


def run(root):
    if not __debug__:
        raise ValueError('Assertions required')
    results = {}
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(Path(root)/f'pause-{ms}.json',pin)
        assert data['ms']==ms
        results[ms] = audit(data)
    return dict(observed=results,globalTimer1Model=False,runHistory=False,physicalAcceptance=False)


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,separators=(',',':')))
