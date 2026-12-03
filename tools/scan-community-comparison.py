#!/usr/bin/env python3
"""Bounded Community/current point-kernel experiment, not full HBS timing.

Community bodies are extracted unchanged from the pinned source; both arms
share timed mechanical truth, step events, quantization and 125-ms apertures.
Only the old ADC runs continuously, independently of repeated register reads.
No production firmware is modified. Failed/partial runs remain in the output.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LEGACY_COMMIT = "49a60a97eefb5dbd5b5eeea4344f090979c2d070"
LEGACY_BLOBS = {
    "RF.cpp": "47d1b360696193d89de5badd188d2af9d3021213",
    "RF.h": "782bba83db9b43b297238bf6ce4ac70498b835be",
    "RF1000.h": "0463e23810f5f85ee2f249c6a09f4c50abfdb199",
}
LEGACY_FUNCTIONS = (
    "initStrainGauge", "readStrainGauge", "adjustPressureLimits",
    "testIdlePressure", "readAveragePressure", "moveZPlusDownFast",
    "moveZPlusDownSlow", "moveZMinusUpFast", "moveZMinusUpSlow",
)
CURRENT_INPUTS = (
    "Repetier/ScanProbe.cpp", "Repetier/ScanProbe.h",
    "Repetier/ScanSettings.cpp", "Repetier/ScanSettings.h",
    "Repetier/StrainGauge.cpp", "Repetier/StrainGauge.h",
    "Repetier/PressureMeasurement.h", "Repetier/ScanApproachBudget.h",
    "Repetier/CalibrationScan.h", "Repetier/TwiTransfer.h", "Repetier/RF1000.h",
    "tests/scan-dynamic-plant.h", "tests/scan-community-comparison.cpp",
    "tools/scan-community-comparison.py",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def blob_sha1(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def function(source, name):
    """Keep the source bytes of a complete top-level function, without edits."""
    matches = list(re.finditer(r"^(?:void|short) " + name + r"\([^\n]*", source, re.M))
    assert len(matches) == 1, (name, "missing or ambiguous definition")
    begin = matches[0].start()
    if name == "adjustPressureLimits":
        end = source.index("\n}\n", begin) + 2
    else:
        marker = "} // " + name
        end = source.index(marker, begin) + len(marker)
    return source[begin:end] + "\n"


def define_line(source, name):
    found = re.findall(r"^#define " + re.escape(name) + r"\s+[^\n]+", source, re.M)
    assert len(found) == 1, (name, "missing or ambiguous default")
    return found[0]


def define_value(line):
    return line.split("//", 1)[0].split(None, 2)[2].strip()


def build(legacy_root, output):
    directory = output / "build"
    directory.mkdir(parents=True, exist_ok=True)
    legacy = legacy_root / "Repetier"
    for name, expected in LEGACY_BLOBS.items():
        actual = blob_sha1((legacy / name).read_bytes())
        assert actual == expected, f"{name}: expected pinned blob {expected}, got {actual}"
    source = (legacy / "RF.cpp").read_text()
    fragments = {name: function(source, name) for name in LEGACY_FUNCTIONS}
    (directory / "legacy.inc").write_text("\n".join(fragments.values()))
    machine = (legacy / "RF1000.h").read_text()
    rf = (legacy / "RF.h").read_text()
    names = (
        "Z_ENDSTOP_DRIVE_OVER", "HEAT_BED_SCAN_Z_START_MM",
        "HEAT_BED_SCAN_CONTACT_PRESSURE_DELTA", "HEAT_BED_SCAN_RETRY_PRESSURE_DELTA",
        "HEAT_BED_SCAN_IDLE_PRESSURE_DELTA", "HEAT_BED_SCAN_UP_FAST_MM",
        "HEAT_BED_SCAN_DOWN_FAST_MM", "HEAT_BED_SCAN_UP_SLOW_MM",
        "HEAT_BED_SCAN_DOWN_SLOW_MM", "HEAT_BED_SCAN_FAST_STEP_DELAY_MS",
        "HEAT_BED_SCAN_SLOW_STEP_DELAY_MS", "HEAT_BED_SCAN_IDLE_DELAY_MS",
        "HEAT_BED_SCAN_RETRIES", "HEAT_BED_SCAN_PRESSURE_READS",
        "HEAT_BED_SCAN_PRESSURE_TOLERANCE", "HEAT_BED_SCAN_PRESSURE_READ_DELAY_MS",
    )
    definitions = [define_line(machine, name) for name in names]
    reasons = ("AVERAGE_PRESSURE", "SCAN_OVER_START", "SCAN_TOO_UNEVEN",
               "SCAN_STEP_DELTA_OUT_OF_RANGE", "REACHED_MAX_COMPENSATION")
    definitions += [define_line(rf, "SCAN_ABORT_REASON_" + name) for name in reasons]
    (directory / "legacy-settings.inc").write_text("\n".join(definitions) + "\n")
    # These two machine settings intentionally agree in both pinned trees;
    # fail closed instead of silently substituting historical defaults later.
    current_machine = (ROOT / "Repetier/RF1000.h").read_text()
    for name in ("HEAT_BED_SCAN_DOWN_FAST_MM", "Z_ENDSTOP_DRIVE_OVER"):
        assert define_value(define_line(machine, name)) == define_value(define_line(current_machine, name))
    current = (ROOT / "Repetier/ScanProbe.cpp").read_text()
    begin = current.index("namespace Calibration {")
    end = current.index("// Scan phases own", begin)
    (directory / "probe.inc").write_text(current[begin:end] + "}\n")
    gauge = (ROOT / "Repetier/StrainGauge.cpp").read_text()
    (directory / "gauge.inc").write_text(gauge[gauge.index("namespace {"):])
    settings = (ROOT / "Repetier/ScanSettings.cpp").read_text()
    (directory / "settings.inc").write_text("\n".join(
        line for line in settings.splitlines() if line.startswith("constexpr ")) + "\n")
    binary = directory / "community-comparison"
    command = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
               "-I", str(directory), "-I", str(ROOT / "tests"), "-I", str(ROOT / "Repetier"),
               str(ROOT / "tests/scan-community-comparison.cpp"), "-o", str(binary)]
    subprocess.run(command, check=True)
    compiler_version = subprocess.run([command[0], "--version"], text=True,
                                      capture_output=True, check=True).stdout.strip()
    source_commit = os.environ.get("GITHUB_SHA")
    if not source_commit:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                text=True, capture_output=True)
        source_commit = commit.stdout.strip() if commit.returncode == 0 else None
    return binary, {
        "source_commit": source_commit,
        "compiler_version": compiler_version,
        "compile_command": command,
        "legacy_functions_sha256": {name: sha256(text.encode()) for name, text in fragments.items()},
        "legacy_inputs": {name: {"git_blob": blob_sha1((legacy / name).read_bytes()),
                                 "sha256": sha256((legacy / name).read_bytes())}
                          for name in ("RF.cpp", "RF.h", "RF1000.h")},
        "current_inputs_sha256": {name: sha256((ROOT / name).read_bytes()) for name in CURRENT_INPUTS},
        "current_inputs_git_blobs": {name: blob_sha1((ROOT / name).read_bytes()) for name in CURRENT_INPUTS},
        "generated_includes": {
            name: {"sha256": sha256((directory / name).read_bytes()),
                   "git_blob": blob_sha1((directory / name).read_bytes())}
            for name in ("legacy.inc", "legacy-settings.inc", "probe.inc", "gauge.inc", "settings.inc")
        },
        "legacy_definitions": definitions,
    }


def summarize(row):
    values = [point["geometry_error_um"] for point in row["points"] if point["measured"]]
    completed = [point for point in row["points"] if point["completed"]]
    row["execution_status"] = (
        "complete" if row["completed_points"] == row["requested_points"] else
        "retry_requested_partial_series" if row["retry_requested"] else
        "aborted_partial_series" if row["abort_reason"] else
        "failed_partial_series")
    row["elapsed_endpoint"] = (
        "final_retreat_complete" if row["execution_status"] == "complete" else
        "first_retry_request_no_recovery" if row["retry_requested"] else
        "point_helper_failure_no_caller_recovery")
    row["measured_without_physical_contact"] = sum(
        point["measured"] and point["peak_force_digits"] == 0 for point in row["points"])
    if values:
        lo, hi = min(values), max(values)
        correction = -(lo + hi) / 2
        bounded = max(-50, min(50, correction))
        row["geometry_summary"] = {
            "measured_count": len(values), "min_um": lo, "max_um": hi,
            "max_abs_um": max(abs(x) for x in values),
            "rms_um": (sum(x*x for x in values)/len(values))**.5,
            "peak_to_valley_um": hi-lo, "best_constant_correction_um": correction,
            "minimax_residual_um": (hi-lo)/2,
            "best_correction_within_50um": bounded,
            "minimax_residual_within_50um": max(abs(lo+bounded), abs(hi+bounded)),
        }
    row["phase_totals_us"] = {key: sum(point[key] for point in row["points"])
                               for key in ("prepare_us", "measure_us", "retreat_us")}
    row["first_point_us"] = (sum(row["points"][0][key] for key in row["phase_totals_us"])
                             if row["points"] else None)
    later = [sum(point[key] for key in row["phase_totals_us"]) for point in completed[1:]]
    row["later_completed_point_time_us"] = {
        "count": len(later), "min": min(later) if later else None,
        "max": max(later) if later else None, "mean": statistics.mean(later) if later else None,
        "sum": sum(later),
    }
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--suite", choices=("smoke", "quiet", "controls"), default="quiet")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    binary, provenance = build(args.legacy_root.resolve(), output)
    cases = [("elastic", 65.536, 1, 0)]
    if args.suite != "smoke":
        cases += [(scenario, stiffness, 100, 0)
                  for scenario in ("elastic", "relax73") for stiffness in (65.536, 131.072)]
    if args.suite == "controls":
        cases += [(scenario, 65.536, 100, 0) for scenario in ("noise", "wave")]
        cases += [("elastic", 65.536, 1, prelude) for prelude in (31, 62, 93)]
    results = []
    for scenario, stiffness, count, prelude in cases:
        for arm in ("community", "current"):
            command = [str(binary), arm, scenario, str(stiffness), str(count), str(prelude)]
            run = subprocess.run(command, text=True, capture_output=True, timeout=60)
            if run.returncode:
                raise RuntimeError(f"{command}: exit {run.returncode}\n{run.stderr}")
            row = summarize(json.loads(run.stdout))
            results.append(row)
            print(f"{arm} {scenario} K={stiffness} points={count} prelude={prelude}: "
                  f"completed={row['completed_points']} elapsed_us={row['elapsed_us']} "
                  f"peak_force_digits={row['peak_force_digits']}", flush=True)
    metadata = {
        "schema": "community-current-point-kernel-v1", "legacy_commit": LEGACY_COMMIT,
        "suite": args.suite, "scope": "Repeated point kernel; no XY, homing, mesh, save or print execution",
        "physical_model": {"steps_per_mm": 1280, "initial_command_um": 1000,
                           "initial_actual_um": 1000, "fixed_surface_um": -499.609375,
                           "initial_free_gap_um": 1499.609375, "retreat_um": 200,
                           "step_interval_us": 200, "event_order": "advance clock then apply step",
                           "adc_aperture_ms": 125, "baseline_digits": 500, "polarity": -1,
                           "current_service_tick_ms": 1, "current_dispatch_ms": 10,
                           "i2c_transaction_duration_us": 0},
        "startup": "Both start at t=0 without a valid ADC result; Community starts continuous acquisition, current executes its real configure/trigger sequence. Prelude advances the same physical clock and acquisition; no reset at points.",
        "legacy_adc": "Continuous 125-ms apertures restart at completion; I2C reads only the held quantized result. Initial held code 0 is invalid until completion; baseline delay excludes it.",
        "limitations": ["Ideal 200-us motor step events; neither production executor nor mechanical inertia/ISR jitter executed",
                        "Legacy periodic hook is a no-op: general historical periodic emergency-stop handling is not executed; neither arm executes the actual StepExecutor, endstop/homing control or hardware interrupt timing",
                        "Current asynchronous TWI adapter has zero bus duration but foreground service ticks; historical Wire calls have zero bus duration",
                        "Historical digit zero/print compensation disabled; no active print compensation is part of this unloaded scan experiment",
                        "Old point helper sequence corresponds to HBS states 50-55; full caller and retry-home policy not executed",
                        "One fixed substep geometric surface phase; bounded prelude controls vary acquisition start relative to preparation, not physical surface phase",
                        "Model force is ADC-digits-equivalent, not calibrated physical force; model parameters are not a validated printer envelope"],
        "provenance": provenance, "results": results,
    }
    (output / "results.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (output / "results.jsonl").write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in results))


if __name__ == "__main__":
    main()
