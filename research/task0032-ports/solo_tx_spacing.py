"""X44 #2995, repeated regular Timer1 entries after the old TX host returns.

After solo_tx_fresh, same three arguments. Tie the optional 13-clock
minimum to both final TOP commits, conditional on no old match or wrap.
"""
from functools import cache
from pathlib import Path
import sys

import networkx as nx

import solo_tx_fresh as fresh

axes, fg = fresh.axes, fresh.fg
slots, queue = axes.slots, axes.queue


def tail(h, origins, ins, irq):
    # solo_tx_phase runs the exact linked tail audit (115 including RETI).
    # Verify both unsigned max operations and the two register pairs.
    commits = set()
    for pc, low, source in ((0xe83c, 0x80, 18), (0xe8fa, 0x60, 12)):
        assert [axes.op(ins, pc+i) for i in (0, 4, 8, 10, 12, 14)] == [
            ("lds", "r24, 0x0084"), ("lds", "r25, 0x0085"),
            ("subi", f"r24, 0x{low:02x}"), ("sbci", "r25, 0xff"),
            ("cp", f"r24, r{source}"), ("cpc", f"r25, r{source+1}")]
        assert ins[pc+16][1] == "brcc" and irq["target"](ins[pc+16][2]) == pc+20
        assert [axes.op(ins, pc+i) for i in (18, 20, 24)] == [
            ("movw", f"r24, r{source}"), ("sts", "0x0089, r25"), ("sts", "0x0088, r24")]
        for i in (4, 8, 10, 12, 14, 16, 18, 20, 24):
            pred = {v[0] for u in h if u[0] == pc+i for v in h.pred[u]}
            assert pred == {pc+j for j in ({4:[0], 8:[4], 20:[16,18], 24:[20]}.get(i, [i-2]))}
        commits.add(pc+24)
    assert commits == {0xe854, 0xe912}
    # The old interrupted path may start with a wider entry class. Only
    # suffixes actually reaching a normal rearm are eligible for spacing.
    skip = [u for u in h if u[0] in commits]
    entry, = (u for u in h if u[0] == 0xe7a0)
    assert origins <= nx.descendants(h, entry) | {entry}
    without = nx.restricted_view(h, skip, [])
    assert not any(ins[u[0]][1] == "reti" for u in nx.descendants(without, entry))
    assert origins <= nx.descendants(without, entry) | {entry}
    return 128 - 115


def endings(g, start, ins, irq, lower):
    """Own time through old RETI for every possible number of prior openings."""
    from pwm_sample_state import edge_cycles
    allowed = axes.adc.MOVING
    view = nx.subgraph_view(g, filter_edge=lambda u, v: allowed.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    origins = {u for u in h if u[-1] and u[0] in lower and
               any(ins[v[0]][1] != "sei" for v in h.pred[u])}
    gap = tail(h, origins, ins, irq)
    mask = irq["admission_blocked_states"](g, ins)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(mask)))))
    entries, forced = queue.edges.implications(g, ins, irq, reverse)
    queue.extend(allowed, g, ins, irq, reverse, entries, forced, retire=True)
    result = {p: {} for p in lower}

    def collect(graph, pcs, choices):
        @cache
        def walk(u, remaining, mark):
            if not graph[u]:
                assert ins[u[0]][1] == "reti"
                return {0: 5}
            if u in entries:
                mark = forced[u]
            values = {}
            for v in graph[u]:
                if choices.get(u[0], v[0]) != v[0]:
                    continue
                if mark and mark[0] == u[0] and mark[1] != v[0]:
                    continue
                j = int(v not in mask)
                if j > remaining:
                    continue
                c = edge_cycles(ins, irq["cost"], irq["target"], u, v)
                m = mark if mark == forced.get(v) else None
                for k, ticks in walk(v, remaining-j, m).items():
                    values[k+j] = max(values.get(k+j, 0), ticks+c)
            return values
        for u in origins:
            if u[0] in pcs and u in graph:
                out = result[u[0]]
                for j, t in walk(u, 6, None).items():
                    out[j] = max(t, out.get(j, 0))
        walk.cache_clear()

    # Each implication below has just been checked by the nested proofs.
    first, second = {0xe7a6, 0xe7a8}, {0xec24, 0xec26}
    split = {0x2d216}
    collect(h, set(lower)-first-second-split, {})
    collect(h, second, {0x313d8: 0x313dc})
    retry = {u for u in h if u[0] in slots.z.RETRY}
    again = slots.z.through_retry(h, retry)
    test, = (u for u in again if u[0] == slots.z.TEST)
    assert {v[0] for v in again[test]} == {0x30f90, 0x30fc0}
    collect(again, first | split, {slots.z.TEST: 0x30f90})
    h.remove_nodes_from(retry)
    collect(h, split, {})
    for path in (slots.X, slots.Y, slots.Z, slots.E, slots.PURE, slots.READY):
        collect(h, first, path)
    assert {p: min(v) for p, v in result.items()} == lower
    return result, gap


def profile(row, active, returns, delay):
    """Admit any number of fresh Timer1 entries before the target selection."""
    def walk(remaining, ticks, completed):
        for k in range(remaining+1):
            # k selections in the final, still active T1 (zero if absent).
            # Other selections outside the completed calls are in foreground.
            f = remaining-k
            entrants = completed + int(k != 0)
            assert 1 <= f+entrants <= 7
            cost = row[f+entrants-1]
            before = f - int(k == 0)
            if delay:
                # A gap without a foreground selection before T1 must be
                # filled entirely by foreground time since the last RETI.
                if before + cost//delay < entrants:
                    continue
                if entrants and row[0] < delay and not before:
                    continue
            yield ticks + cost + (active[k-1] if k else 0)
        for spent, value in returns.items():
            if spent < remaining:
                yield from walk(remaining-spent, ticks+value, completed+1)
    return tuple(max(walk(n, 0, 0)) for n in range(1, 8))


def combine(rows, prices, lower, curves, possible, active, returns, endings, gap):
    assert gap == 13 and len(endings) == len(lower) == 56
    assert endings[0xec26] == {0: 649} and endings[0x2d216] == {0: 393}
    assert endings[0xe7a8] == {0: 441, 1: 568, 2: 570}
    assert endings[0x28454] == {0: 562}
    fast = fg.fresh(fg.FAST)
    for pc, paths in endings.items():
        for j, t in paths.items():
            # Restore the former continuation at this exact return.
            assert all(t+fast[i-j] <= rows[pc][i] for i in range(j, 7)), hex(pc)

    def extend(pc, d, charge):
        # The old estimate still covers all non-returning paths.
        seq = list(rows[pc])
        for j, t in endings[pc].items():
            for i in range(j, 7):
                seq[i] = max(seq[i], t + charge[i-j])
        return tuple(seq)

    previous = None
    expected = {
        0: [254904, 254848, 254770, 86181, 86001, 85952, 85142],
        gap: [1626, 1422, 1245, 1134, 1023, 975, 781],
    }
    for delay in (0, gap):
        by_row = {r: profile(r, active, returns, delay) for r in set(map(tuple, curves.values()))}
        if previous is not None:
            assert all(all(a <= b for a, b in zip(v, previous[k], strict=True)) for k, v in by_row.items())
        previous = by_row
        charges = {p: by_row[tuple(r)] for p, r in curves.items()}
        sites, table = fresh.tally(prices, lower, possible, charges, extend)
        assert [r[2] for r in table] == expected[delay]
        assert len(sites) == 16 and sites[0xec26] == (319 if delay else 84515)
        print("TX_SPACING", delay, len(set(charges.values())),
              [(hex(pc), n) for pc, n in sites.most_common()], flush=True)
        for record in table:
            print("TX_SPACING_JOINT", delay, *record, "releaseProof=False", flush=True)


def run(root, observer, archive):
    cases = []
    def inspect(g, start, ins, irq, rows, offsets, *args):
        variants = list(fresh.retire.refine(g, start, ins, irq, rows, offsets, *args))
        lower = fg.distance(g, start, ins, irq, rows, offsets)
        cases.append((variants[-1][1], fresh.envelope(g, start, ins, irq),
                      endings(g, start, ins, irq, lower)))
        return variants
    def follow(rows, *args):
        (changes, table, old), = cases
        fresh.combine(rows | changes, *args, *table)
        combine(rows | changes, *args, *table, *old)
    fg.run(root, observer, archive, refine=inspect, follow=follow)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
