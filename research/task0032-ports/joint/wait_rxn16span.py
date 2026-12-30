"""X44 #2995. Disjoint Timer1 selections for pending RX during the N16 ramp."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxjoinservice as join, wait_rxjoinrx as rx

s,v,n,p = rx.s,rx.v,rx.n,rx.p
PINS = {
    'JOINSERVICE':'3de5cb6375cc439b5b38d45ae6a83122c16f301b1581b5ec149c653f410d47ec',
    **{k:rx.PINS[k] for k in ('JOINCUT','N16','BRAKEGRID')},
    'JOINZ':'4dc3b23b0418ff011bada54fa5f1bfa29802cab4b0d2f433aae3366a6f71be58',
    'JOINRX':'b016306d2d6abc8429bd4a687931e4261eeedec9664bf0be4053175cb8a8b028',
}


def response(prices,heavy,overflow,spacing):
    # No RX/Timer1 separation assumed for this part. The weaker upper
    # bounds already establish the raster and the minimum A spacing.
    a = max(heavy,overflow,v.RX,s.TX)+prices[0]
    b = max(overflow,v.RX,s.TX)+prices[1]+rx.A+heavy
    o = max(v.RX,s.TX)+prices[2]+rx.A+heavy+overflow
    if not (b+o<s.poll.GRID and max(b,o)+rx.A<spacing):
        raise ValueError('Possible second A or B before Timer0 service')
    return dict(compa=a,compb=b,overflow=o)


def separate(paths,curve,period,service,heavy,light,o):
    """Stop at the first new Timer1 or the last selection of this RX run."""
    horizon = period-4
    if not (0<horizon and horizon+service['compb']<2*s.poll.GRID
            and horizon+service['overflow']<s.poll.WRAP and 0<light<=heavy):
        raise ValueError('Unproved Timer0 multiplicities')
    after = max(q['afterAnchor'] for q in paths.values())
    front = max(curve[:6])
    if len(curve)<6 or min(q['minimum'] for q in paths.values())<=5:
        raise ValueError('Missing pending service prices')
    serial = (4+horizon//v.FRAME)*(s.TX+v.RX)
    compa = n.c.e.A['pulse'][2]+n.c.e.A['off'][2]
    work = after+front+serial+heavy+light+o+compa
    if work>=horizon:
        raise ValueError('An old and a fresh Timer1 can no longer be separated')
    return dict(after=after,front=front,serial=serial,compa=compa,work=work,minimum=horizon,
                margin=horizon-work)


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,cut,graph,grid,z,result = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert pre['credit']['margin']>0 and cut['motion']==n.j.motion()
    assert z['prior']==PINS['JOINCUT'] and z['x']==[30,61] and z['positions']==32
    assert z['start']['correction']==z['start']['scale']==0
    assert graph['motion']==n.trajectory() and cut['off'] and cut['pending']==0
    assert cut['clock']['compa'][-1][-1]+rx.GAP<cut['clock']['timer1']
    assert cut['clock']['timer1']+graph['following'][0]==result['earliestX1433']
    assert result['earliestX1433']<cut['through']==grid['through']
    assert graph['separation']['off']==6096 and min(graph['separation']['restarts'])>=rx.GAP
    assert graph['service']==pre['service']
    paths,curve = graph['paths'],cut['curve']
    assert graph['separation']==n.separation(paths,graph['service']['compa'])
    b,o = rx.hot.grid.calendar()
    heavy = max(c for _,_,c in b)
    light = max(c for i,_,c in b if i%32)
    overflow = max(c for _,_,c in o)
    assert (heavy,light,overflow)==(563,407,85)
    prices = rx.costs(paths,curve,True)
    timing = response(prices,heavy,overflow,rx.GAP)
    assert timing==result['service'] and all(timing[k]<=graph['service'][k] for k in timing)
    period = min(n.period(k) for k in range(n.FIRST,n.LAST+1))
    proof = separate(paths,curve,period,graph['service'],heavy,light,overflow)
    assert result['prices']==rx.costs(paths,curve,False)
    assert rx.reads(result['prices'],result['one'],result['pair'])==result['byRun']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                separation=proof,service=timing,byRun=result['byRun'],observed=result['observed'],
                earliestX1433=result['earliestX1433'],margin=result['margin'])


if __name__=='__main__':
    print('WAIT_RXN16SPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
