"""X44 #2995. Exclude three fresh Timer0 displacements after a returning Timer1."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxn16span as n

s,v,rx,grid = n.s,n.v,n.rx,n.rx.hot.grid
PINS = {key:n.PINS[key] for key in ('JOINCUT','BRAKEGRID')}
CAP,POST,THIRD,PAIR = 5250,1500,172,350
WIDE = dict(compb=1917,overflow=2109)


def serial(t):
    # No TX refill during Timer1 and no TX selection after RETI with RX pending.
    return (4+t//v.FRAME)*(s.TX+v.RX)


def bound(after,front,third,prior,service,cap=CAP):
    """Necessary work up to the fresh selection, given three displaced openings."""
    if any(type(x) is not int or x<=0 for x in
           (after,front,third,prior,cap,service['compb'],service['overflow'])):
        raise ValueError('Positive clock bounds required')
    if prior>563:
        raise ValueError('Previous COMPB outside the calendar')
    pulse,off = (n.n.c.e.A[k][-1] for k in ('pulse','off'))
    assert (pulse,off)==(rx.A,145)
    fixed = after+front+pulse+off
    first = fixed+serial(cap)+563+407+85
    if first>=cap:
        raise ValueError('Old return not bounded within the trial interval')
    # Both B and O are needed at or after the fresh selection. Their flags
    # can precede that selection. Only their latest possible dates matter.
    last = third+pulse+PAIR
    if (cap+last+service['compb']>=2*s.poll.GRID
            or cap+last+service['overflow']>=s.poll.WRAP):
        raise ValueError('Additional earlier B or O not excluded')
    steps = [first]
    while True:
        work = fixed+serial(steps[-1])+prior
        if work==steps[-1]:
            break
        if work>steps[-1]:
            raise ValueError('Inconsistent previous COMPB price')
        steps.append(work)
    return dict(first=first,last=last,previousB=prior,upper=steps,minimumPeriod=work+5)


def verify(paths,front,period,service,proof):
    """Bind the abstract result to each eligible old and fresh graph."""
    if not paths or type(period) is not int or period<proof['minimumPeriod']:
        raise ValueError('Insufficient time to the next Timer1 flag')
    if any(service[k]>WIDE[k] for k in WIDE) or front[0]>proof['front']:
        raise ValueError('Wider return or Timer0 response')
    for path in paths.values():
        if (path['afterAnchor']>proof['post'] or path['minimum']<=5
                or len(path['fresh'])<3 or max(path['fresh'][:3])>proof['third']):
            raise ValueError('Unexpected Timer1 suffix or opening')
    return period-4-proof['upper'][-1]


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    cut,cal = [s.load(name,f.read_bytes(),pin)
               for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert cut['through']==cal['through'] and cut['curve'][0]==170
    b,o = grid.calendar()
    assert all(y-x==s.poll.GRID for (_,x,_),(_,y,_) in zip(b,b[1:]))
    assert all(y-x==s.poll.WRAP for (_,x,_),(_,y,_) in zip(o,o[1:]))
    assert max(t for _,_,t in b)==563 and max(t for i,_,t in b if i%32)==407
    assert max(t for _,_,t in o)==85
    costs = {i:t for i,_,t in b}
    eligible = {i:costs[i-1] for i,f,j,t in grid.pairs()
                if i-1 in costs and t<=PAIR and f>cut['cut']['at']}
    prior = max(eligible.values())
    result = bound(POST,cut['curve'][0],THIRD,prior,WIDE)
    assert result['minimumPeriod']<4180
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                post=POST,front=cut['curve'][0],third=THIRD,pair=PAIR,service=WIDE,
                pairs=sorted(eligible),**result)


if __name__=='__main__':
    print('WAIT_RXRASTERTAIL',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
