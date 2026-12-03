#!/usr/bin/env python3
"""Research the actual probe against a time-dependent, independent plant.

No firmware edit or selector. Exact source extraction fails closed if anchors
change. Failed/biased trials remain in the output, including absent-contact
counterexamples. Parameters describe sensitivity cases, not a measured printer
population or certified mechanical envelope. See dynamic-model-research.md.
"""
import argparse
import csv
import hashlib
import itertools
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ("old", "um12_5", "um25", "fine3", "fine6")
SOURCE_INPUTS = (
    "Repetier/ScanProbe.cpp", "Repetier/ScanProbe.h",
    "Repetier/StrainGauge.cpp", "Repetier/StrainGauge.h",
    "Repetier/TwiTransfer.h", "Repetier/PressureMeasurement.h",
    "Repetier/ScanApproachBudget.h", "Repetier/ScanSettings.h",
    "Repetier/ScanSettings.cpp",
    "Repetier/CalibrationScan.h", "tests/scan-dynamic-plant.h",
    "tests/scan-dynamic-plant.cpp", "tests/scan-dynamic-model.cpp",
    "tools/scan-dynamic-model.py",
)


def build(directory):
    source = (ROOT / "Repetier/ScanProbe.cpp").read_text()
    begin = source.index("namespace Calibration {")
    end = source.index("// Scan phases own", begin)
    probe = source[begin:end] + "}\n"
    anchor = """    const int32_t requested = fine ? -int32_t(probeSettings().slowApproachSteps)
                                   : -3L * probeSettings().fastApproachSteps;"""
    replacement = """    const int32_t requested = candidateRequest(fine, lastProbeZ_, currentZ,
        fine ? -int32_t(probeSettings().slowApproachSteps)
             : -3L * probeSettings().fastApproachSteps);"""
    assert probe.count(anchor) == 1, "approach request anchor changed"
    (directory / "probe.inc").write_text(probe.replace(anchor, replacement))
    gauge = (ROOT / "Repetier/StrainGauge.cpp").read_text()
    (directory / "gauge.inc").write_text(gauge[gauge.index("namespace {"):])
    settings = (ROOT / "Repetier/ScanSettings.cpp").read_text()
    (directory / "settings.inc").write_text("\n".join(
        line for line in settings.splitlines() if line.startswith("constexpr ")) + "\n")
    common = ["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
              "-I", str(directory), "-I", str(ROOT / "tests"), "-I", str(ROOT / "Repetier")]
    units = directory / "plant-tests"
    subprocess.run(common + [str(ROOT / "tests/scan-dynamic-plant.cpp"), "-o", str(units)], check=True)
    subprocess.run([str(units)], check=True)
    binary = directory / "probe-model"
    subprocess.run(common + [str(ROOT / "tests/scan-dynamic-model.cpp"), "-o", str(binary)], check=True)
    return binary


def case(cohort, scenario="elastic", scale=1280, stiffness=65.536, duration=125,
         phase=.390625, seed=7, settle=100, step_us=200, mode="aperture",
         polarity=-1, retreat_um=100, points=3, clock=2**32-201):
    return dict(cohort=cohort, scenario=scenario, scale=scale, stiffness=stiffness,
                duration=duration, phase=phase, seed=seed, settle=settle,
                step_us=step_us, mode=mode, polarity=polarity,
                retreat_um=retreat_um, requested_points=points, clock=clock)


def cases(quick=False):
    if quick:
        return [case("quick", s) for s in ("elastic", "relax73", "play", "combined", "free-pulse")]
    result = []
    # Datasheet rate extrema/typical, fixed per device run. The physical truth
    # phases are held in um while calibration changes; not re-snapped to steps.
    for scale, stiffness, duration, phase in itertools.product(
            (640, 1280, 2560), (32.768, 131.072), (1000/11.5, 125, 1000/6.5),
            (0, .09765625, .390625, .68359375)):
        result.append(case("elastic", scale=scale, stiffness=stiffness, duration=duration, phase=phase))
    for scenario in ("relax31", "relax73", "relax211", "play", "drift+", "drift-", "wave", "noise", "combined"):
        seeds = (7, 41, 97) if scenario in ("noise", "combined") else (7,)
        for stiffness, duration, polarity, seed in itertools.product(
                (32.768, 131.072), (125, 1000/6.5), (-1, 1), seeds):
            result.append(case("dynamics", scenario, stiffness=stiffness, duration=duration,
                               polarity=polarity, seed=seed))
    # Controls change only ADC aperture semantics, not mechanics, noise process,
    # quantizer, cadence, motion trace generation or initial conditions.
    for scenario, mode in itertools.product(
            ("elastic", "relax73", "drift+", "noise", "wave", "combined", "free-pulse"),
            ("aperture", "snapshot")):
        result.append(case("adc-ablation", scenario, mode=mode, seed=41))
    for scenario, step_us in itertools.product(("elastic", "relax73", "combined"), (0, 200, 1000)):
        result.append(case("motion-ablation", scenario, step_us=step_us))
    for scenario in ("elastic", "relax73", "combined"):
        result.append(case("clock-control", scenario, clock=0))
        result.append(case("clock-control", scenario, clock=2**32-201))
    # Outside the assumed stiffness/timing envelope: no assertion that the
    # independent physical force remains below a software threshold.
    for stiffness, duration in itertools.product((131.072, 262.144), (125, 190)):
        result.append(case("envelope-stress", stiffness=stiffness, duration=duration))
    for scenario in ("free-pulse", "rail", "relative-overload", "lost-contact", "busy"):
        result.append(case("fault-counterexample", scenario))
    return result


def run_one(binary, parameters, policy):
    p = parameters
    args = [policy, p["scenario"], p["scale"], p["stiffness"], p["duration"], p["phase"],
            p["seed"], p["settle"], p["step_us"], p["mode"], p["polarity"], p["retreat_um"],
            p["requested_points"], p["clock"]]
    completed = subprocess.run([str(binary)] + list(map(str, args)), text=True,
                               capture_output=True, timeout=30)
    if completed.returncode:
        raise RuntimeError(f"Harness failure, arguments={args!r}\n{completed.stdout}\n{completed.stderr}")
    row = json.loads(completed.stdout)
    assert row["status"] != "harness-timeout", (p, policy, row)
    if not row["measured"]:
        row["max_error_um"] = row["mean_error_um"] = row["max_gap_um"] = None
    row.update(p, policy=policy)
    if p["cohort"] == "elastic":
        assert row["completed"] == p["requested_points"] and row["false_accepts"] == 0, row
        # Only the independently solvable elastic/quiet control has an accuracy
        # assertion. Dynamic failures are retained, never silently excluded.
        assert row["max_error_um"] <= 1000/p["scale"] + 5/p["stiffness"] + 1e-6, row
    if p["scenario"] in ("rail", "busy", "lost-contact", "relative-overload"):
        assert row["status"] != "done" and row["abort"] != 0, row
    return row


def summarize(rows):
    paired = []
    baselines = {r["case_id"]: r for r in rows if r["policy"] == "old"}
    groups = {}
    for row in rows:
        groups.setdefault((row["cohort"], row["policy"]), []).append(row)
        if row["policy"] == "old":
            continue
        old = baselines[row["case_id"]]
        complete = row["completed"] == row["requested_points"] and old["completed"] == old["requested_points"]
        diagnostic = complete and not (row["false_accepts"] or old["false_accepts"]) \
            and max(row["max_error_um"], old["max_error_um"]) <= 2
        paired.append(dict(case_id=row["case_id"], cohort=row["cohort"], scenario=row["scenario"],
                           policy=row["policy"], both_complete=complete,
                           both_within_2um_no_false=diagnostic,
                           reference_status=old["status"], candidate_status=row["status"],
                           reference_false_accepts=old["false_accepts"], candidate_false_accepts=row["false_accepts"],
                           gain_ms=old["elapsed_ms"]-row["elapsed_ms"] if complete else None,
                           peak_change_digits=row["peak_force_digits"]-old["peak_force_digits"],
                           reference_error_um=old["max_error_um"], candidate_error_um=row["max_error_um"]))
    summaries = []
    for (cohort, policy), group in groups.items():
        pairs = [p for p in paired if p["cohort"] == cohort and p["policy"] == policy]
        times = [p["gain_ms"] for p in pairs if p["both_complete"]]
        diagnostic_times = [p["gain_ms"] for p in pairs if p["both_within_2um_no_false"]]
        errors = [r["max_error_um"] for r in group if r["max_error_um"] is not None]
        summaries.append(dict(cohort=cohort, policy=policy, attempts=len(group),
                              complete=sum(r["completed"] == r["requested_points"] for r in group),
                              any_false_accept=sum(r["false_accepts"] > 0 for r in group),
                              any_error_gt_2um=sum(e > 2 for e in errors),
                              worst_error_um=max(errors) if errors else None,
                              peak_force_digits=max(r["peak_force_digits"] for r in group),
                              peak_regression_pairs=sum(p["peak_change_digits"] > 1e-6 for p in pairs),
                              complete_within_2um_no_false=sum(
                                  r["completed"] == r["requested_points"] and not r["false_accepts"]
                                  and r["max_error_um"] is not None and r["max_error_um"] <= 2 for r in group),
                              timed_pairs=len(times), faster=sum(t > .001 for t in times),
                              slower=sum(t < -.001 for t in times),
                              mean_gain_ms=statistics.mean(times) if times else None,
                              worst_gain_ms=min(times) if times else None,
                              diagnostic_timed_pairs=len(diagnostic_times),
                              diagnostic_mean_gain_ms=statistics.mean(diagnostic_times) if diagnostic_times else None,
                              diagnostic_worst_gain_ms=min(diagnostic_times) if diagnostic_times else None))
    # Same physics through uint32 rollover must remain identical. Compare every
    # observation and output metric, not only the final return status.
    controls = {}
    parameter_keys = set(case("dummy")) | {"case_id", "policy"}
    for r in rows:
        if r["cohort"] == "clock-control":
            value = {k: v for k, v in r.items() if k not in parameter_keys}
            key = (r["policy"], r["scenario"])
            if key in controls:
                assert controls[key] == value, (key, controls[key], value)
            else:
                controls[key] = value
    return summaries, paired


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="small local diagnostic; not the qualification sweep")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix="scan-dynamic-") as temporary:
        binary = build(Path(temporary))
        raw_path = args.output_dir / "dynamic-results.jsonl"
        with raw_path.open("w") as raw:
            for case_id, parameters in enumerate(cases(args.quick)):
                for policy in POLICIES:
                    row = run_one(binary, parameters, policy)
                    row["case_id"] = case_id
                    rows.append(row)
                    raw.write(json.dumps(row, sort_keys=True) + "\n")
                if (case_id+1) % 25 == 0:
                    print(f"Completed {case_id+1} physical cases / {len(rows)} paired trials", flush=True)
    summaries, pairs = summarize(rows)
    manifest = dict(source_commit=os.environ.get("GITHUB_SHA", "local-diagnostic"),
                    quick=args.quick, trials=len(rows), summaries=summaries,
                    input_sha256={p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCE_INPUTS},
                    results_sha256=hashlib.sha256(raw_path.read_bytes()).hexdigest(),
                    limitations=["Uncalibrated mechanical/noise sensitivity parameters; no probability weighting",
                                 "Digits-equivalent force, no Newton or permissible-load calibration",
                                 "Actual gauge/probe; mocked bus and constant-rate motion, no actual HBS caller",
                                 "No XY swept path, homing, heater, ISR jitter or mechanical inertia",
                                 "2 um error/20 um free-gap flags are diagnostics, not acceptance limits"])
    (args.output_dir/"dynamic-summary.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    with (args.output_dir/"dynamic-pairs.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(pairs[0]))
        writer.writeheader(); writer.writerows(pairs)
    for s in summaries:
        print(json.dumps(s, sort_keys=True))
    print(f"Retained {len(rows)} trials including failures; results SHA256 {manifest['results_sha256']}")


if __name__ == "__main__":
    main()
