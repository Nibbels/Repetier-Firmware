"""X44 #2995, Z compare age at the final M400 heater sites.
Run after solo_tx_final_gap with its two arguments and active assertions.
"""
from pathlib import Path
import sys

import networkx as nx

import solo_tx_final_gap as gap
import solo_tx_retry_age as age

drain, chain = gap.drain, gap.chain


def rows(g, start, ins, irq):
    from pwm_sample_state import edge_cycles
    age.bounds(g, start, ins, irq)
    old = drain.last.stationary(g, start, ins, irq)
    tail = nx.descendants(old, drain.retire.node(old, 0x2c976))
    op = lambda pc: drain.idle.operation(ins, pc)
    assert {u[0] for u in tail if ins[u[0]][1] in ("st", "std", "xch", "lac", "las", "lat")} == {
        0x2c97a, 0x28470, *range(0x16b32, 0x16b3a, 2), 0x16b3c}
    assert not any(ins[u[0]][1] == "sts" and int(op(u[0])[1].split(",")[0], 0) in range(0x208, 0x20c)
                   for u in tail)
    assert all(drain.retire.node(old, p) in tail for p, _ in gap.PAIRS)
    live = nx.subgraph_view(g, filter_edge=lambda u, v: drain.idle.IDLE.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(live.subgraph(nx.descendants(live, start) | {start}))
    mask = irq["admission_blocked_states"](g, ins)

    def cost(u, v):
        return edge_cycles(ins, irq["cost"], irq["target"], u, v)

    for label, cut, saved in (("saturated", {0xe6be: 0xe6c0}, 27), ("fits", {0xe6d8: 0xe6e2}, 3)):
        view = nx.subgraph_view(h, filter_edge=lambda u, v: cut.get(u[0], v[0]) == v[0])
        fresh = drain.retire.fresh(view, start, ins, irq, mask, cost, skip=False)
        yield label, saved, fresh


def qualify(model, variants):
    (_, prefixes, ends), _, zero, _ = model
    assert drain.PHASES.bit_count() == 10380
    assert prefixes[0x28454] == () and prefixes[0x2ca4e] == (5,)

    def read(p, q, ticks, tx, fresh):
        fg = tuple(range(ticks, ticks+13, 2))
        if q == 0xe436:
            fg = (1,) + tuple(t+1 for t in fg[:-1])
        j = len(prefixes[p])
        old = ends[False, False][p][j]
        assert old == 263+5*j
        choices = [prefixes[p]+tuple(old+t for t in seq[:7-j])
                   for seq in chain.maximal(chain.walks(fg, fresh, {}, fresh, 13))]
        # Charge the full pulse and an extra opening before every RX.
        high = tuple(tx+max(x[n+1] for x in choices)+233+n*82 for n in range(3))
        assert max(high) < 1486 and high[2]+82 < 1920
        assert all(t+33 < (n+2)*640 for n, t in enumerate(high) if n)
        return high[0]+33

    for label, saved, fresh in variants:
        assert fresh == tuple(x-saved for x in zero)
        for tx in (84, 74):
            caps = tuple(f+84-tx+saved for f in (493, 492, 489))
            for (p, q), f in zip(gap.PAIRS, caps, strict=True):
                assert read(p, q, f, tx, fresh) == 1279
                assert read(p, q, f+1, tx, fresh) == 1280
            print("TX_FINAL_AGE", label, tx, fresh[:4], caps, "releaseProof=False", flush=True)


def inspect(archive, g, start, ins, irq, *_):
    gap.clock(archive, g, start, ins, irq)
    qualify(drain.timer(g, start, ins, irq), rows(g, start, ins, irq))


def run(root, archive):
    from functools import partial
    gap.phase.run(root, archive, follow=partial(inspect, archive))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
