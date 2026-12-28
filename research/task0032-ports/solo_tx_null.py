"""X44 #2995, populated retirement and the first subsequent Timer1.
After solo_tx_slots with its two arguments and ownership assumptions.
"""
from functools import cache
from pathlib import Path
import sys

import networkx as nx

import solo_tx_slots as slots
from solo_tx_spacing import pending_entry

spacing, axes = slots.spacing, slots.axes
PENDING = (204, 205, 206, 224, 225, 226, 227)
# Only in conjunction with the sticky costs below and a preserved skip byte.
JOINT_PENDING = tuple(t-2 for t in PENDING)


def node(h, pc):
    u, = (u for u in h if u[0] == pc)
    return u


def repeated(h, start, ins, irq):
    """The two movement predicates use the same object and unchanged bytes."""
    a, b = node(h, 0x31490), node(h, 0x2d230)
    assert not nx.has_path(nx.restricted_view(h, [a], []), start, b)
    span = nx.descendants(h, a) & nx.ancestors(h, b) | {a, b}
    assert len(span) == 51 and nx.is_directed_acyclic_graph(h.subgraph(span))
    assert {u[0] for u in span if u[-1]} == {0x2d214, 0x2d216}
    assert {ins[u[0]][1] for u in span} <= set(
        "ldd cp cpc brge andi brne lds cpi movw pop jmp push sei nop cli".split())
    # No store, and only the two explicitly tracked changes to Y.
    writes = {u[0] for u in span if ins[u[0]][1] in ("movw", "pop", "lds", "ldd", "andi")
              and axes.op(ins, u[0])[1].split(",")[0] in ("r28", "r29", "r1")}
    assert writes == {0x3150c, 0x3150e, 0x2d210}
    for path in nx.all_simple_paths(h.subgraph(span), a, b):
        pcs = [u[0] for u in path]
        assert pcs[:12] == list(range(0x31490, 0x314a8, 2)) and pcs[12] == 0x314bc
        assert pcs[pcs.index(0x3150a):pcs.index(0x2d210)+1] == [
            0x3150a, 0x3150c, 0x3150e, 0x31510, *range(0x2d1f8, 0x2d212, 2)]
        assert pcs[pcs.index(0x2d218):-1] in (list(range(0x2d218, 0x2d22a, 2)),
                                              list(range(0x2d218, 0x2d230, 2)))
    assert axes.op(ins, 0x3150a) == ("movw", "r24, r28")
    assert axes.op(ins, 0x2d210) == ("movw", "r28, r24")
    assert all(ins[p][1] == "push" for p in range(0x2d1f8, 0x2d210, 2))
    assert [axes.op(ins, p) for p in (0x3150c, 0x3150e)] == [("pop", "r29"), ("pop", "r28")]
    for begin, exhausted, moving in ((0x31490, 0x314a8, 0x314bc), (0x2d218, 0x2d230, 0x2d244)):
        assert [axes.op(ins, begin+2*i) for i in range(8)] == [
            *(("ldd", f"r{24+i}, y+{60+i}") for i in range(4)),
            *(("cpc" if i else "cp", f"r1, r{24+i}") for i in range(4))]
        assert [axes.op(ins, begin+i) for i in (18, 20)] == [
            ("ldd", "r24, y+3"), ("andi", "r24, 0xf0")]
        for offset, op, dest in ((16, "brge", exhausted), (22, "brne", moving)):
            assert ins[begin+offset][1] == op and irq["target"](ins[begin+offset][2]) == dest
    assert {u[0] for u in h.pred[node(h, 0x2d236)]} == {0x2d234}
    assert not nx.has_path(nx.restricted_view(h, [b], []), start, node(h, 0x2d236))


def previous_wait(h, start, ins):
    """Every queued finish passes a zero r12..15 test coherent with SRAM."""
    end = node(h, 0xe7c4)
    for pc in (0xe6fe, 0xe7bc, 0xe7c4, 0xe7c6):
        assert not any(u[0] == 0x2ca4e for u in
                       nx.descendants(nx.restricted_view(h, [node(h, pc)], []), start))
    a = node(h, 0xe6fe)
    span = nx.descendants(h, a) & nx.ancestors(h, end) | {a, end}
    assert len(span) == 123 and all(ins[u[0]][1] not in ("st", "std", "xch", "lac", "las", "lat")
                                    for u in span)
    writes = {u[0] for u in span if ins[u[0]][1] not in ("cp", "cpc") and
              axes.op(ins, u[0])[1].split(",")[0] in ("r1", "r12", "r13", "r14", "r15")}
    assert writes == {0xe6fe, 0xe702, 0xe706, 0xe70a, 0xe77a, 0xe77c, 0xe77e}
    assert [axes.op(ins, 0xe6fe+4*i) for i in range(4)] == [
        ("lds", f"r{12+i}, 0x{0x4ff+i:04x}") for i in range(4)]
    assert [axes.op(ins, 0xe76a+4*i) for i in range(4)] == [
        ("sts", f"0x{0x4ff+i:04x}, r1") for i in range(4)]
    assert [axes.op(ins, p) for p in (0xe77a, 0xe77c, 0xe77e)] == [
        ("mov", "r12, r1"), ("mov", "r13, r1"), ("movw", "r14, r12")]
    for seq in (range(0xe6fe, 0xe70f, 4), [*range(0xe76a, 0xe77b, 4), 0xe77c, 0xe77e],
                range(0xe7bc, 0xe7c5, 2)):
        for pc, nxt in zip(seq, seq[1:]):
            assert list(h[node(h, pc)]) == [node(h, nxt)]
            assert set(h.pred[node(h, nxt)]) == {node(h, pc)}
    # No other writer to the saved remainder in this invocation before TX.
    candidates = {u for u in h if u[0] == 0x2ca4e}
    before = nx.descendants(h, end) & set.union(*(nx.ancestors(h, u) for u in candidates))
    assert not any(0xe92e <= u[0] <= 0xe93a for u in before)


def fresh(h, start, ins, irq, mask, cost, *, skip):
    gates = spacing.fresh.solo_adc_idle.FRESH | {0xe610: 0xe61e}
    if skip:
        gates.update({0xe62c: 0xe62e, 0xe716: 0xe718, 0xe7c4: 0xe7c8})
    else:
        gates.update({0xe716: 0xe780, 0xe7c4: 0xe7c6, 0xebea: 0xec0e})
    view = nx.subgraph_view(h, filter_edge=lambda u, v: gates.get(u[0], v[0]) == v[0])
    test = node(h, 0xe62c if skip else 0xebea)
    span = nx.descendants(view, start) & nx.ancestors(view, test) | {start, test}
    assert not {ins[u[0]][1] for u in span} & {"st", "std", "xch", "lac", "las", "lat"}
    assert not any(ins[u[0]][1] == "sts" and
                   axes.op(ins, u[0])[1].split(",")[0] in (("0x020c",) if skip else ("0x168b", "0x168c"))
                   for u in span)
    @cache
    def walk(u, n):
        assert view[u] and ins[u[0]][1] != "reti"
        times = []
        for v in view[u]:
            # Exclude the E-only extra admission on both paths.
            k = n - int(v not in mask and v[0] != 0xe7ba)
            times.append(cost(u, v)+(walk(v, k) if k else 0))
        return max(times)
    return tuple(walk(start, n)+10 for n in range(1, 8))


def bounds(g, start, ins, irq, *, monotone=False):
    """Return fresh zero-wait row and old RETI ticks (clear, pending)."""
    from pwm_sample_state import edge_cycles
    assert pending_entry(g, start, ins, irq) == PENDING
    gates = axes.adc.MOVING | {0x31456: 0x31458, 0x2ca28: 0x2ca2a}
    view = nx.subgraph_view(g, filter_edge=lambda u, v: gates.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    mask = irq["admission_blocked_states"](g, ins)
    def cost(u, v):
        return edge_cycles(ins, irq["cost"], irq["target"], u, v)
    repeated(h, start, ins, irq)
    previous_wait(h, start, ins)

    # Active slot publication belongs to Timer1. All other direct writes
    # are clears. Indirect accesses retain the prior valid-object premise.
    writers = {p for p in ins if ins[p][1] == "sts" and
               axes.op(ins, p)[1].split(",")[0] in ("0x168b", "0x168c") and
               not axes.op(ins, p)[1].endswith(", r1")}
    assert writers == {0x2d1a4, 0x2d1a8, 0x31404, 0x31408}
    assert [axes.op(ins, p) for p in (0x28472, 0x28476, 0xe91a, 0xe91c, 0xe626, 0xe62a)] == [
        ("sts", "0x168c, r1"), ("sts", "0x168b, r1"), ("ldi", "r24, 0x01"),
        ("sts", "0x020c, r24"), ("lds", "r24, 0x020c"), ("and", "r24, r24")]
    assert ins[0xe62c][1] == "breq" and irq["target"](ins[0xe62c][2]) == 0xe6a4
    assert axes.op(ins, 0xe916) == ("sbis", "0x16, 1")
    assert axes.op(ins, 0x2ca28) == ("cpse", "r24, r1")
    assert axes.op(ins, 0x2ca24) == ("lds", "r24, 0x168f")
    assert axes.op(ins, 0x31456) == ("sbrs", "r24, 0")
    slots.slots.z.nested(ins, irq)
    slots.slots.slot(h, node(h, axes.adc.OPEN), ins, irq)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(mask)))))
    entries, forced = slots.queue.edges.implications(g, ins, irq, reverse)
    slots.queue.extend(axes.adc.MOVING, g, ins, irq, reverse, entries, forced, retire=True)

    origins = {u for u in h if u[0] == 0x2ca4e and u[-1]}
    assert {u[1] for u in origins} == {(0xe8d0, p) for p in (0x2d0ae, 0x2d194, 0x2d23a)}
    assert {v for u in origins for v in h[u]} == {v for v in h if v[0] == 0x28454 and v[-1]}
    times = {}
    for u in origins:
        v, = h[u]
        assert cost(u, v) == 5 and v not in mask
        if 0x2d23a in u[1]:
            # Excluded by the identical, repeated movement predicate.
            assert not nx.has_path(nx.restricted_view(h, [node(h, 0x2d236)], []), start, u)
            continue
        if 0x2d194 in u[1]:
            assert nx.shortest_path_length(h, v, node(h, 0xe6a2),
                                           weight=lambda a, b, d: int(b not in mask)) >= 7
            continue
        assert u[1] == (0xe8d0, 0x2d0ae)
        # 0x2d108 loads 1000. Verify the forced short TOP branch on
        # every path, before applying it to the old suffix.
        short = nx.subgraph_view(h, filter_edge=lambda a, b: a[0] != 0xe8f4 or b[0] == 0xe8f8)
        tail = short.subgraph(nx.descendants(short, v) | {v})
        assert nx.is_directed_acyclic_graph(tail)
        last, = (w for w in tail if not tail[w])
        assert ins[last[0]][1] == "reti" and set(tail)-{v} <= mask
        for line in nx.all_simple_paths(tail, v, last):
            pcs = [w[0] for w in line]
            assert pcs.index(0x28472) < pcs.index(0x28476) < pcs.index(0x2ca28)
            assert line[pcs.index(0x2d108)] in entries
            assert all(forced.get(w) == (0xe8f4, 0xe8f8)
                       for w in line[pcs.index(0x2d108):pcs.index(0xe8f4)+1])
            assert not set(pcs) & writers
            assert not {ins[p][1] for p in pcs[pcs.index(0x28476):]} & {"st", "std", "xch", "lac", "las", "lat"}
            first, second = 0xe91c in pcs, 0xe924 in pcs
            assert (0xe91a in pcs) == first
            assert (0xe922 in pcs) != second and (0xe92e in pcs) == second
            t = sum(cost(a, b) for a, b in zip(line, line[1:]))+5
            times[first, second] = max(t, times.get((first, second), 0))
    assert times == {(False, False): 185, (True, False): 187, (False, True): 197, (True, True): 199}
    clear, pending = times[not monotone, False], times[True, True]
    zero = fresh(h, start, ins, irq, mask, cost, skip=False)
    early = fresh(h, start, ins, irq, mask, cost, skip=True)
    print("TX_NULL_PATHS", times, zero, early, flush=True)
    assert zero == (172, 173, 174, 239, 240, 861, 862)
    assert early == (162, 163, 164, 182, 183, 184, 185)
    assert all(max(early[i]+pending, PENDING[i]+times[False, True]) == x+pending
               for i, x in enumerate(JOINT_PENDING))
    return zero, {0x28454: (clear, pending), 0x2ca4e: (clear+5, pending+5)}


def run(root, archive):
    def inspect(g, start, ins, irq, *args):
        print("TX_NULL", bounds(g, start, ins, irq), "releaseProof=False", flush=True)
    axes.phase.run(root, archive, follow=inspect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
