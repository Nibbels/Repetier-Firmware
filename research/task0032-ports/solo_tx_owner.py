"""X44 #2995, long TX handoff with retained ownership of the queue.

Same three inputs as solo_tx_handoff.py. Do not extrapolate to a restart
after a pause or active direct motion. No minimum first COMPA delay.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_handoff as hand

chain, axes = hand.chain, hand.retire.axes


def fourth(g, start, ins, irq):
    """Price the fourth opening of a fresh Timer1 by its destination."""
    from pwm_sample_state import edge_cycles
    masked = irq["admission_blocked_states"](g, ins)
    gates = chain.fresh.solo_adc_idle.FRESH | axes.adc.MOVING | {
        0xe610: 0xe61e, 0xe716: 0xe780, 0xe7c4: 0xe7c6, 0x313d8: 0x313da}
    # Exactly the ordinary fresh, zero-wait hypotheses in solo_tx_fresh.
    # No extra cut of a possibly infeasible path is required.
    def price(extra):
        forced = gates | extra

        @cache
        def walk(u, k):
            assert g[u] and ins[u[0]][1] != "reti"
            values = {}
            for v in g[u]:
                if forced.get(u[0], v[0]) != v[0]:
                    continue
                ticks = edge_cycles(ins, irq["cost"], irq["target"], u, v)
                left = k-int(v not in masked)
                for pc, t in (walk(v, left) if left else {v[0]: 0}).items():
                    values[pc] = max(values.get(pc, 0), t+ticks)
            return values
        result = {pc: t+10 for pc, t in walk(start, 4).items()}
        walk.cache_clear()
        return result

    # Active, still moving, and already owned by the queue. An exhausted
    # move, a null pointer and the extra E gate remain possible.
    assert [axes.op(ins, p) for p in (0x314bc, 0x314c0, 0x31502, 0x31506)] == [
        ("lds", "r24, 0x06ad"), ("cpi", "r24, 0x02"),
        ("lds", "r24, 0x078b"), ("cpi", "r24, 0x01")]
    for p, op, dest in ((0x314c2, "brne", 0x31502), (0x31508, "brne", 0x314c4),
                        (0x314ea, "rjmp", 0x31486), (0x314a6, "brne", 0x314bc)):
        assert ins[p][1] == op and irq["target"](ins[p][2]) == dest
    assert axes.op(ins, 0x314a4) == ("andi", "r24, 0xf0")
    assert axes.op(ins, 0x314a8) == ("sei", "")
    kept = {0x314c2: 0x31502, 0x31508: 0x3150a}
    empty = price({0x314a6: 0x314a8})
    own, all_paths = price(kept), price({})
    assert empty == {0x30efa: 310, 0xec12: 237, 0xe7ba: 183}
    assert own == empty | {0x2d216: 349}
    assert all_paths == own | {0x31486: 375}
    assert [price({p: v}) for p, v in kept.items()] == [all_paths, own | {0x31486: 369}]
    print("TX_OWNER_FOURTH", {hex(k): v for k, v in all_paths.items()}, flush=True)
    return tuple(map(max, (empty.values(), own.values(), all_paths.values())))


def qualify(clocks, grants, residual, null, heating, results, times, tables, rows, prices,
            lower, curves, possible, active, returns, endings, gap, pending):
    slots, (regular, exits) = times
    _, _, recent = heating
    assert clocks == (310, 349, 375) and regular[3] == clocks[-1]
    assert set(residual) == {(0xe7f6, 0xe438), (0xe802, 0xe438)}
    assert gap == 13 and min(exits) == 4 and len(regular) == 7
    tail = {p: d for p, (_, d) in slots["clear"].items()}

    def test(t, tx, table):
        # Even if the first fresh invocation returns, it has spent >=4
        # selections. No second fresh invocation can use column four.
        times = (*regular[:3], t, *regular[4:])
        missed = chain.check(residual, rows, prices, table, times, exits, tail, gap, pending,
                             allowed=partial(hand.allowed, tx=tx), first_zero_gap=gap)
        assert all(bits & ~residual[key] == 0 for key, bits in missed.items())
        return missed

    assert test(375, 84, recent) == residual
    assert not test(310, 84, recent)
    for t, tx, maximum in ((349, 84, 482), (349, 74, 492), (375, 84, 456), (375, 74, 466)):
        def synthetic(n):
            return {0xe438: tuple(range(n, n+13, 2))}
        assert not test(t, tx, synthetic(maximum))
        witness = test(t, tx, synthetic(maximum+1))
        assert {k: b.bit_count() for k, b in witness.items()} == {(0xe7f6, 0xe438): 4}
        for key, profiles in grants.items():
            for case in profiles:
                passed = not test(t, tx, case)
                assert passed == (case[0xe438][0] <= maximum)
        print("TX_OWNER", t, tx, maximum, "cases", len(grants)*3, "releaseProof=False", flush=True)
    assert max(r[0xe438][0] for r in grants[0, 1, 0, True]) == 492
    assert max(r[0xe438][0] for (ch, hot, bed, sole), seq in grants.items()
               if sole and not (hot, bed)[ch] for r in seq) == 465
    assert 74+219+492+349+233+2*82 == 1531


def run(root, observer, archive, *, follow=None):
    original_timer, original_rows = hand.moving.timer, hand.heater.rows
    clocks, grants = [], []

    def inspect_timer(g, start, ins, irq):
        data = original_timer(g, start, ins, irq)
        clocks.append(fourth(g, start, ins, irq))
        return data

    def split(*args, **kwargs):
        plain, wrapped, recent, group = original_rows(*args, **kwargs, split=True)
        grants.append(group)
        return plain, wrapped, recent

    def collect(*args):
        bounds, = clocks
        profiles, = grants
        qualify(bounds, profiles, *args)
        if follow is not None:
            follow(*args)

    with patch.object(hand.moving, "timer", inspect_timer), patch.object(hand.heater, "rows", split):
        hand.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
