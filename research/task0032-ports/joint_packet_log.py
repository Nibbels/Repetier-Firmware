"""Audit the two automatic-layout packet sweeps independently of the observer."""
import hashlib
from pathlib import Path
import sys
from joint_three import SWEEPS

IMAGE = "ffc9f14e2e5162cd7b22b925f3a605e6d898c29ef7d13abd1e5024a012c982b9"


def audit(name, lines, image=None, entry="0x955c"):
    image = IMAGE if image is None else image
    _, packet, ack, _, queued, begin, pause = SWEEPS[name]
    start = begin + pause
    assert lines.count(f"LOCAL DIAGNOSTIC {image} entry={entry} openings=3 releaseProof=False") == 1
    assert lines.count(f"PACKET {packet} wireACK {ack} queued {queued} first {start} delay None") == 1
    assert not any("Traceback" in line for line in lines)
    worst, rows = [], []
    for line in lines:
        if not line.startswith("READS "):
            continue
        d, *times = map(int, line.split()[1:])
        assert d == len(rows) and len(times) == 22
        assert all(t < u for t, u in zip(times, times[1:]))
        margin, index = min((start + d + 616 + 640*j + 1280 - t, j)
                            for j, t in enumerate(times))
        assert margin > 0
        assert all(t >= start + d + 616 + 640*j + 33 for j, t in enumerate(times))
        rows.append(tuple(times))
        worst.append((margin, d, 22*packet+index))
    assert len(rows) == 640
    summary = (f"SWEEP {packet} 640 {len(set(rows))} baseline {worst[0]} "
               f"worst {min(worst)} releaseProof=False")
    assert [s for s in lines if s.startswith("SWEEP ")] == [summary]
    digest = hashlib.sha256(b"".join(t.to_bytes(4, "little") for r in rows for t in r)).hexdigest()
    return min(worst), digest


def controls(name, lines, image=None, entry="0x955c"):
    i = next(i for i, line in enumerate(lines) if line.startswith("READS 0 "))
    fields = lines[i].split()
    replacements = ([], [lines[i], lines[i]], [" ".join(fields[:-1])],
                    [" ".join(fields[:3] + fields[2:3] + fields[4:])],
                    [" ".join(fields[:2] + [str(int(fields[2])+1280)] + fields[3:])])
    for damaged in replacements:
        try:
            audit(name, lines[:i]+damaged+lines[i+1:], image, entry)
        except AssertionError:
            continue
        raise AssertionError("corrupted packet evidence was accepted")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] not in SWEEPS:
        raise SystemExit("Supply N106 or N169 and the corresponding joint_three.py log")
    name = sys.argv[1]
    lines = Path(sys.argv[2]).read_text().splitlines()
    result = audit(name, lines)
    controls(name, lines)
    print("READS", name, "640 x 22", result, "negativeControls=5 releaseProof=False")
