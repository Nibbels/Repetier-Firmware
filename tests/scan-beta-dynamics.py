#!/usr/bin/env python3
"""Active beta scan on an unchanged independent dynamic plant and ADC aperture.

This is a finite sensitivity corpus, not a measured printer distribution.
The program under test is the actual ScanProbe/StrainGauge source, without
source substitutions or alternate policies. Physical truth is Plant.surface(),
never the history-dependent zero-force position Plant.freeSurface().

Default output is versioned tagged JSONL for the canonical host-test log. An
optional --output-dir also retains the exact rows, manifest and summary files.
Rejected cases stay in the denominator; accepted errors are reported without a
hardware accuracy pass threshold. Independent safety/control assertions remain.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "rfx000-scan-beta-dynamics-v1"
SOURCE_INPUTS = (
    "Repetier/ScanProbe.cpp", "Repetier/ScanProbe.h", "Repetier/RMathBounds.h",
    "Repetier/StrainGauge.cpp", "Repetier/StrainGauge.h", "Repetier/TwiTransfer.h",
    "Repetier/PressureMeasurement.h", "Repetier/ScanApproachBudget.h",
    "Repetier/ScanSettings.h", "Repetier/ScanSettings.cpp", "Repetier/CalibrationScan.h",
    "tests/scan-dynamic-plant.h", "tests/scan-dynamic-plant.cpp",
    "tests/scan-beta-dynamics.cpp", "tests/scan-beta-dynamics.py",
)
# Header-guard-only migration: model implementation and independent truth unchanged.
PLANT_SHA256 = "5a25ab67a59a76df2bc2eab76eafd3a7d6bed09eaf27a277f12a73a539150314"
TRUTH_UM = -499.609375
STEP_UM = 1000 / 1280
CLOCK_WRAP = 2 ** 32 - 201


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(directory):
    source = (ROOT / "Repetier/ScanProbe.cpp").read_text(encoding="utf-8")
    begin = source.index("namespace Calibration {")
    end = source.index("// Scan phases own", begin)
    # Only platform-only includes and the XY/UI wrapper tail are excluded.
    # No production token, state, setting or branch is rewritten.
    (directory / "probe.inc").write_text(source[begin:end] + "}\n", encoding="utf-8")
    gauge = (ROOT / "Repetier/StrainGauge.cpp").read_text(encoding="utf-8")
    (directory / "gauge.inc").write_text(gauge[gauge.index("namespace {"):], encoding="utf-8")
    settings = (ROOT / "Repetier/ScanSettings.cpp").read_text(encoding="utf-8")
    # Only the two common probe increments used by this fixed-plant replay.
    increments = [line for line in settings.splitlines()
                  if line.startswith(("constexpr float fastApproachMm = ",
                                      "constexpr float slowRetreatMm = "))]
    assert len(increments) == 2
    (directory / "settings.inc").write_text("\n".join(increments) + "\n", encoding="utf-8")
    common = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
              "-I", str(directory), "-I", str(ROOT / "tests"), "-I", str(ROOT / "Repetier")]
    units = directory / "plant-tests"
    subprocess.run(common + [str(ROOT / "tests/scan-dynamic-plant.cpp"), "-o", str(units)], check=True)
    subprocess.run([str(units)], check=True)
    binary = directory / "probe-model"
    subprocess.run(common + [str(ROOT / "tests/scan-beta-dynamics.cpp"), "-o", str(binary)], check=True)
    return binary, {name: sha256(directory / name) for name in ("probe.inc", "gauge.inc", "settings.inc")}


def case(name, scenario="elastic", stiffness=65.536, points=20, gate=True,
         prelude=0, baseline=500, seed=7, aperture=125, clock=CLOCK_WRAP, group="sensitivity"):
    return {"case_id": name, "scenario": scenario, "stiffness_digits_per_um": stiffness,
            "requested_points": points, "preflight": gate, "prelude_ms": prelude,
            "baseline_digits": baseline, "seed": seed, "aperture_ms": aperture,
            "clock_base": clock, "group": group}


def cases():
    result = []
    # Same flat geometry, stiffness, compliance and deterministic nuisance laws
    # as the earlier archived hinge/acquisition research. Acquisition is now
    # the selected beta, so former durations are not expected to match.
    for stiffness, label in ((65.536, "65"), (131.072, "131")):
        result.append(case("core-elastic-" + label, stiffness=stiffness, points=100, group="core"))
        result.append(case("core-relax73-" + label, "relax73", stiffness, 100, group="core"))
    for scenario in ("noise", "wave"):
        result.append(case("core-" + scenario + "-kernel", scenario, points=100, gate=False, group="core"))
        result.append(case("preflight-" + scenario, scenario, points=100, group="preflight"))
    for stiffness, label in ((65.536, "65"), (131.072, "131")):
        result.append(case("relax211-" + label, "relax211", stiffness, 12))
    # Existing lower-stiffness endpoint: the fixed trace capacity must refuse
    # safely if the new load target needs too many unloading coordinates.
    result.append(case("soft-elastic", stiffness=32.768, points=12))
    result.append(case("soft-relax73", "relax73", stiffness=32.768, points=12))
    result.append(case("play", "play"))
    for direction in ("+", "-"):
        result.append(case("preflight-drift" + direction, "drift" + direction, points=3, group="preflight"))
        result.append(case("kernel-drift" + direction, "drift" + direction, points=12, gate=False))
    result.append(case("preflight-combined", "combined", points=20, group="preflight"))
    result.append(case("kernel-combined", "combined", points=20, gate=False))
    result.append(case("late-release-kernel", "late-release", points=10, gate=False))
    result.append(case("late-release-gated", "late-release", points=10))
    for baseline in (-600, 500, 700):
        result.append(case("fixed-offset-" + str(baseline), baseline=baseline, gate=False, group="fixed-offset"))
    # Identical flat surface and physical parameters, changed absolute-time
    # nuisance phase only. First two runs train one correction; four remain
    # held out. No per-run plane or independent per-run centering is allowed.
    phases = (0, 17310, 101730, 210970, 318290, 402030)
    for scenario in ("noise", "combined"):
        for index, prelude in enumerate(phases):
            result.append(case(f"wander-{scenario}-{index}", scenario, gate=False, prelude=prelude,
                               group="scan-wander-" + scenario))
    result.append(case("aperture-fast", aperture=1000 / 11.5, group="cadence-control"))
    result.append(case("aperture-slow", aperture=1000 / 6.5, group="cadence-control"))
    result.append(case("clock-zero", gate=False, clock=0, group="clock-control"))
    for scenario in ("rail", "relative-overload", "lost-contact", "busy", "free-pulse", "no-contact-wave"):
        result.append(case("fault-" + scenario, scenario, points=3,
                           gate=scenario in ("rail", "lost-contact", "busy"), group="fault-control"))
    # Owner reports about +/-1 digit at the warm, free hotend. Only the
    # amplitude changes from the earlier deterministic noise sensitivity law;
    # this remains a synthetic range, not measured raw hardware samples.
    result.append(case("owner-quiet-noise", "quiet-noise", points=100, group="owner-range"))
    assert len({c["case_id"] for c in result}) == len(result)
    return result


def errors(values):
    if not values:
        return {"count": 0, "bias_um": None, "min_um": None, "max_um": None,
                "ptv_um": None, "max_abs_um": None, "rms_um": None,
                "max_about_mean_um": None, "ideal_constant_radius_um": None}
    mean = statistics.fmean(values)
    low, high = min(values), max(values)
    return {"count": len(values), "bias_um": mean, "min_um": low, "max_um": high,
            "ptv_um": high - low, "max_abs_um": max(abs(x) for x in values),
            "rms_um": math.sqrt(statistics.fmean(x * x for x in values)),
            "max_about_mean_um": max(abs(x - mean) for x in values),
            "ideal_constant_radius_um": (high - low) / 2}


def execute(binary, spec):
    args = [spec["scenario"], spec["stiffness_digits_per_um"], spec["requested_points"],
            int(spec["preflight"]), spec["prelude_ms"], spec["baseline_digits"], spec["seed"],
            spec["aperture_ms"], spec["clock_base"]]
    completed = subprocess.run([str(binary)] + [str(x) for x in args], capture_output=True,
                               text=True, timeout=30)
    assert completed.returncode == 0, (spec, completed.stdout, completed.stderr)
    row = json.loads(completed.stdout)
    row.update(spec)
    row["protocol"] = PROTOCOL
    assert row["status"] != "harness-timeout", row
    assert row["completed"] == len(row["points"]) <= spec["requested_points"]
    assert row["requested"] == spec["requested_points"]
    assert row["false_accepts"] == 0, row
    error_values, fit_error_values = [], []
    for p in row["points"]:
        # Independent truth calculation, without the temporary free surface.
        assert p["truth_um"] == TRUTH_UM
        error = p["mark_steps"] * STEP_UM - TRUTH_UM
        fit_error = p["fit_steps"] * STEP_UM - TRUTH_UM
        assert abs(error - p["error_um"]) < 1e-8
        assert p["executed_steps"] > p["mark_steps"]
        assert p["actual_um"] > p["free_surface_um"] and p["force_digits"] == 0
        assert p["point_peak_digits"] > 0 and p["loaded"] >= 3 and p["free"] >= 2
        assert p["fit_slope_digits_per_step"] > 0 and p["fit_sse"] >= 0
        error_values.append(error)
        fit_error_values.append(fit_error)
    row["error"] = errors(error_values)
    row["unrounded_fit_error"] = errors(fit_error_values)
    row["accepted_fraction"] = row["completed"] / spec["requested_points"]
    row["kernel_ms_per_accepted"] = row["kernel_ms"] / row["completed"] if row["completed"] else None
    if row["completed"]:
        assert row["min_endpoint_clearance_um"] > 0
    if spec["scenario"] in ("elastic", "quiet-noise"):
        # Linear elastic controls, with at most one digit of added noise in
        # the owner-range case; not a tolerance fitted to SLS or disturbances.
        # Signed nearest-step quantization contributes at most half a step;
        # allow one full step for quantized ADC and binary32 fit arithmetic.
        assert row["status"] == "done" and row["completed"] == spec["requested_points"], row
        assert row["error"]["max_abs_um"] <= STEP_UM, row
        assert row["peak_force_digits"] < 8000 and row["peak_adc_abs"] < 10000, row
    if spec["scenario"] in ("rail", "busy", "lost-contact", "relative-overload"):
        assert row["completed"] == 0 and row["abort"] in (17, 18), row
    if spec["scenario"] in ("free-pulse", "no-contact-wave"):
        assert row["completed"] == 0 and row["peak_force_digits"] == 0, row
    if spec["scenario"] in ("drift+", "drift-") and spec["preflight"]:
        assert row["status"] == "preflight-failed" and row["abort"] == 22 and row["moves"] == 0, row
    return row


def wander_summary(rows):
    # Selection is by declared corpus order, never acceptance or outcome.
    training, held_out = rows[:2], rows[2:]
    accepted_training = [p["error_um"] for r in training for p in r["points"]]
    complete_training = all(r["status"] == "done" for r in training)
    # A biased accepted prefix cannot stand in for either requested training
    # run. Report the missing frozen-reference experiment explicitly.
    offset = -statistics.fmean(accepted_training) if complete_training else None
    held_errors = [p["error_um"] + offset for r in held_out for p in r["points"]] if offset is not None else []
    means = [r["error"]["bias_um"] for r in rows if r["completed"]]
    return {"training_case_ids": [r["case_id"] for r in training],
            "held_out_case_ids": [r["case_id"] for r in held_out],
            "training_complete_runs": sum(r["status"] == "done" for r in training),
            "training_requested_runs": len(training),
            "training_accepted_points": len(accepted_training),
            "training_requested_points": sum(r["requested_points"] for r in training),
            "frozen_correction_um": offset,
            "held_out_complete_runs": sum(r["status"] == "done" for r in held_out),
            "held_out_requested_runs": len(held_out),
            "held_out_accepted_points": sum(r["completed"] for r in held_out),
            "held_out_requested_points": sum(r["requested_points"] for r in held_out),
            "held_out_error_after_frozen_correction": errors(held_errors),
            "accepted_run_mean_span_um": max(means) - min(means) if means else None,
            "limitation": "run-mean span is conditional on accepted prefixes; frozen correction requires two complete training runs; no imputation, per-run correction or fitted plane"}


def summarize(rows):
    fixed = [r for r in rows if r["group"] == "fixed-offset"]
    assert len(fixed) == 3
    marks = [[p["mark_steps"] for p in r["points"]] for r in fixed]
    assert marks[0] == marks[1] == marks[2], "quiet fixed signal offset changed fitted geometry"
    zero = next(r for r in rows if r["case_id"] == "clock-zero")
    wrapped = next(r for r in fixed if r["baseline_digits"] == 500)
    assert [p["mark_steps"] for p in zero["points"]] == [p["mark_steps"] for p in wrapped["points"]]
    assert zero["moves"] == wrapped["moves"] and zero["elapsed_ms"] == wrapped["elapsed_ms"]
    return {"protocol": PROTOCOL, "cases": len(rows),
            "completed_runs": sum(r["status"] == "done" for r in rows),
            "requested_points": sum(r["requested_points"] for r in rows),
            "accepted_points": sum(r["completed"] for r in rows),
            "false_accepts": sum(r["false_accepts"] for r in rows),
            "denominator_note": "requested diagnostic point budgets; stops retain uncompleted points; these deliberately selected cases are not a printer-population probability estimate",
            "peak_force_digits": max(r["peak_force_digits"] for r in rows),
            "all_accepted_error": errors([p["error_um"] for r in rows for p in r["points"]]),
            "fixed_signal_offset_control": "identical elastic marks for -600, +500, +700 digits",
            "clock_control": "identical marks, motion count and elapsed time across uint32 wrap",
            "scan_wander": {scenario: wander_summary([r for r in rows if r["group"] == "scan-wander-" + scenario])
                            for scenario in ("noise", "combined")},
            "qualification": "host sensitivity diagnostic; no measured printer population, AVR timing or hardware qualification"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    hashes = {path: sha256(ROOT / path) for path in SOURCE_INPUTS}
    assert hashes["tests/scan-dynamic-plant.h"] == PLANT_SHA256, "independent plant changed"
    specs = cases()
    manifest = {"protocol": PROTOCOL, "row_tag": "SCAN_BETA_ROW", "source_sha256": hashes,
                "model": {"steps_per_mm": 1280, "surface_um": TRUTH_UM, "initial_command_um": 1000,
                          "step_duration_us": 200, "clearance_mm": .2, "physical_polarity": -1,
                          "adc": "integral of independent raw signal over each actual conversion aperture",
                          "bus_transfer_duration_us": 0, "foreground_service_ms": 1,
                          "maximum_dispatch_interval_ms": 10,
                          "noise": "physical-time hash bins, amplitude8/bin73ms; owner quiet-range amplitude1/bin73ms; combined amplitude4/bin37ms",
                          "wave": "amplitude12digits, period1700ms",
                          "sls": "relaxedFraction0.5/tau73or211ms; combined0.65/tau137ms",
                          "late_release": "fixed +8/-8/+8 digits at physical11200/20000ms; not beta-retimed"},
                "scope": ["actual selected beta source; no source mutation or production selector",
                          "one repeated flat physical point; no XY, homing, mesh save or full caller retry integration",
                          "preflight=false is a conditional point-kernel diagnostic, never a firmware option",
                          "stop at first failed point; preserve accepted prefix and requested denominator",
                          "freeSurface is diagnostic only; geometry truth remains the constant surface",
                          "SSE is reported; a low residual is not an accuracy certificate"],
                "stop_diagnostic": {"recomputed_fit_status": ["Incomplete", "Ready", "Invalid", "Overflow",
                                                                "NoKink", "Unsupported", "Unstable", "OutOfRange", "Pending"],
                                    "meaning": "enum ordinals use this manifest's mapping, not a prior run's; read-only fit recomputation at stop, not the recorded production failure cause; cached extrema may belong to a prior successful window"},
                "parameter_provenance": {"dynamic_source": "tools/scan-dynamic-model.py at f2c70a17 (retired research)",
                                         "hinge_source_commit": "af0e514ab4d508bf8b4132f200ee141f32a54de6",
                                         "hinge_n2_observations_sha256": "1288d7bc4a0244560468ba50f85933714873ec37569c71750068eb42d89454b3"},
                "cases": specs}
    with tempfile.TemporaryDirectory(prefix="rfx-beta-dynamics-") as temp:
        binary, includes = build(Path(temp))
        manifest["extracted_includes_sha256"] = includes
        manifest["compiler"] = subprocess.run([os.environ.get("CXX", "c++"), "--version"],
                                                check=True, capture_output=True, text=True).stdout.splitlines()[0]
        print("SCAN_BETA_MANIFEST " + encoded(manifest), flush=True)
        rows = []
        for spec in specs:
            row = execute(binary, spec)
            rows.append(row)
            print("SCAN_BETA_ROW " + encoded(row), flush=True)
    summary = summarize(rows)
    assert hashes == {path: sha256(ROOT / path) for path in SOURCE_INPUTS}, "test inputs changed during run"
    print("SCAN_BETA_SUMMARY " + encoded(summary), flush=True)
    # Keep exact bytes so an archived canonical stdout extraction has a stable
    # counterpart; files are optional and never written in the repository.
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "manifest.json").write_text(encoded(manifest) + "\n", encoding="utf-8")
        (args.output_dir / "observations.jsonl").write_text("".join(encoded(r) + "\n" for r in rows), encoding="utf-8")
        (args.output_dir / "summary.json").write_text(encoded(summary) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
