"""X44 #2995, join four N238 replays to the linked TX qualification.

Inputs as for solo_tx_prefix plus an independent solo_endpoint_binary
trace and the folder created by solo_tx_arrivals. Assertions required.
"""
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from pathlib import Path
import sys

import solo_endpoint_pause_check as pauses
import solo_tx_prefix as pref


def check_timer(d, trace):
    rows = d["rows"]["17"]
    reads = [t for _, t, _ in d["reads"]]
    depth = [t for t, *_ in d["depths"]]
    assert len(rows) == {0: 18906, 200: 18906, 275: 18909, 500: 19977}[d["ms"]]
    assert {mask for _, mask in d["leaseMask"]} == {0, 2}
    assert [n for _, n in trace["syncs"]] == [22]*8
    b = d["rows"]["22"]
    starts = [s for _, s, *_ in b]
    for t, _ in trace["syncs"]:
        _, begin, *_, end = b[bisect_right(starts, t)-1]
        assert begin < t < end
    for j, (row, entry, program) in enumerate(zip(
            rows, trace["entries"], trace["programmed"], strict=True)):
        due, start, end = row
        when, pc, wait, count, ptr, flags, n = entry
        which, tick, site, elapsed, want, first, z, target = program
        assert when == start and j == which and start < tick < end and not flags
        assert n == bisect_left(reads, start)
        if j:  # First enable can admit an already sticky flag.
            assert tick-elapsed == due
        if start >= d["commands"][7]:
            k = bisect_left(depth, start)
            assert count == (d["depths"][k-1][2] if k else 0)
        assert site in (0xe83c, 0xe8fa)
        long = site == 0xe83c
        assert end-tick == (113 if long else 92)
        # Observer timestamp precedes the two-cycle LDS. The linked
        # model samples the low byte in its second clock.
        sampled = elapsed+1
        top = max(first if long else want, sampled+(128 if long else 160))
        assert top < 65536
        if j+1 < len(rows):
            assert rows[j+1][0] == tick-elapsed+top+1
        if not long:
            assert not wait and want < 3000
    return [t for _, t, _ in rows]


def motor(d):
    # The acknowledged M400 packet is not the physical end. Use the
    # next dispatch and both edges of the last pulse as independent cuts.
    pulses = d["extruder"]
    timers = d["rows"]["21"]
    retires = d["depths"][-1]
    command = d["commands"][264]
    assert retires[1:] == [1, 0, 0x28484]
    last = max(t for t, axis, _, rise, *_ in d["pulses"] if axis == 0 and rise)
    assert retires[0] == last+611
    assert [s for t, s, high, _ in pulses if t > last and high] == [-1, -1]
    assert all(t > retires[0] for t, *_ in pulses[-4:])
    assert pulses[-1][2:] == [False, 264] and pulses[-1][0]-pulses[-2][0] == 31
    assert d["commands"][263] < last and pulses[-1][0] < timers[-1][-1] < command
    assert d["acknowledgements"][256][0] == 271 and d["acknowledgements"][256][1] < last
    rises = [t for t, _, high, _ in pulses if high]
    assert len(rises) == len(pulses)//2
    # Closely spaced COMPA selections must not be conflated with pulses.
    tx = [t for t, *_ in d["nested"]]
    close = 0
    for (_, a, ae), (_, b, be) in zip(timers, timers[1:]):
        if b-a < 2470:
            close += 1
            assert ae-a == 145 and be-b == 231
            assert bisect_left(rises, a) == bisect_left(rises, ae)
            assert bisect_left(rises, be) == bisect_left(rises, b)+1
            assert bisect_right(tx, a) == bisect_right(tx, a-2531)
    result = (len(rises), min(y-x for x, y in zip(rises, rises[1:])), close,
              pulses[-1][0]-last, command-pulses[-1][0], command-timers[-1][-1])
    assert result == {0: (910, 2553, 7, 3547, 17913, 15353),
                      200: (910, 2555, 7, 3548, 20566, 18006),
                      275: (936, 2559, 10, 3608, 20549, 17959),
                      500: (926, 2557, 7, 3579, 20494, 17933)}[d["ms"]]
    return result


def events(d, trace):
    starts = check_timer(d, trace)
    ends = [t for t, _, _ in d["reads"]]
    stops = {start: end for _, start, end in d["rows"]["26"]}
    long = []
    for row, visit in zip(d["nested"], trace["visits"], strict=True):
        t, pc, o, b, a = row
        start, j, i, flags, tim0, tim1 = visit
        assert t == start and j == bisect_right(starts, start)-1
        assert i == bisect_left(ends, t) and not flags and not tim1
        assert tim0 == (5 if a is None else 7) and stops[t]-t in (61, 74)
        _, fg, wait, count, ptr, *_ = trace["entries"][j]
        if pc in (0xe7f6, 0xe802):
            _, sample, site, elapsed, request, first, z, target = trace["programmed"][j]
            _, _, end = d["rows"]["17"][j]
            assert site == 0xe83c and count == 40 and ptr and not wait
            assert z == target and request == first < 0xff00 and request >= elapsed+1+636
            assert not trace["entries"][j+1][2]
            long.append((t, pc, fg, request, elapsed+1, d["rows"]["17"][j+1][0]-end))
        first = max(t+1, ends[i-1]+640 if i else 0)
        credit = 0
        if 68 <= i < 68+22*256:
            n, pos = divmod(i-68, 22)
            grant = (d["acknowledgements"][n-5][1]+1280+pos*640 if n >= 5
                     else d["packets"][0][1]+640*(i-67))
            credit = max(0, stops[t]-max(first, grant)+1)
            if credit:
                assert n < 5 or d["acknowledgements"][n-5][1] < t
        hit = i < len(ends) and ends[i] <= stops[t]
        yield t, (pc, fg, o-t, b-t, None if a is None else a-t, i, count, ptr, wait,
                  max(0, stops[t]-first+1), credit, hit)
    assert long == [(125505730, 0xe802, 0x8b6a, 4878, 1814, 2953),
                    (140057618, 0xe802, 0xf162, 3434, 1481, 1842)]


def check(binary, folder, result, residual, null, heating, results, times, tables, rows,
          prices, lower, curves, possible, *args):
    reference = json.loads(binary.read_bytes())
    pauses.print_check.check(reference, "binary")
    assert (folder/"stop0.json").read_bytes() == (folder/"replay.json").read_bytes()
    wide = result[0]
    assert len(wide) == 845 and wide.keys() <= results[0].keys()
    txs, fgs = map(set, zip(*wide))
    assert len(txs) == 15 and len(fgs) == 191
    unique = {}
    for ms, visits in zip((0, 200, 275, 500), (69, 71, 76, 76), strict=True):
        d = json.loads((folder/f"stop{ms}.json").read_bytes())
        side = json.loads((folder/f"arrivals{ms}.json").read_bytes())
        report = pauses.inspect(d, ms, reference)
        assert sum(p in fgs for t, p, *_ in side["entries"]) == visits
        assert not any(p == 0xe438 for t, p, *_ in side["entries"])
        for t, row in events(d, side):
            assert unique.setdefault(t, row) == row
        print("TX_REPLAY", ms, report["nested"], visits, motor(d), flush=True)

    assert len(unique) == 1128 and len({row[:2] for row in unique.values()}) == 1016
    maybe, credits, hits = [], {}, []
    for t, (pc, fg, o, b, a, i, count, ptr, wait, n, credit, hit) in sorted(unique.items()):
        assert pc in rows and fg in curves and fg not in fgs and (pc, fg) not in wide
        if pc in lower and lower[pc]+possible[0].get(fg, 8) <= 7:
            maybe.append((t, pc, fg, lower[pc], possible[1][fg], i, count, credit, hit))
        if credit:
            assert count and ptr and not wait
            credits[t] = (pc, fg, o, b, a, i, credit)
        if hit:
            hits.append((t, i))
    assert maybe == [(125804914, 0x2d216, 0x1e698, 0, 6, 1212, 40, 0, False)]
    assert sum(v[0] in lower for v in unique.values()) == 377
    assert sum(v[0] in txs for v in unique.values()) == 127
    assert sum(v[-3] for v in unique.values()) == 80450 and len(credits) == 14
    assert hits == [(114672122, 56), (148055897, 5027), (148056537, 5028)]
    by_byte = Counter()
    for pc, fg, o, b, a, i, credit in credits.values():
        by_byte[i] += credit
    assert by_byte == {4974: 862, 5027: 73, 5028: 73}
    assert sum(min(b, o) < 1532 for _, _, o, b, *_ in credits.values()) == 5
    print("TX_ARRIVALS_CHECK", len(unique), 377, len(credits), sum(by_byte.values()),
          "releaseProof=False", flush=True)
    return credits


def run(root, observer, archive, binary, folder):
    pref.run(root, observer, archive, follow=lambda *args: check(binary, folder, *args))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
