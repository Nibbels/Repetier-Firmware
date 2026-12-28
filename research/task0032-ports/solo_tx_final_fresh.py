"""X44 #2995, bound TCNT1 before the first RX after returning to heater.
Run after solo_tx_final_age. Same two arguments, active assertions.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

import solo_tx_final_age as z

gap, drain, chain = z.gap, z.drain, z.chain


def qualify(archive, g, start, ins, irq, *_):
    from pwm_sample_state import edge_cycles
    gap.clock(archive, g, start, ins, irq)
    (_, prefixes, ends), _, zero, _ = drain.timer(g, start, ins, irq)
    variants = [("any", 0, zero), *z.rows(g, start, ins, irq)]
    op = partial(drain.idle.operation, ins)
    assert [op(p) for p in (0x28456, 0x2845a, 0x2845e, 0x28460, 0x28486)] == [
        ("lds", "r24, 0x168d"), ("cpi", "r24, 0x27"), ("subi", "r24, 0xff"),
        ("sts", "0x168d, r24"), ("ldi", "r24, 0x00")]
    for p, name, dst in ((0x2845c, "brcc", 0x28486), (0x28488, "rjmp", 0x28460),
                         (0xe798, "rjmp", 0xe7a0)):
        assert ins[p][1] == name and irq["target"](ins[p][2]) == dst
    assert op(0xe796) == ("sbis", "0x16, 1")
    h = drain.last.stationary(g, start, ins, irq)

    def cost(u, v):
        return edge_cycles(ins, irq["cost"], irq["target"], u, v)

    paths = nx.all_simple_paths(h, drain.retire.node(h, 0x28454), drain.retire.node(h, 0xe6a2))
    suffix = []
    for path in paths:
        pcs = {u[0] for u in path}
        if pcs.isdisjoint({0xe91c, 0xe924}):
            assert {0x28456, 0x2845a, 0x2845c, 0x28460} <= pcs
            suffix.append((0x28486 in pcs, 5+sum(map(cost, path, path[1:]))))
    assert len(suffix) == 28 and max(t for _, t in suffix) == 263
    assert max(t for wrap, t in suffix if not wrap) == 260

    live = nx.subgraph_view(g, filter_edge=lambda u, v: drain.idle.IDLE.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(live.subgraph(nx.descendants(live, start) | {start}))
    mask = irq["admission_blocked_states"](g, ins)
    gates = {"any": {}, "saturated": {0xe6be: 0xe6c0}, "fits": {0xe6d8: 0xe6e2}}
    assert drain.PHASES.bit_count() == 10380
    # Until RX1 only one A can delay selection. The new compare cannot
    # be pending before old RETI. A second compare would require >=1000
    # clocks after the first. Even the uncut bound excludes that case.
    assert zero[0] == 172
    assert 84+268+536+2+233+zero[1] < 1486
    assert 536+2+233+zero[0] < 1000

    def read(p, q, ticks, tx, saving, first, ordinary):
        assert ticks <= 536
        row = tuple(range(ticks, ticks+13, 2))
        if q == 0xe436:
            row = (1,) + tuple(t+1 for t in row[:-1])
        j = len(prefixes[p])
        old = ends[False, False][p][j]-saving
        assert old == 263+5*j-saving
        high = []
        for n in range(3):
            fresh = ordinary if n else first
            seqs = chain.maximal(chain.walks(row, fresh, {}, fresh, 13))
            high.append(tx+old+max(s[n+1-j] for s in seqs)+233+n*82)
        assert max(high) < 1486 and high[2]+82 < 1920
        return high[0]+33

    for label, saved, ordinary in variants:
        cut = gates[label] | {0xe796: 0xe798}
        view = nx.subgraph_view(h, filter_edge=lambda u, v: cut.get(u[0], v[0]) == v[0])
        first = drain.retire.fresh(view, start, ins, irq, mask, cost, skip=False)
        assert first == tuple(t-2 for t in ordinary)
        for tx in (84, 74):
            for saving in (0, 3):
                caps = tuple(f+84-tx+saved+saving for f in (495, 494, 491))
                for (p, q), f in zip(gap.PAIRS, caps, strict=True):
                    assert read(p, q, f, tx, saving, first, ordinary) == 1279
                    assert read(p, q, f+1, tx, saving, first, ordinary) == 1280
                print("TX_FINAL_FRESH", label, tx, saving, caps, "releaseProof=False", flush=True)


def run(root, archive):
    gap.phase.run(root, archive, follow=partial(qualify, archive))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
