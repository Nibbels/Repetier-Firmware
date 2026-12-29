"""X44 #2995, busy UDR0 at the first NOP, then an A and any B order."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import txforward as tx, later_lease as lease

q,again,later = lease.q,tx.again,tx.later
GRANT = lease.GRANT


def bounds(pc,site,price):
    assert price in (74,84)
    top = site['whole']['maxElapsed']
    assert top<4032 and top+2560+1567+691 < 8192
    r = site['whole']['rx']
    assert r<=4
    if pc==later.STEP:
        # At most two competitors after A. With a previous sync or
        # Timer3 latch use the common cap on the positive heater grant.
        assert later.PREFIX[pc]==(179,4) and site['earliestA']==1181
        return (later.AFTER-179-695-87,1181,1181)
    assert 'vacancy' in site
    if pc==q.WARM:
        # Same suffix as repeated TX, but A is selected at or after
        # the first NOP. The extra 126 clocks apply only to idle.
        bound = q.suffix(pc,price,top)
        clean = min(bound['afterBusy'],bound['afterIdle']+tx.ENTRY-75)
        return clean,site['earliestA'],site['earliestA']
    assert pc in (q.WAIT,q.RESUME)
    # X is the last mandatory vacancy (or a later Timer3). In the
    # branch without Timer3, X must be idle and <=681. If A follows
    # X, even the full price of all remaining work permits <=2 RX.
    own = q.OWN[pc]
    assert own+233+850+r*82+price < 1+3*640
    # Otherwise at most one RX can have returned before X. A second
    # one must finish receiving at 641 or later and still needs RETI.
    assert 1+640+q.MIN_RX>tx.BEFORE
    # No RX is pending at X. Two after X cannot coexist with an
    # additional target. With one or more idle slots before X the
    # same argument still applies to the last one.
    assert r<=4 and own+850+r*82+price < 1+3*640
    assert own+850+2*82+price < 1+2*640
    return tuple(later.AFTER-own-x for x in (695+164,850+164,850+111+r*82))


def qualify(case,split,first,rows):
    """Cover both sides of the last vacancy independently."""
    assert case[2]==1 and first['firstTX']
    sites = first['sites']
    base = later.residual([r for r in rows if r[0] in sites],
                          {s:dict(earliestA={'a':v['earliestA']}) for s,v in sites.items()},'a')
    assert len(base)==first['withA'][0]
    # The ordered proof already includes A before a vacancy with no
    # later B. Only a B after BOTH the vacancy and last A is new.
    remaining = set(tuple(row[:2]) for row in first['ordered']['settledAfterPhase'])
    checks = []
    for s,t,n in base:
        key = pc,p = int(s,16),int(t,16)
        site = sites[s]
        if key==(later.STEP,GRANT):
            # Apply the original separately verified booking prices
            # with a 392 cap on failure or previous synchronization.
            need = [(1343 if case[0]=='broad' else 1326)-(84-case[1]),1114,1114]
        elif pc in (q.WAIT,q.RESUME,q.WARM):
            mask = case[3][key] & ~tx.pwm.phase.visible(2,site['nextB']-1)
            tail = again.SETTLED[pc]
            plain = lease.needed(case,key,split,tail,mask)
            if plain<=site['earliestA']:
                continue
            need = [plain,lease.needed(case,key,split,tail,mask,sync=True),
                    lease.needed(case,key,split,tail,mask,third=True)]
        else:
            remaining.add((s,t))
            continue
        gaps = bounds(pc,site,case[1])
        checks.append([s,t,gaps,need])
        if any(a<b for a,b in zip(gaps,need,strict=True)):
            remaining.add((s,t))
    if case[0]=='recent':
        assert not remaining,sorted(remaining)
    return dict(withA=len(base),remaining=sorted(remaining),bounds=checks,
                anyOrder=True,quietZ=True,releaseProof=False)
