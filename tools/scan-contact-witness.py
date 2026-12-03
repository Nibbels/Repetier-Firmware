#!/usr/bin/env python3
"""Observe and challenge directional contact evidence through the actual caller.

Reuses the dynamic caller unchanged. Records software-visible accepted samples
and their actual uses, completed commanded moves, baseline/reset/retry epochs,
successful retreat and the pre-publication boundary. Plant truth remains only
in the existing independent result oracle. A passive run must reproduce the
retained 63-case result file byte for byte. Optional host-only vetoes run after
successful retreat and before point publication, using the existing retry path.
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
from tempfile import TemporaryDirectory
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "research/scan-dynamic-caller-results.jsonl.gz"
GOLDEN_SHA256 = "d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3"
MODES = ("observe", "directional_both", "directional_repeat_both")
CONTROLS = ("none", "adc-loss", "adc-busy", "adc-rail", "partial-retreat", "cancel", "veto-once", "veto-persistent")
spec = importlib.util.spec_from_file_location("witness_dynamic_caller", ROOT / "tools/scan-dynamic-caller.py")
dynamic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dynamic)
replace = dynamic.replace
oracle_spec = importlib.util.spec_from_file_location("witness_oracle", ROOT / "tests/scan-contact-witness-oracle.py")
oracle = importlib.util.module_from_spec(oracle_spec)
oracle_spec.loader.exec_module(oracle)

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
    "W": ("attempt", "time_ms", "mode", "leg_mask", "allow", "epoch_valid"),
    "F": ("attempt", "time_ms", "control"),
    "I": ("attempt", "time_ms", "control", "retries"),
}


def install_observer(challenge=None):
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
            "            ScanWitness::completedMeasurement(HAL::now, measuredZ_);\n"
            "            if (ScanWitness::faultArmed && ScanWitness::control == 1) Printer::strainGauge.disconnected = true;\n"
            "            if (ScanWitness::faultArmed && ScanWitness::control == 5) scanSession.requestAbort(ScanAbort::Canceled);")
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
            "    const bool witnessAllowed = ScanWitness::allowPublication(HAL::now);\n"
            "    const bool forcedVeto = witnessAllowed && ScanWitness::injectVeto(HAL::now, Calibration::scanSession.retriesRemaining());\n"
            "    if (!witnessAllowed || forcedVeto) {\n"
            "        Calibration::scanSession.requestRetryOrAbort(ScanAbort::StepDeltaOutOfRange);\n"
            "        return;\n    }\n"
            "    if (!recordPoint(short(z)))")

    def fixture(source):
        source = original_fixture(source)
        if challenge == "late-release-offset":
            source = replace(source, "TwiTransfer* TwiTransfer::active_=nullptr;",
                "TwiTransfer* TwiTransfer::active_=nullptr;\n"
                "// One fixed absolute-time nuisance, identical under every policy.\n"
                "static double witnessLateOffsetMean(double start, double duration) {\n"
                "    const double overlap = std::max(0., std::min(start+duration, 20000.) - std::max(start, 11200.));\n"
                "    return 8. - 16. * overlap / duration;\n}\n")
            source = replace(source,
                "        const double raw=callerAdc.unquantized()+callerWaveMean(callerAdcStartedMs,callerAdcDurationMs);",
                "        const double raw=callerAdc.unquantized()+callerWaveMean(callerAdcStartedMs,callerAdcDurationMs)\n"
                "            +witnessLateOffsetMean(callerAdcStartedMs,callerAdcDurationMs);")
            source = replace(source, "    assert(argc==9);",
                "    assert(argc==9);\n"
                "    assert(witnessLateOffsetMean(0,125)==8 && witnessLateOffsetMean(11200,125)==-8);\n"
                "    assert(witnessLateOffsetMean(20000,125)==8);\n"
                "    assert(std::abs(witnessLateOffsetMean(11150,125)+1.6)<1e-12);\n"
                "    assert(std::abs(witnessLateOffsetMean(19950,125)-1.6)<1e-12);\n"
                "    const double whole=witnessLateOffsetMean(11150,9000)*9000;\n"
                "    const double split=witnessLateOffsetMean(11150,50)*50+witnessLateOffsetMean(11200,8800)*8800+witnessLateOffsetMean(20000,150)*150;\n"
                "    assert(std::abs(whole-split)<1e-8);")
        source = replace(source, "bool moveZ(long distance) {\n    assertCellNotPublishedBeforeRetreat(distance);",
            "bool moveZ(long distance) {\n    const long witnessFromZ = Printer::zMotion.scanSteps();\n"
            "    assertCellNotPublishedBeforeRetreat(distance);")
        source = replace(source, "    lastMoveAt=HAL::now; moved=true;\n    return true;",
            "    lastMoveAt=HAL::now; moved=true;\n"
            "    ScanWitness::completedMove(HAL::now, witnessFromZ, Printer::zMotion.scanSteps());\n    return true;")
        source = replace(source, "    assert(argc==9);",
            '    assert(argc==9);\n    const char* mode = std::getenv("RFX_SCAN_WITNESS_MODE");\n'
            "    ScanWitness::mode = mode ? unsigned(std::atoi(mode)) : 0;\n    assert(ScanWitness::mode <= 2);\n"
            '    const char* control = std::getenv("RFX_SCAN_WITNESS_CONTROL");\n'
            "    ScanWitness::control = control ? unsigned(std::atoi(control)) : 0;\n    assert(ScanWitness::control <= 7);")
        source = replace(source, "    const bool ready=!callerAdc.active();",
            "    const bool ready=!callerAdc.active() && !(ScanWitness::faultArmed && ScanWitness::control == 2);")
        source = replace(source, "        researchApertures.back().input=callerCode;",
            "        if (ScanWitness::faultArmed && ScanWitness::control == 3) callerCode = 32767;\n"
            "        researchApertures.back().input=callerCode;")
        source = replace(source, "        if(HAL::now!=before) callerPump();",
            "        if(HAL::now!=before) callerPump();\n"
            "        if (ScanWitness::control == 4 && ScanWitness::faultArmed && !ScanWitness::partialFault &&\n"
            "            distance == scanSettings.fastRetreatSteps && i+1 == count/2) {\n"
            "            ScanWitness::partialFault = true;\n"
            "            lastMoveAt=HAL::now; moved=true;\n"
            "            ScanWitness::completedMove(HAL::now, witnessFromZ, Printer::zMotion.scanSteps());\n"
            "            Calibration::scanSession.requestAbort(ScanAbort::EndstopProtection);\n"
            "            return false;\n        }")
        return replace(source, "assert(unpublishedRetreats==100 && callerAccepted>0);",
            "assert(unpublishedRetreats==100+ScanWitness::vetoes && callerAccepted>0);")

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


def rule_self_test():
    with TemporaryDirectory(prefix="rfx-witness-rule-") as temporary:
        executable = Path(temporary) / "rule"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=undefined", "-fno-sanitize-recover=all", str(ROOT / "tests/scan-contact-witness-rule.cpp"),
            "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)


def run_controls(binary, mode, output_dir):
    rows = []
    observation_path = output_dir / "witness-control-observations.jsonl"
    with observation_path.open("w") as observations:
        for control in range(1, len(CONTROLS)):
            command = [str(binary), "elastic", "65.536", "0", "0", "41", "0", "0", "0"]
            run = subprocess.run(command, capture_output=True, text=True, timeout=60,
                env=dict(os.environ, RFX_SCAN_WITNESS_MODE=str(mode), RFX_SCAN_WITNESS_CONTROL=str(control)))
            if run.returncode:
                (output_dir / f"control-{control}.stderr").write_text(run.stderr)
                raise RuntimeError(f"Witness control {CONTROLS[control]}: {run.stderr[-2000:]}")
            events = decode_events(run.stderr)
            row = json.loads(run.stdout.strip().splitlines()[-1])
            forced = [event for event in events if event[0] == "I"]
            p = [event for event in events if event[0] == "P"]
            f = [event for event in events if event[0] == "F"]
            observations.write(json.dumps(dict(control=CONTROLS[control], mode=MODES[mode], events=events), separators=(",", ":")) + "\n")
            if control <= 5:
                assert len(f) == 1 and not p and not forced
                assert not row["saved"] and not row["raw_cells"] and row["abort"] == {1:17, 2:17, 3:18, 4:13, 5:1}[control], row
                marker = events.index(f[0])
                assert not any(event[0] == "M" and event[-1] < 0 for event in events[marker+1:]), row
            elif control == 6:
                assert len(forced) == 1 and row["saved"] and row["raw_cells"] == 100 and not row["false_saved_cells"], row
                assert row["retry_homes"] == 1 and len(p) == 101, row
            else:
                assert len(forced) == 6 and len(p) == 6 and row["retry_homes"] == 5, row
                assert [event[-1] for event in forced] == [5,4,3,2,1,0]
                assert not row["saved"] and not row["raw_cells"] and row["abort"] == 7, row
                marker = events.index(forced[-1])
                assert not any(event[0] == "M" and event[-1] < 0 for event in events[marker+1:]), row
            rows.append(dict(control=CONTROLS[control], mode=MODES[mode], checks_passed=True,
                publication_attempts=len(p), injected_vetoes=len(forced),
                **{k: row[k] for k in ("saved", "raw_cells", "false_saved_cells", "abort", "elapsed_ms", "retry_homes", "moves_down", "peak_force_digits")}))
    (output_dir / "witness-controls.json").write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--mode", choices=MODES, default="observe")
    parser.add_argument("--challenge", choices=("late-release-offset",),
        help="one fixed first-point height counterexample; separate from the retained63 and seven controls")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rule_self_test()
    oracle_self_test = oracle.self_test()
    golden = gzip.decompress(GOLDEN.read_bytes())
    assert hashlib.sha256(golden).hexdigest() == GOLDEN_SHA256
    original_install = dynamic.install_adaptation
    mode = MODES.index(args.mode)
    if mode or args.challenge:
        def validate_candidate(row, parameters):
            # Candidate rejection of a positive case is a retained result,
            # not a reason to stop the cohort or hide availability loss.
            assert row["status"] != "harness-timeout", row
        dynamic.validate_result = validate_candidate
    if args.challenge:
        assert not args.quick, "The fixed challenge has exactly one full-caller case"
        parameters = dynamic.cases(False)[0]
        dynamic.cases = lambda quick=False: [parameters]
    # Keep the original module's defaults, scenarios, result formatting and
    # assertions. Only its extracted code and subprocess result observation
    # are adapted. The imported production source files remain untouched.
    def install():
        original_install()
        install_observer(args.challenge)
        original_build = dynamic.base.build
        def build(path):
            binary = original_build(path)
            if not args.challenge:
                run_controls(binary, mode, args.output_dir)
            return binary
        dynamic.base.build = build
    dynamic.install_adaptation = install
    trial_count = 0
    event_counts = {kind: 0 for kind in EVENT_FIELDS}
    trial_events = []
    observation_path = args.output_dir / "witness-observations.jsonl"
    with observation_path.open("w") as observations:
        def run(*positional, **kwargs):
            nonlocal trial_count
            command = positional[0] if positional else kwargs.get("args")
            if command and Path(command[0]).name == "scaled-caller":
                kwargs["env"] = dict(os.environ, RFX_SCAN_WITNESS_MODE=str(mode), RFX_SCAN_WITNESS_CONTROL="0")
            result = subprocess.run(*positional, **kwargs)
            if command and Path(command[0]).name == "scaled-caller":
                # Preserve even failing stderr before the original runner
                # raises; no rejected/incomplete trial is silently skipped.
                if result.returncode:
                    (args.output_dir / f"witness-failed-{trial_count}.stderr").write_text(result.stderr)
                    return result
                events = decode_events(result.stderr)
                for event in events:
                    event_counts[event[0]] += 1
                decisions = [dict(zip(EVENT_FIELDS["W"], event[1:])) for event in events if event[0] == "W"]
                trial_events.append(dict(publication_attempts=sum(event[0] == "P" for event in events),
                    vetoes=sum(not event["allow"] for event in decisions),
                    admissions=sum(event["allow"] for event in decisions),
                    invalid_epochs=sum(not event["epoch_valid"] for event in decisions)))
                observations.write(json.dumps(dict(trial=trial_count, argv=command[1:], events=events), separators=(",", ":")) + "\n")
                observations.flush()
                trial_count += 1
            return result
        dynamic.subprocess = SimpleNamespace(run=run, check_output=subprocess.check_output)
        previous_argv = sys.argv
        sys.argv = [str(ROOT / "tools/scan-dynamic-caller.py"), "--output-dir", str(args.output_dir)] + (["--quick"] if args.quick else [])
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                dynamic.main(policy_ids=(0,) if args.challenge else (0, 1, 2))
        finally:
            sys.argv = previous_argv
    result_path = args.output_dir / "caller-results.jsonl"
    actual = result_path.read_bytes()
    reference = [json.loads(row) for row in golden.splitlines()]
    fields = ("scenario", "stiffness", "policy", "wave_onset_ms", "seed", "home_wait_ms", "home_shift_um", "timed_xy")
    outcomes = []
    for i, row in enumerate(map(json.loads, actual.splitlines())):
        matched = [other for other in reference if all(other[k] == row[k] for k in fields)]
        assert len(matched) == 1
        expected = dict(matched[0], case_id=row["case_id"])
        same_heights = ([(c["x"], c["y"], c["z_steps"]) for c in row["commits"]] ==
                        [(c["x"], c["y"], c["z_steps"]) for c in expected["commits"]])
        if not mode and not args.challenge:
            assert row == expected, row
        outcomes.append(dict(case_id=row["case_id"], mode=args.mode, **{k: row[k] for k in fields},
            status=row["status"], abort_name=row["abort_name"], saved=row["saved"],
            false_raw_cells=row["false_raw_cells"], false_saved_cells=row["false_saved_cells"],
            raw_cells=row["raw_cells"], max_error_um=row["max_error_um"],
            elapsed_ms=row["elapsed_ms"], elapsed_delta_ms=row["elapsed_ms"]-expected["elapsed_ms"],
            peak_force_digits=row["peak_force_digits"], peak_force_delta_digits=row["peak_force_digits"]-expected["peak_force_digits"],
            moves_down=row["moves_down"], moves_down_delta=row["moves_down"]-expected["moves_down"],
            retry_homes=row["retry_homes"], retry_homes_delta=row["retry_homes"]-expected["retry_homes"],
            baseline_saved=expected["saved"], baseline_false_saved_cells=expected["false_saved_cells"],
            same_heights_as_baseline=same_heights, **trial_events[i]))
    if not mode and not args.quick and not args.challenge:
        assert actual == golden, "Passive observer changed the retained full-caller result"
    if args.challenge:
        # Freeze the observed counterexample in the evaluator only. A later
        # rule fix must deliberately review this expectation, not hide it.
        assert trial_count == len(outcomes) == 1
        challenge_row = json.loads(actual)
        assert challenge_row["saved"] == 1 and challenge_row["raw_cells"] == len(challenge_row["commits"]) == 100
        assert challenge_row["false_raw_cells"] == challenge_row["false_saved_cells"] == 1
        assert challenge_row["retry_homes"] == outcomes[0]["vetoes"] == 0
        first = challenge_row["commits"][0]
        assert first["z_steps"] == -608 and first["force_digits"] == 0 and first["gap_um"] == 24.609375
        assert hashlib.sha256(actual).hexdigest() == "5c17ddfdec3bf9f75e8dc038d6ef929d41029c5f913d331b3490744f0ef925d8", \
            "Fixed negative challenge changed; review its frozen expectation"
    outcomes_path = args.output_dir / "witness-outcomes.jsonl"
    outcomes_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in outcomes))
    oracle_result = oracle.verify_observations(observation_path, args.mode)
    oracle_controls = (oracle.verify_observations(args.output_dir / "witness-control-observations.jsonl", args.mode)
                       if not args.challenge else None)
    baseline_summary = json.loads((args.output_dir / "caller-summary.json").read_text())
    inputs = dict(baseline_summary["input_sha256"])
    for path in ("tools/scan-contact-witness.py", "tests/scan-contact-witness-observer.h",
                 "tests/scan-contact-witness-rule.h", "tests/scan-contact-witness-rule.cpp",
                 "tests/scan-contact-witness-oracle.py",
                 "research/scan-dynamic-caller-results.jsonl.gz"):
        inputs[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    quiet = [row for row in outcomes if row["scenario"] == "elastic" and not args.challenge]
    quiet_preserved = all(row["saved"] and row["same_heights_as_baseline"] for row in quiet)
    summary = dict(schema_version=2, mode=args.mode, source_commit=os.environ.get("GITHUB_SHA", "local-diagnostic"),
        trials=trial_count, quick=args.quick, baseline_unchanged=not (mode or args.challenge), golden_results_sha256=GOLDEN_SHA256,
        challenge=args.challenge,
        challenge_expected_counterexample_reproduced=True if args.challenge else None,
        challenge_definition=(dict(additive_digits_before=8, additive_digits_during=-8, additive_digits_after=8,
            interval_ms=[11200,20000], aperture_mean="8 - 16 * overlap([start,start+duration],[11200,20000]) / duration",
            feedback_independent=True, amplitude_bound_digits=8, difference_with_quantization_allowance_digits=18,
            stiffness=65.536, stiffness_unit="digits/um",
            fixed_case="Original elastic case0, old landing, instantaneous XY") if args.challenge else None),
        rule_ubsan_checks_passed=True, integration_controls=0 if args.challenge else 7,
        integration_controls_passed=None if args.challenge else True,
        independent_oracle=oracle_result, independent_control_oracle=oracle_controls,
        independent_oracle_self_test=oracle_self_test,
        controls_sha256=hashlib.sha256((args.output_dir / "witness-controls.json").read_bytes()).hexdigest() if not args.challenge else None,
        control_observations_sha256=hashlib.sha256((args.output_dir / "witness-control-observations.jsonl").read_bytes()).hexdigest() if not args.challenge else None,
        results_sha256=hashlib.sha256(actual).hexdigest(),
        observations_sha256=hashlib.sha256(observation_path.read_bytes()).hexdigest(),
        event_fields=EVENT_FIELDS, event_counts=event_counts, input_sha256=inputs,
        outcomes_sha256=hashlib.sha256(outcomes_path.read_bytes()).hexdigest(),
        saved=sum(row["saved"] for row in outcomes), aborted=sum(not row["saved"] for row in outcomes),
        false_raw_cells=sum(row["false_raw_cells"] for row in outcomes),
        false_saved_cells=sum(row["false_saved_cells"] for row in outcomes),
        quiet_controls=len(quiet), quiet_controls_preserved=None if args.challenge else quiet_preserved,
        vetoes=sum(row["vetoes"] for row in outcomes), invalid_epochs=sum(row["invalid_epochs"] for row in outcomes),
        candidate_passes_frozen_controls=(quiet_preserved and not any(row["false_raw_cells"] for row in outcomes)) if mode else None,
        compiler_version=baseline_summary["compiler_version"],
        limitations=["Host-only directional contact evidence; no height estimate or physical calibration",
            "Positive-pair envelope remains 22 + .005*span digits; conservative span uses readAtMs+1",
            "Veto invokes existing bounded retries; it can change later time/noise phases and total motion/load",
            "ADC completion is not observed; only conversion start and result-read times are recorded",
            "Same sequence reused across a motion-free phase boundary is not an independent sample",
            "Existing dynamic plant and timing assumptions remain uncalibrated",
            "Host trace storage is unbounded diagnostic storage, not proposed firmware SRAM"])
    (args.output_dir / "witness-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(f"Witness {args.mode}: {trial_count} trials; {summary['saved']} saved / {summary['aborted']} aborted; "
          f"{summary['false_saved_cells']} false saved cells; {summary['vetoes']} vetoes; "
          f"result SHA256 {summary['results_sha256']}")


if __name__ == "__main__":
    main()
