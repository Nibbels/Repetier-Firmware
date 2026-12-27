"""Recheck the ADC deadlines at all 128 prescaler phases on a fixed trace."""

import json

from packet_check import WIRE
from solo_chain import check_chain


def validate(samples, phase):
    # The first warm start is pending at the origin. Every later one
    # follows the write. A tie may start here or one prescaler period
    # later. At most 128+13*128 clocks to completion in either case.
    latest = 14 * 128
    previous = 0
    slacks = []
    observed = []
    for i, (start, done, control, result, restart) in enumerate(samples, 1):
        (poll, end), (read, end2) = control
        cycle, value = restart
        channel = (13, 15, 12)[(i - 1) // 32 % 3]
        assert start["channel"] == done["channel"] == result["channel"] == channel
        assert done["value"] == result["value"] == 512 and not done["resultLocked"]
        assert 0 <= start["cycle"] - previous <= 128 and (start["cycle"] + phase) % 128 == 0
        assert done["cycle"] == start["cycle"] + 13 * 128
        assert done["cycle"] < poll <= end < result["lowCycle"] < result["highCycle"] < read <= end2 < cycle
        assert value & 0xD0 == 0xD0
        slacks.append(poll - previous - latest)
        observed.append(poll - done["cycle"])
        previous = cycle
    assert min(slacks) > 0, (min(slacks), slacks.index(min(slacks)) + 1)
    return min(observed), min(slacks), slacks.index(min(slacks)) + 1


def controls():
    # An observed completion may be earlier than the all-phases bound.
    # Require strict headroom even if the actual phase was safe.
    def example(poll):
        return [(dict(channel=13, cycle=1),
                 dict(channel=13, cycle=1665, value=512, resultLocked=False),
                 [(poll, poll+2), (poll+9, poll+11)],
                 dict(channel=13, value=512, lowCycle=poll+5, highCycle=poll+7),
                 (poll+13, 0xD7))]

    assert validate(example(1793), 127) == (128, 1, 1)
    for poll in (1792, 1791, 1665):
        try:
            validate(example(poll), 127)
        except AssertionError:
            continue
        raise AssertionError("late conversion accepted")


def check_tail(p):
    """Distinguish future start, active conversion and unread completion.

    Advance includes events at the stop clock. Only the n results already
    consumed by PWM count as samples, regardless of the final restart.
    """
    adc, stop = p["adc"], p["stopCycle"]
    pwm = p["actualPwmServices"]
    n = len(pwm)
    assert n == p["adcSamplesConsumed"] == len(adc["resultReads"]) > 0
    assert not adc["lostResultsWhileLocked"] and not adc["resultLocked"]
    last = pwm[-1]
    assert len(last["adcControlWrites"]) == 1
    write, value = last["adcControlWrites"][0]
    assert value == 0xD7 and adc["resultReads"][-1]["highCycle"] < write < last["end"] <= stop
    phase, order = adc["prescalerPhase"], adc["startTieOrder"]
    assert phase == p["initialState"]["adcPrescalerPhase"] and 0 <= phase < 128
    assert order == p["initialState"]["adcStartTieOrder"]
    wait = (-write - phase) % 128
    if wait == 0:
        assert order in ("write-before-edge", "edge-before-write")
        wait = 128 if order == "edge-before-write" else 0
        assert adc["startClockCoincidences"][-1] == dict(writeCycle=write, startCycle=write+wait)
    start = write + wait
    done = start + 13 * 128
    assert len(adc["starts"]) == n + (start <= stop)
    assert len(adc["completions"]) == n + (done <= stop)
    channel = (13, 15, 12)[(n // 32) % 3]
    if start <= stop:
        assert adc["starts"][-1] == dict(cycle=start, channel=channel)
    if done <= stop:
        assert adc["completions"][-1] == dict(cycle=done, channel=channel, value=512, resultLocked=False)
        assert adc["control"] == 0x97 and adc["nextEvent"] is None
    else:
        assert adc["control"] == 0xC7
        assert adc["nextEvent"] == (start if stop < start else done)


def check(row, policy, *, origin=0):
    controls()
    assert row["board"] == "RF2000-X44" and row["inputFrameSha256"] == WIRE[98]
    p = row["actualPeripherals"]
    assert p["initialState"]["initialHeaterPwmPhase"] == 0
    assert p["accessory"]["setting"] == "X44 Auto"
    pwm = p["actualPwmServices"]
    n = len(pwm)
    adc = p["adc"]
    assert p["stopCycle"] == row["elapsedCycles"]
    check_tail(p)
    assert n // 32 == p["adcBatchesPublished"]
    # Account for the entire replay, including the idle tail after drain.
    counter, phase = divmod(origin, 256)
    assert 0 <= counter < 65536 and phase % 64 == 0
    assert p["initialState"]["sharedTimerPrescalerPhase"] == phase
    assert p["initialState"]["timer3Counter"] == counter
    assert n == (p["stopCycle"] - 64) // 4096 and n >= 8192
    samples = []
    for i, b in enumerate(pwm, 1):
        assert b["due"] == i * 4096 + 64
        assert b["start"] <= b["rearm"] < b["adcControlReads"][0][0]
        restart, = b["adcControlWrites"]
        assert restart[0] < b["end"]
        samples.append((adc["starts"][i-1], adc["completions"][i-1], b["adcControlReads"],
                        adc["resultReads"][i-1], restart))
    timing = validate(samples, adc["prescalerPhase"])
    wrap = [r for r in p["timer3"]["clears"] if r["bit"] == 1]
    assert not p["timer3"]["coalesced"]["1"]
    assert len(wrap) == (p["stopCycle"] + origin) // (1 << 24) >= 2
    assert [r["firstPending"] for r in wrap] == [((j+1) << 24) - origin for j in range(len(wrap))]
    pwm_lag = max(r["rearm"] - r["due"] for r in pwm)
    ovf_lag = max(r["acknowledge"] - r["due"] for r in p["actualOverflowServices"])
    assert pwm_lag < 4032 and ovf_lag < 16384
    rx = row["actualRx"]["byteReads"]
    assert len(rx) == 22 * 256 and all(r["id"] == i and not r['status'] for i, r in enumerate(rx))
    age = max(r["readComplete"] - r["complete"] for r in rx)
    assert age < 1280
    e = row["extrusion"]
    assert e["finalLead"] == e["finalPending"] == 0 and e["signedPhysicalSteps"] == e["nominalSteps"] == 896
    lease = p["actualPoweredLease"]
    first = lease["actualOutputEdges"][0]["cycle"]
    assert lease["grants"][0]["maskCycle"] < first < lease["grants"][1]["cycle"]
    info = dict(policy=policy, clocks=row["elapsedCycles"], pwm=n, batches=n//32,
                grants=len(lease["grants"]), first=first, lease=lease["minimumObservedLeaseLeftTicks"],
                pwmLag=pwm_lag, ovfLag=ovf_lag, wrap=[r["cycle"] - r["firstPending"] for r in wrap],
                adc=timing, rxAge=age, motion=check_chain(row, policy, origin=origin), releaseProof=False)
    print("ADC_WINDOW", json.dumps(info), flush=True)
