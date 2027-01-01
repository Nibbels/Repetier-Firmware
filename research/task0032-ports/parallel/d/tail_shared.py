"""Last visible RX, X44 f37aed6b. Use each interrupt return only once.

The hypotheses from tail_rx.md are required throughout. This module
replaces a subset of its arithmetic, never the paired input checks.
"""
from itertools import product
import json
from pathlib import Path
import sys
from parallel.d import tail_rx as rx


def local_limits(proof, events, passes, free, after):
    """Bound each Timer1 segment by gaps between its own free A services."""
    fragment, prefix = proof[3:5]
    left = len(events) - 2*passes
    if left < 0 or after <= max(events)+2:
        raise ValueError('insufficient separation for the three openings')
    old = 2+free+left
    for n in range(1, free):
        # Before the next free A in a returning old segment. Start just
        # after the first free A. Two extra charges even for a fragment.
        k = n+3+left
        if k > rx.LIMIT:
            raise ValueError('fragment too long')
        if 6+sum(events[:left])+fragment[k] < n*after:
            old = min(old, 2+n+left)
            break
    fresh = rx.LIMIT
    if passes:
        # Even with all other gates paid as cheaply as possible, only
        # left+2 rivals can occur here. The first A may enter immediately.
        count = left+2
        for k in range(4, rx.LIMIT+1):
            need = k-count-1
            if need >= 2 and 6+sum(events[:count])+prefix[k-1] < (need-1)*after:
                fresh = k-1
                break
    return old, fresh


def split(proof, passes, old, fresh, budget, foreground, costs):
    """Maximise over all distributions of resumed open instructions."""
    if not (0 <= passes <= 2 and 3*passes <= budget <= rx.LIMIT and
            0 <= old <= rx.LIMIT and 3 <= fresh <= rx.LIMIT and 0 <= foreground <= rx.LIMIT):
        raise ValueError('open count')
    prefix, suffix = proof[-2:]
    separate = best = -1
    for slots in product(range(3, min(fresh, budget)+1), repeat=passes):
        new = sum(slots)
        for end in range(min(old, budget-new)+1):
            amount = suffix[end]+sum(prefix[i] for i in slots)
            separate = max(separate, amount+costs[foreground])
            # At most one open instruction already underway in the old
            # segment. At least 3m returns already reserved for the gates.
            used = max(0,end-1)+new
            if used > budget-1:
                continue
            remaining = foreground-(used-3*passes)
            if remaining >= 0 and amount+costs[remaining] > best:
                best = amount+costs[remaining]
                allocation = [end, *slots, remaining]
    if best < 0:
        raise ValueError('no admissible allocation')
    return best, allocation, separate


def window(proof, clocks, ticks, horizon, older, heavy, ordinary):
    # The unrefined sum may be above the horizon. Only its per-branch
    # charges and count bounds are needed for prefixes before the horizon.
    entry = rx._parts(proof, clocks, ticks, horizon, older, heavy, ordinary)
    after = (ticks+1)*64+1-rx.wrap18.AFTER
    common = entry['common']
    events = entry['rivals']
    # Check provisional counts before crediting the switch proof. Even if
    # both foreground re-arms were still possible, the first 24th open
    # instruction would require more intervening returns.
    assert max(r['kS']+2 for r in entry['rows']) <= rx.LIMIT
    bounds = [entry['stays'], *(a['end'] for a in entry['active'])]
    coarse = list(bounds)
    rows = []
    for row in entry['rows']:
        m, j, kt = row['m'], row['j'], row['kT']
        old, fresh = local_limits(proof, events, m, entry['free'], after)
        old = min(old, row['old'])
        fixed = common+m*rx.GATE
        fg, fg_at, independent = split(proof, m, old, fresh, kt, row['kF'], proof[2])
        regular = fixed+fg+rx.FINAL
        # The switch curve excludes both foreground arm writes. Keep
        # both in the independent control to isolate the effect of sharing.
        sw, sw_at, _ = split(proof, m, old, fresh, kt-2, row['kS'], proof[1])
        _, _, original = split(proof, m, old, fresh, kt, row['kS'], proof[1])
        switch = fixed+sw+j*rx.EARLY
        bounds.extend((regular, switch))
        coarse.extend((fixed+independent+rx.FINAL, fixed+original+j*rx.EARLY))
        rows.append(dict(m=m, old=old, fresh=fresh if m else None,
                         regular=regular, switch=switch, regularAt=fg_at, switchAt=sw_at))
    end = max(bounds)
    if end >= horizon:
        raise ValueError(('selection horizon open', end, horizon))
    assert end <= max(coarse) <= entry['selection']
    return dict(ticks=ticks, horizon=horizon, older=older, after=after,
                free=entry['free'], common=common, rows=rows, independent=max(coarse),
                selection=end, reti=end+rx.RESERVE[2])


def run(report, paired):
    data = rx.solo6.load(report)
    pair = rx.solo6.read(paired, rx.x_required.PAIRS['3006'])
    clocks, _ = rx.prices(pair)
    assert data['sha'] == pair['sha']
    assert (data['heavy'], data['ordinary'], data['ticks']) == (992,632,16)
    assert data['ocr'] < 4032 and data['ack'] < 16384
    assert data['ticks18'] == [3946,3518,15102]
    values = {}
    for key, ticks, horizon, older in (
            ('single16',16,12288,0), ('pair16',16,12288,1),
            ('single18',18,12288,0), ('pair18',18,12288,1),
            ('single29',29,8192,0)):
        # ticks18 uses the checked full two-TOV3 publication price.
        heavy = 1132 if ticks==18 else data['heavy']
        values[key] = window(data['proof'], clocks, ticks, horizon, older,
                             heavy, data['ordinary'])
    return dict(sha=data['sha'], conditional=True, releaseProof=False, runHistory=False, limits=values)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('solo6.json 3006.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])), sort_keys=True))
