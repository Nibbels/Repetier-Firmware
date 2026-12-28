"""Sensitivity of the X44 RX window to earlier old-Timer1 returns.

Consumes the follow tuple from solo_tx_dms_zstage or a conservative
refinement. No hypothesis in the sensitivity output is credited as proof.
"""
from collections import Counter
from functools import cache, partial
from unittest.mock import patch

from solo_tx_dms_zstage import chain, clock, dms


@cache
def geometry():
    return chain.grid.geometry()


def transition(pc, p):
    """Use exactly the three established reentry reductions, where valid."""
    if pc in clock.WAIT:
        return 'wait'
    if pc in clock.RETRY:
        return 'retry'
    if pc == 0xe7f6 and p in clock.FIRST:
        return 'zero'
    return None


@cache
def tails(row, active, returns, pending, gap, kind):
    walk = chain.walks
    if kind:
        walk = partial(clock.profiles, walk, kind=kind)
    return tuple(chain.maximal(walk(row, active, dict(returns), pending, gap)))


def endings(paths, reduction):
    # A hypothetical reduction is applied to *every* conditional RETI
    # bound at a site. Never move a return through its final RETI.
    return {j: max(5+j, t-reduction) for j,t in paths.items()}


def windows(case, key, profiles=None, *, allow=None):
    """Compile the suffixes once for the entire sweep of one pair."""
    name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending = case
    pc,p = key
    empty = pc in dms.NULL
    cap = adjusted.get(p, table[p]) if empty else table[p]
    active, returns = (short,{}) if empty else fresh
    curves = profiles(p, cap) if profiles else (tuple(cap),)
    suffixes = chain.maximal(seq for row in curves for seq in
        tails(row, tuple(active), tuple(returns.items()), tuple(pending), gap, transition(pc,p)))
    assert suffixes and all(len(row) == 7 for row in suffixes)
    segments = tuple(zip(geometry(), prices, strict=True))
    allowed = partial(dms.pref.allowed, tx=tx, earliest=first) if allow is None else allow
    assert all(not (chain.COMMON & region & ~allowed(tuple(rows[pc]), b))
               for region,b in segments)
    def missed(reduction):
        assert reduction >= 0
        left = pairs[key]
        for j,t in endings(costs[pc], reduction).items():
            prefix = tuple(min(x,y,t-5) for x,y in
                           zip(rows[pc][:j], inside.get(pc, rows[pc])[:j], strict=True))
            assert len(prefix) == j and all(prefix) and prefix == tuple(sorted(prefix))
            for seq in suffixes:
                times = prefix + tuple(t+x for x in seq[:7-j])
                for region,b in segments:
                    if left & region:
                        left &= ~region | allowed(times,b)
                if not left:
                    return pairs[key]
        return pairs[key] ^ left
    return missed


def oracle(case, reduction):
    """Independent grouping via the previous full checker, no split rows."""
    name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending = case
    model = {pc:endings(v,reduction) for pc,v in costs.items()}
    result = {}
    groups = {(pc in dms.NULL,transition(pc,p)) for pc,p in pairs}
    original = chain.walks
    for empty,kind in groups:
        keys = [k for k in pairs if (k[0] in dms.NULL,transition(*k)) == (empty,kind)]
        walk = partial(clock.profiles,original,kind=kind) if kind else original
        with patch.object(chain,'walks',walk):
            out = chain.check(keys,rows,prices,table | adjusted if empty else table,
                              *((short,{}) if empty else fresh),model,gap,pending,
                              allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        result.update((k, pairs[k] & out.get(k,0)) for k in keys)
    return result


def threshold(missed, limit):
    """First sufficient reduction in [0,limit], or None if none suffices."""
    if missed(limit):
        return None
    lo, hi = -1, limit
    while lo+1 < hi:
        mid = (lo+hi)//2
        if missed(mid):
            lo = mid
        else:
            hi = mid
    assert not missed(hi) and (hi == 0 or missed(hi-1))
    return hi


def sweep(case, profiles=None, cuts=(0,1,5,10,25,50,100), *, exact=False, verify=False):
    pairs = case[3]
    assert cuts[0] == 0 and list(cuts) == sorted(set(cuts))
    remaining = {cut:{} for cut in cuts}
    changes = []
    for key,bits in sorted(pairs.items()):
        missed = windows(case,key,profiles)
        last = bits
        for cut in cuts:
            now = missed(cut)
            assert not now & ~last
            remaining[cut][key] = last = now
        if exact:
            changes.append((*map(hex,key),threshold(missed,cuts[-1])))
    if verify:
        assert profiles is None
        for cut in cuts:
            assert remaining[cut] == oracle(case,cut)
    counts = Counter(pc for pc,p in pairs)
    report = []
    for pc,n in counts.most_common():
        cleared = [sum(not b for (a,_),b in row.items() if a == pc)
                   for row in remaining.values()]
        report.append([hex(pc),n,*cleared])
    totals = [sum(not b for b in row.values()) for row in remaining.values()]
    phases = [sum(b.bit_count() for b in row.values()) for row in remaining.values()]
    return dict(model=list(case[:3]), pairs=len(pairs), cuts=list(cuts), cleared=totals,
                openPhases=phases, bySite=report, minimumCut=changes,
                hypothetical=True, releaseProof=False)


if __name__ == '__main__':
    import json
    from pathlib import Path
    import sys
    import solo_tx_dms_zstage as prior

    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Use python3 -B solo_auto_cost.py source observer 2995.zip')

    def report(*case):
        if case[:3] == ('broad',84,1):
            result = sweep(case,exact=True,verify=True)
            assert result['pairs'] == 380
            assert result['cleared'] == [0,3,14,26,47,89,168]
            assert result['openPhases'] == [2943940,2923331,2830581,2727640,2531036,2220163,1457273]
            print(json.dumps(result),flush=True)
    prior.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=report)
