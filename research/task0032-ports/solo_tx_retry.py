"""X44 #2995, couple each queued retry to its own prefix and next Timer1.

Run with the same three inputs and assumptions as solo_tx_capacity.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_tx_capacity as capacity

handoff, chain = capacity.handoff, capacity.chain
retire = handoff.retire
slots = retire.slots
FIRST, STEP = slots.FIRST, slots.STEP
AGE, FLAG, E = 0x2dc8c, 0x2d27c, 0x2dcd4


def bounds(g, start, ins, irq):
    """Own clocks through RETI from STEP, split by saved wait and skip."""
    from pwm_sample_state import edge_cycles
    allowed = slots.axes.adc.MOVING
    view = nx.subgraph_view(g, filter_edge=lambda u, v: allowed.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    mask = irq["admission_blocked_states"](g, ins)
    node = partial(retire.node, h)
    op = partial(slots.axes.op, ins)

    def cost(u, v):
        return edge_cycles(ins, irq["cost"], irq["target"], u, v)

    first, step, last = map(node, (FIRST, STEP, 0xe6a2))
    assert ins[last[0]][1] == "reti" and not h[last]
    assert slots.check(h, mask, ins, irq) == {node(AGE), node(FLAG)}
    retire.previous_wait(h, start, ins)
    # The same zero remainder check also dominates STEP. There is no
    # later update until the final timer commit (including the E case).
    before = nx.ancestors(h, step)
    for pc in (0xe6fe, 0xe7bc, 0xe7c4, 0xe7c6):
        assert not nx.has_path(nx.restricted_view(h, [node(pc)], []), start, step)
    assert not any(0xe92e <= u[0] <= 0xe93a for u in before)

    # Count down the first seven openings. A null dispatch cannot reach
    # STEP before them. Do not mix the optional A gate into the direct path.
    span = nx.descendants(h, first) & before | {first, step}
    prefix = {first: {(): 0}}
    for u in nx.topological_sort(h.subgraph(span)):
        for v in h[u]:
            if v not in span:
                continue
            row = prefix.setdefault(v, {})
            for used, t in prefix.get(u, {}).items():
                key = used if v in mask else used+(v[0],)
                if len(key) < 7:
                    row[key] = max(row.get(key, 0), t+cost(u, v))
    assert prefix[step] == {(STEP,): 175, (0xe7ba, STEP): 177}
    assert prefix[node(0xe7ba)] == {(0xe7ba,): 9}
    assert cost(node(FIRST-2), first) == 1
    assert {node(p) for p in (FIRST-2, FIRST, STEP, 0xe7ba)}.isdisjoint(mask)

    # E returns 512. The common epilogue does not touch r22..25 before
    # the unsigned 3000 test. FLAG returns zero-extended TCNT1 plus 512.
    assert [op(E+2*i) for i in range(4)] == [
        ("ldi", f"r{22+i}, 0x{v:02x}") for i, v in enumerate((0, 2, 0, 0))]
    assert op(0x2d278) == op(0xe916) == op(0xe858) == ("sbis", "0x16, 1")
    assert [op(p) for p in (0x2d27c, 0x2d280, *range(0x2d284, 0x2d28e, 2))] == [
        ("lds", "r22, 0x0084"), ("lds", "r23, 0x0085"), ("ldi", "r25, 0x00"),
        ("ldi", "r24, 0x00"), ("subi", "r23, 0xfe"), ("sbci", "r24, 0xff"),
        ("sbci", "r25, 0xff")]
    assert [op(0x2d28e+2*i) for i in range(12)] == [
        ("pop", f"r{i}") for i in (29, 28, *range(17, 7, -1))]
    assert [op(p) for p in (0x2d2a6, 0xe8e4, 0xe8e6)] == [
        ("ret", ""), ("movw", "r12, r22"), ("movw", "r14, r24")]
    assert [op(p) for p in (0xe85c, 0xe85e, 0xe91a, 0xe91c)] == [
        ("ldi", "r18, 0x01"), ("sts", "0x020c, r18"),
        ("ldi", "r24, 0x01"), ("sts", "0x020c, r24")]
    assert [op(p) for p in range(0xed1e, 0xed26, 2)] == [
        ("sbc" if i else "sub", f"r{12+i}, r{24+i}") for i in range(4)]
    assert [op(p) for p in range(0xe818, 0xe822, 2)] == [
        ("mov", "r8, r1"), ("ldi", "r18, 0x80"), ("mov", "r9, r18"),
        ("mov", "r10, r1"), ("mov", "r11, r1")]

    # Reuse the linked short/long and return-value tests in slots.bounds,
    # including 0x30f90 returning zero to the caller's 0xe82c test.
    facts = {}
    for site in (AGE, FLAG, E):
        at = node(site)
        assert not nx.has_path(nx.restricted_view(h, [step], []), start, at)
        head = nx.descendants(h, step) & nx.ancestors(h, at) | {step, at}
        assert head-{step} <= mask and nx.is_directed_acyclic_graph(h.subgraph(head))
        lead = max(sum(cost(u, v) for u, v in zip(line, line[1:]))
                   for line in nx.all_simple_paths(h.subgraph(head), step, at))
        assert lead == {AGE: 76, FLAG: 52, E: 131}[site]
        choices = {0xe8f4: 0xe8f8} if site == E else {slots.slots.z.TEST: 0x30f90, 0xe82c: 0xe83a}
        route = nx.subgraph_view(h, filter_edge=lambda u, v: choices.get(u[0], v[0]) == v[0])
        tail = nx.DiGraph(route.subgraph(nx.descendants(route, at) | {at}))
        assert set(tail) <= mask and nx.is_directed_acyclic_graph(tail)
        assert {u for u in tail if not tail[u]} == {last}
        for line in nx.all_simple_paths(tail, at, last):
            pcs = [u[0] for u in line]
            assert pcs[pcs.index(0x2d28e):pcs.index(0xe8f4)+1] == [
                *range(0x2d28e, 0x2d2a8, 2), 0xe8d0, *range(0xe8e4, 0xe8f6, 2)]
            if site == E:
                assert pcs[:5] == list(range(E, E+10, 2)) and pcs[5] == 0x2d28e
            short = 0xe8f8 in pcs
            mark = (0xe91c if short else 0xe85e) in pcs
            pending = (0xe924 if short else 0xe866) in pcs
            split = 0xe818 in pcs
            positive = pending or 0xed1e in pcs
            if short:
                assert not split and (0xe92e in pcs) == pending
            else:
                assert 0x30f90 in pcs and 0xe82c in pcs and 0xe83a in pcs
                assert (0xed28 in pcs) != positive and 0xe92e in pcs
                if not pending and not split and positive:
                    # No split and no correction: written TOP >= request.
                    continue
            key = (site, short, split, mark, pending, positive, 0x30fb0 in pcs)
            ticks = lead+sum(cost(u, v) for u, v in zip(line, line[1:]))+5
            facts[key] = max(facts.get(key, 0), ticks)

    def case(*, monotone=True, short_only=False, no_split=False, settled=False, e_only=False):
        result = [0, 0, 0]
        for (site, short, split, mark, pending, positive, correction), t in facts.items():
            if monotone and ((site == FLAG and not mark) or (mark and not pending)):
                continue
            if (short_only and not short) or (no_split and split) or (settled and correction):
                continue
            if e_only and site != E:
                continue
            index = 0 if not positive else 2 if mark else 1
            result[index] = max(result[index], t)
        return tuple(result)

    prices = {"all": case(monotone=False), "sticky": case(), "no_split": case(no_split=True),
              "settled": case(settled=True), "short": case(short_only=True), "E": case(e_only=True)}
    early = retire.fresh(h, start, ins, irq, mask, cost, skip=True)
    assert early == (162, 163, 164, 182, 183, 184, 185)
    print("TX_RETRY", prices, early, flush=True)
    return prices, early


def qualify(model, residual, null, heating, results, times, tables, rows, prices, lower, curves,
            possible, active, returns, endings, gap, pending):
    bounds_by_case, early = model
    assert bounds_by_case == {"all": (388, 386, 388), "sticky": (386, 386, 381),
                              "no_split": (382, 375, 377), "settled": (337, 337, 332),
                              "short": (271, 283, 285), "E": (271, 283, 285)}
    _, warm, _, _ = results
    slots_by_case, fresh = times
    _, steady = tables
    table = steady[1] | heating[2]
    assert chain.counts(warm) == (659, 118, 409, 74)
    assert gap == 13 and pending == retire.PENDING
    affected = {k: b for k, b in warm.items() if k[0] in (FIRST, FIRST-2, STEP)}
    assert all(not slots_by_case["no_retry"][p][1] for p, q in affected)

    # Paths without an early return have already passed on their own
    # rows. The tighter first two times apply only on paths to a retry.
    prefixes = {FIRST: (175, 177), FIRST-2: (1, 176, 178)}

    def check(name, tx, minimum):
        misses = {}
        for j, t in enumerate(bounds_by_case[name]):
            old = {STEP: {0: t}, FIRST: {1: t+175, 2: t+177}, FIRST-2: {2: t+176, 3: t+178}}
            cases = slots_by_case["no_z_retry" if name == "E" else "unblocked"]
            assert all(d <= cases[p][1][i] for p, paths in old.items() for i, d in paths.items())
            next_row = early if j == 2 else pending
            entry = (next_row, {}) if j else fresh
            late = chain.check(affected, rows, prices, table, *entry, old, gap, next_row,
                               prefixes=prefixes, first_zero_gap=None if j else gap,
                               allowed=partial(capacity.allowed, tx=tx, earliest=minimum))
            for key, bits in late.items():
                assert bits & ~affected[key] == 0
                misses[key] = misses.get(key, 0) | bits
        print("TX_RETRY_PAIRS", name, tx, minimum, chain.counts(misses), "releaseProof=False", flush=True)
        return misses

    # Check all unaffected cases at the smallest advertised threshold.
    other = {k: b for k, b in warm.items() if k not in affected}
    old = endings.copy()
    for name in ("no_retry", "enabled", "populated", "settled"):
        old.update({p: paths for p, (_, paths) in slots_by_case[name].items()})
    for tx, minimum in ((84, 1131), (74, 1121)):
        assert not chain.check(other, rows, prices, table, *fresh, old, gap, pending,
                               allowed=partial(capacity.allowed, tx=tx, earliest=minimum))
    for name, first, n, m in (("all", 1362, 256, 216), ("sticky", 1362, 256, 216),
                              ("no_split", 1351, 212, 172), ("settled", 1313, 15, 5),
                              ("short", 1131, 464, 424)):
        for tx, minimum, count in ((84, first, n), (74, first-10, m)):
            assert not check(name, tx, minimum)
            witness = check(name, tx, minimum-1)
            assert {k: b.bit_count() for k, b in witness.items()} == {(STEP, 0xe438): count}
    assert bounds_by_case["short"] == bounds_by_case["E"]


def run(root, observer, archive):
    original = handoff.moving.timer
    models = []

    def inspect(g, start, ins, irq):
        data = original(g, start, ins, irq)
        models.append(bounds(g, start, ins, irq))
        return data

    def collect(*args):
        model, = models
        qualify(model, *args)

    with patch.object(handoff.moving, "timer", inspect):
        handoff.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
