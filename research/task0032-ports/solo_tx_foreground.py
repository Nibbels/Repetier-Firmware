"""X44 #2995, foreground cost after the interrupted Timer1 returns.

After solo_tx_axes and solo_adc_rearm, on the same board and inputs.
File arguments as for solo_tx_grid. Preserve the fresh Timer1 class.
"""
from collections import Counter
from functools import cache
from itertools import accumulate
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_adc_queue
import solo_adc_rearm as fg
import solo_tx_axes as axes
from solo_early import FAST, ACTIVE, IDLE

FULL = axes.FULL


def distance(g, start, ins, irq, rows, offsets):
    """Minimum intervening selections after TX, excluding resumed opcode."""
    mask = irq["admission_blocked_states"](g, ins)
    edges = nx.subgraph_view(g, filter_edge=lambda u, v: axes.adc.MOVING.get(u[0], v[0]) == v[0])
    h = edges.subgraph(nx.descendants(edges, start) | {start})
    sites = {u for u in h if u[-1] and u[0] != 0xe7ba and
             any(ins[v[0]][1] != "sei" for v in h.pred[u])}
    ends = {u for u in h if not h[u]}
    assert {ins[u[0]][1] for u in ends} == {"reti"}
    dist = nx.multi_source_dijkstra_path_length(
        h.reverse(copy=False), ends, weight=lambda v, u, data: int(v not in mask))
    lower = {}
    for u in sites:
        lower[u[0]] = min(7, lower.get(u[0], 7), dist[u])
    assert set(lower) == set(rows)
    assert [list(lower.values()).count(n) for n in range(8)] == [8, 8, 7, 6, 8, 11, 8, 2605]
    assert all(lower[p] == 7 for p in offsets)
    return {p: d for p, d in lower.items() if d < 7}


def calls(edges, blocked, nodes, closed):
    """Count even reaching a folded call as a possible E restart."""
    pred = [[] for _ in edges]
    for i, children in enumerate(edges):
        for j in children:
            pred[j].append(i)
    arm = {key for pc, _, _, key in nodes if pc == fg.ARM}
    for key in closed:
        if any(child in arm for _, child, _, k in nodes if k == key):
            arm.add(key)
    assert arm == {(fg.START, 0), (fg.LEAD, 0), (fg.DRAIN, 0)}
    outer = {i: p for i, (p, c, _, k) in enumerate(nodes) if c in arm and k not in closed}
    assert Counter(outer.values()) == {fg.WAIT: 1, 0xa998: 1, 0x282cc: 2,
                                       0x274b8: 1, 0x1d58e: 1, 0x13af8: 2}

    def possible(wait_only):
        todo = [(i, 0) for i, p in outer.items() if not wait_only or p == fg.WAIT]
        before = {}
        while todo:
            i, n = todo.pop()
            n += int(not blocked[i])
            if n > 7 or before.get(i, 8) <= n:
                continue
            before[i] = n
            todo.extend((j, n) for j in pred[i])
        launch = {}
        for i, n in before.items():
            pc, _, enabled, _ = nodes[i]
            if enabled:
                launch[pc] = min(launch.get(pc, 8), n)
        print("TX_FG_ARM", wait_only, len(launch), Counter(launch.values()), flush=True)
        return launch

    return possible(False), possible(True)


def foreground(ins, labels, contexts, closed, sites, cost, target, cumulative):
    from pwm_sample_state import edge_cycles
    from solo_short import order
    nodes = [(s[0][0], v["calls"].get(s), s[1], key)
             for key, v in contexts.items() for s in v["graph"]]
    assert len(nodes) == 107545 and len(sites) == 5 and len(closed) == 60
    assert all(pc not in sites for pc, _, _, k in nodes if k in closed)
    prices = {}
    for key in closed:
        ctx = contexts[key]
        table = {}
        for u in reversed(list(nx.topological_sort(ctx["graph"]))):
            pc = u[0][0]
            child = ctx["calls"].get(u)
            assert child is None or child in prices
            table[u] = prices.get(child, 0) + max(
                (edge_cycles(ins, cost, target, u[0], v[0]) + table[v] for v in ctx["graph"][u]),
                default=cost(ins[pc][1]))
        prices[key] = table[ctx["entry"]]
        assert prices[key] <= closed[key]

    rows = {}
    possible = []
    def observe(edges, blocked, charge, limit):
        opened, masked = order(edges, blocked)
        possible.extend(calls(edges, blocked, nodes, closed))
        body = [prices.get(child, 0) + 4*(p in sites) for p, child, _, _ in nodes]
        arcs = [[(j, edge_cycles(ins, cost, target, (nodes[i][0],), (nodes[j][0],)))
                 for j in kids] for i, kids in enumerate(edges)]
        for i, (p, child, _, _) in enumerate(nodes):
            assert cost(ins[p][1]) + closed.get(child, 0) == charge[i]
            assert all(0 < w <= cost(ins[p][1]) for j, w in arcs[i])
        prev = [0]*len(edges)
        for k in range(8):
            cur = [0]*len(edges)
            def step(i, t):
                return body[i] + max((w+t[j] for j, w in arcs[i]), default=cost(ins[nodes[i][0]][1]))
            if k:
                for i in opened:
                    cur[i] = step(i, prev)
            for i in masked:
                cur[i] = step(i, cur)
            prev = cur
            if k:
                for (pc, _, active, _), v in zip(nodes, cur, strict=True):
                    if active:
                        r = rows.setdefault(pc, [0]*7)
                        r[k-1] = max(v, r[k-1])
        return []
    with patch.dict(cumulative.__globals__, bounds=observe):
        cumulative(ins, contexts, cost, closed, limit=7)
    assert tuple(map(max, zip(*rows.values(), strict=True))) == (862, 864, 866, 868, 870, 872, 874)
    assert len(rows) == 84515 and len(set(map(tuple, rows.values()))) == 5094
    return rows, possible


def fresh(r):
    """Pay each foreground return at most once, then optionally start T1."""
    return tuple(max([r[k]] + [r[j]+t[k-j] for j in range(k+1) for t in (ACTIVE, IDLE)])
                 for k in range(7))


def delta(r):
    # A previous upper bound may come from an entirely different path.
    # Increase it by the largest excess of any possible continuation.
    return tuple(accumulate((max(0, x-y) for x, y in zip(fresh(r), fresh(FAST), strict=True)), max))


def combine(rows, prices, lower, fg_rows, possible, *, expected=(2598, 824, 844, 3784, 2837)):
    phase, grid = axes.phase, axes.grid
    assert tuple(map(len, possible)) == (48, 11)
    assert len(rows) == 2661 and len(lower) == 56
    assert fresh(FAST) == (178, 184, 190, 355, 438, 865, 871)
    deltas = {pc: delta(r) for pc, r in fg_rows.items()}
    counts = Counter(deltas.values())
    assert len(counts) == 389 and counts[(0,)*7] == 83618
    high = tuple(map(max, zip(*counts, strict=True)))
    assert high == (856,)*7
    common = FULL ^ (phase.visible(2, 1531) | phase.visible(4, 1531))
    parts = grid.geometry()

    @cache
    def allowed(times):
        return sum(region & grid.allowed(times, b) for region, b in zip(parts, prices, strict=True))

    remaining = {}
    uncovered = Counter()
    empty = Counter()
    for pc, d in sorted(lower.items()):
        def extra(ex):
            return tuple(x + (ex[i-d] if i >= d else 0) for i, x in enumerate(rows[pc]))
        if allowed(extra(high)) & common == common:
            continue
        bad = set()
        for ex, n in counts.items():
            bits = allowed(extra(ex))
            if bits & common != common:
                bad.add(ex)
                uncovered[pc] += n
                if not bits:
                    empty[pc] += n
        remaining[pc] = {p for p, ex in deltas.items() if ex in bad}
        print("TX_FG_SITE", hex(pc), d, uncovered[pc], empty[pc], flush=True)

    def needs_arm(arms):
        return {(pc, p) for pc, d in lower.items() for p, n in arms.items() if d+n <= 7}
    missing = {(pc, p) for pc, group in remaining.items() for p in group}
    assert len(remaining) == 16 and len(missing) == sum(uncovered.values()) == expected[0]
    assert sum(empty.values()) == expected[1] and len({p for pc, p in missing}) == expected[2]
    allowed.cache_clear()
    print("TX_FG_TIME", len(rows)*len(fg_rows), len(missing), sum(empty.values()), flush=True)
    for arms, target in zip(possible, expected[3:], strict=True):
        uncertain = needs_arm(arms)
        total = missing | uncertain
        assert len(total) == target
        print("TX_FG_JOINT", len(uncertain), len(missing & uncertain), len(total),
              len({p for pc, p in total}), len({pc for pc, p in total}), "releaseProof=False", flush=True)


def run(root, observer, archive, *, refine=None, follow=None):
    lower = {}
    alternatives = []
    def inspect(*args):
        lower.update(distance(*args[:6]))
        if refine is not None:
            alternatives.extend(refine(*args))
    rows, offsets, prices = axes.run(root, observer, archive, inspect=inspect)
    assert not lower.keys() & offsets.keys()
    samples = []
    prior = solo_adc_queue.refine
    def collect(*args):
        prior(*args)
        samples.append(foreground(*args))
    with patch.object(solo_adc_queue, "refine", collect):
        solo_adc_queue.run(root, archive)
    sample, = samples
    combine(rows, prices, lower, *sample)
    for name, changes, expected in alternatives:
        assert all(all(x <= y for x, y in zip(times, rows[pc], strict=True))
                   for pc, times in changes.items())
        print("TX_FG_REFINE", name, flush=True)
        combine(rows | changes, prices, lower, *sample, expected=expected)
    if follow is not None:
        follow(rows, prices, lower, *sample)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
