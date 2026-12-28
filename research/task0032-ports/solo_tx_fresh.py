"""X44 #2995, one additional queued Timer1, including a return to foreground.

Run after solo_tx_retire with the same three arguments. Separate variant,
including the step conditions at the NOP and the nominal Z retry split.
"""
from collections import Counter
from functools import cache
from itertools import accumulate
from pathlib import Path
import sys

import networkx as nx

import solo_adc_idle
import solo_tx_retire as retire

fg, axes = retire.foreground, retire.axes
grid, phase = axes.grid, axes.phase


def envelope(g, start, ins, irq, *, zero_wait=False, slot=False):
    """Admitted fresh queue paths until a selection or an early RETI."""
    from pwm_sample_state import edge_cycles
    masked = irq["admission_blocked_states"](g, ins)
    gates = {**solo_adc_idle.FRESH, 0xe610: 0xe61e, **axes.adc.MOVING}
    if zero_wait:
        # Use after solo_tx_spacing.pending_entry has verified the two
        # r12..15 comparisons and preservation through the first gate.
        gates.update({0xe716: 0xe780, 0xe7c4: 0xe7c6})
    if slot:
        # Only with the repeated pointer test verified by solo_tx_slots.
        # The null branch cannot reach the second test in this prefix.
        assert zero_wait
        gates[0x313d8] = 0x313da
    view = nx.subgraph_view(g, filter_edge=lambda u, v: gates.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    assert {ins[u[0]][1] for u in h if not h[u]} == {"reti"}
    assert ins[0xe610][1] == "brcc" and irq["target"](ins[0xe610][2]) == 0xe61e
    assert {v[0] for u in h if u[0] == 0xe716 for v in h[u]} == ({0xe780} if zero_wait else {0xe718, 0xe780})
    assert [axes.op(ins, 0xe6fe + 4*i) for i in range(4)] == [
        ("lds", f"r{12+i}, 0x{0x4ff+i:04x}") for i in range(4)]
    entry, = (u for u in h if u[0] == 0xe7a0)
    assert not any(ins[u[0]][1] == "reti" for u in
                   nx.descendants(nx.restricted_view(h, [entry], []), start))
    if not zero_wait:
        assert len(nx.descendants(h, entry)) == 30283
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(masked)))))
    entries, forced = axes.queue.edges.implications(g, ins, irq, reverse)
    axes.queue.extend(axes.adc.MOVING, g, ins, irq, reverse, entries, forced, retire=True)

    # Reuse the slot proof only on paths that enter a Z retry.
    z = axes.slots.z
    retries = {u for u in h if u[0] in z.RETRY}
    again = z.through_retry(h, retries)
    test, = (u for u in again if u[0] == z.TEST)
    other, = (v for v in again[test] if v[0] == 0x30fc0)
    again.remove_edge(test, other)
    h.remove_nodes_from(retries)

    def cost(graph):
        # Key zero means the next requested opening. A positive key gives
        # the number of openings still missing at the end of RETI.
        @cache
        def walk(u, k, mark):
            if not graph[u]:
                assert ins[u[0]][1] == "reti"
                return {k: 5}
            if u in entries:
                mark = forced[u]
            values = {}
            for v in graph[u]:
                if mark and mark[0] == u[0] and mark[1] != v[0]:
                    continue
                c = edge_cycles(ins, irq["cost"], irq["target"], u, v)
                m = mark if mark == forced.get(v) else None
                if v not in masked and k == 1:
                    tails = {0: 0}
                else:
                    tails = walk(v, k-int(v not in masked), m)
                for key, ticks in tails.items():
                    values[key] = max(values.get(key, 0), ticks+c)
            return values
        table = [{j: x+10 for j, x in walk(start, k, None).items()} for k in range(1, 8)]
        walk.cache_clear()
        return table

    tables = [cost(graph) for graph in (h, again)]
    active = tuple(max(row.get(0, 0) for row in pair) for pair in zip(*tables, strict=True))
    returns = {}
    for table in tables:
        for i, row in enumerate(table, 1):
            for left, ticks in row.items():
                if left:
                    returns[i-left] = max(returns.get(i-left, 0), ticks)
    if zero_wait:
        assert active == (172, 173, 174, 375, 1188, 1199, 1201)
        expected = {4: 742, 5: 744}
        assert returns == (expected if slot else {3: 615} | expected)
        print("TX_ZERO_WAIT", active, returns, flush=True)
        return active, returns
    assert active == (204, 205, 206, 407, 1220, 1231, 1233)
    assert returns == {3: 647, 4: 774, 5: 776}
    print("TX_FRESH", active, returns, flush=True)
    return active, returns


def excess(row, active, returns):
    # For n selections let j be the number spent in the new Timer1.
    # An early RETI adds one foreground continuation. The two foreground
    # pieces are a single walk in the foreground-only graph.
    values = []
    for n in range(1, 8):
        choices = [row[n-1]]
        choices.extend(row[n-j] + active[j-1] for j in range(1, n+1))
        choices.extend(row[n-j] + t for j, t in returns.items() if j < n)
        values.append(max(choices))
    return tuple(accumulate((max(0, x-y) for x, y in zip(values, fg.fresh(fg.FAST), strict=True)), max))


def tally(prices, lower, possible, charges, extend):
    """Count once per address pair, including intersections with E restarts."""
    parts = grid.geometry()
    @cache
    def allowed(t):
        return sum(region & grid.allowed(t, b) for region, b in zip(parts, prices, strict=True))

    limits = (1532, 1600, 1720, 1800, 1900, 2200, 2531)
    guards = {k: phase.FULL ^ (phase.visible(2, k-1) | phase.visible(4, k-1)) for k in limits}
    counts = Counter(charges.values())
    high = tuple(map(max, zip(*counts, strict=True)))
    sites = Counter()
    total = Counter()
    residual = [Counter() for _ in possible]
    for pc, d in sorted(lower.items()):
        def extra(profile):
            return extend(pc, d, profile)
        # Reserve even a possible restart by the folded foreground call.
        arms = [Counter(charges[p] for p, n in by_pc.items() if d+n <= 7) for by_pc in possible]
        same = allowed(extra(high)) & guards[1532] == guards[1532]
        for ex, count in counts.items():
            value = phase.FULL if same else allowed(extra(ex))
            for k, guard in guards.items():
                if value & guard != guard:
                    total[k] += count
                    if k == limits[0]:
                        sites[pc] += count
                else:
                    for rem, arm in zip(residual, arms, strict=True):
                        rem[k] += arm[ex]
    assert sum(sites.values()) == total[limits[0]]
    return sites, [(k, guards[k].bit_count(), total[k], *(total[k]+rem[k] for rem in residual))
                   for k in limits]


def combine(rows, prices, lower, curves, possible, active, returns):
    all_ex = {p: excess(row, active, returns) for p, row in curves.items()}
    counts = Counter(all_ex.values())
    high = tuple(map(max, zip(*counts, strict=True)))
    assert len(counts) == 431 and high == (888, 888, 888, 1156, 1644, 1644, 1644)
    def extend(pc, d, ex):
        return tuple(x + (ex[i-d] if i >= d else 0) for i, x in enumerate(rows[pc]))
    _, results = tally(prices, lower, possible, all_ex, extend)
    assert [r[2] for r in results] == [255052, 170863, 85746, 1359, 1012, 1002, 911]
    for row in results:
        print("TX_FRESH_JOINT", *row, "releaseProof=False", flush=True)


def run(root, observer, archive):
    cases = []
    def inspect(g, start, ins, irq, *args):
        variants = list(retire.refine(g, start, ins, irq, *args))
        cases.append((variants[-1][1], envelope(g, start, ins, irq)))
        return variants
    def follow(rows, *args):
        (changes, table), = cases
        combine(rows | changes, *args, *table)
    fg.run(root, observer, archive, refine=inspect, follow=follow)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
