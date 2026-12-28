"""X44 #2995, one pending RX chain at nested TX. Run after solo_adc_z,
solo_adc_wrap and solo_tx_rearm. Same three arguments as solo_tx_grid.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

import solo_tx_rearm as rearm
import solo_tx_z as slots

adc, queue, grid = rearm.adc, rearm.queue, rearm.grid
phase, FULL = rearm.phase, rearm.FULL
op = slots.z.phase.operation
ZERO = {0x310f0: 0x310f2, 0x31100: 0x31114}


def latch(h, ins, irq):
    """The first of a pair of A services cannot take the heater cut."""
    # solo_tx_phase.lease_bound and solo_pair.linked have checked the
    # paths, including the 188 bound without pulse or expiry. Recheck
    # the pulse/write exclusion and both stores to the sticky latch.
    slots.z.phase.pulse(ins, irq["cost"], irq["target"], 0xd8cc, grid.m.OVERFLOW)
    assert op(ins, 0x2edd6) == ("lds", "r18, 0x0809")
    assert op(ins, 0x2edda) == ("cpse", "r18, r1")
    assert ins[0x2eddc][1] == "rjmp" and irq["target"](ins[0x2eddc][2]) == 0x2ee76
    checks = {u for u in h if u[0] == 0x2edda}
    assert len(checks) == 13
    assert {v[0] for u in checks for v in h.pred[u]} == {0x2edd6}
    assert {v[0] for u in checks for v in h[u]} == {0x2eddc, 0x2edde}

    # Trace the last zeroing instruction in T1, also on paths through
    # arithmetic helpers. The nested vectors preserve the caller registers.
    seen, zero, todo = set(), set(), list(checks)
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        name, args = op(ins, u[0])
        if (name, args) == ("eor", "r1, r1"):
            zero.add(u[0])
            continue
        assert h.in_degree(u)
        assert not name.startswith(("mul", "fmul"))
        assert name != "movw" or not args.startswith("r0,")
        assert args.split(",")[0] != "r1" or name in ("cp", "cpc", "cpse", "push")
        todo.extend(h.pred[u])
    assert len(seen) == 1845 and zero == {0xe5c2, 0x31188, 0x3bc5c}

    # Every arm is reached through startTimer under CLI. It cannot
    # bypass the equality test, even via the second base booking.
    enable = {u for u in h if u[0] == adc.ARM}
    assert len(enable) == 13
    todo, seen = list(enable), set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        assert not u[-1] and h.in_degree(u)
        seen.add(u)
        if u in checks:
            continue
        todo.extend(h.pred[u])
    assert checks <= seen and len(seen) == 819 and nx.is_directed_acyclic_graph(h.subgraph(seen))
    assert {v[0] for u in checks for v in h[u] if v in seen} == {0x2edde}
    print("TX_AXES_LATCH", len(seen), len(enable), flush=True)


def refine(g, start, ins, irq, prior, gate):
    from pwm_sample_state import edge_cycles
    rows = slots.prefixes(g, ins, irq, prior, gate)
    view = nx.subgraph_view(g, filter_edge=lambda u, v: adc.MOVING.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    latch(h, ins, irq)
    blocked = irq["admission_blocked_states"](g, ins)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    entries, forced = queue.edges.implications(g, ins, irq, reverse)
    queue.extend(adc.MOVING, g, ins, irq, reverse, entries, forced)
    costs = {(u, v): edge_cycles(ins, irq["cost"], irq["target"], u, v) for u, v in h.edges}
    nop, = (u for u in h if u[0] == 0xec24)
    nxt, = h[nop]
    assert nxt[0] == slots.SECOND and nxt not in blocked and op(ins, nop[0]) == ("nop", "")
    assert costs[nop, nxt] == 1
    rows[nop[0]] = (1,) + tuple(t+1 for t in rows[slots.SECOND][:-1])

    assert op(ins, 0x310f0)[0] == "brne" and irq["target"](ins[0x310f0][2]) == 0x31128
    assert op(ins, 0x31100)[0] == "breq" and irq["target"](ins[0x31100][2]) == 0x31114
    pair = (0x2d328, 0x2d32c)
    for name, choices in (("X", slots.X), ("Y", slots.Y), ("Z", slots.Z),
                          ("pure", slots.PURE), ("zero", ZERO)):
        remove = [(u, v) for u, v in h.edges if choices.get(u[0], v[0]) != v[0]]
        assert {u[0] for u, v in remove} == set(choices)
        h.remove_edges_from(remove)
        assert all(h[u] for u, v in remove)
        for pc in pair:
            row = slots.price(h, pc, costs, blocked, reverse, entries, forced)
            print("TX_AXES", name, hex(pc), row, flush=True)
            rows[pc] = tuple(map(max, zip(rows.get(pc, row), row, strict=True)))
        h.add_edges_from(remove)
    assert rows[pair[0]] == (2, 726, 737, 738, 740, 742, 743)
    assert rows[pair[1]] == (724, 735, 736, 738, 740, 741, 743)
    return rows


def verify(rows, offsets, prices):
    parts = grid.geometry()
    def cover(pc, first):
        return sum(region & rearm.allowed(rows[pc], b, offsets.get(pc, 0), first=first)
                   for region, b in zip(parts, prices, strict=True))
    result = {p: cover(p, 188) for p in rows}
    full = sum(v == FULL for v in result.values())
    common = FULL
    for p, v in result.items():
        assert v and v & cover(p, 236) == cover(p, 236)
        common &= v
    total = sum(v.bit_count() for v in result.values())
    print("TX_AXES_RESULT", prices, len(rows), full, common.bit_count(), total,
          "releaseProof=False", flush=True)
    assert (full, total) == {
        (724, 835, 793, 793): (2557, 43365031),
        (739, 850, 808, 808): (2542, 43358564),
    }[prices]
    assert len(rows) == 2661 and common.bit_count() == 10196
    assert [result[p].bit_count() for p in (0xe7a8, 0xec26, 0x2d328, 0x2d32c)] == [
        11144, 10336, 10904, 11752]
    assert common == FULL ^ (phase.visible(2, 1531) | phase.visible(4, 1531))
    assert not result[0x28454] & (1 << 1530)
    assert offsets[0x2d328] == 1
    assert grid.TX + 188 + grid.A + rows[0x2d328][2] + 33 == 1278
    assert cover(0x2d328, 189) and not cover(0x2d328, 190)


def run(root, observer, archive, *, inspect=None):
    rows = {}
    offsets = {}
    def check(g, start, ins, irq, gate, prior, passed):
        sites, gap = rearm.corridor(g, start, ins, irq)
        offsets.update(gap)
        current = queue.edges.prefixes(g, ins, irq, prior, gate,
                                       refine=partial(queue.extend, adc.MOVING))
        rows.update({p: current[p] for p in sites})
        refined = refine(g, start, ins, irq, prior, gate)
        for p, times in refined.items():
            assert all(x <= y for x, y in zip(times, rows[p], strict=True))
        rows.update(refined)
        if inspect is not None:
            inspect(g, start, ins, irq, rows, offsets, prior, gate)
    phase.run(root, archive, follow=check)
    extra = grid.profile(root, observer, archive)
    exclude = grid.pair.KEYS | grid.pair.FAN | grid.pair.LOW_MUX
    warm = tuple(max(t for (m, n), t in extra.items()
                     if not m & exclude and m & 9 == mask and n <= 1)
                 for mask in (0, 1, 8, 8))
    assert warm == (739, 850, 808, 808)
    verify(rows, offsets, grid.prices(extra))
    verify(rows, offsets, warm)
    return rows, offsets, warm


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
