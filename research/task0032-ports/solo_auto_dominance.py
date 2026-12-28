"""Find the limiting pairs for a *shared* A and T lower bound.

Curves are lists of minimal sufficient (A,T) values, increasing in A
and strictly decreasing in T. Discard no pair or phase from the RX report.
An empty curve remains a separate unresolved obligation.
"""
from collections import defaultdict

from solo_auto_frontier import LIMIT


def covers(left,right):
    """Every bound that satisfies left must satisfy right."""
    return all(any(a>=x and t>=y for x,y in right) for a,t in left)


def needed(curve,a):
    return min((t for x,t in curve if x<=a), default=LIMIT+1)


def intersect(curves,first):
    """Independent sweep over A breakpoints. The maximum T is binding."""
    result = []
    top = LIMIT+1
    for a in sorted({first} | {x for c in curves for x,_ in c}):
        t = max((needed(c,a) for c in curves),default=1)
        if t<top:
            result.append((a,t))
            top = t
    return tuple(result)


def reduce_curves(rows,first):
    by_curve = defaultdict(list)
    for pc,p,n,points in rows:
        curve = tuple((x,y) for x,y in points)
        assert n>0 and all(first<=x<=LIMIT and 1<=y<=LIMIT for x,y in curve)
        assert all(x<u and y>v for (x,y),(u,v) in zip(curve,curve[1:]))
        by_curve[curve].append((pc,p))
    special = by_curve.pop((),[])
    maximal = [c for c in by_curve if not any(d!=c and covers(d,c) for d in by_curve)]
    assert all(any(covers(d,c) for d in maximal) for c in by_curve)
    shared = intersect(by_curve,first)
    assert shared==intersect(maximal,first)
    # Check every corner against each actual pair. Moving either
    # coordinate one tick earlier must lose at least one pair, unless
    # that crosses the model's lower edge.
    for a,t in shared:
        assert all(needed(c,a)<=t for c in by_curve)
        if a>first:
            assert any(needed(c,a-1)>t for c in by_curve)
        if t>1:
            assert any(needed(c,a)>t-1 for c in by_curve)
    return dict(pairs=len(rows),unresolved=special,distinctNonempty=len(by_curve),
                limiting=[dict(points=c,pairs=by_curve[c]) for c in maximal],
                sufficientExceptUnresolved=shared)


def summarize(bounds,first):
    rows = bounds['byPair']
    sites = defaultdict(list)
    assert len({(pc,p) for pc,p,_,_ in rows})==len(rows)
    for row in rows:
        sites[row[0]].append(row)
    common = reduce_curves(rows,first)
    groups = {pc:reduce_curves(group,first) for pc,group in sites.items()}
    # A globally common bound must satisfy every site's conjunction.
    valid = [g['sufficientExceptUnresolved'] for g in groups.values()]
    assert intersect(valid,first)==common['sufficientExceptUnresolved']
    all_pairs = () if common['unresolved'] else common['sufficientExceptUnresolved']
    assert all_pairs==tuple(map(tuple,bounds['allSufficient']))
    assert sorted(common['unresolved'])==sorted(x for g in groups.values() for x in g['unresolved'])
    return dict(common=common,perTimerSite=groups,conditional=True,releaseProof=False)
