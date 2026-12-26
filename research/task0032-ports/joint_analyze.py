"""Cross-check all T1 epochs, Z correction stamps and serial service on a single trace."""

from bisect import bisect_left, bisect_right
from collections import Counter
import json

LIMIT = 0xffffff
LAP = 1 << 24


def ages(epochs, xyz, periods):
    expected = 0
    age = LIMIT
    pulses = [v for v in xyz if v["axis"] == "Z" and v["value"]]
    stamps, saturation, x = [], [], 0
    counts = Counter()
    for i, (epoch, entry, end, old, new, a0, s0, a1, s1, rises, z) in enumerate(epochs):
        assert epoch == expected and epoch <= entry < end < epoch + new + 1
        if i:
            assert epoch - previous == old + 1
        assert not s0 and not s1 and a0 == age
        extrapolated = age + old + 1
        if age == LIMIT:
            kind = "saturated"
        elif extrapolated > LIMIT:
            kind = "overshoot"
        elif extrapolated == LIMIT:
            kind = "equality"
        else:
            kind = "ordinary"
        counts[kind] += 1
        age = min(LIMIT, extrapolated)
        if z:
            rise = pulses[len(stamps)]["cycle"]
            assert z == 1 and -65535 <= a1 < 0 and entry <= rise <= epoch-a1 < end
            stamps.append((i, rise, epoch-a1))
            age = a1
        elif kind in ("overshoot", "equality"):
            saturation.append((i, epoch, extrapolated-LIMIT))
        assert a1 == age
        previous, expected = epoch, epoch + new + 1
        x += rises
    assert len(stamps) == len(pulses) and x == len(periods) == 9606
    return stamps, saturation, counts


def gap(slots, left, right):
    """Largest gap between selection opportunities overlapping [left,right).

    Even an initial gap may include time from before Timer1's entry.
    Include both adjacent slots, not just boundaries in the ISR body.
    """
    assert 0 < left < right <= slots[-1]
    lo = bisect_left(slots, left)
    hi = bisect_left(slots, right)
    assert 0 < lo <= hi
    return max((slots[i]-slots[i-1], slots[i-1], slots[i]) for i in range(lo, hi+1))


def extrema(slots, picks, gates, step=640, read=33, deadline=1280):
    """Earliest completion compatible with earlier RX selections.

    Stop at the next actual selection. A hypothetical earlier selection
    may change every later instruction. Only charge up to its UDR read.
    An unused opportunity is a lower bound, never a new time origin
    for the wire. Retain the previous frame floor even across idle slots.
    """
    last = -step
    previous = -1
    worst, late, lower = (-1,), [], []
    for i, (end, gate) in enumerate(zip(picks, gates, strict=True)):
        assert previous < end < len(slots)
        first = previous + 1
        floor = max(last + step, gate)
        for k in range(first, end + 1):
            t = slots[k]
            if k > first:
                # The last idle boundary alone is sufficient to skip
                # small gaps. Carry the wire bound across all such skips.
                if t - slots[k-1] + read - 1 <= min(deadline-1, worst[0]):
                    continue
                floor = max(floor, slots[k-1] + 1)
            age = t - floor + read
            if age > worst[0]:
                worst = age, i, t, floor
            if age >= deadline:
                late.append((age, i, t, floor))
        if end > first:
            floor = max(floor, slots[end-1]+1)
        assert floor <= slots[end]
        last, previous = floor, end
        lower.append(last)
    return worst, late, lower


def controls():
    # Exhaustively vary the completion time of each arriving byte with
    # a reduced frame length. Preserve all earlier selections and allow
    # the current one to be the first to diverge. Enumerate feasible
    # arrivals directly instead of using the lower-bound recurrence.
    from itertools import combinations, product
    count = 0
    for gaps in product((1, 3, 5), repeat=5):
        times = [sum(gaps[:i]) for i in range(1,6)]
        for picks in combinations(range(5), 3):
            for gates in ((0, 0, 0), (1, 6, 9)):
                prior = -1
                possible = {-3}
                max_age = -1
                danger = {}
                limits = []
                for i, end in enumerate(picks):
                    next_possible = set()
                    for prev in possible:
                        for t in range(max(gates[i],prev+3), times[end]+1):
                            k = bisect_left(times, t, prior+1)
                            age = times[k]-t+1
                            max_age = max(max_age, age)
                            if age >= 4:
                                danger[i,k] = max(danger.get((i,k), -1), age)
                            if k == end:
                                next_possible.add(t)
                    if not next_possible:
                        break
                    possible, prior = next_possible, end
                    limits.append(min(possible))
                else:
                    peak, alarms, earliest = extrema(times,picks,gates,3,1,4)
                    assert max_age == peak[0] and limits == earliest
                    assert danger == {(i,times.index(t)):a for a,i,t,_ in alarms}
                    count += 1
    assert extrema([1246], [0], [0])[0][0] == 1279
    assert extrema([1247], [0], [0])[1] == [(1280,0,1247,0)]
    # An idle opportunity at 101 cannot make byte two arrive at 102.
    assert extrema([100,101,1350],[0,2],[100,100]) == ((643,1,1350,740), [], [100,740])
    return count


def opportunities(row, slots):
    rx = row["actualRx"]["byteReads"]
    cmd = row["hostCredit"]["commands"]
    ack = row["hostCredit"]["acknowledgements"]
    assert row["hostCredit"]["limit"] == 127
    assert len(rx) == 22 * len(cmd) == 22 * len(ack) == 5632
    picks, gates = [], []
    for i, r in enumerate(rx):
        number, j = divmod(i,22)
        selected = r["readComplete"] - 33
        end = bisect_left(slots, selected)
        assert slots[end] == selected
        release = ack[number-5]["wireComplete"] if number >= 5 else 0
        ready = 616 + 640*j
        assert r["complete"] == cmd[number]["wireStart"] + ready
        assert release <= cmd[number]["queued"] <= cmd[number]["wireStart"]
        picks.append(end)
        gates.append(release+ready)
    worst, late, lower = extrema(slots,picks,gates)
    for i, r in enumerate(rx):
        assert lower[i] <= r["complete"] <= slots[picks[i]]
        assert r["readComplete"] - r["complete"] <= worst[0]
    return worst, late


def analyze(row, epochs, knot, slots, origin, phase=0):
    assert controls() == 3929
    from joint_z_windows import windows
    windows(row, epochs, slots, origin)
    p = row["actualPlanner"]
    per = row["actualPeripherals"]
    xyz = p["physicalXYZEdges"]
    stamps, saturation, counts = ages(epochs, xyz, row["armedPrimaryPeriods"])
    from struct import pack, unpack
    scale = row["initialPlanner"]["stepsPerMm"][0]
    assert scale == unpack("<f",pack("<f",152.38))[0]
    assert row["slope"]["knots"] == [int(unpack("<f",pack("<f",mm*scale))[0])
                                    for mm in (knot,knot+2,knot+4)]
    assert row["slope"]["depth"] == 9
    assert [(s["rise"],s["sign"]) for s in row["slope"]["pulses"]] == [
        (v["cycle"],v["sign"]) for v in xyz if v["axis"] == "Z" and v["value"]]
    assert all(t-r == 26 for _,r,t in stamps)
    assert len(epochs) == sum(v["vector"] == 17 for v in row["irqSpans"])
    z_gaps = [gap(slots,*epochs[i][1:3]) for i,_,_ in stamps]
    cap_gaps = [gap(slots,*epochs[i][1:3]) for i,_,_ in saturation]
    outer = lambda group: max(group)[0]+32 if group else None
    h = per["actualPoweredLease"]
    delays = [d["ticket"]["consumeCycle"]-d["ticket"]["cycle"] for d in h["deadlineWrites"]]
    assert len(delays) == len(h["grants"]) == 29 and min(delays) > 0
    boundary = [r[0] for r in epochs]
    wraps = []
    events = [t for t in per["timer3"]["clears"] if t["bit"] == 1]
    for i, ev in enumerate(events, 1):
        wrap = i*LAP-origin
        assert ev["firstPending"] == wrap
        j = bisect_right(boundary,wrap)-1
        # Epoch j can still be active or pending. Use only a stamp
        # strictly preceding this overflow, irrespective of entry lag.
        earlier = [t for _,_,t in stamps if t < wrap]
        past = wrap-earlier[-1] if earlier else None
        index = (wrap + origin % (256*4096)) // 4096
        pwm = per["actualPwmServices"][index-1]
        assert index % 32 == 0
        assert pwm["due"] == wrap + (origin % (256*4096)) + 64
        assert wrap <= ev["cycle"] < pwm["end"]
        assert pwm["start"] < per["adc"]["resultReads"][index-1]["highCycle"] < pwm["end"]
        wraps.append((index, past, ev["cycle"]-wrap, int(pwm["start"] <= ev["cycle"]),
                      gap(slots,pwm["start"],pwm["end"])[0]+32, epochs[j][5]))
    toggles = per["watchdogOutputEdges"]
    expected = [n for n in range(1,len(per["actualPwmServices"])+1) if (n+phase)%125 in (0,62)]
    for (time,level), n in zip(toggles,expected,strict=True):
        b = per["actualPwmServices"][n-1]
        assert b["start"] < time < b["end"]
    worst, late = opportunities(row, slots)
    result = dict(x=knot, origin=origin, compensation=phase, epochs=len(epochs), paths=dict(counts), rises=len(stamps),
                  lastStamp=stamps[-1][-1], saturation=saturation, highZ=outer(z_gaps),
                  highCap=outer(cap_gaps), wraps=wraps, ticket=max(delays), rx=worst,
                  violations=late, releaseProof=False)
    print("JOINT_Z", json.dumps(result), flush=True)
    return result
