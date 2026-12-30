"""X44 #2995. Account for elapsed time before a carried Timer0 service."""
from itertools import permutations
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbusy as b

STEP = b.BYTE


def flags(k,n,quiet):
    i = k+n-1
    events = b.poll.calendar(i)
    return sorted((r['flag']-STEP*k,r['quiet' if quiet and kind=='b' else 'cycles'])
                  for kind in ('b','o') for r in events[kind]
                  if (k-1)*STEP<=r['flag']<=b.poll.ENDS[i]+b.poll.LIMIT-b.READ)


def can_use_all(jobs,tail):
    """Can every job have occupied a distinct counted opening in the old Timer1?"""
    for order in permutations(jobs):
        spent = tail
        for j,(release,cost) in enumerate(order):
            if release>spent+b.OLD[j]:
                break
            spent += cost
        else:
            return True
    return False


def charge(jobs,fg,tail,resume=True,fresh=True):
    m = len(jobs)
    assert m<=3
    # Always include the path selecting RX in the old timer itself.
    choices = [b.OLD[m]]
    top = m if can_use_all(jobs,tail) else m-1
    if jobs and all(t>tail+b.OLD[0] for t,c in jobs):
        top = 0
    for h in range(top+1):
        for j in range(m-h+1):
            previous = b.RET[h] if h<3 or resume else 604
            choices.append(previous+fg[j]+(b.FRESH[m-h-j] if fresh else 0))
    return max(choices)+tail+sum(price for _,price in jobs)+b.READ


def case(k,n,fg=b.BED,tx=74,quiet=True,resume=True,fresh=True):
    if not (n in (1,2) and 0<=k<=64-n and tx in (74,84)):
        raise ValueError('Expected first or second read')
    timers = flags(k,n,quiet)
    assert len(timers)<=2
    prior = [f for f,cost in timers if f<0]
    rx = [(STEP-b.READ,b.RX)]*(n-1)
    # No carry. If no UART is running, its allowance covers the
    # six-clock cut. All possible future jobs are charged.
    cost = charge(rx+[(t,c) for t,c in timers if t>=0],fg,tx)
    if prior:
        # Even the latest possible origin is earlier than the byte end.
        # Include every timer back to the preceding byte end, also any
        # timer finishing between our origin and the current byte.
        carry = max(prior)+b.response(n-1+len(timers),fg,True,max(tx,b.RX),True)
        cost = max(cost,carry+sum(c for _,c in timers+rx)+b.READ)
    # Also start at the actual byte, allowing every possible old flag.
    # With visible RX, an ongoing lower priority TX started strictly
    # before s. A preceding RX post-read costs at most 49.
    at_byte = charge(rx+timers,fg,tx-1,resume,fresh)
    cost = min(cost,at_byte)
    old,limit = b.solve(k,n,fg,True,tx,True,quiet)
    return min(cost-(n-1)*STEP,old),limit


def profile(**kw):
    result = []
    for n in (1,2):
        values = [case(k,n,**kw) for k in range(65-n)]
        result.append(dict(position=n,open=[k+n for k,(t,end) in enumerate(values) if t>end],
                           maxProved=max((t for t,end in values if t<=end),default=None)))
    return result


def verify(warm):
    b.bind(warm)
    times = warm['origin']
    assert max(r['ret'][3] for k,r in times.items() if k!='resume')==604
    assert times['resume']['ret'][3]==932
    previous = b.profile(fg=b.BED,tail=74,quiet=True)
    tight = profile()
    assert [len(r['open']) for r in tight]==[26,5]
    assert [sorted(set(p['open'])-set(r['open'])) for p,r in zip(previous,tight)]==[
        [20,33,39,52],[6,8,31,32]]
    assert tight[1]['open']==[7,33,57,58,59]
    no_rest = profile(resume=False)
    no_fresh = profile(fresh=False)
    neither = profile(resume=False,fresh=False)
    no_heat = profile(fg=b.front.CURVES['noHeater'],resume=False)
    assert no_rest[1]['open']==[57,58,59] and no_fresh[1]['open']==[58,59]
    assert not neither[1]['open'] and neither[1]['maxProved']==1120
    assert not no_heat[1]['open'] and no_heat[1]['maxProved']==1279
    return dict(regular=tight,noRest=no_rest,noFresh=no_fresh,neither=neither,
                noRestNoHeater=no_heat,conditional=True,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply SOURCE ZIP2995 FIRMWARE with assertions enabled')
    from contextlib import redirect_stdout
    from joint import wait_rxwarm
    with redirect_stdout(sys.stderr):
        result = verify(wait_rxwarm.run(*(Path(s).resolve() for s in sys.argv[1:])))
    print('WAIT_RXCARRY',json.dumps(result,sort_keys=True))
