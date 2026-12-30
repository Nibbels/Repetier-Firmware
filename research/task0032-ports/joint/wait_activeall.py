"""X44. Intersect all remaining regular columns with an inner X and both return paths."""
from functools import cache
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import accept, grant_clock, pending, wait_activegap as gap
from joint import wait_activevisits as visits, wait_actual, wait_review as review

a = gap.active
END = a.CLI
LIMIT = a.QUIET
REVIEW = 'c877a08af7033c7b26307a06861e2a6b7ca9ab1a7d4aae4ceaad0625aea15188'
VISITS = '282cef80217c9009f632959b8edb1bbb7e3fba29c74c77823108fc5572289c8c'


def least(predicate,lo,hi):
    if lo>hi or not predicate(hi):
        raise ValueError('Missing upper bound')
    while lo<hi:
        mid = (lo+hi)//2
        if predicate(mid):
            hi = mid
        else:
            lo = mid+1
    return lo


def frontier(wins,lower,limit):
    """Minimal sufficient (next A, next T1) points for an upward closed comparison."""
    if not 1<=lower<=limit or not wins(limit,limit):
        raise ValueError('Expected a nonempty upper set')
    points = []
    t = limit
    while t and wins(limit,t):
        x = least(lambda k:wins(k,t),lower,limit)
        y = least(lambda k:wins(x,k),1,t)
        assert wins(x,y)
        assert x==lower or not wins(x-1,y)
        assert y==1 or not wins(x,y-1)
        if points:
            assert x>points[-1][0] and y<points[-1][1]
        points.append((x,y))
        t = y-1
    return points


def columns(case,pairs):
    # The published base curve already bounds every split alternative.
    # Take the slower of both columns even when the null adjustment is available.
    base = grant_clock.restrict(case)
    out = {}
    for u,v in sorted(pairs):
        assert (u,v) in case[3]
        normal = base[4][v]
        adjusted = base[5].get(v,normal)
        window = tuple(map(max,zip(normal,adjusted,strict=True)))[:4]
        assert len(window)==4 and all(0<x<y for x,y in zip(window,window[1:]))
        if v in gap.d.BED:
            assert window==a.slow.openings(v,case[0]=='recent')
        out[u,v] = window
    return out


def direct(tx,windows):
    """A sufficient shared deadline using just two foreground openings."""
    if tx not in (74,84) or not windows:
        raise ValueError('Missing active X prices')
    one,two = (max(row[k] for row in windows) for k in (0,1))
    first = tx+gap.TAIL+one
    second = tx+gap.TAIL+two+82
    assert (one,two)==(516,518) and first<second<LIMIT
    assert first+33<1280 and second+82<1280
    return dict(columns=len(windows),first=first,firstRead=first+33,second=second,
                secondReturn=second+82,earliest=second+1)


def describe(pairs):
    return [(hex(u),hex(v)) for u,v in sorted(pairs)]


def project(case,table):
    model,tx,floor = case[:3]
    assert floor==1 and tx in (74,84)
    sites = columns(case,table)
    early = {key for key in sites if key[0] in (a.THIRD,a.STEP)}
    compare = {key for key in sites if key[0]==a.BRANCH}
    jump = {key for key in sites if key[0]==a.JUMP}
    long = {key for key in sites if key[0]==END}
    outside = set(sites)-early-compare-jump-long
    assert {u for u,v in outside}.isdisjoint(a.SITES)
    # Before X three old opportunities suffice. On the long comparison
    # there are two old opportunities after BRCS, before its CLI.
    for times in ((175,310,312),(135,137,139)):
        assert a.early(times,tx)['secondEnd']<1280
    assert tx+3+231+82<640
    # With a short period only one such opening remains. Charge A there
    # even when the new Timer1 wins at its first possible opportunity.
    short = {key:a.receive(sites[key],gap.SLOTS,tx,109,231,True) for key in compare}
    unresolved = {k for k,r in short.items() if not r['covered']}
    assert unresolved==({(a.BRANCH,0x1168a),(a.BRANCH,0x27812)} if model=='broad' else set())
    # If A cannot win at +2 then RX1 wins, both on the short branch and
    # at RJMP on the long branch. Only the CLI remains to be priced.
    low = tx+3
    assert low-1+82<640 and gap.TAIL==501 and gap.SLOTS==(204,205,206,409)

    @cache
    def failures(next_a,next_t):
        return frozenset(key for key in long
                         if not gap.schedules(sites[key],gap.SLOTS,tx,next_a,next_t,LIMIT)['covered'])

    remain = failures(LIMIT,LIMIT)
    fault = {(END,v) for v in (0x1168a,0x27810,0x27812)}
    assert remain==(fault if model=='broad' else set())
    def sufficient(x,y):
        bad = failures(x,y)
        assert remain<=bad
        return bad==remain
    corners = frontier(sufficient,low,LIMIT)
    independent = None
    if model=='recent':
        assert failures(LIMIT,1)=={(END,0xe438)}
        independent = direct(tx,[sites[key] for key in long])
        bound = independent['earliest']
        assert (bound,bound) in corners and len(corners)==3
    control = []
    for x,y in corners:
        at = {}
        for key in long-remain:
            score = gap.schedules(sites[key],gap.SLOTS,tx,x,y,LIMIT)
            assert score['covered'] and score['first']<1280 and score['last']<LIMIT
            at[key] = score
        control.append(dict(a=x,timer=y,first=max(r['first'] for r in at.values()),
                            last=max(r['last'] for r in at.values()),
                            earlierA=describe(failures(x-1,y)-remain) if x>low else [],
                            earlierTimer=describe(failures(x,y-1)-remain) if y>1 else []))
    assert len(early)+len(compare)+len(jump)+len(long)+len(outside)==len(table)
    return dict(pairs=len(table),columns=len({v for _,v in table}),outside=len(outside),early=len(early),
                compare=len(compare),jump=len(jump),cli=len(long),
                short=dict(openWithoutFloor=describe(unresolved),aSufficient=low if unresolved else 1),
                long=dict(open=describe(remain),corners=corners,controls=control,direct=independent,
                          immediate=describe(failures(LIMIT,1))))


def run(progress,directory,report,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    reviewed = wait_actual.load(report,REVIEW)
    assert reviewed['reports']==review.PINS
    active = visits.run(traces,progress)
    if a.backlog.w.digest(active)!=VISITS:
        raise ValueError('Different Timer1 observations')
    models = accept.checked(Path(progress).read_bytes(),accept.p.sources())['models']
    records,_,_ = pending.read(Path(directory)/(pending.DIGEST+'.pending'))
    groups = {}
    for row in models:
        key = tuple(row['model'])
        name,tx,floor = key
        if floor!=1:
            continue
        case = records[key][0]
        assert case[:3]==key and pending.LABELS[0]=='regular'
        groups[name+str(tx)] = project(case,gap.d.pairs(row['regular']))
    assert len(groups)==4
    return dict(groups=groups,review=REVIEW,activeVisits=VISITS,progress=accept.RESULT,
                pending=pending.DIGEST,conditional=True,firstGapOnly=True,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
