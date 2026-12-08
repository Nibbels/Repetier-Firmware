"""Task0043: compare endpoint-only, selective and all-join context revocation.

Ideal Timer1 dispatch chronology only. The event mask is generated at the
actual source's ownership/admission branches, never from the completed-slot
oracle. Scope: fixed tool/reference/temperature/Z, ordinary mixed paths.
"""
from bisect import bisect_left
from collections import Counter
from pathlib import Path


# 1: noncontinuous owner/rest/queue, 2: unsupported new segment shape,
# 4: refusal/revocation, 8: any queued-path initialization (including joins).
SELECTIVE = 7
ALL_JOINS = 15
CPU = 16000000


def compare(rows, masks, span):
    assert len(rows) == len(masks) and len(rows) > 1 and span > 0
    assert all(0 <= m <= ALL_JOINS for m in masks)
    assert all(a.end == b.start for a, b in zip(rows, rows[1:]))
    starts = [w.start for w in rows]
    bad, selective, all_joins = [0], [0], [0]
    for w, mask in zip(rows, masks):
        bad.append(bad[-1] + (w.stage != 1))
        selective.append(selective[-1] + bool(mask & SELECTIVE))
        all_joins.append(all_joins[-1] + bool(mask & ALL_JOINS))
    actual = total = max_overshoot = 0
    counts = [[0, 0, 0] for _ in range(3)]  # accepted, false, missed
    for i, w in enumerate(rows):
        j = bisect_left(starts, w.start + span, lo=i+1)
        if j == len(rows):
            break  # must have a real end snapshot
        total += 1
        max_overshoot = max(max_overshoot, starts[j] - w.start - span)
        truth = bad[j] == bad[i]
        actual += truth
        endpoints = w.rate is not None and rows[j].rate is not None
        decisions = (endpoints, endpoints and selective[j] == selective[i],
                     endpoints and all_joins[j] == all_joins[i])
        assert decisions[2] <= decisions[1] <= decisions[0]
        for c, decision in zip(counts, decisions):
            c[0] += decision
            c[1] += decision and not truth
            c[2] += truth and not decision
    for accepted, false, missed in counts:
        assert accepted - false == actual - missed
        assert 0 <= false <= total - actual and 0 <= missed <= actual
    return total, actual, max_overshoot, counts


def report(rows, path):
    lines = Path(path).read_text().splitlines()
    assert len(lines) == len(rows)
    masks = []
    for row, line in zip(rows, lines):
        marker, start, duration, mask = line.split()
        assert marker == "G" and int(start) == row.start and int(duration) == row.duration
        masks.append(int(mask))
    # Count hook effects, not inferred moves; multiple reasons may share a dispatch.
    reasons = Counter(bit for mask in masks for bit in (1, 2, 4, 8) if mask & bit)
    print(f"Task0043 boundary events: intervals={len(rows)} rest={reasons[1]} shape={reasons[2]} "
          f"refusal={reasons[4]} init={reasons[8]}")
    for ms in (125, 200, 500, 1000):
        total, actual, overshoot, counts = compare(rows, masks, ms*CPU//1000)
        assert total > 0 and actual > 0
        print(f"Task0043 boundary aperture: targetMs={ms} windows={total} actual={actual} "
              f"maxOvershootTicks={overshoot} " + " ".join(
              f"{name}Accepted={a} {name}False={f} {name}Missed={m}"
              for name, (a, f, m) in zip(("endpoint", "selective", "allJoins"), counts)))


def self_test():
    from types import SimpleNamespace
    rows = [SimpleNamespace(start=i*100, end=(i+1)*100, stage=s,
                            rate=1 if s else None)
            for i, s in enumerate((1, 0, 1, 1, 1))]
    # A non-deposition interval lies entirely between eligible endpoints.
    # A legal eligible-to-eligible join then lies inside a true window.
    assert compare(rows, [0, 2, 8, 0, 0], 200) == (
        3, 1, 0, [[2, 1, 0], [1, 0, 0], [0, 0, 1]])
    # A missed revocation must still be detected by the independent oracle.
    assert compare(rows, [0, 0, 8, 0, 0], 200) == (
        3, 1, 0, [[2, 1, 0], [2, 1, 0], [1, 1, 1]])
    assert compare(rows, [0, 2, 8, 0, 0], 199)[2] == 1
    print("Task0043 boundary controls: hidden break, legal join, missed event, overshoot PASS")


if __name__ == "__main__":
    self_test()
