#!/usr/bin/env python3
"""Diagnose seed 7 at amplitude 8, with and without preflight, on pinned inputs."""
import argparse
from collections import Counter
import importlib.util
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def load_driver(root):
    path = root / "tests/scan-beta-dynamics.py"
    spec = importlib.util.spec_from_file_location("scan_beta", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def edit_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def instrument(root):
    pressure = root / "Repetier/PressureMeasurement.h"
    src = pressure.read_text()
    condition = "if (magnitude <= maximumSlopeMilliDigitsPerSecond && int32_t(hi) - lo <= maximumRangeDigits) {"
    src = edit_once(src, condition, r'''std::fprintf(stderr, "window %d %.9g %d %d\n",
            int(hi)-int(lo), double(magnitude), int(magnitude <= maximumSlopeMilliDigitsPerSecond),
            int(int32_t(hi) - lo <= maximumRangeDigits));
        ''' + condition)
    pressure.write_text(src)
    probe = root / "Repetier/ScanProbe.cpp"
    src = probe.read_text()
    # Log original source line, before introducing any new lines into this file.
    lines = src.splitlines(keepends=True)
    for i, line in enumerate(lines):
        lines[i] = re.sub(r'return (travelLimit\(ScanAbort::\w+\));',
                          lambda m: f'return (std::fprintf(stderr, "failure {i + 1} %d\\n", int(pointPhase_)), {m[1]});', line)
    src = ''.join(lines)
    src = edit_once(src, '''if (!(digits > releaseMin_ && digits < releaseMax_))
        return false;''', r'''if (!(digits > releaseMin_ && digits < releaseMax_)) {
        std::fprintf(stderr,"plateau_mean %d %d %d\n", int(digits), int(releaseMin_), int(releaseMax_));
        return false;
    }''')
    key = 'return int32_t(plateauMax_) - plateauMin_ < probeSettings().pressureTolerance;'
    src = edit_once(src, key, r'''if (int32_t(plateauMax_) - plateauMin_ >= probeSettings().pressureTolerance)
        std::fprintf(stderr,"plateau_span %d %d %d\n", int(plateauMin_), int(plateauMax_), int(probeSettings().pressureTolerance));
    ''' + key)
    src = edit_once(src, 'if (status != PressureMeasurement::ProbeTrace::FitStatus::Ready ||',
                    r'''std::fprintf(stderr,"fit %d %ld %ld %ld\n", int(status),
        status == PressureMeasurement::ProbeTrace::FitStatus::Ready ? long(fit.zSteps) : 0L, releaseStartZ_, freeZ_);
    if (status != PressureMeasurement::ProbeTrace::FitStatus::Ready ||''')
    probe.write_text(src)


def summarize(root, work):
    driver = load_driver(root)
    traced_root = work / "traced_source"
    for name in driver.SOURCE_INPUTS:
        dest = traced_root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, dest)
    instrument(traced_root)
    builds = []
    for source, name in [(root, "control"), (traced_root, "traced")]:
        build_dir = work / name
        build_dir.mkdir()
        builds.append(load_driver(source).build(build_dir)[0])
    result = {}
    for gate in (True, False):
        args = ["noise", "65.536", "100", str(int(gate)), "0", "500", "7", "125", str(driver.CLOCK_WRAP)]
        control, traced = [subprocess.run([binary, *args], capture_output=True, check=True, timeout=30)
                           for binary in builds]
        assert control.stdout == traced.stdout
        assert not control.stderr
        stream = traced.stderr.decode().splitlines()
        windows = [s.split() for s in stream if s.startswith("window ")]
        observation = json.loads(control.stdout)
        info = {k: observation[k] for k in ("abort", "retry", "moves", "completed", "status", "false_accepts", "preflight_ms")}
        info["raw_stdout_sha256"] = hashlib.sha256(control.stdout).hexdigest()
        info["original_and_traced_stdout_identical"] = True
        info["predicate_events"] = [s for s in stream if not s.startswith("window ")]
        if windows:
            counts = Counter((int(slope), int(span)) for _, _, _, slope, span in windows)
            info.update(window_evaluations=len(windows),
                        window_span_bounds_digits=[min(int(w[1]) for w in windows), max(int(w[1]) for w in windows)],
                        window_slope_magnitude_bounds_millidigits_per_s=[min(float(w[2]) for w in windows), max(float(w[2]) for w in windows)],
                        window_counts={f"slope_{a}_span_{b}":counts[a,b] for a in range(2) for b in range(2)})
        result["gated" if gate else "ungated"] = info
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, help="Pinned firmware tree at 253946ca")
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        result = summarize(args.source.resolve(), Path(scratch))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
