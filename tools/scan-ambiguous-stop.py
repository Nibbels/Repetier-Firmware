#!/usr/bin/env python3
"""Replay stationary confirmation of ambiguous HBS stops using actual ADC timing."""
import itertools
import os
from typing import NamedTuple
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

comparison = runpy.run_path(str(Path(__file__).with_name("scan-release-comparison.py")))
plateau = comparison["plateau"]

OBSERVER = r"""
#define RFX_AMBIGUOUS_STOP_REPLAY
static bool limitRetry = false, finishPoint = false;
static long retryFloor = 0, priorStop = 0;
struct Anchor {
    uint32_t start = 0;
    long z = 0;
    int digits = 0;
    bool valid = false;
    bool supports(int current) const {
        return valid && z > Printer::zMotion.position &&
            int64_t(digits - current) * 1000 > 22000 + int64_t(5) * uint32_t(HAL::now - start);
    }
};
struct StopObservation {
    Anchor previous, strongest;
    int idle = 0, votes = 0, envelopeVotes = 0;
    bool settled = false, floorWithoutTrigger = false;
    void recordMove(long z, int q, uint32_t sampleStart) {
        previous.valid = true;
        previous.z = z;
        previous.digits = q;
        previous.start = sampleStart;
        if (!strongest.valid || int64_t(q - strongest.digits) * 1000 +
            int64_t(5) * uint32_t(sampleStart - strongest.start) >= 0)
            strongest = previous;
    }
    struct StoppedSample { int q; uint32_t start; bool approachEvidence; };
    StoppedSample stop[2]{};
    unsigned samples = 0;
    bool reversible(int unloaded, uint32_t end) const {
        for (unsigned i = 0; i < samples; ++i) {
            if (stop[i].approachEvidence && int64_t(unloaded - stop[i].q) * 1000 >
                22000 + int64_t(5) * uint32_t(end - stop[i].start))
                return true;
        }
        return false;
    }
    void vote(int current, uint32_t sampleStart) {
        assert(samples < 2);
        stop[samples++] = {current, sampleStart, strongest.supports(current)};
        votes += previous.supports(current);
        envelopeVotes += strongest.supports(current);
    }
} observation;
"""


def build(path):
    source = plateau["probe_source"]()
    approach = "        progress = approach(false, digits);"
    release = "        progress = release(1, digits);"
    assert source.count(approach) == source.count(release) == 1
    source = source.replace(approach, """
        {
            const long z = Printer::zMotion.position;
            StrainGauge::Sample reading{};
            assert(Printer::strainGauge.latest(now, reading) == StrainGauge::Availability::Ready);
            assert(Printer::strainGauge.correctedDigits(reading) == digits);
            progress = approach(false, digits);
            if (progress == ProbeProgress::Done) {
                observation.idle = idleDigits_;
                observation.vote(digits, reading.startedAtMs);
            } else if (Printer::zMotion.position < z) {
                observation.recordMove(z, digits, reading.startedAtMs);
            }
        }""")
    source = source.replace(release, """
        if (!finishPoint) {
            observation.vote(digits, acceptedAt);
            observation.settled = true;
            return ProbeProgress::Pending;
        }
""" + release)
    step = "    if (!moveZ(RMath::max(-static_cast<long>(step), limit - currentZ)))"
    assert source.count(step) == 1
    source = source.replace(step, """    long dz = RMath::max(-static_cast<long>(step), limit - currentZ);
    if (limitRetry) {
        assert(currentZ >= retryFloor);
        if (currentZ == retryFloor) {
            observation.floorWithoutTrigger = true;
            return ProbeProgress::Done; // settle here before the diagnostic retreat
        }
        // Land at the first ambiguous stop before considering any
        // independently admitted fine step on this fresh attempt.
        const long bound = currentZ > priorStop ? priorStop : retryFloor;
        dz = RMath::max(dz, bound - currentZ);
    }
    if (!moveZ(dz))""")
    return plateau["build_fixture"](path, OBSERVER + source)


def cases(matrix, noise):
    if matrix == "matched":
        yield from comparison["cases"](noise)
    else:
        for drift, slope, clearance, phase, seed in itertools.product(
                (-5, 0, 5), (32768, 65536, 131072), (290, 291, 292, 293), (1, 3, 5, 7), range(4)):
            yield (drift, slope, 125, 1, -1, clearance, phase, noise, seed)


class Result(NamedTuple):
    reached: int
    first: int
    votes: int
    supported: int
    last: int
    extra_ms: int
    extra_adc: int
    total_ms: int
    total_adc: int
    fault: int
    cleared: int
    retry: int
    floor: int
    extra_travel: int
    peak_load: int
    height: int


def trial(exe, args, policy, finish=False):
    raw = subprocess.check_output([exe, *map(str, args)], text=True, timeout=10,
                                  env={**os.environ, "RFX_STOP_ACTION": policy, "RFX_STOP_FINISH": str(int(finish))})
    return Result(*map(int, raw.strip().split(",")))


def summarize(exe, matrix, noise):
    groups = {policy: [] for policy in ("stop", "hold", "retry", "capped", "hold-retry", "envelope", "envelope-hold", "fine", "envelope-fine")}
    for args in cases(matrix, noise):
        ref = trial(exe, args, "stop")
        assert ref.reached
        if ref.votes == 2:
            continue
        truth = -640 + args[6] / 8
        for policy, group in groups.items():
            r = ref if policy == "stop" else trial(exe, args, policy)
            assert (r.reached, r.first, r.votes) == (ref.reached, ref.first, ref.votes)
            assert not r.supported or r.last < truth
            assert policy != "capped" or r.last >= r.first
            assert policy not in ("fine", "envelope-fine") or r.last >= r.first - 5
            group.append((r, truth))
    for policy, group in groups.items():
        n = len(group)
        committed = [(r, h) for r, h in group if r.supported and r.cleared]
        shallow = sum(0 < h-r.first <= 1 for r, h in group)
        shallow_same = sum(0 < h-r.first <= 1 and r.last == r.first for r, h in committed)
        free_recovered = sum(r.first >= h for r, h in committed)
        print(matrix, noise, policy, n, len(committed), free_recovered, shallow, shallow_same,
              sum(r.retry for r, _ in group), sum(r.floor for r, _ in group),
              sum(not r.cleared for r, _ in group), max(r.peak_load for r, _ in group),
              round(sum(r.extra_ms for r, _ in group) / n),
              round(sum(r.total_ms for r, _ in group) / n),
              round(sum(r.extra_travel for r, _ in group) / n, 1),
              max((r.first-r.last for r, _ in committed), default=0), sep=",", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-ambiguity-") as directory:
        exe = build(Path(directory))
        print("matrix,noise,policy,ambiguous,supported_and_cleared,initially_free_recovered,"
              "initially_shallow,shallow_same_z,retries,floor_no_trigger,cleanup_failed,"
              "peak_true_load_digits,mean_decision_extra_ms,mean_total_ms,mean_extra_z_steps,max_deeper_steps")
        for matrix, noise in itertools.product(("matched", "grazing"), (0, 5, 10)):
            summarize(exe, matrix, noise)
