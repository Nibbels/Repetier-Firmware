#!/usr/bin/env python3
"""Offline interval veto on unchanged plateau-candidate motion, HBS only."""
import itertools
import math
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

plateau = runpy.run_path(str(Path(__file__).with_name("scan-plateau-replay.py")))


def surface_interval(samples):
    # Units: Z steps, corrected digits, timestamps in ms relative to trial start.
    # Bounds are frozen over the sweep, including no-noise cases.
    lower, upper = -math.inf, math.inf
    for first, last in itertools.combinations(samples, 2):
        zi, qi, start, _ = first
        zj, qj, _, end = last
        travel = zj - zi
        assert travel > 0 and end >= start
        envelope = 22 + 5 * (end - start) / 1000  # 2*10 noise + 2 rounding
        displacement_min = max(0, (qj - qi - envelope) / 102.4)
        displacement_max = min(travel, (qj - qi + envelope) / 25.6)
        if displacement_min > displacement_max:
            return None
        if displacement_min > 0:
            lower = max(lower, zi + displacement_min)
        if displacement_max < travel:
            upper = min(upper, zi + displacement_max)
    return (lower, upper) if lower <= upper else None


def estimate(samples):
    interval = surface_interval(samples)
    _, value = classify_interval(interval, samples)
    return value


def classify_interval(interval, samples):
    if not samples:
        return "before-release", None
    if interval is None:
        return "inconsistent", None
    lower, upper = interval
    if not math.isfinite(lower):
        return "no-loaded-witness", None
    if not math.isfinite(upper):
        return "no-upper-bound", None
    if samples[-1][0] <= upper:
        return "still-loaded-or-ambiguous", None
    result = math.floor((lower + upper) / 2 + 0.5)
    if max(result - lower, upper - result) > 1:
        return "height-too-wide", None
    return "accepted", result


def build(path):
    source = plateau["candidate"](plateau["probe_source"]())
    anchor = "    const long z = Printer::zMotion.scanSteps();"
    begin = source.index(anchor, source.index("ProbeProgress ScanProbe::release("))
    end = begin + len(anchor)
    observation = r"""
    std::fprintf(stderr, "%ld,%d,%u,%u\n", z, int(digits),
                 unsigned(acceptedAt - driftStartedAt), unsigned(HAL::now - driftStartedAt));
"""
    return plateau["build_fixture"](path, source[:end] + observation + source[end:])


def sweep(exe, noise, drift):
    old_count = old_bad = accepted = bad = 0
    worst = 0
    cases = itertools.product((32768, 65536, 131072), (125, 190),
                              (256, 1024), (1, 3, 5, 7), range(8))
    for slope, duration, clearance, phase, seed in cases:
        args = (drift, slope, duration, 1, -1, clearance, phase, noise, seed)
        run = subprocess.run([exe, *map(str, args)], capture_output=True,
                             text=True, timeout=10, check=True)
        _, status, old_delta, *_ = map(int, run.stdout.strip().split(","))
        if status != 1:
            continue
        old_count += 1
        old_bad += abs(old_delta - phase / 8) > 1
        samples = [tuple(map(int, row.split(","))) for row in run.stderr.splitlines()]
        prediction = estimate(samples)
        # Oracle only after inference: independent fixed plant target in fixture.
        truth = -640 + phase / 8
        interval = surface_interval(samples)
        assert interval is not None and interval[0] <= truth <= interval[1]
        if prediction is not None:
            accepted += 1
            error = abs(prediction - truth)
            worst = max(worst, error)
            bad += error > 1
    assert bad == 0
    print(noise, drift, old_count, old_bad, accepted, bad,
          worst if accepted else "-", sep=",", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-contact-") as directory:
        exe = build(Path(directory))
        print("noise,drift,plateau_ok,plateau_bad,interval_ok,interval_bad,max_error_steps")
        for noise, drift in itertools.product((0, 5, 10), (-5, -2, 0, 2, 5)):
            sweep(exe, noise, drift)
