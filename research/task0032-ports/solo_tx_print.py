"""X44 #2995, nested TX until the first RX gap, including segment handoff.

Same three inputs as solo_tx_chain. All conclusions are conditional.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_adc_wrap as wrap
import solo_tx_chain as chain
import solo_tx_prices as vectors
import solo_tx_sense as sense
import solo_tx_slots as slots

spacing = chain.spacing
PASS = (0, 0, 0, 0)


def foreground(curves, ins, labels, contexts, closed, sites, cost, target, cumulative):
    inputs = (ins, contexts, closed, sites, cost, target, curves)
    sense.rows(*inputs, mode="raw")
    merged = curves | sense.rows(*inputs)
    steady = wrap.foreground(ins, labels, contexts, closed, sites, cost, target, cumulative,
                             extended=True)
    for cap, table in steady.items():
        assert table.keys() == curves.keys()
        for p, row in table.items():
            assert all(x <= y for x, y in zip(row, curves[p], strict=True))
            table[p] = tuple(map(min, zip(row, merged[p], strict=True)))
    assert all(x <= y for p, row in steady[0].items()
               for x, y in zip(row, steady[1][p], strict=True))
    assert tuple(map(max, zip(*steady[1].values(), strict=True))) == (555, 557, 559, 561, 563, 565, 705)
    return merged, steady


def timer(g, start, ins, irq):
    cases = slots.bounds(g, start, ins, irq)
    # A fresh entry passes FIRST too. Once there, the null route cannot
    # reach the second test within the seven selections (solo_tx_slots).
    return cases, chain.fresh.envelope(g, start, ins, irq, zero_wait=True, slot=True)


def qualify(clocks, foregrounds, remaining, zero, rows, prices, lower, curves, possible,
            active, returns, endings, gap, pending):
    cases, fresh = clocks
    merged, steady = foregrounds
    assert len(rows)*len(curves) == 224894415 and gap == 13
    assert fresh[0] == zero[0] and fresh[1] | {3: 615} == zero[1]
    assert chain.counts(remaining) == (1087, 156, 655, 90)

    def combine(*names):
        out = {}
        for name in names:
            for p, (_, paths) in cases[name].items():
                assert p not in out
                assert all(t <= endings[p][j] for j, t in paths.items())
                out[p] = paths
        return endings | out

    def test(name, pairs, table, times, expected, *, entry=fresh, **options):
        verify = partial(vectors.allowed, **options)
        result = chain.check(pairs, rows, prices, table, *entry, times, gap, pending, allowed=verify)
        counts = chain.counts(result)
        print("TX_PRINT", name, counts, "releaseProof=False", flush=True)
        assert counts == expected
        if isinstance(pairs, dict):
            assert all(bits & ~pairs[key] == 0 for key, bits in result.items())
        return result

    # Every refinement below is a subset of its parent. Already covered
    # pairs retain their proof. No assumptions about frequency or reach.
    priced = test("vectors", remaining, curves, endings, (1053, 149, 642, 89), entry=zero)
    initial = combine("base")
    linked = test("slot", priced, curves, initial, (890, 140, 581, 80))
    broad = test("sense", linked, merged, initial, (868, 118, 575, 74))
    assert len({q for p, q in broad}) == 191
    warm = test("steady", broad, steady[1], initial, (659, 118, 409, 74))
    ready = test("ready", warm, steady[1], combine("unblocked", "after_warmup"), (280, 59, 177, 39))
    z = test("no_z_retry", ready, steady[1], combine("no_z_retry", "after_warmup"), (228, 43, 162, 36))
    moved = test("no_retry", z, steady[1], combine("no_retry", "after_warmup"), (188, 39, 136, 32))

    def boundary(mode="populated", end="settled"):
        return combine("no_retry", "enabled", mode, end)

    full = boundary()
    settled = test("settled", moved, steady[1], boundary("after_warmup"), (23, 0, 18, 0))
    pop = test("populated", settled, steady[1], full, (12, 0, 9, 0))
    assert {q for p, q in pop} == {0x9fe0, 0xe436, 0xe438, 0xf08c, 0x2b4f8}
    for (p, q), bits in pop.items():
        print("TX_PRINT_PAIR", hex(p), hex(q), bits.bit_count(), flush=True)
    no_sync = test("no_sync", pop, steady[0], full, (3, 0, 0, 0))
    assert {p for p, q in no_sync} == {0xe7f6}
    test("no_sync_no_marker", no_sync, steady[0], full, PASS, tx=74)
    test("no_sync_no_wait", no_sync, steady[0], boundary(end="no_wait"), PASS)
    test("later_A", pop, steady[1], full, PASS, earliest=1125)
    test("earlier_A", pop, steady[1], full, (1, 0, 0, 0), earliest=1124)

    short = boundary(end="short_no_wait")
    rest = test("short_no_wait", pop, steady[1], short, (3, 0, 3, 0))
    assert set(rest) == {(0x28454, 0xe436), (0x28454, 0xe438), (0x2ca4e, 0xe438)}
    test("short_joined", rest, steady[1], boundary("joined", "short_no_wait"), PASS)
    test("short_later_A", rest, steady[1], short, PASS, earliest=1098)
    assert chain.check(rest, rows, prices, steady[1], *fresh, short, gap, pending,
                       allowed=partial(vectors.allowed, earliest=1097))
    return broad, warm, pop, rest


def run(root, observer, archive, *, follow=None):
    old_timer, old_fg = spacing.endings, spacing.fg.foreground
    clocks, foregrounds = [], []

    def inspect_timer(g, start, ins, irq, lower):
        data = old_timer(g, start, ins, irq, lower)
        clocks.append(timer(g, start, ins, irq))
        return data

    def inspect_fg(*args):
        data = old_fg(*args)
        foregrounds.append(foreground(data[0], *args))
        return data

    def collect(remaining, zero, *args):
        vectors.linked(archive)
        times, = clocks
        tables, = foregrounds
        results = qualify(times, tables, remaining, zero, *args)
        if follow is not None:
            follow(results, times, tables, *args)

    with patch.object(spacing, "endings", inspect_timer), patch.object(spacing.fg, "foreground", inspect_fg):
        chain.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
