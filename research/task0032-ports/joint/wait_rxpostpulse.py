"""X44 #2995. Localize positive COMPA pulses inside their own Timer1 service."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrasterspan as prev

s,v,rx,x = prev.s,prev.v,prev.rx,prev.x
PINS = {'RASTERX':prev.PINS['RASTERX'],
        'RASTERJOIN':'03b545e071f7fc31ce1f4426d11768bb84eb5081aadde03cee1ab71088912a9e'}
PULSE,OFF = (x.c.e.A[k][-1] for k in ('pulse','off'))


def interior(q):
    """For one positive step, with OCIE0A clear before booking and residual delay zero."""
    if (q['minimum']<=5 or len(q['old'])<6 or len(q['ret'])<6 or len(q['fresh'])<6
            or q['read'][0]<=0 or q['arm'][1]-q['read'][0]>192):
        raise ValueError('Unpriced path or late enable')
    # Three prescaler ticks from IN through the flag also bound the own
    # execution until readiness. Include the cut at an instruction or ISR.
    ready = 3*64
    late = ready+6+max(q['old'][0],q['ret'][0])
    suffix = q['minAfterRead']-late
    early = q['read'][0]-max(q['fresh'][:6])
    if early<=0 or suffix<=max(q['ret'][:6]):
        raise ValueError('Pulse might meet an entry or a returning tail')
    return dict(latest=late,remaining=suffix,exitMargin=suffix-max(q['ret'][:6]),
                entryMargin=early,inside=q['old'][:6])


def inside(paths):
    if not paths:
        raise ValueError('Missing pulse owners')
    rows = [interior(p) for p in paths.values()]
    return [max(row['inside'][i] for row in rows) for i in range(6)]


def price(k,curve,interrupt,one,pair):
    """From the first byte end through read k (zero based), within this class."""
    if (type(k) is not int or not 0<=k<=2 or interrupt not in (0,PULSE,OFF)
            or not 0<one<=pair or len(curve)<6 or min(curve[:6])<=0):
        raise ValueError('Expected three reads and valid competing services')
    return s.TX+k*v.RX+v.READ+interrupt+max(
        curve[k+int(interrupt>0)+j]+t for j,t in enumerate((0,one,pair)))


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    graph,joins = [s.load(key,f.read_bytes(),pin)
                   for (key,pin),f in zip(PINS.items(),reports,strict=True)]
    assert graph['motion']==x.trajectory() and joins['separation']['minimum']==1905
    assert (PULSE,OFF)==(231,145) and v.FRAME==640 and rx.GAP==2470
    assert rx.p.TAIL-v.READ+PULSE<rx.GAP
    assert {x.c.e.chain(False,d)[0] for d in range(256)}=={0,1,2}
    assert all(x.c.e.chain(False,d)[1]==['pulse','off'] for d in range(256))
    owners = {k:graph['paths'][k] for k in ('baseOld','baseNew','reuseOld','reuseNew')}
    costs = inside(owners)
    assert costs==[240,242,244,349,406,408]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                owners={k:interior(q) for k,q in owners.items()},prices=costs,
                firstPairLimit=s.poll.LIMIT-s.TX-v.READ-PULSE-costs[3])


if __name__=='__main__':
    print('WAIT_RXPOSTPULSE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
