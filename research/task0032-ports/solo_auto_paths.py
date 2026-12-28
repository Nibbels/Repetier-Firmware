"""X44 #2995, path-sensitive foreground costs to the first seven openings.

Run with the same three arguments and hypotheses as solo_tx_dms_zstage.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_dms_zstage as prior

chain, dms = prior.chain, prior.dms


def envelope(rows):
    return tuple(map(max, zip(*rows, strict=True)))


def frontier(rows, cap=64):
    """Keep actual upper profiles. Excess width falls back to one upper bound."""
    candidates = tuple(rows)
    assert candidates and cap > 0
    kept = tuple(chain.maximal(candidates))
    if len(kept) > cap:
        return (envelope(candidates),)
    return kept


def separate(starts, blocked, successors, width=7, cap=64):
    """Return all undominated cumulative profiles at the supplied entries.

    successors(i) gives (next, edge cost including any masked call).
    None denotes an exit. Index zero of the internal vectors is the delay
    to the next open node, zero at an open node itself. A resumed open
    instruction must execute once before the next selection, hence [1:].
    """
    @cache
    def step(i, left):
        opened = not blocked[i]
        if not left and opened:
            return ((0,),)
        paths = []
        for j, ticks in successors(i):
            assert ticks > 0
            remaining = left - int(opened)
            tails = step(j, remaining) if j is not None else ((0,) * (remaining+1),)
            for tail in tails:
                paths.append(((0,) if opened else ()) + tuple(ticks+x for x in tail))
        return frontier(paths, cap)

    result = {p: frontier((row[1:] for i in indices for row in step(i, width)), cap)
              for p, indices in starts.items()}
    step.cache_clear()
    return result


def foreground(curves, ins, labels, contexts, closed, sites, cost, target, cumulative):
    """Replay the edge and call costs in solo_tx_foreground on expensive rows."""
    from pwm_sample_state import edge_cycles

    nodes = [(u[0][0], c['calls'].get(u), u[1]) for c in contexts.values() for u in c['graph']]
    prices = {}
    for key in closed:
        c = contexts[key]
        h = c['graph']
        times = {}
        for u in reversed(list(nx.topological_sort(h))):
            pc, child = u[0][0], c['calls'].get(u)
            assert pc not in sites and (child is None or child in prices)
            times[u] = prices.get(child, 0) + max(
                (edge_cycles(ins, cost, target, u[0], v[0]) + times[v] for v in h[u]),
                default=cost(ins[pc][1]))
        prices[key] = times[c['entry']]
        assert prices[key] <= closed[key]

    # solo_tx_spacing already established a common bound for all other rows.
    limits = (12, 73, 185, 186, 870, 872, 874)
    starts = {p: [] for p, row in curves.items()
              if any(x > y for x, y in zip(row, limits, strict=True))}
    assert len(starts) == 319
    for i, (p, _, enabled) in enumerate(nodes):
        if enabled and p in starts:
            starts[p].append(i)
    assert all(starts.values())
    result = {}

    def observe(edges, blocked, charge, limit):
        assert len(edges) == len(nodes) == 107545 and limit == 7

        @cache
        def successors(i):
            pc, child, _ = nodes[i]
            body = prices.get(child, 0) + 4*(pc in sites)
            if not edges[i]:
                return ((None, body + cost(ins[pc][1])),)
            return tuple((j, body + edge_cycles(ins, cost, target, (pc,), (nodes[j][0],)))
                         for j in edges[i])

        result.update(separate(starts, blocked, successors))
        successors.cache_clear()
        return []

    with patch.dict(cumulative.__globals__, bounds=observe):
        cumulative(ins, contexts, cost, closed, limit=7)
    assert all(envelope(result[p]) == tuple(curves[p]) for p in starts)
    split = {p: v for p, v in result.items() if len(v) > 1}
    print('AUTO_FG', len(starts), len(split), max(map(len, result.values())),
          'DMS', result[0x92a4], flush=True)
    return split


def profiles_for(split, p, cap):
    """Apply a proved common per-column cap to every alternative at p."""
    if p not in split:
        return (tuple(cap),)
    return frontier(tuple(map(min, zip(r, cap, strict=True))) for r in split[p])


def analyze(split, name, tx, first, pairs, table, adjusted, short, fresh, rows, prices,
            costs, inside, gap, pending, *, follow=None):
    """A phase remains open when any admissible branch still needs it."""
    rest = dict(pairs)
    changed = {}
    for (pc, p), bits in pairs.items():
        if p not in split:
            continue
        empty = pc in dms.NULL
        cap = adjusted.get(p, table[p]) if empty else table[p]
        profiles = profiles_for(split, p, cap)
        if len(profiles) == 1 and profiles[0] == tuple(cap):
            continue
        entry = (short, {}) if empty else fresh
        key = pc, p
        missing = 0
        for profile in profiles:
            result = chain.check([key], rows, prices, {p: profile}, *entry, costs, gap, pending,
                                 allowed=partial(dms.pref.allowed, tx=tx, earliest=first),
                                 prefixes=inside)
            missing |= bits & result.get(key, 0)
        if missing != bits:
            changed[hex(pc), hex(p)] = bits.bit_count() - missing.bit_count()
            if missing:
                rest[key] = missing
            else:
                del rest[key]
    assert all(b and not b & ~pairs[k] for k, b in rest.items())
    print('AUTO_PATHS', name, tx, first, len(pairs), chain.counts(rest),
          sum(b.bit_count() for b in rest.values()), changed, 'releaseProof=False', flush=True)
    if follow:
        follow(name, tx, first, rest, table, adjusted, short, fresh, rows, prices,
               costs, inside, gap, pending)
    return rest


def run(root, observer, archive, *, follow=None, observe=None):
    old = dms.moving.foreground
    captured = []

    def collect(*args):
        captured.append(foreground(*args))
        if observe:
            observe(captured[0])
        return old(*args)

    def verify(*args):
        proof, = captured
        analyze(proof, *args, follow=follow)

    with patch.object(dms.moving, 'foreground', collect):
        prior.run(root, observer, archive, follow=verify)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
