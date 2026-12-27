"""Cross-check planned signed E carry, actual pulse spacing and the first TOV3."""

from collections import Counter
from struct import unpack


def first_batch(origin):
    """Match the first TOV3 to a complete 32-sample PWM/ADC batch."""
    assert 0 <= origin < (1 << 24)
    wrap = (1 << 24) - origin
    offset = origin % (256 * 4096)
    # q minus 65 Timer0 ticks, with the unshifted counter as a control.
    assert offset == 0 or offset + 65 * 64 in (14528, 14784, 15040, 15296, 15552)
    batch, rem = divmod(wrap + offset, 4096)
    assert not rem and batch > 0 and not batch % 32
    return offset, batch


def check_chain(row, policy, *, origin=0):
    p = row["actualPlanner"]
    requested = [v for v in p["completedCalls"] if "requestedEStepsHex" in v]
    moves = [v for v in p["activations"] if v["generation"] > 0]
    rising = [v for v in p["physicalXYZEdges"] if v["value"]]
    x = [v for v in rising if v["axis"] == "X"]
    z = [v for v in rising if v["axis"] == "Z"]
    actual = Counter(edge["generation"] for edge in x)
    carry = 0.0
    base = 0
    # The long initial approach supplies the incoming fraction for N16.
    # Its geometry is outside the short-segment theorem. Compare the
    # requests and fractions at the actual binary32 call boundaries.
    for i, call, move, commit in zip(range(15, 271), requested, moves, p["logicalCommits"], strict=True):
        assert i == call["line"] == move["generation"] == commit["line"]
        assert move["primaryAxis"] == 0 and commit["published"]
        dx, dy, dz, e = move["deltaSigned"]
        assert actual[i] == abs(dx) and dy == dz == 0 and e in (3, 4)
        assert dx in ((-1402,) if i == 15 else (30, 31))
        demand, = unpack("<f", bytes.fromhex(call["requestedEStepsHex"]))
        _, _, remainder = unpack("<fff", bytes.fromhex(commit["extrusionPlannerHex"]))
        assert abs(demand - 3.5) <= 1 / 256 and -0.5 <= remainder < 0.5
        assert abs(demand + carry - e - remainder) <= 2**-20
        carry = remainder
        base += e
    assert base == 896 and len(x) == 9606
    assert p["signedPhysicalXYZ"] == p["signedNominalXYZ"] == [6802, 0, 0]
    assert sum(v["sign"] for v in z) == 0 and z
    periods = row["armedPrimaryPeriods"]
    assert [v["generation"] for v in periods] == [v["generation"] for v in x]
    intervals = []
    interior = 0
    ticks = armed_ticks = span = steps = 0
    for left, right, armed in zip(x[:-1], x[1:], periods[1:], strict=True):
        dt = right["cycle"] - left["cycle"]
        assert dt >= armed["period"]
        if 17 <= left["generation"] <= right["generation"] <= 269:
            if not steps:
                span = -left["cycle"]
            steps += 1
            ticks += dt
            armed_ticks += armed["period"]
            interior += left["generation"] == right["generation"]
            last = right["cycle"]
        if left["generation"] == right["generation"] >= 16:
            assert armed["period"] >= 1072 and dt - armed["period"] >= 496
            intervals.append((armed["period"], dt, dt - armed["period"]))
    assert len(intervals) == 7517
    # Charge zero for every boundary in the optimistic speed ceiling.
    # Split the actual time at the timer intervals, including crossings.
    assert ticks == span + last and (steps, interior) == (7709, 7457)
    assert ticks >= armed_ticks + interior * 496
    assert 16_000_000 * steps * 10000 < 6923 * 15238 * interior * (1072 + 496)
    if policy in ("fixed", "batch"):
        assert armed_ticks == 19367927

    # Locate actual receive completions within the B service covering
    # the first overflow, without changing the IRQ or host history.
    p = row["actualPeripherals"]
    wrap = (1 << 24) - origin
    # In the shifted test the conversion ending the 32-sample block is
    # published later. A foreground read may already have cleared TOV3.
    offset, batch = first_batch(origin)
    first = p["actualPwmServices"][batch-1]
    clear = next(event["cycle"] for event in p["timer3"]["clears"] if event["bit"] == 1)
    assert first["due"] == wrap + offset + 64
    if origin:
        assert wrap <= clear < first["end"]
    else:
        assert first["start"] < clear < first["end"]
    overlaps = [(v["id"], v["complete"] - wrap, v["readComplete"] - wrap)
                for v in row["actualRx"]["byteReads"] if first["start"] < v["complete"] < first["end"]]
    if policy in ("batch", "relaxed"):
        assert overlaps == [(3204, 361, 712)]
        assert first["start"] == wrap + 83 and first["end"] == wrap + 677
        assert clear == wrap + 398 and z[-1]["cycle"] == 12370903
        assert len(z) == 28
        assert p["adc"]["resultReads"][4095]["highCycle"] == wrap + 250
        assert first["adcControlWrites"][0][0] == wrap + 605
        assert any(t["vector"] == 23 and t["start"] == wrap + 1 and t["end"] == wrap + 81
                   for t in row["irqSpans"])
        assert any(t["vector"] == 25 and t["start"] == wrap + 679 and t["end"] == wrap + 761
                   for t in row["irqSpans"])
        if policy == "batch":
            assert row["hostCredit"]["commands"][223]["queued"] == 24480000
    return dict(base=base, carry=carry, inner=len(intervals),
                minima=[min(v) for v in zip(*intervals)], z=len(z),
                lastZ=z[-1]["cycle"], firstWrapRx=overlaps,
                clocksN17to269=[ticks, armed_ticks, ticks - armed_ticks])
