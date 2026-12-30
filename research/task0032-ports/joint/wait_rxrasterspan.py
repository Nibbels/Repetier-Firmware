"""X44 #2995. Joint read deadlines inside three independently anchored grid segments."""
from hashlib import sha256
from math import isqrt
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrastertail as tail, wait_rxrastergrid as grid
from joint import wait_rxrasterx as x, wait_rxrasterz as z

s,v,rx = grid.s,grid.v,grid.rx
timer = x.n.timer
PINS = {
    'N16REVIEW':'6081f501a363805921e9113a474068f1ca5fe57c9e06195060cc2dfe78f3bdd1',
    'RASTERTAIL':'5542a32a35319e4202b96358eedff2b84299b7b0efc514bcd34d0179195b6c42',
    'RASTERGRID':'be56f9cfbb311082e058849b0eb899638e771544aa433d6bd11c60f4579f6379',
    'RASTERX':'88eef9099accacb48ed54b6a58a920af0d57a5ef6d3810e0d4b4c7185417250f',
    'RASTERZ':'bdf82ab0b2ffbddcc1c6bca8aba4c6e4c715f9e774efd3f46f75427200d0d923',
    'RASTERCUT':'a14ba4cfc276aa30a933a7fb70ae6ebf826fc4aef8ee28695bd690cbb38dc98d',
}
PACKETS = {17:(62,),18:(63,64),19:(65,)}
KINDS = ('plain','reuse','reuseOld','reuseNew')


def entrance(cut,plan):
    i = cut['n']-16
    k = cut['step']
    if (i not in (1,2,3) or plan!=z.plan(i+16) or not plan['stable']
            or k!=x.JOIN[i-1]+1 or k!=plan['first'] or k not in x.BASE
            or plan['last']!=x.JOIN[i] or plan['exitEnergy']!=x.RATE[i]**2):
        raise ValueError('Different raster entry')
    state = dict(phase=plan['dx']-plan['de'],remaining=plan['dx']-1,
                 energy=x.energy(k+1),completed=isqrt(x.energy(k)),rate=isqrt(x.energy(k+1)),
                 delay=x.period(k),reserve=plan['exitEnergy'],braking=0,
                 horizon=(plan['vmax']**2-1)//x.D+1,
                 pending=0,mask=517,lead=x.trajectory()['lead'][i-1],
                 neutral=True,unchanged=True,descriptor=sha256(x.SLOTS[i]).hexdigest())
    for key,value in state.items():
        if cut[key]!=value:
            raise ValueError('Unexpected cut field',key)
    if not (cut['compa'][-1][-1]<cut['at']<min(cut[k] for k in ('nextT','nextB','nextO'))
            and cut['fifo']==0 and cut['reads']==cut['received']==68+22*(PACKETS[i+16][0]-15)):
        raise ValueError('Missing post-pulse entry or pending receive data')



def clocks(paths,curve,envelope,proof):
    if set(paths)!=set(KINDS) or tuple(curve[:6])!=grid.FRONT:
        raise ValueError('Expected the inner paths and tight foreground')
    wide = rx.costs(paths,curve,True)
    prices = grid.costs(paths,curve)
    assert prices==envelope['prices'] and wide==envelope['unrestricted']
    timing = tail.n.response(wide,563,85,rx.GAP)
    assert timing==rx.SERVICE and min(p['minimum'] for p in paths.values())>5
    period = min(x.period(k) for i in range(3) for k in range(x.JOIN[i]+2,x.JOIN[i+1]))
    margin = tail.verify(paths,curve,period,timing,proof)
    lag = 563+curve[0]+6
    own = max(p['full'] for p in paths.values())
    wall = timer.service.service(own,9800,True)
    off = max(row[-1] for row in x.n.a.limits(timing['compa']).values())
    return dict(period=period,margin=margin,service=timing,lag=lag,wall=wall,off=off)


def motion(paths,timing,cut,plan):
    entrance(cut,plan)
    first,last = cut['step']+1,plan['last']
    flags = {first:cut['nextT']}
    bookings = []
    for k in range(first,last):
        names = {x.name(k,d) for d in (0,2)}
        if not names<=set(paths):
            raise ValueError('Unpriced path')
        if k in x.BASE:
            assert names=={'reuseOld','reuseNew'}
            bookings.append(k)
        intervals = [timer.interval(paths[name],x.period(k),timing['lag'],timing['wall'])
                     for name in names]
        flags[k+1] = flags[k]+min(t[0] for t in intervals)
    # Even discarding the remainder of the booking step, its TCNT0 read
    # precedes the next flag. Sum relative lower increments, not absolute
    # observations, up to the following booking or segment boundary.
    initial = flags[bookings[0]]-cut['compa'][-1][-1]
    margins = [flags[b]-flags[a+1]-timing['off']
               for a,b in zip(bookings,bookings[1:]+[last],strict=True)]
    if min(initial,*margins)<=rx.GAP:
        raise ValueError('E sequence may reach another start')
    return dict(first=first,last=last,stop=flags[last],bookings=bookings,
                firstGap=initial,clearance=min(margins))


def packet(k,cut,stop,envelope,proof):
    t = grid.FIRST[k-62]
    if t-max(tail.WIDE.values())<=cut['at']:
        raise ValueError('Need earlier state')
    row = grid.packet(t,stop,envelope['prices'])
    other = grid.packet(t,stop,envelope['prices'],tail.WIDE)
    if row['byRun']!=envelope['byRun'] or any(row[j]!=other[j] for j in ('one','pair','byRun')):
        raise ValueError('Inconsistent carry-in')
    carry,span = grid.p.horizon(tail.WIDE)
    b,o = grid.hot.grid.calendar(t-carry,row['last']+grid.hot.selection())
    pairs = [(i,f,j,q+r) for i,f,q in b for j,g,r in o if abs(g-f)<=span]
    if (pairs!=[tuple(envelope['pairs'][k-62])] or pairs[0][0] not in proof['pairs']
            or pairs[0][-1]>proof['pair'] or row['one']>proof['pair']):
        raise ValueError('Unproved Timer0 pair')
    return stop-row['last']-grid.p.TAIL


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,proof,env,graph,geom,state = [s.load(key,f.read_bytes(),pin)
            for (key,pin),f in zip(PINS.items(),reports,strict=True)]
    assert pre['observed']==[1034,4611529,env['first'][0]]
    assert graph['motion']==x.trajectory() and geom['stableThrough']>=19 and geom['scale']==0
    assert geom['range']['lastZero']>=x.JOIN[3]-1372 and geom['prior']==tail.n.PINS['JOINZ']
    assert state['prior']==tail.PINS['JOINCUT'] and state['through']+1==env['until']
    assert [r['n'] for r in state['cuts']]==list(PACKETS)
    paths = {k:graph['paths'][k] for k in KINDS}
    timing = clocks(paths,state['curve'],env,proof)
    records = {}
    last = pre['observed'][1]
    for cut in state['cuts']:
        n = cut['n']
        assert last+grid.p.TAIL<cut['at']
        record = motion(paths,timing,cut,geom['first'][str(n)])
        stop = min(record['stop'],env['until'])
        margins = [packet(k,cut,stop,env,proof) for k in PACKETS[n]]
        records[n] = dict(**record,packets=list(PACKETS[n]),margin=min(margins))
        last = grid.hot.last(grid.FIRST[PACKETS[n][-1]-62])
    assert env['observed']==[pre['observed'][0]+88,last,5178333] and last<env['until']<5178333
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                timing=timing,segments=records,byRun=env['byRun'],checks=env['checks'],
                observed=env['observed'],nextB=env['until'])


if __name__=='__main__':
    print('WAIT_RXRASTERSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
