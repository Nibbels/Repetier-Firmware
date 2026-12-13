"""CU057 diagnostic on received M105 values only. No interpolation or inferred duty.

Compare the measured approach in the Hold corridor with later zero-target
cooling. A 12 s window stops at the first available sample at or after 12 s.
The 1 C reference is the existing Full requirement, not a proposed limit.
"""
import csv
from bisect import bisect_left
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def milliseconds(stamp):
    t = datetime.strptime(stamp, "%H:%M:%S.%f")
    return ((t.hour * 60 + t.minute) * 60 + t.second) * 1000 + t.microsecond // 1000


def segments(rows, channel):
    """Split at target changes and the same recording gaps as replay.mjs."""
    points = []
    previous = None
    for row in rows:
        t = milliseconds(row["time_recv"])
        key = (row["printer"], int(row[channel + "_target_C"]))
        if points and (key != previous or t - points[-1][0] > 3000):
            yield previous, points
            points = []
        temp = Decimal(row[channel + "_C"]) * 10
        assert int(temp) == temp and (not points or points[-1][0] < t)
        points.append((t, int(temp), int(row[channel + "_PWM_255"])))
        previous = key
    yield previous, points


def windows(points, direction):
    times = [t for t, _, _ in points]
    for i, (start, value, _) in enumerate(points):
        j = bisect_left(times, start + 12000)
        if j < len(points):
            yield direction * (points[j][1] - value), times[j] - start


def describe(points, direction):
    pairs = list(windows(points, direction))
    if not pairs:
        return "no complete window"
    gains, durations = zip(*pairs)
    return (f"{len(gains)} windows of {min(durations)}..{max(durations)} ms, "
            f"{min(gains)/10:.1f}..{max(gains)/10:.1f} C, "
            f"{sum(x < 10 for x in gains)} below 1 C")


def heating(points, target):
    # First observed approach only. Do not mix in overshoot after readiness.
    def first(band):
        return next((i for i, (_, x, _) in enumerate(points) if abs(target - x) <= band), None)
    entry, pause, ready = map(first, (190, 40, 20))
    if ready is None:
        return f"no observed readiness in {points[-1][0] - points[0][0]} ms"
    assert entry <= pause <= ready and all(x < target - 20 for _, x, _ in points[entry:ready])
    start = points[entry][0]
    return (f"19 C to 4 C {points[pause][0]-start} ms, to 2 C {points[ready][0]-start} ms, "
            + describe(points[entry:ready], 1))


def main():
    with Path(__file__).with_name("m105.csv").open(newline="", encoding="utf-8") as data:
        rows = list(csv.DictReader(data))
    assert len(rows) == 820
    for channel in ("hotend", "bed"):
        for (printer, target), points in segments(rows, channel):
            if target:
                print(printer, channel, target, heating(points, 10 * target))
            elif points[0][1] > 330:
                assert all(duty == 0 for _, _, duty in points)
                print(printer, channel, "off", len(points), "rows",
                      f"{points[0][1]/10:.1f} to {points[-1][1]/10:.1f} C in",
                      points[-1][0] - points[0][0], "ms,", describe(points, -1))


if __name__ == "__main__":
    main()
