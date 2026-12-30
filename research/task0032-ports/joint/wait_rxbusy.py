"""X44 #2995. Bound a continuous run of unread ASCII bytes through the first late read."""
from functools import cache
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpoll as poll, wait_rxfront as front

# Componentwise maxima. Different slots need not share a path.
OLD = (433,434,455,456,457,627,628)
RET = (601,602,603,932,933,998,999)
FRESH = (202,203,204,233,234,627,628)
FULL,BED = front.CURVES['general'],front.CURVES['bedOff']
BYTE,READ,RX,TAIL = 640,33,82,84
CAP = 5


@cache
def response(m,fg,old,tail,fresh):
    """Own time to RX selection for m services besides Timer1 and the initial tail."""
    if type(m) is not int or not 0<=m<=6:
        raise ValueError('At most six displaced slots')
    costs = []
    if old:
        costs.append(OLD[m])
    for h in range(m+1 if old else 1):
        previous = RET[h] if old else 0
        for j in range(m-h+1):
            # One running or resumed instruction, then j external services.
            final = FRESH[m-h-j] if fresh else 0
            costs.append(previous+(0 if tail else 6)+fg[j]+final)
    return tail+max(costs)


def solve(k,n,fg=FULL,old=True,tail=TAIL,fresh=True,quiet=False):
    """One continuous prefix from k. Stop adding flags once they cannot interfere."""
    if not (0<=k<64 and 1<=n<=CAP and k+n<=64):
        raise ValueError('Invalid start or length')
    i = k+n-1
    begin = k*BYTE
    limit = min(poll.ENDS[i]+poll.LIMIT,begin+CAP*BYTE-1)
    events = poll.calendar(i)
    if tail:
        assert tail in (49,74,TAIL)
        # If a lower-priority RX or TX is *still running*, any older
        # Timer0 flag must have been served before its selection.
        with_tail = begin-TAIL
    else:
        with_tail = begin-BYTE
    choices = [(r['flag'],r['quiet' if quiet and key=='b' else 'cycles'])
               for key in ('b','o') for r in events[key]
               if with_tail<=r['flag']<=limit-READ]
    assert len(choices)<=2
    # Until selection, each earlier RX costs at most one service. Iterate
    # with all already released timer flags before admitting a later flag.
    slots,other = n-1,(n-1)*RX
    for flag,price in sorted(choices):
        if begin+other+response(slots,fg,old,tail,fresh)<flag:
            break
        slots += 1
        other += price
    at = begin+other+response(slots,fg,old,tail,fresh)+READ
    if tail:
        # Either such a service is active, or no tail is chargeable.
        no_tail,_ = solve(k,n,fg,old,0,fresh,quiet)
        at = max(at,poll.ENDS[i]+no_tail)
    return at-poll.ENDS[i],limit-poll.ENDS[i]


def profile(**options):
    levels = []
    for n in range(1,CAP+1):
        checks = [solve(k,n,**options) for k in range(65-n)]
        peaks = max(t for t,limit in checks)
        misses = [k+n for k,(t,limit) in enumerate(checks) if t>limit]
        levels.append(dict(length=n,cost=peaks,open=misses))
    assert not levels[-1]['open']
    return levels


def bind(warm):
    assert (warm['admission'],warm['reti'],warm['prefix'])==(8,5,1943)
    costs = warm['origin']
    assert set(costs)=={'idle','resume','retry','retire'}
    assert min(row['minimum'] for row in costs.values())>=7
    for name,expected in (('old',OLD),('ret',RET),('fresh',FRESH)):
        values = zip(*(r[name] for r in costs.values()),strict=True)
        assert tuple(map(max,values))==expected
    assert (BYTE,READ,RX,TAIL)==(poll.STEP,33,82,84)
    assert CAP*BYTE+BYTE<poll.GRID<poll.WRAP and CAP-1+2==6
    assert BED==tuple(368+2*i for i in range(7))


def check():
    broad = profile()
    base = dict(fg=BED,tail=74,quiet=True)
    idle = profile(**base,old=False)
    regular = profile(**base)
    assert [r['cost'] for r in broad]==[2006,1775,1219,753,197]
    assert [r['cost'] for r in regular]==[1879,1648,1092,626,70]
    assert max(r['cost'] for r in idle)==1278 and not any(r['open'] for r in idle)
    assert regular[1]['open']==[6,7,8,31,32,33,57,58,59]
    noheat = profile(fg=front.CURVES['noHeater'],old=False)
    assert max(r['cost'] for r in noheat)==1268
    return dict(broad=broad,regular=regular,noPriorTimer=idle,noHeaterNoPriorTimer=noheat,
                cap=CAP,conditional=True,releaseProof=False,physicalAcceptance=False)


def run(root,archive,sources,folder):
    if not __debug__:
        raise ValueError('Assertions required')
    from joint import wait_rxwarm as warm
    from contextlib import redirect_stdout
    from unittest.mock import patch
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        bind(warm.run(root,archive,sources))
    seeds = [poll.seed(poll.host.actual.load(folder/f'pause-{ms}.json',pins[0]))
             for ms,pins in poll.host.actual.PINS.items()]
    assert len(seeds)==4 and all(s==seeds[0] for s in seeds)
    assert (seeds[0]['origin'],seeds[0]['lastReturn'])==(114638895,-290)
    return check()


if __name__=='__main__':
    print('WAIT_RXBUSY',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
