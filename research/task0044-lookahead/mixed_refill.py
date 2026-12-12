"""Mixed lengths on the ideal 40-slot host replay. Compare X over 5..45 mm.

Twenty G1 are staged. Each later interval starts after the last admission.
This isolates the planner from parser, competing services and IRQ jitter.
"""
import random
from trace_replay import replay


# Period zero is one sustained longer run. Negative selects seeded scatter.
PROFILES = ((13, 25), (13, 20), (13, 15), (13, 32), (13, 40), (13, 50),
            (20, 25), (11, 25), (8, 25), (4, 25), (2, 25), (5, 30),
            (10, 30), (100, 38), (0, 25), (0, 40), (-1, 30), (-1, 40))


def path(period, longer):
    rng = random.Random(301)
    distance = 0  # hundredths of a millimeter
    values = []
    for line in range(1, 1001):
        if period == 0:
            extend = 250 <= line < 500
        elif period < 0:
            extend = rng.random() < 0.08
        else:
            extend = line % period == 0
        distance += longer if extend else 5
        values.append(f"{10+distance/100:.2f} 10 {distance/2500:.5f} 3600")
    return distance, " ".join(values)


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    inputs, expected = [], []
    for us in (1100, 1850, 2600, 3200, 4100, 4750, 6250):
        for period, longer in PROFILES:
            d, commands = path(period, longer)
            inputs.append(f"1 1000 0 20 10 10 0 {us} 1000 0 {commands}\n")
            expected.append((us, period, longer, d))
    result = replay((), capacity=40, schedules=inputs)
    rows = [line.split()[1:] for line in result.splitlines() if line.startswith("pace ")]
    assert len(rows) == len(expected)
    print("us period hundredths valleys reverse variation_mm_s retire_ms X E empty stops")
    for row, (us, period, longer, d) in zip(rows, expected):
        data = list(map(int, row))
        assert data[:6] == [40, 20, us, 1000, 0, 6096]
        low, high, variation, valleys, stops, empty, warmups, idle, x, e, fwd, rev, ticks, end = data[6:]
        assert x == round((1000+d)*15238/10000) - 1524
        assert e == fwd-rev == round(d*256/2500) and ticks <= end
        print(us, period, longer, valleys, rev, round(variation/152.38), round(ticks/16000, 1),
              x, e, empty, stops, flush=True)
        assert not (idle or empty or stops or warmups) and 0 < low <= high
        if period == 13 and longer == 25:
            assert (x, e) == (9935, 668)
            assert valleys <= 60 and rev <= 20
            if us >= 2600:
                assert 980*us*16 <= ticks < 1.05*980*us*16


if __name__ == "__main__":
    main()
