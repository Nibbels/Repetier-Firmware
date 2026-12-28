"""X44 #2995, nested RX during a populated retirement or settled timer tail.

Rebuild the preceding solo_tx_print results with its three arguments.
"""
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_heater as heater
import solo_tx_null as retire
import solo_tx_print as moving

chain, grid = moving.chain, moving.chain.grid
allowed = moving.vectors.allowed


def qualify(null, heating, results, times, tables, rows, prices, lower, curves, possible,
            active, returns, endings, gap, pending):
    _, _, populated, short = results
    slots, (regular, exits) = times
    _, steady = tables
    zero, durations = null
    plain, wrapped, recent = heating
    assert gap == 13 and pending == retire.PENDING
    assert len(populated) == 12 and len(short) == 3
    assert set(short) == {pair for pair in populated if pair[0] in durations}
    assert prices == (739, 850, 808, 808)
    for p in recent:
        assert all(a <= b <= d <= e for a, b, d, e in zip(
            plain[p], recent[p], wrapped[p], steady[1][p], strict=True))

    def test(name, pairs, table, entry, early, costs, *, first_zero_gap=None):
        missed = chain.check(pairs, rows, prices, steady[1] | table, *entry, costs, gap, early,
                             allowed=allowed, first_zero_gap=first_zero_gap)
        assert all(bits & ~populated[key] == 0 for key, bits in missed.items())
        print("TX_HANDOFF", name, chain.counts(missed), "releaseProof=False", flush=True)
        return missed

    def handoff(n):
        answer = {}
        for pc, prices_at_pc in durations.items():
            j, = slots["populated"][pc][1]
            assert prices_at_pc[n] <= slots["populated"][pc][1][j]
            answer[pc] = {j: prices_at_pc[n]}
        return answer

    # Both subsequent entry classes guarantee seven selections before
    # their own RETI. Even immediate entry is charged in both alternatives.
    assert not test("clear", short, wrapped, (zero, {}), zero, handoff(0))
    sticky = test("pending", short, wrapped, (pending, {}), pending, handoff(1))
    assert set(sticky) == {(0x28454, 0xe438), (0x2ca4e, 0xe438)}
    assert not test("pending_recent", short, recent, (pending, {}), pending, handoff(1))

    # For settled longer periods keep the 13-clock rule for all later
    # entries. Only the first new Timer1 has a known zero remainder.
    rest = populated.keys() - short.keys()
    tail = {p: d for p, (_, d) in slots["clear"].items()}
    assert {p for p, q in rest} == {0xe7f4, 0xe7f6, 0xe802, 0xe8f6}
    assert all(t <= slots["settled"][p][1][j] for p in tail for j, t in tail[p].items())

    def longer(name, table, minimum):
        return test(name, rest, table, (regular, exits), pending, tail, first_zero_gap=minimum)

    assert not longer("no_sync", plain, gap)
    residual = longer("long", recent, gap)
    assert {k: b.bit_count() for k, b in residual.items()} == {
        (0xe7f6, 0xe438): 256, (0xe802, 0xe438): 232}
    assert residual == longer("long_520", recent, 520)
    union = 0
    for (p, q), bits in residual.items():
        union |= bits
        print("TX_HANDOFF_PAIR", hex(p), hex(q), bits.bit_count(), flush=True)
    assert chain.COMMON ^ union == chain.region(1596)
    assert (chain.COMMON ^ union).bit_count() == 9940
    assert 636-115 == 521  # From the linked TCNT1-to-RETI bound.
    assert not longer("long_521", recent, 521)
    print("TX_HANDOFF_PHASES", 9940, 10196, "releaseProof=False", flush=True)
    return residual


def run(root, observer, archive, *, follow=None):
    original_timer, original_fg, original_b = moving.timer, moving.foreground, grid.pwm
    null, publication, heating = [], [], []

    def inspect_timer(g, start, ins, irq):
        data = original_timer(g, start, ins, irq)
        null.append(retire.bounds(g, start, ins, irq))
        return data

    def inspect_b(*args):
        original_b(*args)
        publication.append(heater.publication(*args))

    def inspect_fg(curves, ins, labels, *args):
        proof, = publication
        data = original_fg(curves, ins, labels, *args)
        heating.append(heater.rows(ins, *args, warm=proof))
        return data

    def collect(*args):
        bounds, = null
        profiles, = heating
        residual = qualify(bounds, profiles, *args)
        if follow is not None:
            follow(residual, bounds, profiles, *args)

    with patch.object(moving, "timer", inspect_timer), patch.object(moving, "foreground", inspect_fg), \
            patch.object(grid, "pwm", inspect_b):
        moving.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
