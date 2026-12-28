"""One nominal RX backlog at nested TX in the running #2995 queue.

Run after solo_timer_carry, solo_m400_timing and solo_adc_wrap. Same three
arguments as solo_tx_grid. Preserve the documented entry and clock bounds.
"""
from collections import defaultdict
from functools import cache, partial
from itertools import permutations
from pathlib import Path
import sys

import networkx as nx

import solo_adc_grid as adc
import solo_tx_grid as grid
import solo_tx_phase as phase
import solo_tx_queue as queue

A, TX, END = phase.LATCHED
FULL = phase.FULL
ORDERS = sorted(set(permutations("AABORRRR")))


def corridor(g, start, ins, irq):
    """Count selections AFTER the resumed TX instruction, before OCIE0A."""
    def keep(u, v):
        return adc.MOVING.get(u[0], v[0]) == v[0]

    view = nx.subgraph_view(g, filter_edge=keep)
    live = view.subgraph(nx.descendants(view, start) | {start})
    blocked = irq["admission_blocked_states"](g, ins)
    arms = {u for u in live if u[0] == adc.ARM}
    assert adc.ARM == 0x2ee72 and len(live) == 30531 and len(arms) == 13
    assert all(not u[-1] for u in arms)
    sites = {u for u in live if u[-1] and u[0] != 0xe7ba and
             any(ins[v[0]][1] != "sei" for v in live.pred[u])}

    # Count the child, never the resumed instruction itself. Even the
    # shortest fresh queue entry is much too far from a new enable.
    dist = nx.multi_source_dijkstra_path_length(
        live.reverse(copy=False), arms, weight=lambda v, u, data: int(v not in blocked))
    assert dist[start] == 34
    # At delayed I=1 allow either zero or one selection. Also look for
    # two writes with an intervening A in a single pending backlog.
    todo = [(u, 0, u[1][-1]) for u in arms]
    seen, pairs = set(), set()
    counts = defaultdict(set)
    while todo:
        u, n, end = todo.pop()
        if (u, n, end) in seen:
            continue
        seen.add((u, n, end))
        if u in sites:
            counts[u[0]].add(n)
        for v in live.pred[u]:
            for k in range(n + int(u not in blocked), n + int(bool(u[-1])) + 1):
                if k > 7:
                    continue
                if v in arms:
                    pairs.add((v[1][-1], end, k))
                todo.append((v, k, end))
    assert pairs == {(0x2d45e, 0x2d4fe, 0)}
    assert set(counts) == {u[0] for u in sites if dist.get(u, 8) < 8}
    assert all(len(js) == 1 for js in counts.values())
    offsets = {p: next(iter(js)) for p, js in counts.items()}
    assert all(dist[u] == offsets[u[0]] for u in sites if dist.get(u, 8) < 8)
    assert sorted(offsets.values()) == sorted(list(range(8))*2 + [5, 6, 7])
    assert {p for p, j in offsets.items() if not j} == {0x2d32c, 0x312c8}
    print("TX_REARM", dist[start], [(hex(p), j) for p, j in sorted(offsets.items())], flush=True)
    return {u[0] for u in sites}, offsets


@cache
def allowed(times, price, gap, *, first=A):
    """RX can be next at every opening. Refuse an eighth selection."""
    # Only the two-A branch can use a smaller first service.
    assert 0 < first <= A
    baseline = grid.allowed(times, price)
    if not gap:
        return baseline
    # An A in the first 'gap' slots may be followed by one after rearm.
    # An A first selected later has no second slot in this window.
    states = {(0, 0, 0, 0): FULL}
    bad = 0
    for i, own in enumerate(times, 1):
        after = defaultdict(int)
        for (a, b, o, r), bits in states.items():
            t = TX + own + (0, first, first+A)[a] + b*price + o*87 + r*86
            if t+33 >= (r+2)*640 or t+86 >= END:
                bad |= bits
                continue
            if t+86 >= (r+1)*640:
                after[a, b, o, r+1] |= bits
            if not b:
                after[a, 1, o, r] |= bits & phase.visible(2, t)
            if not o:
                after[a, b, 1, r] |= bits & phase.visible(4, t)
            if (not a and i <= gap) or (a == 1 and i > gap):
                after[a+1, b, o, r] |= bits
        states = after
    for bits in states.values():
        bad |= bits

    # Independently add the relevant orders with two As to all the
    # original single-A orders. Keep the latest B and O release bounds.
    check = FULL ^ baseline
    cost = dict(A=A, B=price, O=87, R=86)
    for order in ORDERS:
        if order[:gap].count("A") != 1:
            continue
        paid, reads = TX, 0
        limits = dict(B=phase.PERIOD, O=phase.PERIOD)
        for i, (event, slot) in enumerate(zip(order, times), 1):
            t = paid+slot
            if event == "R":
                reads += 1
                if t+33 >= (reads+1)*640 or t+86 >= END:
                    check |= phase.mask(limits["B"], limits["O"])
                    break
                if t+86 < reads*640:
                    break
            elif event != "A":
                limits[event] = t
            paid += first if event == "A" and i <= gap else cost[event]
        else:
            check |= phase.mask(limits["B"], limits["O"])
    assert check == (bad | (FULL ^ baseline))
    return baseline & ~bad


def evaluate(rows, offsets, prices, kind):
    parts = grid.geometry()
    result = {}
    changed = {}
    for p, times in rows.items():
        def cover(gap):
            return sum(part & allowed(times, price, gap)
                       for part, price in zip(parts, prices, strict=True))
        before = cover(0)
        bits = cover(offsets.get(p, 0))
        result[p] = bits
        assert bits & before == bits
        if bits != before:
            changed[hex(p)] = (before.bit_count(), bits.bit_count())
    common = FULL
    for bits in result.values():
        common &= bits
    complete = sum(bits == FULL for bits in result.values())
    empty = sorted(hex(p) for p, bits in result.items() if not bits)
    total = sum(bits.bit_count() for bits in result.values())
    print("TX_REARM_PHASES", kind, prices, complete, empty, common.bit_count(),
          total, changed, "releaseProof=False", flush=True)
    old, warm, uncovered = {
        "moving": ((2557, 43319635), (2542, 43313168), ["0x2d328", "0x2d32c", "0xe7a8", "0xec26"]),
        "ready": ((2567, 43386273), (2552, 43380706), ["0x2d328"]),
        "primary": ((2557, 43375913), (2542, 43369262), []),
    }[kind]
    assert (complete, total) == (old if prices[0] == 724 else warm)
    assert empty == uncovered and changed["0x312c6"] == (14196, 13244)
    if kind == "primary":
        assert changed["0x2d328"] == (13352, 12228)
        assert common == FULL ^ (phase.visible(2, 1531) | phase.visible(4, 1531))
        assert common.bit_count() == 10196
        assert not result[0x28454] & (1 << (1531-1))
    else:
        assert not common
    return result, common


def run(root, observer, archive):
    cases = []
    def check(g, start, ins, irq, gate, prior, passed):
        sites, offsets = corridor(g, start, ins, irq)
        assert len(sites) == 2661 and len(sites - passed) == 197
        for kind, choices in (("moving", adc.MOVING), ("ready", queue.READY),
                              ("primary", queue.PRIMARY)):
            if kind != "moving":
                assert queue.reachable(g, start, ins, choices) == sites
            bounds = queue.edges.prefixes(g, ins, irq, prior, gate,
                                          refine=partial(queue.extend, choices))
            cases.append(({p: bounds[p] for p in sites}, offsets, kind))
    phase.run(root, archive, follow=check)
    extra = grid.profile(root, observer, archive)
    excluded = grid.pair.KEYS | grid.pair.FAN | grid.pair.LOW_MUX
    warm = tuple(max(t for (m, n), t in extra.items()
                     if not m & excluded and m & 9 == mask and n <= 1)
                 for mask in (0, 1, 8, 8))
    assert warm == (739, 850, 808, 808) and len(ORDERS) == 840
    for rows, offsets, kind in cases:
        for prices in (grid.prices(extra), warm):
            evaluate(rows, offsets, prices, kind)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
