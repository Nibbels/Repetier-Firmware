"""X44 #2995, nested TX in the stationary last planar G1 via 0x2d0aa.

Same two arguments as solo_tx_phase. Count old Timer1 clocks only.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

import solo_adc_rearm as rearm
import solo_tx_null as retire

ENTRY, POINT, CALL, CLI, RETI = 0xe7a0, 0x2d0aa, 0x2ca4e, 0x28454, 0xe6a2


def stationary(g, start, ins, irq):
    """Use the verified 1000 return and require the actual call history."""
    assert rearm.finish(g, ins, irq) == 282
    first = retire.node(g, ENTRY)
    assert not any(u[-1] for u in nx.ancestors(g, first))
    allowed = rearm.PRINT | {0xe8f4: 0xe8f8}
    view = nx.subgraph_view(g, filter_edge=lambda u, v: allowed.get(u[0], v[0]) == v[0])
    live = view.subgraph(nx.descendants(view, first) | {first})
    point = retire.node(live, POINT)
    assert not nx.has_path(nx.restricted_view(g, [first], []), start, point)
    before, after = nx.ancestors(live, point), nx.descendants(live, point)
    assert before.isdisjoint(after) and len(before) == 4237 and len(after) == 451
    h = nx.DiGraph(live.subgraph(before | {point} | after))
    h.remove_edges_from([(u, v) for u, v in h.edges if u in before and v in after])
    assert len(h) == 4689 and nx.is_directed_acyclic_graph(h)

    # This caller passes r22 = 1 to finishMove. No instruction before
    # CPSE changes it. Nested services must preserve interrupted registers.
    node = partial(retire.node, h)
    path = (0x2d0a6, 0x2d0a8, POINT, *range(0x2c970, 0x2c97e, 2))
    for a, b in zip(path, path[1:]):
        assert set(h.pred[node(b)]) == {node(a)} and set(h[node(a)]) == {node(b)}
    op = partial(rearm.operation, ins)
    assert [op(pc) for pc in path if pc != POINT] == [
        ("ldi", "r22, 0x01"), ("movw", "r24, r28"), ("push", "r28"), ("push", "r29"),
        ("movw", "r28, r24"), ("ldd", "r24, y+3"), ("andi", "r24, 0x0f"),
        ("std", "y+3, r24"), ("cpse", "r22, r1")]
    assert set(h[node(0x2c97c)]) == {node(0x2c97e), node(0x2c980)}
    assert ins[0x2c97e][1] == "rjmp" and irq["target"](ins[0x2c97e][2]) == CALL
    assert ins[CALL][1] == "call" and irq["target"](ins[CALL][2]) == CLI
    h.remove_edge(node(0x2c97c), node(0x2c980))
    h = h.subgraph(nx.descendants(h, first) | {first}).copy()
    assert len(h) == 4476 and {ins[u[0]][1] for u in h if not h[u]} == {"reti"}
    last = retire.node(h, RETI)
    assert nx.ancestors(h, last) | {last} == set(h)
    for pc in (POINT, CALL, CLI, 0x28472, 0x28476, 0x28480):
        assert not nx.has_path(nx.restricted_view(h, [retire.node(h, pc)], []), first, last)
    assert not any(u[-1] for u in nx.descendants(h, retire.node(h, CLI)))
    return h


def bounds(g, start, ins, irq):
    """Return all TX PCs, early prefixes and early costs by (mark, wait).

    prefixes[pc] is a tuple of own clocks to each opening before RETI.
    endings[mark, wait][pc][j] includes the five final RETI clocks.
    """
    from pwm_sample_state import edge_cycles
    h = stationary(g, start, ins, irq)
    node = partial(retire.node, h)
    op = partial(rearm.operation, ins)
    blocked = irq["admission_blocked_states"](g, ins)
    sites = {u for u in h if u[-1] and u[0] != 0xe7ba and
             any(ins[v[0]][1] != "sei" for v in h.pred[u])}
    pcs = {u[0] for u in sites}
    assert (len(sites), len(pcs)) == (695, 527)
    assert pcs.isdisjoint({0xe8f4, 0xe8f8})
    last = node(RETI)
    # A missing opening can only lower this count. Prove the exact seven
    # cases separately below by enumerating their complete suffixes.
    short = {}
    for u in reversed(list(nx.topological_sort(h))):
        short[u] = {0} if u == last else {
            j + int(v not in blocked) for v in h[u] for j in short[v]
            if j + int(v not in blocked) < 7}
    order = (CLI, CALL, 0x2c97e, 0x2c97c, 0x2c97a, 0x2c978, 0x2c976)
    assert {u: short[u] for u in sites if short[u]} == {node(pc): {j} for j, pc in enumerate(order)}
    assert not short[node(0x2c974)]

    # The caller decrements the queue count and clears both pointer
    # bytes. IdleStatus::schedule writes through Z to 0x070f..0x0713.
    assert [op(p) for p in (CLI, 0x28472, 0x28476, 0x2847a, 0x2847e, 0x28480)] == [
        ("cli", ""), ("sts", "0x168c, r1"), ("sts", "0x168b, r1"),
        ("lds", "r24, 0x168f"), ("subi", "r24, 0x01"), ("sts", "0x168f, r24")]
    tail = nx.descendants(h, node(0x28476))
    assert {u[0] for u in tail if ins[u[0]][1] in ("st", "std", "xch", "lac", "las", "lat")} == {
        0x16b32, 0x16b34, 0x16b36, 0x16b38, 0x16b3c}
    assert [op(p) for p in range(0x16b2e, 0x16b3e, 2)] == [
        ("ldi", "r30, 0x0f"), ("ldi", "r31, 0x07"), ("st", "z, r22"),
        ("std", "z+1, r23"), ("std", "z+2, r24"), ("std", "z+3, r25"),
        ("ldi", "r25, 0x01"), ("std", "z+4, r25")]
    assert not any(ins[u[0]][1] == "sts" and
                   int(op(u[0])[1].split(",")[0], 0) in (0x168b, 0x168c) for u in tail)

    retire.previous_wait(g, start, ins)
    assert retire.pending_entry(g, start, ins, irq) == retire.PENDING
    assert [op(p) for p in (0xe916, 0xe91a, 0xe91c)] == [
        ("sbis", "0x16, 1"), ("ldi", "r24, 0x01"), ("sts", "0x020c, r24")]
    costs, count = {}, 0
    prefix = list(reversed(order))
    for path in nx.all_simple_paths(h, node(prefix[0]), last):
        count += 1
        seq = [v[0] for v in path]
        assert seq[:7] == prefix and all(v not in blocked for v in path[:7])
        assert all(v in blocked for v in path[7:])
        assert seq.index(0x28472) < seq.index(0x28476) < seq.index(0x28480)
        if any(0x16b32 <= pc <= 0x16b3c for pc in seq):
            i = seq.index(0x16b32)
            assert seq[i-2:i+6] == list(range(0x16b2e, 0x16b3e, 2))
        mark, wait = 0xe91c in seq, 0xe924 in seq
        assert (0xe91a in seq) == mark and (0xe922 in seq) != wait and (0xe92e in seq) == wait
        t = 5+sum(edge_cycles(ins, irq["cost"], irq["target"], u, v)
                  for u, v in zip(path[6:], path[7:]))
        costs[mark, wait] = max(costs.get((mark, wait), 0), t)
    assert count == 112 and costs == {
        (False, False): 263, (True, False): 265, (False, True): 275, (True, True): 277}

    prefixes, endings = {CLI: ()}, {key: {} for key in costs}
    for j, pc in enumerate(order):
        if j:
            prev = order[j-1]
            t = edge_cycles(ins, irq["cost"], irq["target"], node(pc), node(prev))
            prefixes[pc] = (t,) + tuple(t+x for x in prefixes[prev])
        for key, ticks in costs.items():
            endings[key][pc] = {j: ticks + (prefixes[pc][-1] if j else 0)}
    assert list(prefixes.values()) == [
        (), (5,), (2, 7), (1, 3, 8), (2, 3, 5, 10), (1, 3, 4, 6, 11), (2, 3, 5, 6, 8, 13)]
    print("TX_LAST", len(pcs), costs, {hex(p): row for p, row in prefixes.items()},
          "releaseProof=False", flush=True)
    return pcs, prefixes, endings


def run(root, archive):
    def inspect(g, start, ins, irq, *args):
        bounds(g, start, ins, irq)
    retire.axes.phase.run(root, archive, follow=inspect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
