"""X44 #2995. Joint read deadlines up to the last packet before B28934."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighx as x, wait_rxnextjoint as step, wait_rxpostreview as review

s,v,rx,prev,tail = step.s,step.v,step.rx,step.prior,step.tail
PINS = {
    'DEBTSPAN':'e39eefe7dfcfdb9072fbc4683b4d0459345ff1c4074bbcdb4b862ef4fd88cdaa',
    'HIGHCUT':'9d46e5db448d8dce71c334e4bf624fb49e789bfa43b0cdb2cfe92c824d6b81f8',
    'HIGHX':'19124a9397fac9455bbf96bd92118dab9d0f1388ea4c8ea120cc18584f48324c',
    **{k:step.PINS[k] for k in ('LATEFG','LATEGRID','BRAKETX')},
}
OWNERS = ('baseOld','baseNew')


def motion(row,graph,curve,calendar,model=x,*,limit=498):
    b,o = calendar
    if (row['irq'] or not row['enabled'] or row['skip'] or row['pending'] or row['mask']!=517
            or not row['neutral'] or row['lead']!=17 or row['fifo']
            or row['compa'][-1][-1]+rx.GAP>=row['nextT']
            or not row['at']<min(row['firstByte'],row['nextT'],row['nextB'],row['nextO'])
            or (row['nextB'],row['nextO'])!=(b[0][1],o[0][1])):
        raise ValueError('Different Timer1 or Timer0 boundary')
    n = row['packet']
    first,stop = model.WINDOWS[n]
    if first!=row['step']+1:
        raise ValueError('Wrong motion interval')
    kinds = {model.name(k,d) for k in range(first,stop) for d in (0,2)}
    paths = {q:graph['paths'][q] for q in kinds}
    heavy = max(c for _,_,c in b)
    if not heavy<=limit<=step.timer.service.q.LIGHT or max(c for _,_,c in o)>85 or min(q['minimum'] for q in paths.values())<=5:
        raise ValueError('Missing vector price')
    wide = rx.costs(paths,curve,True)
    service = tail.tail.n.response(wide,heavy,85,rx.GAP)
    if max(service['overflow'],service['compb'])+rx.p.TAIL-v.READ>=4032:
        raise ValueError('More than one pair possible')
    lag = heavy+curve[0]+6
    wall = step.timer.service.service(max(q['full'] for q in paths.values()),14700,True)
    flags = [row['nextT']]
    bookings = []
    for k in range(first,stop):
        names = {model.name(k,d) for d in (0,2)}
        if k in model.BASE:
            assert names==set(OWNERS)
            bookings.append((k,flags[-1]+min(paths[q]['read'][0] for q in names)))
        intervals = [step.timer.interval(paths[q],model.period(k),lag,wall) for q in names]
        flags.append(flags[-1]+min(span[0] for span in intervals))
    exclude = prev.hot.last(row['firstByte'])+rx.p.TAIL
    if len(bookings)>1 or flags[-1]<=exclude:
        raise ValueError('New motion class before last read')
    if not bookings:
        assert not kinds.intersection(OWNERS)
        return paths,dict(wide=wide,flags=flags,service=service,booking=None,pulse=exclude+1,off=exclude+1)
    (k,at), = bookings
    inside = step.pulse.inside({q:paths[q] for q in OWNERS})
    return paths,dict(wide=wide,flags=flags,service=service,booking=k,pulse=at,off=at+rx.GAP,inside=inside)


def refine(n,paths,calendar,front,clock,begin):
    """Only these two windows need a triple displacement with a fresh Timer1."""
    if n not in (84,90):
        return None,None
    b,o = calendar
    (j,g,fee), = o
    i = 28776 if n==84 else 28920
    f = g+64
    if fee!=80 or (i,f,270) not in b or (i-1,f-4096,339) not in b:
        raise ValueError('Missing pair or previous B')
    # X2591 returns before X2592 can create the pulse. There is no
    # further join in the N90 window. Retain the join for every
    # unrestricted price and for all split allocations.
    if 'join' in paths and not (n==90 and clock['booking']==2592
                                and x.trajectory(n)['joins']==[2591]):
        raise ValueError('Possible join after the pulse')
    owners = {q:v for q,v in paths.items() if q!='join'}
    proof = tail.bound(owners,OWNERS,front,339,(270,80),max(c for _,_,c in b),85)
    if (proof['wide']!=clock['wide'] or proof['service']!=clock['service']
            or proof['split']!=tail.raster.costs(paths,front)
            or f-proof['geometry']['bLatest']-proof['geometry']['last']<=begin):
        raise ValueError('Insufficient coverage for the triple')
    return proof,((i,270),(j,80))


def packet(row,graph,front,cal):
    n = row['packet']
    first = row['firstByte']
    last = prev.hot.last(first)
    stop = last+rx.p.TAIL
    assert step.fg.window(row['at'],stop)==1 and first==cal['first'][n-77]
    x.bind(row)
    calendar = step.grid.calendar(row['at'],stop)
    paths,clock = motion(row,graph,front,calendar)
    one,pair = rx.p.bounds(calendar,rx.p.horizon(clock['service'])[1])
    assert [one,pair[0],pair[-1]]==cal['windows'][n-77]
    proof,allowed = refine(n,paths,calendar,front,clock,row['at'])
    result = step.reads(first,calendar,clock,proof,allowed)
    return dict(packet=n,first=first,last=last,stopX=x.WINDOWS[n][1],
                pair=pair,earliest=clock['flags'][-1],service=clock['service'],
                booking=clock['booking'],**result)



def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,state,graph,front,cal,uart = [s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert state['prior']==front['prior']['NEXTCUT']==step.PINS['NEXTCUT']
    assert front['through']==cal['through']==step.grid.END and front['arbitraryExtra']==6
    assert front['intervals'][1]==list(step.fg.INTERVALS[1]) and cal['first']==list(step.grid.TIMES)
    assert uart['frame']==v.FRAME==640 and uart['graph']['prices']==[61,74,78,84]
    assert uart['ring']['withoutWrite']==127 and (s.TX,v.RX,v.READ)==(84,82,33)
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    prior = pre['observed']
    assert prior==[1518,7604230,7725448]
    rows = state['cuts']
    assert len(rows)==7 and graph['motion']==[x.bind(row) for row in rows]
    records = []
    for n,row in enumerate(rows,84):
        record = packet(row,graph,front['narrow'],cal)
        count,end = review.check(n,prior,row,record)
        prior = [count,end,cal['first'][n+1-77] if n<90 else state['extra'][0]['firstByte']]
        records.append(record)
    assert [q['booking'] for q in records if q['booking']] == list(x.BASE)
    observed,checks = prev.replay(traces,84,records)
    assert prior==observed==[1672,8327530,8438956]
    assert observed[1]+rx.p.TAIL<step.grid.END+1==8381146<observed[-1]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,nextB=step.grid.END+1)


if __name__=='__main__':
    print('WAIT_RXHIGHSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
