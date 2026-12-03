#!/usr/bin/env python3
"""Observe actual full-caller contact evidence without changing its decisions.

Reuses the dynamic caller unchanged. Records software-visible accepted samples
and their actual uses, completed commanded moves, baseline/reset/retry epochs,
successful retreat and the pre-publication boundary. Plant truth remains only
in the existing independent result oracle. A passive run must reproduce the
retained 63-case result file byte for byte before contact veto research begins.
"""
import argparse
import contextlib
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "research/scan-dynamic-caller-results.jsonl.gz"
GOLDEN_SHA256 = "d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3"
spec = importlib.util.spec_from_file_location("witness_dynamic_caller", ROOT / "tools/scan-dynamic-caller.py")
dynamic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dynamic)
replace = dynamic.replace

EVENT_FIELDS = {
    "A": ("attempt", "sequence", "started_ms", "read_ms", "accepted_ms", "z_steps", "raw_digits", "digits"),
    "B": ("attempt", "baseline_digits", "time_ms", "z_steps", "x_steps", "y_steps", "retries"),
    "S": ("attempt", "leg", "sequence", "started_ms", "read_ms", "used_ms", "z_steps", "raw_digits", "digits", "accepted_ms", "shortcut"),
    "M": ("attempt", "time_ms", "from_z_steps", "to_z_steps", "direction"),
    "D": ("attempt", "time_ms", "z_steps"),
    "T": ("attempt", "time_ms", "z_steps"),
    "P": ("attempt", "time_ms", "x_index", "y_index", "z_steps", "retries"),
    "R": ("attempt", "time_ms", "z_steps", "retries"),
    "H": ("attempt", "time_ms", "z_steps", "retries"),
}


def install_observer():
    base = dynamic.base
    original_probe, original_hbs, original_fixture = base.instrument_probe, base.instrument_hbs, base.fixture
    base.STATE += '\n#include "scan-contact-witness-observer.h"\n'

    def probe(source):
        source = original_probe(source)
        source = replace(source,
            "    if (measurement.record(sample.startedAtMs, sample.readAtMs, digits))\n        updateDigitCompensation(digits);",
            "    if (measurement.record(sample.startedAtMs, sample.readAtMs, digits)) {\n"
            "        updateDigitCompensation(digits);\n"
            "        ScanWitness::accept(sample, digits, now, Printer::zMotion.scanSteps());\n    }")
        source = replace(source, "    idleDigits_ = baseline;",
            "    ScanWitness::begin(baseline, HAL::now, Printer::zMotion.scanSteps(), Printer::xyMotor[X_AXIS], Printer::xyMotor[Y_AXIS], scanSession.retriesRemaining());\n"
            "    idleDigits_ = baseline;")
        source = replace(source, "    if (firstApproach && now - phaseStartedAt_ <= 20 &&",
            "    bool witnessShortcut = false;\n    if (firstApproach && now - phaseStartedAt_ <= 20 &&")
        source = replace(source, "        researchAcceptAperture(sample.startedAtMs);",
            "        researchAcceptAperture(sample.startedAtMs);\n"
            "        ScanWitness::selectShortcut(sample, digits, now); witnessShortcut = true;")
        source = replace(source, "    ProbeProgress progress;\n    switch (pointPhase_)",
            "    if (!witnessShortcut) ScanWitness::selectAccepted(digits);\n"
            "    ProbeProgress progress;\n    switch (pointPhase_)")
        source = replace(source, "ProbeProgress ScanProbe::approach(bool fine, short digits) {",
            "ProbeProgress ScanProbe::approach(bool fine, short digits) {\n"
            "    ScanWitness::use(fine ? 2 : 0, digits, HAL::now, Printer::zMotion.scanSteps());")
        source = replace(source, "ProbeProgress ScanProbe::release(uint8_t divisor, short digits) {",
            "ProbeProgress ScanProbe::release(uint8_t divisor, short digits) {\n"
            "    ScanWitness::use(divisor == 1 ? 1 : 3, digits, HAL::now, Printer::zMotion.scanSteps());")
        source = replace(source, "            measuredZ_ = Printer::zMotion.scanSteps();",
            "            measuredZ_ = Printer::zMotion.scanSteps();\n"
            "            ScanWitness::completedMeasurement(HAL::now, measuredZ_);")
        return replace(source, "            researchRetreated=true;",
            "            researchRetreated=true;\n"
            "            ScanWitness::completedRetreat(HAL::now, Printer::zMotion.scanSteps());")

    def hbs(source):
        source = original_hbs(source)
        anchor = "Calibration::scanProbe.reset(); researchPending=false;"
        assert source.count(anchor) == 3
        source = source.replace(anchor, anchor +
            " ScanWitness::reset(HAL::now, Printer::zMotion.scanSteps(), Calibration::scanSession.retriesRemaining());")
        source = replace(source, "void HeatBedScan::retryHomeY() {",
            "void HeatBedScan::retryHomeY() {\n"
            "    ScanWitness::retry(HAL::now, Printer::zMotion.scanSteps(), Calibration::scanSession.retriesRemaining());")
        return replace(source, "    if (!recordPoint(short(z)))",
            "    ScanWitness::beforePublication(HAL::now, xIndex_, yIndex_, z, Calibration::scanSession.retriesRemaining());\n"
            "    if (!recordPoint(short(z)))")

    def fixture(source):
        source = original_fixture(source)
        source = replace(source, "bool moveZ(long distance) {\n    assertCellNotPublishedBeforeRetreat(distance);",
            "bool moveZ(long distance) {\n    const long witnessFromZ = Printer::zMotion.scanSteps();\n"
            "    assertCellNotPublishedBeforeRetreat(distance);")
        return replace(source, "    lastMoveAt=HAL::now; moved=true;\n    return true;",
            "    lastMoveAt=HAL::now; moved=true;\n"
            "    ScanWitness::completedMove(HAL::now, witnessFromZ, Printer::zMotion.scanSteps());\n    return true;")

    base.instrument_probe, base.instrument_hbs, base.fixture = probe, hbs, fixture


def decode_events(stderr):
    events = []
    for line in stderr.splitlines():
        fields = line.split(",")
        kind = fields[0]
        assert kind in EVENT_FIELDS, line
        values = list(map(int, fields[1:]))
        assert len(values) == len(EVENT_FIELDS[kind]), line
        events.append([kind, *values])
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    golden = gzip.decompress(GOLDEN.read_bytes())
    assert hashlib.sha256(golden).hexdigest() == GOLDEN_SHA256
    original_install = dynamic.install_adaptation
    # Keep the original module's defaults, scenarios, result formatting and
    # assertions. Only its extracted code and subprocess result observation
    # are adapted. The imported production source files remain untouched.
    def install():
        original_install()
        install_observer()
    dynamic.install_adaptation = install
    trial_count = 0
    event_counts = {kind: 0 for kind in EVENT_FIELDS}
    observation_path = args.output_dir / "witness-observations.jsonl"
    with observation_path.open("w") as observations:
        def run(*positional, **kwargs):
            nonlocal trial_count
            result = subprocess.run(*positional, **kwargs)
            command = positional[0] if positional else kwargs.get("args")
            if command and Path(command[0]).name == "scaled-caller":
                # Preserve even failing stderr before the original runner
                # raises; no rejected/incomplete trial is silently skipped.
                if result.returncode:
                    (args.output_dir / f"witness-failed-{trial_count}.stderr").write_text(result.stderr)
                    return result
                events = decode_events(result.stderr)
                for event in events:
                    event_counts[event[0]] += 1
                observations.write(json.dumps(dict(trial=trial_count, argv=command[1:], events=events), separators=(",", ":")) + "\n")
                observations.flush()
                trial_count += 1
            return result
        dynamic.subprocess = SimpleNamespace(run=run, check_output=subprocess.check_output)
        previous_argv = sys.argv
        sys.argv = [str(ROOT / "tools/scan-dynamic-caller.py"), "--output-dir", str(args.output_dir)] + (["--quick"] if args.quick else [])
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                dynamic.main()
        finally:
            sys.argv = previous_argv
    result_path = args.output_dir / "caller-results.jsonl"
    actual = result_path.read_bytes()
    if args.quick:
        reference = [json.loads(row) for row in golden.splitlines()]
        fields = ("scenario", "stiffness", "policy", "wave_onset_ms", "seed", "home_wait_ms", "home_shift_um", "timed_xy")
        for row in map(json.loads, actual.splitlines()):
            matched = [other for other in reference if all(other[k] == row[k] for k in fields)]
            assert len(matched) == 1
            expected = dict(matched[0], case_id=row["case_id"])
            assert row == expected, row
    else:
        assert actual == golden, "Passive observer changed the retained full-caller result"
    baseline_summary = json.loads((args.output_dir / "caller-summary.json").read_text())
    inputs = dict(baseline_summary["input_sha256"])
    for path in ("tools/scan-contact-witness.py", "tests/scan-contact-witness-observer.h", "research/scan-dynamic-caller-results.jsonl.gz"):
        inputs[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    summary = dict(schema_version=1, mode="observe", source_commit=os.environ.get("GITHUB_SHA", "local-diagnostic"),
        trials=trial_count, quick=args.quick, baseline_unchanged=True, golden_results_sha256=GOLDEN_SHA256,
        results_sha256=hashlib.sha256(actual).hexdigest(),
        observations_sha256=hashlib.sha256(observation_path.read_bytes()).hexdigest(),
        event_fields=EVENT_FIELDS, event_counts=event_counts, input_sha256=inputs,
        compiler_version=baseline_summary["compiler_version"],
        limitations=["Passive instrumentation only; no contact veto or new physical bound",
            "ADC completion is not observed; only conversion start and result-read times are recorded",
            "Same sequence reused across a motion-free phase boundary is not an independent sample",
            "Existing dynamic plant and timing assumptions remain uncalibrated",
            "Host trace storage is unbounded diagnostic storage, not proposed firmware SRAM"])
    (args.output_dir / "witness-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(f"Passive witness: {trial_count} unchanged trials; result SHA256 {summary['results_sha256']}; {event_counts['S']} sample uses")


if __name__ == "__main__":
    main()
