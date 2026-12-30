"""X44 #2995. Joint read deadlines before, during and after the B28152 dispatch."""
from math import isqrt
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostpulse as pulse, wait_rxpostgrid as grid
from joint import wait_rxpostfg as fg, wait_rxpostx as x

r,s,v,rx = pulse.prev,pulse.s,pulse.v,pulse.rx
hot = rx.hot
PINS = {
    'RASTERSPAN':fg.PINS['RASTERSPAN'],
    'RASTERX':pulse.PINS['RASTERX'],
    'RASTERZ':r.PINS['RASTERZ'],
    'POSTPULSE':'ffa7965009e48372af7dd164fd21021d8bd1fa5dbe00c7c4a1f609997018ba28',
    'POSTGRID':'f7a6932e0deacc41832f39aada24e258a51877511be82e01dcc7089a0602f98e',
    'POSTFG':'302a3482380e69a14145796c0b02e624c1946208e7dbb09d50e51041cea547cc',
    'POSTCUT':'291728838e009ec5a03b8ec12c9b90818f4a1078f25f3b0f8c96e56969747915',
    'POSTX':'676b74a36544c5a995c3bd02e251db3350bd9f9c9f4a8e350823bf5dd547ad3b',
    'POSTJOIN':'5320e59c7d0ab8767d83564a220c6c8883b951b838ea0c3350e9e7046611109a',
}


def eligibility(rows,t,until,response):
    """Include a tie on both sides, including an ISR active on entry."""
    possible = [(i,c) for i,f,c in rows if f<=until and f+response>=t]
    if len(possible)>1:
        raise ValueError('Possible second flag of the same kind')
    return possible


def rank(k):
    if type(k) is not int or not 0<=k<=2:
        raise ValueError('Unknown read rank')
    return min(s.poll.LIMIT+k*v.FRAME,rx.p.TAIL)


def reads(first,calendar,service,wide,single,second,booking,inside):
    if (booking is None)!=(inside is None) or rx.p.TAIL-v.READ+pulse.PULSE>=rx.GAP:
        raise ValueError('Missing localization or possible second COMPA')
    b,o = calendar
    by = {q:[0]*3 for q in (0,pulse.PULSE,pulse.OFF)}
    for i in range(22):
        t = first+i*v.FRAME
        for k in range(min(3,22-i)):
            until = t+rank(k)-v.READ
            extra = (eligibility(b,t,until,service['compb'])+
                     eligibility(o,t,until,service['overflow']))
            # The opening prices are nondecreasing. Charge every eligible
            # vector, including a possible carry across the first byte end.
            ordinary = single if until<second else wide
            choices = [(0,ordinary)]
            if booking is not None and booking<=until:
                choices.append((pulse.PULSE,inside))
                if booking+rx.GAP<=until:
                    choices.append((pulse.OFF,ordinary))
            for a,curve in choices:
                if len(curve)!=6 or sorted(curve)!=curve or min(curve)<=0:
                    raise ValueError('Expected monotone opening costs')
                cost = (s.TX+v.READ+k*v.RX+a+sum(fee for _,fee in extra)
                        +curve[k+len(extra)+int(bool(a))])
                if cost>rank(k):
                    raise ValueError('Unproved read',i,k,a,extra,cost)
                by[a][k] = max(by[a][k],cost)
    return dict(byRun=list(map(max,zip(*by.values()))),classes=by)


def motion(model,graph,cut,stop):
    plan = r.z.plan(cut['n'])
    step = cut['step']
    if (not plan['stable'] or not plan['first']<=step<plan['last']
            or cut['remaining']!=plan['last']-step
            or cut['phase']!=(-plan['de']*(step+1-plan['first']))%plan['dx']
            or cut['rate']!=isqrt(model.energy(step+1)) or cut['delay']!=model.period(step)
            or cut['lead']!=cut['completed']*plan['advance']//65536
            or cut['pending'] or cut['mask']!=517 or not cut['neutral']
            or cut['compa'][-1][-1]+rx.GAP>=cut['nextT']):
        raise ValueError('Different cruise state or COMPA carry')
    flags = [cut['nextT']]
    paths,owners,periods = {},{},{}
    booking = None
    k = step
    while flags[-1]<=stop:
        k += 1
        if k>=plan['last'] or k in model.LEAD:
            raise ValueError('Segment change or Advance inside the window')
        if k in model.BASE:
            if booking is not None:
                raise ValueError('Second E booking')
            booking = k
        names = {model.name(k,d) for d in (0,2)}
        group = {n:graph['paths'][n] for n in names}
        if k==booking:
            owners.update(group)
        paths.update(group)
        periods[k] = model.period(k)
        flags.append(flags[-1]+periods[k]-4+min(q['anchor'][0] for q in group.values()))
    if len(flags)<3:
        raise ValueError('Expected at least two Timer1 flags')
    return paths,periods,flags,booking,pulse.inside(owners) if owners else None


def packet(model,graph,cut,curve,thermal):
    first = cut['firstByte']
    stop = hot.last(first)+rx.p.TAIL
    paths,periods,flags,booking,inside = motion(model,graph,cut,stop)
    b,o = grid.calendar(cut['at'],stop)
    assert (b[0][1],o[0][1])==(cut['nextB'],cut['nextO'])
    heavy = max(c for _,_,c in b)
    wide = rx.costs(paths,curve,True)
    single = rx.costs(paths,curve,False)
    service = r.tail.n.response(wide,heavy,85,rx.GAP)
    if max(c for _,_,c in o)>85 or service['overflow']+rx.p.TAIL-v.READ>=4032:
        raise ValueError('Unpriced Timer0 calendar')
    lag = heavy+curve[0]+6
    own = max(q['full'] for q in paths.values())
    wall = r.timer.service.service(own,9800,True)
    for k,period in periods.items():
        for d in (0,2):
            r.timer.interval(paths[model.name(k,d)],period,lag,wall)
    # A full pair of Timer1 owners is otherwise admitted. In N66
    # charge even an overflow following the old anchor, if any.
    separation = None
    if thermal:
        separation = r.tail.n.separate(paths,curve,min(periods.values()),service,heavy,heavy,85)
        wide = single
    a = None if booking is None else flags[booking-cut['step']-1]
    result = reads(first,(b,o),service,wide,single,flags[1],a,inside)
    return dict(first=first,last=hot.last(first),flags=flags,firstX=cut['step']+1,
                booking=booking,service=service,separation=separation,**result)


def replay(traces,start,records):
    times = [record['first'] for record in records]
    observed = hot.packets(traces,start,times)
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        trial = []
        for n,record in enumerate(records,start):
            i = 68+22*(n-15)
            trial.append(list(r.grid.review.packet(data['received'][i:i+22],
                data['reads'][i:i+22],data['rows']['25'][i:i+22],record['byRun'])))
        checks.append(trial)
    assert len(checks)==4 and all(q==checks[0] for q in checks)
    return observed,checks[0]


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,base,z,credit,cal,foreground,state,graph,joins = [s.load(key,f.read_bytes(),pin)
            for (key,pin),f in zip(PINS.items(),reports,strict=True)]
    assert pre['observed']==[1122,5046748,grid.TIMES[0]]
    assert pre['nextB']==foreground['begin']==cal['ticks'][0][1]
    assert cal['through']==state['through']==foreground['through']==fg.END
    assert state['foreground']==PINS['POSTFG'] and state['curve']==foreground['narrow']
    assert state['dispatcher']['pc']==0x36304 and state['dispatcher']['counter']==34
    assert cal['windows']==grid.windows() and cal['first']==list(grid.TIMES)
    assert base['motion']==r.x.trajectory() and graph['motion']==x.trajectory()
    assert z['stableThrough']>=24 and z['scale']==0 and z['range']['lastZero']>=x.LAST-1372
    assert joins['thermal']['following']==5723766 and credit['firstPairLimit']==582
    assert [rank(k) for k in range(3)]==[1279,1919,1919]
    last = pre['observed'][1]
    records = []
    for n,cut in enumerate(state['cuts'],66):
        assert cut['packet']==n and cut['n']==n-46 and cut['firstByte']==grid.TIMES[n-66]
        assert last+rx.p.TAIL<cut['at']<cut['firstByte']
        if n==66:
            row = packet(r.x,base,cut,foreground['thermal'],True)
        else:
            assert state['dispatcher']['at']<cut['at']<state['nextFeature']
            row = packet(x,graph,cut,state['curve'],False)
        last = row['last']
        assert last+rx.p.TAIL<state['nextFeature']
        records.append(row)
    assert [row['booking'] for row in records]==[1540,1576,1609,None,1670]
    assert records[0]['last']+rx.p.TAIL<state['dispatcher']['at']
    observed,checks = replay(traces,66,records)
    assert observed==[1232,last,grid.TIMES[5]]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks)


if __name__=='__main__':
    print('WAIT_RXPOSTSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
