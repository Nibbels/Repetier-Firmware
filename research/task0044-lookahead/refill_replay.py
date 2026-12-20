"""Finite G1 supply on the ideal host timer, including complete depletion.

No parser, transmission, ISR latency, planner CPU cost or competing work.
Each interval starts after the previous successful admission, in microseconds.
A full ring can stall one decoded request. No more accumulate behind it.
The 32 and 120 ms stalls follow admissions 256, 512 and 768.
The periodic 22 ms stall follows every eighth admission after prefill. Input is a
straight 50 mm X stroke, 1,000 moves of 50 um with 2 mm total filament.
The sparse and staged profiles use 110 and 150 um moves respectively.
All profiles request 1 mm of filament per 25 mm of X.

For 5..45 mm sample the completed X rate at each rising edge. Sum absolute
rate changes, count transitions from falling to rising across plateaus and
count zero-rate boundaries. Separately count physical queue drains up to
the final command (excluding the final drain), idle time between retirement
and next publication, and warmup slots. Timings end at final retirement and
after physical E drain. Compare the synthetic 500 us source separately.
"""
import argparse
import sys

from trace_replay import replay


# First 20 commands are already staged. 1100 us is a diagnostic offer.
# The shorter interval stresses a local producer independently of serial I/O.
CASES = (
    ("local", 100, 500, 1000, 0),
    ("wire", 60, 1100, 1000, 0),
    ("steady", 40, 1100, 1000, 0),
    ("limited", 60, 1850, 1000, 0),
    ("slow", 60, 3200, 1000, 0),
    ("burst", 40, 1100, 256, 32000),
    ("drain", 40, 1100, 256, 120000),
    # A 9 ms clock delta or a periodic pause used to reset the estimate.
    ("slow-boundary", 60, 8125, 1000, 0),
    ("periodic-gap", 60, 1100, 8, 22000),
    ("sparse", 60, 32000, 1000, 0),
    # Counting same-tick staged commands as timed supply led to a stop.
    ("staged", 60, 10000, 3, 2000),
)

# Chord in micrometers, X rises and signed E pulses for the full stroke.
STROKES = {"sparse": (110, 16762, 1126), "staged": (150, 22857, 1536)}


def stroke(name):
    return STROKES.get(name, (50, 7619, 512))


def schedules(profiles):
    for name, speed, interval, burst, pause in profiles:
        chord, _, _ = stroke(name)
        values = " ".join(f"{10+i*chord/1000} 10 {i*chord/25000} {speed*60}" for i in range(1, 1001))
        for advance in (0, 20):
            yield f"{int(chord != 50)} 1000 0 {advance} 10 10 0 {interval} {burst} {pause} {values}\n"


def main():
    if not __debug__:
        sys.exit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval-us", type=int, help="Additional steady 60 mm/s profile")
    parser.add_argument("--capacity", type=int, choices=(24, 32, 40), nargs="+", default=(24, 32, 40))
    args = parser.parse_args()
    profiles = list(CASES)
    if args.interval_us is not None:
        if not 1 <= args.interval_us <= 10000:
            parser.error("Expected an interval in 1..10000 us")
        profiles.append((f"test{args.interval_us}", 60, args.interval_us, 1000, 0))
    print("case capacity L inner_min_mm_s inner_max_mm_s inner_variation_mm_s valleys stops "
          "intermediate_empty warmups empty_ms X E forward reverse retire_ms drain_ms")
    for capacity in args.capacity:
        result = replay((), capacity=capacity, schedules=schedules(profiles))
        rows = [line.split()[1:] for line in result.splitlines() if line.startswith("pace ")]
        assert len(rows) == len(profiles)*2
        for index, row in enumerate(rows):
            name, _, interval, burst, pause = profiles[index//2]
            cfg = list(map(int, row))
            assert cfg[:5] == [capacity, (index%2)*20, interval, burst, pause]
            (samples, low, high, variation, valleys, stops, empty, warmups, idle,
             x, e, fwd, rev, ticks, end) = cfg[5:]
            assert samples == 6096 and 0 <= low <= high and variation >= high-low
            assert (x, e) == stroke(name)[1:]
            assert e == fwd-rev and 0 <= idle < ticks <= end
            if capacity == 40 and name == "sparse":
                # One startup drain may occur. The eight-interval estimator
                # alone repeatedly ran dry before taking its first sample.
                assert empty <= 1 and not stops and rev <= 6
                assert variation/152.38 < 65 and 980*interval*16 <= ticks < 1.05*980*interval*16
            if name == "drain":
                assert empty == stops == 3 and warmups == 12 and idle > 0 and low == 0
            elif name in ("local", "steady"):
                assert not empty and not warmups and not idle and not stops
            if capacity == 40 and name in ("wire", "limited", "slow", "slow-boundary", "periodic-gap", "staged"):
                # The pre-regulation producer admitted repeated 0/1-E
                # changes at speed valleys even when the ring never emptied.
                # Compare the movement, pulse balance and time together.
                assert not (empty or stops or idle or warmups)
                assert valleys < 60 and variation/152.38 < 65 and rev <= 6
                # Arrivals 20..999 are timed. Old periodic-gap reached zero
                # eight times with no queue drain. Count the pauses as input.
                ideal = (980*interval + (999//burst - 19//burst)*pause)*16
                assert ideal <= ticks < ideal*1.05
            if name == "steady" or (capacity == 40 and name == "burst"):
                assert 39.9 <= low/152.38 <= high/152.38 <= 40.1 and variation == 0
            print(name, capacity, cfg[1], *(f"{v/152.38:.3f}" for v in (low, high, variation)),
                  valleys, stops, empty, warmups, f"{idle/16000:.3f}", x, e, fwd, rev,
                  f"{ticks/16000:.3f}", f"{end/16000:.3f}", flush=True)


if __name__ == "__main__":
    main()
