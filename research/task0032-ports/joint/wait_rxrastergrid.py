"""X44 #2995. RX envelope for N62..65, isolating three selections inside a fresh Timer1."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxn16review as review

s,v,rx = review.s,review.v,review.span.rx
p,hot = rx.p,rx.hot
FIRST = (4706306,4864305,4928094,5033308)
FRONT = (170,171,173,175,177,179)
PINS = {
    'N16SPAN':review.PINS['N16SPAN'],
    **{k:rx.PINS[k] for k in ('JOINCUT','BRAKEGRID','N16')},
}


def costs(paths,curve):
    """Only for the first read, exclude three displacements in the fresh
    timer after a previous Timer1 RETI. Keep all other distributions."""
    group = list(paths.values() if isinstance(paths,dict) else paths)
    if not group or tuple(curve[:6])!=FRONT:
        raise ValueError('Expected paths and the checked dispatcher curve')
    wide = rx.costs(group,curve,True)
    # This includes old alone, foreground alone, and all three displacements
    # in a fresh timer without an old one.
    one = rx.costs(group,curve,False)[3]
    split = max(q['ret'][i]+curve[j]+r['fresh'][3-i-j]
                for q in group for r in group
                for i in range(4) for j in range(4-i) if i+j>0)
    result = wide[:3]+[max(one,split)]+wide[4:]
    if not (wide==sorted(wide) and result==sorted(result) and result[3]<=wide[3]):
        raise ValueError('Non-monotone selection prices')
    return result


def reads(prices,one,pair):
    """k=1 and k=2 use the unrestricted prices at k+3. This also covers
    the unrestricted price at m=3 with fewer displacements."""
    if len(prices)!=6 or list(prices)!=sorted(prices) or prices[3]<FRONT[0]:
        raise ValueError('Missing or inconsistent prices')
    rows = rx.reads(prices,one,pair)
    assert rows==[s.TX+prices[k+3]+rx.A+pair+k*v.RX+v.READ for k in range(3)]
    return rows


def interval(prices,service,first_read):
    """Necessary range of f-s. Here f is the paired B flag and s the
    first waiting byte. B and O are both selected within the fresh timer."""
    # The first of B and O has at most A before it. O is at f-64.
    hi = s.TX+prices[1]+rx.A+64
    # After the later B/O RETI at most A, remaining fresh own time and
    # the RX prefix remain. The no-old case includes FRONT[0]+fresh[3].
    fresh = prices[3]-FRONT[0]
    last = max(service['compb'],service['overflow']-64)
    lo = first_read+1-(last+rx.A+fresh+v.READ)
    return lo,hi


def packet(first,until,prices,service=rx.SERVICE):
    """First excluded instant in until. Candidate byte numbers start at one."""
    carry,span = p.horizon(service)
    last = hot.last(first)
    if last+p.TAIL>=until:
        raise ValueError('Possible subsequent segment or temperature service')
    flags = hot.grid.calendar(first-carry,last+hot.selection())
    one,pair = p.bounds(flags,span)
    rows = reads(prices,one,max(one,pair[-1]))
    lo,hi = interval(prices,service,rows[0])
    # Keep every intersecting pair, including a cheaper second pair.
    b,o = flags
    candidates = [[i+1,at,n,f,k] for n,f,_ in b for k,g,_ in o if f-g==64
                  for i in range(22) if lo<=f-(at:=first+i*v.FRAME)<=hi]
    return dict(first=first,last=last,one=one,pair=pair,byRun=rows,candidates=candidates)


def exceptions(begin,prices,wide):
    """Classify all B and paired B/O fees from the dispatcher to the tick.
    For the first read the triple exclusion is still a separate premise."""
    b,o = hot.grid.calendar(begin)
    pair = [r for r in hot.grid.pairs() if r[1]-64>=begin]
    assert len(o)==len(pair)+1 and len(b)==190 and o[-1][1]+64==hot.grid.END+1
    assert {f for _,f,_ in o[:-1]}=={f-64 for _,f,_,_ in pair}
    limits = []
    for k in range(3):
        q = wide if k else prices
        cap = min(s.poll.LIMIT+k*v.FRAME,p.TAIL)-s.TX-rx.A-k*v.RX-v.READ
        limits.append([cap-q[k+2],cap-q[k+3]])
    singles = [i for i,_,fee in b if fee>limits[0][0]]
    adc = [i for i,_,_,fee in pair if fee>limits[0][1]]
    assert singles==sorted(adc+[28033,28062])
    assert adc==[i for i,_,t in b if not i%32]
    assert max(t for _,_,t in b)<=min(row[0] for row in limits[1:])
    assert max(t for _,_,_,t in pair)<=limits[1][1]
    third = [i for i,_,_,t in pair if t>limits[2][1]]
    return dict(limits=limits,count=len(pair),adc=adc,single=[28033,28062],third=third,
                heavier=[i for i,_,_,t in pair if 350<t<=limits[0][1]])


def observed(traces,rows):
    peaks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = []
        for n,row in enumerate(rows,62):
            i = 68+(n-15)*22
            received = data['received'][i:i+22]
            assert data['packets'][n-15]==[n,v.C+row['first']-v.FRAME,v.C+row['last']]
            times.append(review.packet(received,data['reads'][i:i+22],data['rows']['25'][i:i+22],
                                       row['byRun']))
        peaks.append(times)
    assert len(peaks)==4 and all(check==peaks[0] for check in peaks)
    return peaks[0]


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,cut,grid,steps = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert pre['observed']==[1034,4611529,FIRST[0]] and pre['service']==rx.SERVICE
    assert cut['cut']['at']==4398221 and cut['through']==grid['through']==hot.grid.END
    until = cut['through']+1
    assert until==5178074 and pre['earliestX1433']<FIRST[0]
    # N16 is a cost reference. Subsequent graph families must be admitted
    # separately and the remaining triple displacement must be excluded.
    paths,curve = steps['paths'],cut['curve']
    prices = costs(paths,curve)
    wide = rx.costs(paths,curve,True)
    assert prices==[555,557,558,560,791,793] and wide[3]==734
    rows = [packet(t,until,prices) for t in FIRST]
    alternate = [packet(t,until,prices,steps['service']) for t in FIRST]
    assert all(all(a[k]==b[k] for k in ('one','pair','byRun'))
               for a,b in zip(rows,alternate,strict=True))
    assert [row['one'] for row in rows]==[339,339,339,345]
    assert [row['pair'][0] for row in rows]==[28040,28076,28092,28120]
    assert all(row['pair'][-1]==350 and row['byRun']==[1258,1571,1655] for row in rows)
    # Check the unrestricted m=3 term explicitly for both subsequent reads.
    for k in (1,2):
        peak = max(wide[k+i+j]+i*rx.A+fee for i in range(2) for j,fee in enumerate((0,345,350)))
        assert s.TX+peak+k*v.RX+v.READ==rows[0]['byRun'][k]
    ids = [[x[0] for x in row['candidates']] for row in rows]
    assert ids==[[20,21,22],[4,5,6],[7,8],[21,22]]
    extra = exceptions(cut['cut']['at'],prices,wide)
    assert extra['count']==47 and extra['heavier']==[27984,28080] and extra['third']==[28000]
    seen = hot.packets(traces,62,FIRST)
    assert seen==[1122,5046748,5178333] and seen[1]+p.TAIL<until<seen[2]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,prices=prices,unrestricted=wide,byRun=rows[0]['byRun'],
                observed=seen,checks=observed(traces,rows),first=FIRST,until=until,
                one=[row['one'] for row in rows],pairs=[row['pair'] for row in rows],
                offsets=interval(prices,pre['service'],rows[0]['byRun'][0]),candidates=ids,
                margin=until-seen[1]-p.TAIL,exceptions=extra)


if __name__=='__main__':
    print('WAIT_RXRASTERGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
