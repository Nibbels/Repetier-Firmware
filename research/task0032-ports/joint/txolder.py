"""X44 #2995, an earlier autonomous A before the preceding nonempty TX."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import txforward as tx, later_lease as lease

later,q,again = tx.later,lease.q,tx.again
BYTE,AFTER = tx.BYTE,tx.AFTER
FIRST,REPEATED,SHORT = 'first','repeated','repeatedShortWait'
MODES = (FIRST,REPEATED,SHORT)
STEP = later.STEP
GAP = tx.ready.GAP+again.timer.ENTRY


def elapsed(clock,price,r,base,limit):
    """No A, B or O from a clean opening. Charge its own ISR if present."""
    assert price in (74,84) and 0<=r<=4
    while True:
        own = min(clock['tail'][1+r],limit) if clock is not None else limit
        bound = base+own+82*r
        n = (bound+price-1)//BYTE
        if n>=r:
            return bound
        r = n


def window(pc,clock,price,mode):
    """Clock zero is the TX selection before the one being checked."""
    assert mode in MODES
    # The first-TX bound applies to a repeated TX too. If the k-th
    # preceding mandatory slot is before the previous TX, the whole
    # previous service is over by 84, already covered by the 681.
    full = tx.whole(pc,clock,price,without_a=True)
    possible = tx.whole(pc,clock,price)
    r = full['rx']
    assert r<=possible['rx']<=4
    own = later.PREFIX.get(pc,(58785,))[0]
    direct = mode!=FIRST and (pc==STEP or mode==SHORT and pc==q.WAIT)
    shallow = mode==FIRST and pc in (STEP,tx.ready.THIRD)
    if direct:
        # Acyclic, both TX selections in this Timer1. Use the actual
        # prefix even if a vacancy occurred late. Here B must be absent
        # from the earlier TX selection, not only after the vacancy.
        if pc==q.WAIT:
            own = q.OWN[pc]
        bounds = [elapsed(None,price,r,84+h,own) for h in (0,111)]
    else:
        if shallow:
            # At the two short first-TX sites, exclude B through the
            # whole interval. Even with RX carry at e7a4, a vacancy
            # must then occur. At most one RX fits in the whole time.
            assert tx.BEFORE+111+own+82*r+price<1+3*BYTE
            assert tx.BEFORE+111+own+2*82+price<1+2*BYTE
            assert tx.ready.PRIOR[pc]>=2
        # X is the last mandatory vacancy, any later Timer3, or the
        # preceding TX itself. It clears O. A new O before this TX
        # would have to be serviced. The B following it after 64
        # clocks is pending by the end of O (even its body needs 67)
        # or has already run after X. Thus no B after X means no O.
        bounds = [tx.BEFORE+elapsed(clock,price,r,h,own) for h in (0,111)]
        if mode!=FIRST:
            bounds[0] = max(bounds[0],elapsed(clock,price,r,84,own))
    def phase_bound(span,a):
        # A previous B flagged at X+1 would make the next one due no
        # earlier than 4097-before. Equality still permits the earlier B.
        before = span['maxElapsed']
        if direct:
            before = min(before,84+111+own+850+233*a+82*span['rx'])
        elif shallow and not a:
            # At STEP e7ba would itself select A, leaving just the
            # three ordinary slots. At THIRD only two are available.
            # Without Timer3, charge B plus at most two R. An O in
            # place of R reduces B to 739. A Timer3 selection through
            # 681 separates B before it from B newly flagged after it.
            assert later.PREFIX[STEP]==(179,4) and later.PREFIX[tx.ready.THIRD]==(2,2)
            assert 739+87<850+82
            other = 2 if pc==STEP else 1
            ordinary = tx.BEFORE+own+850+other*82
            after_b = tx.BEFORE+111+own+other*82
            before_b = 111+own+850+82
            # Each bound measures at least the time from just BEFORE
            # the previous B flag to TX, not necessarily all of D.
            before = min(before,max(ordinary,after_b,before_b))
        elif not shallow:
            assert mode!=FIRST or span['slots']<=tx.ready.PRIOR[pc]
            # 111 covers Timer3 and also a previous TX at X itself.
            # If O needed a slot, B drops from 850 to 739.
            suffix = tx.suffix(clock,price,span['rx'],a,1)
            n = suffix['rx']
            k = 2+a+n
            work = max(850+clock['tail'][k],739+87+clock['tail'][k+1])
            before = min(before,111+233*a+82*n+work)
        assert 0<before<4032
        return 4096-before
    # Suppose one A is admitted. It cannot precede X (<=681) if the
    # earlier A is young enough. Even including this possible A in
    # the number of mandatory slots, its own service cannot delay its
    # start. A fourth earlier RX would require a byte at 1921 or later.
    r = possible['rx']
    before_a = tx.BEFORE+111+min(own,clock['tail'][2+r])
    assert before_a+82*r<1+3*BYTE
    latest_a = before_a+82*min(3,r)
    with_a = possible['maxElapsed']
    if direct:
        with_a = min(with_a,84+111+own+850+233+82*r)
    return dict(elapsed=bounds,elapsedWithA=with_a,
                noBFrom='previousTX' if direct or shallow else 'vacancyOrPreviousTX',
                latestPossibleA=latest_a,sufficientNextBAtMost=phase_bound(full,0),
                nextBAtMostExcludingA=phase_bound(possible,1))


def requirements(case,split,rows):
    """Retain the original curve or an independently verified shorter tail."""
    for name,address,n,points in rows:
        pc,p = key = int(name,16),int(address,16)
        mask = case[3][key]
        assert 0<n<=mask.bit_count()
        base = min((a for a,t in points if t==1),default=2532)
        plain = latched = base
        if pc in again.SETTLED and base>900:
            tail = again.SETTLED[pc]
            plain = min(base,lease.needed(case,key,split,tail,mask))
            latched = plain if plain<=900 else min(plain,lease.needed(case,key,split,tail,mask,third=True))
        elif key==(STEP,lease.GRANT):
            assert case[10][STEP]=={0:386}
            latched = min(base,lease.needed(case,key,split,386,mask,third=True))
        yield name,address,n,(plain,latched)


def assess(terms,windows):
    """Largest common age allowed by the selected upper bounds."""
    open_pairs,ages = [],[]
    for name,fg,n,needs in terms:
        if name not in windows:
            assert int(name,16) in tx.LONG
            continue
        # If A intervenes, even allow B anywhere in this interval.
        # Its next autonomous selection needs another complete gap.
        # Do not take a Timer3 credit in this third alternative.
        w = windows[name]
        limits = [AFTER-t-a for t,a in zip(w['elapsed'],needs,strict=True)]
        limits.append(AFTER+GAP-w['elapsedWithA']-needs[0])
        if min(limits)<1:
            open_pairs.append([name,fg,n])
        else:
            ages.append((min(limits),name,fg,limits.index(min(limits))))
    assert ages
    cap = min(ages)[0]
    latest = max(v['latestPossibleA'] for v in windows.values())
    assert AFTER-cap>latest>=tx.ENTRY
    b = min(v['sufficientNextBAtMost'] for v in windows.values())
    strict = min(v['nextBAtMostExcludingA'] for v in windows.values())
    def count(t):
        phases = later.recheck.cache.paths.chain.COMMON & tx.pwm.phase.visible(2,t)
        assert phases and phases.bit_count()<10196
        return phases.bit_count()
    assert strict<=b
    return dict(ageAfterReti=cap,ageFromSelection=cap-AFTER+GAP,
                limiting=[[p,f,i] for x,p,f,i in ages if x==cap],
                latestPossibleA=latest,nextBAtMost=b,sufficientPhases=count(b),
                nextBAtMostExcludingA=strict,phasesExcludingA=count(strict),
                remaining=open_pairs,coveredPairs=len(ages),sites=windows)


def qualify(case,split,clocks,rows):
    """Use after txforward.qualify, later_quiet.linked and later_lease.latch."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    if case[2]!=1:
        return None
    assert {int(k,16) for k in clocks}==tx.ready.PRIOR.keys()
    assert all(r[0] in clocks for r in rows)
    terms = list(requirements(case,split,rows))
    out = {}
    for mode in MODES:
        sites = {s:window(int(s,16),clock,case[1],mode) for s,clock in clocks.items()
                 if mode!=FIRST or int(s,16) not in tx.LONG}
        out[mode] = assess(terms,sites)
        if case[0]=='recent':
            assert not out[mode]['remaining']
    return dict(**out,releaseProof=False)
