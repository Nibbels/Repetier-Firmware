"""X44 #2995, preserve one Timer1 dispatch history through the first RX gap.

Same three inputs as solo_tx_spacing. Recheck all formerly uncovered
pairs in the 10,196-phase region. No assumption that the foreground
actually visits each paired address during printing.
"""
from functools import cache
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_sites as sites

spacing = sites.spacing
fresh, grid, phase = spacing.fresh, spacing.fresh.grid, spacing.fresh.phase


def region(k):
    return phase.FULL ^ (phase.visible(2, k-1) | phase.visible(4, k-1))


COMMON, QUIET = region(1532), region(2531)


def walks(row, active, returns, pending, gap, *, first_zero_gap=None):
    """Bound each possible prefix with a single foreground/T1 event order."""
    def follow(index, ticks, events, foreground_selection):
        left = 7-len(events)
        if not left:
            yield events
            return
        assert index < 7
        # A foreground selection, or the next entry into Timer1, consumes
        # at most one more open foreground instruction plus adjacent masks.
        base = ticks + row[index]
        yield from follow(index+1, ticks, events+(base,), True)
        # With positive remaining wait the new T1 cannot retire before
        # the seventh opening. Admit this path even without a minimum gap.
        # A zero remainder may be established just for the first new
        # invocation. Each later invocation keeps the general alternatives.
        known_zero = first_zero_gap is not None and not ticks
        if not known_zero:
            yield events + tuple(base+x for x in pending[:left])
        # Without an intervening foreground selection, at least 'gap'
        # clocks must have elapsed in the foreground since the last RETI.
        # The cumulative bound includes even earlier foreground work.
        minimum = first_zero_gap if known_zero else gap
        if foreground_selection or row[index] >= minimum:
            yield events + tuple(base+x for x in active[:left])
            for j, t in returns.items():
                if j < left:
                    prefix = events + tuple(base+x for x in active[:j])
                    yield from follow(index+1, ticks+t, prefix, False)
    yield from follow(0, 0, (), False)


def maximal(profiles):
    """Later times only admit more competing services and longer backlogs."""
    def below(a, b):
        return all(x <= y for x, y in zip(a, b, strict=True))
    kept = []
    for seq in profiles:
        if not any(below(seq, old) for old in kept):
            kept = [old for old in kept if not below(old, seq)]
            kept.append(seq)
    return kept


def check(pairs, rows, prices, curves, active, returns, endings, gap, pending,
          *, allowed=grid.allowed, first_zero_gap=None, prefixes=None):
    """Only paths through old RETI can change the previous positive result."""
    parts = grid.geometry()

    @cache
    def cover(seq):
        return sum(region & allowed(seq, price)
                   for region, price in zip(parts, prices, strict=True))

    @cache
    def suffix(row):
        return maximal(walks(row, active, returns, pending, gap, first_zero_gap=first_zero_gap))

    missing = {}
    for pc, p in sorted(pairs):
        # If the old T1 stays active through the last selection its
        # original bound already passed, including every relevant phase.
        assert cover(rows[pc]) & COMMON == COMMON
        good = COMMON
        for j, t in endings[pc].items():
            # The first j selections cost at most the old prefix, and
            # also at most t minus the five clocks of the final RETI.
            # A path returning after j selections must have made all j
            # inside the old Timer1. Never use these shorter prefixes for
            # a path which has already returned to the foreground.
            inside = rows[pc] if prefixes is None else prefixes.get(pc, rows[pc])
            start = tuple(min(x, y, t-5) for x, y in zip(rows[pc][:j], inside[:j], strict=True))
            assert len(start) == j and all(start) and start == tuple(sorted(start))
            for seq in suffix(tuple(curves[p])):
                times = start + tuple(t+x for x in seq[:7-j])
                good &= cover(times)
                if not good:
                    break
        if good != COMMON:
            missing[pc, p] = COMMON ^ good
    return missing


def counts(missing):
    dms = {pair for pair in missing if 0x9034 <= pair[1] < 0x9034+0xdbe}
    quiet = {pair for pair, bits in missing.items() if bits & QUIET}
    return len(missing), len(dms), len(quiet), len(quiet & dms)


def compare(zero, pairs, rows, prices, lower, curves, possible, active, returns, endings, gap, pending):
    assert len(pairs) == 1626 and {pc for pc, p in pairs} <= lower.keys()
    prior = check(pairs, rows, prices, curves, active, returns, endings, gap, pending)
    assert counts(prior) == (1171, 157, 655, 90)
    split = check(prior, rows, prices, curves, *zero, endings, gap, pending)
    assert counts(split) == (1087, 156, 655, 90)
    assert all(bits & ~prior[pair] == 0 for pair, bits in split.items())
    print("TX_CHAIN", counts(prior), counts(split), "releaseProof=False", flush=True)
    return split


def run(root, observer, archive, *, follow=None):
    original = spacing.pending_entry
    tables = []
    def classify(g, start, ins, irq):
        pending = original(g, start, ins, irq)
        tables.append(fresh.envelope(g, start, ins, irq, zero_wait=True))
        return pending
    def collect(pairs, *args):
        zero, = tables
        remaining = compare(zero, pairs, *args)
        if follow is not None:
            follow(remaining, zero, *args)
    with patch.object(spacing, "pending_entry", classify):
        sites.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
