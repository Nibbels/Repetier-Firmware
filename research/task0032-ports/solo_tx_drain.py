"""X44 #2995, first RX sequence through the stationary last planar G1.

Same three inputs as solo_tx_prefix. Also proves the eleven waiting
foreground sites with a possible E restart after retiring the final entry.
"""
from functools import cache
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_tx_drain_phase as timing
import solo_tx_inside as inside
import solo_tx_last as last
import solo_tx_prefix as pref
import solo_tx_wait as wait

retire, idle, chain = last.retire, wait.idle, pref.chain
PHASES = chain.region(1486)


def timer(g, start, ins, irq):
    """The first fresh interrupt now has an empty queue, not a successor."""
    from pwm_sample_state import edge_cycles
    inside.first_service(g, start, ins, irq)
    _, offsets = inside.axes.rearm.corridor(g, start, ins, irq)
    old = last.bounds(g, start, ins, irq)
    stationary = last.stationary(g, start, ins, irq)
    early = retire.node(stationary, 0x2c976)
    pcs = {u[0] for u in nx.descendants(stationary, early) | {early}}
    indirect = {p for p in pcs if ins[p][1] in ("st", "std", "xch", "lac", "las", "lat")}
    assert indirect == {0x2c97a, 0x28470, *range(0x16b32, 0x16b3a, 2), 0x16b3c}
    assert idle.stores(ins, pcs-indirect) == {0x28472, 0x28476, 0x28480}
    assert old[1].keys().isdisjoint(offsets)
    # A queue entry, its task byte and the scheduling object do not
    # alias the extruder. No stores by a new timer before its first gates.
    assert idle.idle(g, ins, irq) == (662, 676)
    gates = idle.IDLE
    view = nx.subgraph_view(g, filter_edge=lambda u, v: gates.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    mask = irq["admission_blocked_states"](g, ins)

    def cost(u, v):
        return edge_cycles(ins, irq["cost"], irq["target"], u, v)

    zero, skip = (retire.fresh(h, start, ins, irq, mask, cost, skip=s) for s in (False, True))
    assert zero == (172, 173, 174, 239, 240, 861, 862)
    assert skip == (162, 163, 164, 182, 183, 184, 185)
    return old, offsets, zero, skip


def qualify(model, waiting, rows, prices, lower, curves, possible, tables, pending, heating):
    (sites, prefixes, ends), offsets, zero, skip = model
    assert len(sites) == 527 and len(prefixes) == 7 and sites <= rows.keys()
    assert pending == retire.PENDING and prices == (739, 850, 808, 808)
    # For 520 sites the stationary return history has >=7 openings.
    # An upper bound from the larger family remains valid even when it
    # includes more expensive alternatives not on the final G1 path.
    common = inside.FULL
    for p in sites-prefixes.keys():
        common &= inside.cover(rows[p], offsets.get(p, 0), prices)
    assert common == PHASES and common.bit_count() == 10380
    assert prefixes.keys() <= lower.keys()
    assert len(curves) == 84515 and all(w.keys() == possible[1].keys() for w in waiting)

    @cache
    def series(p, fg):
        # The foreground is resumed at least once before entering a
        # fresh timer. It cannot return again within these five choices.
        j = len(prefixes[p])
        candidates = []
        for (marked, wait), old in ends.items():
            fresh = (skip if marked else pending) if wait else zero
            assert list(old[p]) == [j]
            t = old[p][j]
            suffix = []
            for n in range(1, 6-j):
                own = max(fg[n-1], max(fg[i]+fresh[n-i-1] for i in range(n)))
                suffix.append(t+own)
            candidates.append(prefixes[p][:5]+tuple(suffix))
        return tuple(map(max, zip(*candidates, strict=True)))

    def times(seq, tx, count):
        # Before B or O can be selected, at most 'count' E services
        # delay RX. The pair branch also covers any prefix of this pair.
        a = (233, 170+202)[count-1]
        return tuple(tx+seq[n+count]+a+n*82 for n in range(3))

    def limit(t, first_flag):
        return (all(x+33 < (n+2)*640 for n, x in enumerate(t))
                and max(t) < first_flag and t[-1]+82 < 3*640)

    for count, table in enumerate(waiting, 1):
        outcomes = [times(series(p, row), 84, count) for p in prefixes for row in table.values()]
        assert len(outcomes) == 77 and all(limit(t, 1486) for t in outcomes)
        high = tuple(map(max, zip(*outcomes, strict=True)))
        assert high == ((1127, 1211, 1311) if count == 1 else (1245, 1345, 1432))
        if count == 2:
            assert times(series(0x2ca4e, table[0x9fe0]), 84, 2)[0] == 1245
            assert not limit((1247, *high[1:]), 1486)
        print("TX_DRAIN_WAIT", count, len(outcomes), high, "releaseProof=False", flush=True)

    # Without the wait call there is no foreground E restart. Use the
    # original warm foreground, including empty-queue paths at 0x9fe0.
    # Do not import the occupied-queue shortcut from solo_tx_heater.
    _, steady = tables

    def other(cap, tx, first, expected):
        grouping = {}
        for fg, row in steady[cap].items():
            if fg not in possible[1]:
                grouping.setdefault(tuple(row[:5]), []).append(fg)
        assert sum(map(len, grouping.values())) == 84515-11
        missed = {(p, fg) for p in prefixes for seq, group in grouping.items()
                  if not limit(times(series(p, seq), tx, 1), first) for fg in group}
        assert len(missed) == expected
        print("TX_DRAIN_OTHER", cap, tx, first, len(missed), "releaseProof=False", flush=True)
        return missed

    wide = other(1, 84, 1486, 14)
    subset = other(1, 84, 1532, 5)
    no_sync = other(0, 84, 1486, 2)
    assert no_sync < subset < wide
    assert no_sync == {(0x2ca4e, 0xf08c), (0x2ca4e, 0x2b4f8)}
    assert subset-no_sync == {(0x28454, 0xe436), (0x28454, 0xe438), (0x2ca4e, 0xe438)}
    assert not other(0, 74, 1486, 0)

    # The other foreground entries cannot arm E within seven openings.
    # Allow a Timer3 sync. For just the two heater addresses apply the
    # ADC publication proof, keeping the possibly empty queue everywhere.
    heated = steady[1] | {p: heating[2][p] for p in (0xe436, 0xe438)}
    for u in (0xe436, 0xe438):
        assert all(x <= y for x, y in zip(heated[u], steady[1][u], strict=True))

    def histories(p, u):
        j = len(prefixes[p])
        for (marked, wait), old in ends.items():
            fresh = (skip if marked else pending) if wait else zero
            # One possible new Timer1. Even the shortest first interval
            # is allowed by the "pending" arm of walks, at every index.
            for seq in chain.maximal(chain.walks(heated[u], fresh, {}, fresh, 13)):
                yield prefixes[p]+tuple(old[p][j]+x for x in seq[:7-j])

    @cache
    def residual(first, tx, earliest):
        failed = {}
        for pair in wide:
            bad = 0
            for seq in histories(*pair):
                assert len(seq) == 7
                good = inside.cover(seq, 0, prices, tx=tx, earliest=earliest)
                bad |= chain.region(first) & ~good
            if bad:
                failed[pair] = bad
        return failed

    for first, tx, earliest, control in ((1486, 84, 1125, 80), (1486, 74, 1115, 40),
                                         (1532, 84, 1084, 10196), (1532, 74, 1074, 10196)):
        assert not residual(first, tx, earliest)
        previous = residual(first, tx, earliest-1)
        assert {k: v.bit_count() for k, v in previous.items()} == {(0x28454, 0xe438): control}
        timing.qualify(chain.region(first), tx, lambda n: residual(first, tx, n))
        print("TX_DRAIN_DELAY", first, tx, earliest, control, "releaseProof=False", flush=True)
    return offsets


def run(root, observer, archive, *, follow=None):
    timing.clock(observer)
    moving = pref.capacity.handoff.moving
    old_timer = moving.timer
    old_foreground = moving.foreground
    models, waits = [], []

    def inspect_timer(g, start, ins, irq):
        data = old_timer(g, start, ins, irq)
        models.append(timer(g, start, ins, irq))
        return data

    def inspect_fg(curves, *args):
        data = old_foreground(curves, *args)
        waits.append(wait.foreground(*args))
        return data

    def collect(result, residual, null, heating, results, times, tables, rows, prices,
                lower, curves, possible, active, returns, endings, gap, pending):
        model, = models
        waiting, = waits
        offsets = qualify(model, waiting, rows, prices, lower, curves, possible, tables, pending, heating)
        if follow is not None:
            follow(offsets, result, residual, null, heating, results, times, tables, rows, prices,
                   lower, curves, possible, active, returns, endings, gap, pending)

    with patch.object(moving, "timer", inspect_timer), patch.object(moving, "foreground", inspect_fg):
        pref.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
