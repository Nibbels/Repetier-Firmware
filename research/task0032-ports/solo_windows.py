"""Cross-check all 18 timer3_prefix.py --all-phases series from Arduino #2992."""

from ast import literal_eval
from pathlib import Path
import sys

from timer3_prefix import CANDIDATE, COUNTER, IMAGES, N, WIRE


def timings(ages):
    assert len(ages) == 44
    assert all(type(a) is int and 33 <= a < 1280 for a in ages)
    reads = [i * 640 + a for i, a in enumerate(ages)]
    assert all(a < b for a, b in zip(reads, reads[1:]))
    return [(max(packet), packet.index(max(packet))) for packet in (ages[:22], ages[22:])]


def check(path, port, seed):
    aligned = seed == 128
    masks = (0,) if aligned else (0, 1024, 9, 2047)
    packet = (223 if port == "X44" else 256) if aligned else 130
    initial = COUNTER[port] if aligned else 0
    wrap = (N[port] if aligned else 4096) * 4096
    events = list(range(256 * (65536 - initial), wrap + 1, 1 << 24))
    mode = "Auto" if port == "X44" else "On"
    with path.open() as f:
        assert next(f).split() == ["T3_INPUT", CANDIDATE.source, "seed", str(seed)]
        assert next(f).split() == ["INPUT", CANDIDATE.source, CANDIDATE.elf,
                                  next(h for h, obj in IMAGES.items() if obj is CANDIDATE),
                                  "stream", port, mode]
        assert next(f).split() == ["INPUT", "RF2000-X44", "v2-100", "5880", WIRE[98]]
        lines = (s.strip() for s in f if s.startswith(("ROW ", "PULSE_ROW ", "T3_PREFIX ")))
        for mask in masks:
            worst = [None, None]
            label = f"PULSE_ROW {mask}" if mask else "ROW"
            for delay in range(640):
                line = next(lines)
                prefix = f"{label} {delay} "
                assert line.startswith(prefix), (path, prefix)
                data = literal_eval(line[len(prefix):])
                assert data["phase"] == (202 if seed == 204 else 254)
                assert data["wraps"] == events and events[-1] == wrap
                assert data["pwm"][0] < data["adc"] < data["clear"] < data["pwm"][1]
                assert (data["age"] == 0xffffff) == (packet == 256)
                if mask:
                    keys = data["keys"]
                    assert len(keys) == 6 and keys[3] != 0
                    assert [i for i, key in enumerate(keys) if key] == ([1, 2, 3, 4] if seed else [3])
                else:
                    assert "keys" not in data
                if aligned:
                    assert data["clear"] < data["publish"] < data["pwm"][1]
                    assert data["channel"] == (13 if port == "X44" else 12)
                for i, (age, byte) in enumerate(timings(data["ages"])):
                    if worst[i] is None or age > worst[i][0]:
                        worst[i] = (age, delay, byte)
            assert next(lines) == (f"T3_PREFIX {port} {packet} {initial} 640 {worst} "
                                   f"buttons {mask} releaseProof=False")
            print(port, seed, mask, worst, "spare", 1280 - max(worst)[0])
        assert next(lines, None) is None
    return len(masks) * 640 * 44


def controls():
    valid = [33] * 44
    valid[-1] = 1279
    assert timings(valid) == [(33, 0), (1279, 21)]
    for bad in (valid[:-1], valid + [33], valid[:-1] + [1280],
                [32] + valid[1:], [673] + valid[1:]):
        try:
            timings(bad)
        except AssertionError:
            continue
        raise AssertionError("corrupt trace accepted")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply directory of the six #2992 logs, with assertions enabled")
    controls()
    total = sum(check(Path(sys.argv[1]) / f"{port}-{label}.log", port, seed)
                for port in ("X44", "X19")
                for seed, label in ((0, "0"), (204, "204"), (128, "aligned")))
    assert total == 506880
    print("SOLO_WINDOWS OK", total, "releaseProof=False")
