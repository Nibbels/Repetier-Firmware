#!/usr/bin/env python3
"""Compare host-only HBS release experiments with matched plant inputs."""
from collections import Counter
import itertools
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

interval = runpy.run_path(str(Path(__file__).with_name("scan-contact-interval.py")))
plateau = interval["plateau"]


def cases(noise):
    for drift, slope, duration, clearance, phase, seed in itertools.product(
            (-5, -2, 0, 2, 5), (32768, 65536, 131072), (125, 190),
            (256, 1024), (1, 3, 5, 7), range(8)):
        yield (drift, slope, duration, 1, -1, clearance, phase, noise, seed)


def replay(executable, args):
    run = subprocess.run([executable, *map(str, args)], capture_output=True,
                         check=True, text=True, timeout=10)
    outcome = tuple(map(int, run.stdout.strip().split(",")))
    samples = [tuple(map(int, line.split(","))) for line in run.stderr.splitlines()]
    return outcome, samples


def build_policy(directory, adaptive):
    source = plateau["candidate"](plateau["probe_source"]())
    start = source.index("    // Diagnostic state only")
    end = source.index("    const long currentZ", start)
    # Keep the actual release travel checks and moveZ call assembled by the
    # predecessor experiment. Every observation follows the real ADC path.
    body = r"""
    static ResearchRelease trace;
    const long z = Printer::zMotion.scanSteps();
    if (!releaseStarted_) {
        trace = ResearchRelease{};
        releaseStartZ_ = z;
        releaseStarted_ = true;
    }
    const auto now = HAL::timeInMilliseconds();
    trace.observe(z, digits, acceptedAt, now);
    std::fprintf(stderr, "%ld,%d,%u,%u\n", z, int(digits),
                 unsigned(acceptedAt - driftStartedAt), unsigned(now - driftStartedAt));
    long height;
    if (trace.estimate(z, height)) {
        measuredZ_ = height;
        releaseStarted_ = false;
        return ProbeProgress::Done;
    }
    if (trace.inconsistent || trace.lower > trace.upper ||
        (z - releaseStartZ_ >= 4 && !std::isfinite(trace.lower)) ||
        trace.samples.size() >= 96 ||
        (std::isfinite(trace.upper) && z >= trace.upper + 4))
        return travelLimit(ScanAbort::StepDeltaOutOfRange);
    const long step = STRIDE;
"""
    stride = "trace.stride(idleDigits_, digits, uint32_t(now - driftStartedAt))" if adaptive else "1"
    source = source[:start] + body.replace("STRIDE", stride) + source[end:]
    source = source.replace("    previousZ = z;\n    previousDigits = digits;\n", "")
    header = Path(__file__).with_name("scan-interval-release.h").read_text()
    return plateau["build_fixture"](directory, header + "\n" + source)


def summarize(executable, policy, noise):
    counts = Counter()
    elapsed = conversions = bad = premature = 0
    worst = 0
    for args in cases(noise):
        row, samples = replay(executable, args)
        prepared, status, _, _, _, ms, reads = row
        elapsed += ms
        conversions += reads
        reason, height = interval["classify_interval"](interval["surface_interval"](samples), samples)
        truth = -640 + args[6] / 8
        if samples and samples[0][0] >= truth:
            premature += 1
        if prepared != 1:
            reason = "preparation"
        elif not samples:
            reason = "before-release"
        elif status != 1 and reason == "accepted":
            reason = "controller-rejected"
        if reason == "accepted":
            error = abs(height - truth)
            if policy != "plateau":
                assert height == -640 + row[2]
            worst = max(worst, error)
            bad += error > 1
        counts[reason] += 1
    total = sum(counts.values())
    print(policy, noise, sorted(counts.items()), "early", premature, "bad", bad,
          "worst", worst, "mean_ms", round(elapsed / total),
          "mean_conversions", round(conversions / total, 2), flush=True)
    return counts, bad


def main():
    with TemporaryDirectory(prefix="rfx-release-") as directory:
        exe = interval["build"](Path(directory))
        for noise, expected in ((0, 648), (5, 635), (10, 441)):
            counts, bad = summarize(exe, "plateau", noise)
            assert counts["accepted"] == expected and not bad
        for policy in ("one-step", "load-bounded"):
            path = Path(directory) / policy
            path.mkdir()
            exe = build_policy(path, policy == "load-bounded")
            for noise in (0, 5, 10):
                _, bad = summarize(exe, policy, noise)
                assert not bad


if __name__ == "__main__":
    main()
