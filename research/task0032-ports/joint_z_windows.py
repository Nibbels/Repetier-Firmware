"""Cross-check carry, service, masks and ADC pairs on each observed TOV3."""

from bisect import bisect_left
from collections import Counter
import json


def windows(row, epochs, slots, origin):
    per = row["actualPeripherals"]
    fg = row["actualForeground"]
    masks = fg["observedIclearIntervals"]
    assert all(a <= b <= c for (a,b), (c,_) in zip(masks, masks[1:]))
    masked = max(b-a for a,b in masks)
    assert masked == fg["maximumObservedIclearCycles"]
    assert per["timer0"]["coalesced"]["1"] == per["timer0"]["coalesced"]["4"] == 0
    assert row["actualRx"]["maximumCompletedShiftHoldCycles"] == 0
    b = per["actualPwmServices"]
    adc = per["adc"]["resultReads"]
    reads = row["actualRx"]["byteReads"]
    events = [r for r in per["timer3"]["clears"] if r["bit"] == 1]
    result = []
    for h, clear in enumerate(events,1):
        wrap = h*(1<<24)-origin
        k = (wrap + origin % (256*4096)) // 4096
        assert k % 32 == 0 and k > 64
        # The previous block and the current one. Start from the first
        # conversion's restart, not from the point at which the CPU reads.
        start = b[k-65]["adcControlWrites"][0][0]
        end = b[k-1]["end"]
        assert start < wrap < end
        samples = []
        available = []
        for i in range(k-64,k):
            grant = b[i-1]["adcControlWrites"][0][0]
            poll = b[i]["adcControlReads"][0][0]
            again = b[i]["adcControlWrites"][0][0]
            assert grant+1792 < poll < adc[i]["lowCycle"] < adc[i]["highCycle"] < again
            available.append(poll-grant-1792)
            if (i+1) % 32 == 0:
                samples.append((adc[i]["channel"], b[i]["due"]-wrap, adc[i]["highCycle"]-wrap,
                                again-wrap, min(available)))
                available.clear()
        assert len(samples)==2 and samples[0][1] == samples[1][1]-32*4096
        assert samples[0][3] < 0 and 0 <= clear["cycle"]-wrap < samples[1][3]
        # Include every intersecting ISR, even if it entered earlier.
        # Nested time is charged to the child only.
        owners = Counter({0:end-start})
        calls = Counter()
        for v in fg["jointSpans"]:
            length = min(v["end"],end) - max(v["start"],start)
            if length > 0:
                calls[v["vector"]] += 1
                owners[17 if v["nested"] else 0] -= length
                owners[v["vector"]] += length
        assert sum(owners.values()) == end-start and min(owners.values()) >= 0
        # Includes the B service in which the first new conversion starts.
        assert calls[22] == 65
        affected = [r for r in reads if start < r["readComplete"] and r["complete"] < end]
        ages = [r["readComplete"]-r["complete"] for r in affected]
        z = [v for v in row["slope"]["pulses"] if start <= v["rise"] < end]
        e = [v for v in row["extrusion"]["pulses"] if start <= v["cycle"] < end]
        spanning = [r for r in epochs if r[0] <= wrap < r[2]]
        assert len(spanning) <= 1
        lo, hi = bisect_left(slots,start), bisect_left(slots,end)
        # Intersecting gaps include both boundaries, even outside the cut.
        assert 0 < lo <= hi < len(slots)
        gap = max(slots[i]-slots[i-1] for i in range(lo,hi+1))
        clear_time = clear["cycle"]-wrap
        result.append(dict(b=k, clocks=end-start, adc=samples, clear=clear_time,
                           cpu=dict(owners), calls=dict(calls), z=len(z), e=len(e),
                           rx=len(affected), maxRx=max(ages,default=None), maxGap=gap,
                           priorAge=spanning[0][5] if spanning else None,
                           mask=max(v-u for u,v in masks if u<end and v>start)))
    print("JOINT_WINDOWS",json.dumps(dict(maxMask=masked, windows=result, releaseProof=False)),
          flush=True)
