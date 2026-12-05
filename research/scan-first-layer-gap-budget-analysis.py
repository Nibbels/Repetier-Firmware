#!/usr/bin/env python3
"""Post-process pinned RFx000 raw results; never execute the plant or firmware.

Each complete saved grid is assessed at its 100 original measured nodes using
stored z_steps, the final modeled homing origin, and the geometric truth.
Corrections are ideal real-valued constants, not commands or UI capabilities.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path
import tarfile


EXPECTED = {
    "scan-dynamic-caller-results.jsonl.gz":
        "a25a42341261b3e079f5b11ad8b9136929e2b2f1f33a690055f4793ecd2ab683",
    "scan-contact-witness-active-results.tar.gz":
        "560077c4cdcc14391a50a6ae60a7f1cfc6886b4bc63c91c5526f0ade1b6b5f39",
    "scan-contact-witness-late-release-results.tar.gz":
        "98f25c3c31aeb678e887a50f59d3c09c76eed1f4952e6f05f55b2ac6cb68ab94",
}
RAW_HASHES = {
    "observe": "d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3",
    "directional_both": "15c381b4c70f6f0292589988572bba118baab87ae0a7ae86db9cbcbcfa2897a0",
    "directional_repeat_both": "e3d8ee7bde9a4c628d9b921999e215ba0ab5f203b10fccfe6efa2c27a3c9f2dc",
    "late_release_all_modes": "5c17ddfdec3bf9f75e8dc038d6ef929d41029c5f913d331b3490744f0ef925d8",
}
BUDGETS = (5, 10, 20)
CORRECTION_BOUND = 50
STEPS_PER_MM = 1280
TRUTH_UM = -499.609375


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned(path):
    data = path.read_bytes()
    assert sha256(data) == EXPECTED[path.name], path
    return data


def read_archive(path):
    read_pinned(path)
    with tarfile.open(path, "r:gz") as archive:
        files = {m.name: archive.extractfile(m).read()
                 for m in archive.getmembers() if m.isfile()}
    manifest = json.loads(files["manifest.json"])
    for name, digest in manifest["files_sha256"].items():
        assert sha256(files[name]) == digest, name
    return files, manifest


def parse_raw(data, mode):
    assert sha256(data) == RAW_HASHES[mode], mode
    return [json.loads(line) for line in data.splitlines()]


def close(actual, expected):
    assert abs(actual - expected) < 2e-8, (actual, expected)


def analyze_row(row):
    # This pinned corpus has a zero initial origin and a zero post-home shift.
    # The fixture sets the latter whenever homedZ > 1, including the final home.
    # Deliberately reject other datasets rather than guessing a final frame.
    assert row["home_shift_um"] == 0
    assert all(c["home_um"] == 0 for c in row["commits"])
    final_home_um = 0
    point_commits = [c for c in row["commits"] if not c["missing"]]
    errors = []
    gaps = []
    for c in point_commits:
        assert c["truth_um"] == TRUTH_UM
        error = 1000 * c["z_steps"] / STEPS_PER_MM + final_home_um - c["truth_um"]
        close(error, c["error_um"])
        gap = c["actual_um"] - c["free_surface_um"]
        close(gap, c["gap_um"])
        errors.append(error)
        gaps.append(gap)
    assert len(point_commits) == row["raw_cells"]
    if errors:
        close(max(map(abs, errors)), row["final_frame_error_um"])
        close(max(map(abs, errors)), row["max_error_um"])
    result = {k: row[k] for k in (
        "case_id", "policy", "scenario", "stiffness", "wave_onset_ms",
        "home_wait_ms", "home_shift_um", "timed_xy", "status", "saved",
        "abort_name", "raw_cells", "false_raw_cells", "false_saved_cells",
        "homes_z", "retry_homes", "reloaded_at_ms")}
    result["final_modeled_home_origin_um"] = final_home_um
    # Partial publications from aborted attempts are not assessed as saved grids.
    if not row["saved"]:
        result["saved_grid_metrics"] = None
        return result
    assert row["status"] == "saved" and row["abort"] == 0
    assert len(point_commits) == 100
    assert {(c["x"], c["y"]) for c in point_commits} == {
        (x, y) for x in range(10) for y in range(10)}
    assert row["homes_z"] >= 2 and row["reloaded_at_ms"] == -1
    low, high = min(errors), max(errors)
    midpoint, ptv = (low + high) / 2, high - low
    correction = -midpoint
    constrained = min(CORRECTION_BOUND, max(-CORRECTION_BOUND, correction))
    residual = max(abs(low + correction), abs(high + correction))
    constrained_residual = max(abs(low + constrained), abs(high + constrained))
    assert residual == ptv / 2
    assert constrained_residual == residual + max(abs(midpoint) - CORRECTION_BOUND, 0)
    metrics = dict(
        measured_node_count=100,
        error_min_um=low, error_max_um=high,
        absolute_error_max_um=max(abs(low), abs(high)),
        error_distribution=[dict(error_um=value, count=count)
                            for value, count in sorted(Counter(errors).items())],
        error_midrange_um=midpoint,
        peak_to_valley_um=ptv,
        optimal_added_global_correction_um=correction,
        minimax_residual_um=residual,
        optimal_correction_outside_50um_scenario=abs(correction) > CORRECTION_BOUND,
        constrained_added_global_correction_um=constrained,
        constrained_error_min_um=low + constrained,
        constrained_error_max_um=high + constrained,
        constrained_minimax_residual_um=constrained_residual,
        maximum_abs_height_error_minus_instantaneous_freegap_um=max(
            abs(e - g) for e, g in zip(errors, gaps)),
    )
    metrics["passes_unconstrained_budget"] = {
        str(b): residual <= b for b in BUDGETS}
    metrics["passes_50um_correction_scenario_budget"] = {
        str(b): constrained_residual <= b for b in BUDGETS}
    result["saved_grid_metrics"] = metrics
    return result


def summarize(results):
    saved = [r for r in results if r["saved"]]
    metrics = [r["saved_grid_metrics"] for r in saved]
    return dict(
        attempted=len(results), saved=len(saved), aborted=len(results) - len(saved),
        saved_by_scenario=dict(sorted(Counter(r["scenario"] for r in saved).items())),
        aborted_by_reason=dict(sorted(Counter(
            r["abort_name"] for r in results if not r["saved"]).items())),
        measured_nodes_in_saved_grids=100 * len(saved),
        signed_error_range_um=[min(m["error_min_um"] for m in metrics),
                               max(m["error_max_um"] for m in metrics)],
        maximum_absolute_error_um=max(m["absolute_error_max_um"] for m in metrics),
        maximum_peak_to_valley_um=max(m["peak_to_valley_um"] for m in metrics),
        maximum_minimax_residual_um=max(m["minimax_residual_um"] for m in metrics),
        maximum_constrained_minimax_residual_um=max(
            m["constrained_minimax_residual_um"] for m in metrics),
        optimal_correction_range_um=[min(m["optimal_added_global_correction_um"] for m in metrics),
                                     max(m["optimal_added_global_correction_um"] for m in metrics)],
        optimal_correction_outside_50um_scenario_count=sum(
            m["optimal_correction_outside_50um_scenario"] for m in metrics),
        optimal_correction_outside_50um_scenario_cases=[
            dict(case_id=r["case_id"], policy=r["policy"], scenario=r["scenario"],
                 correction_um=r["saved_grid_metrics"]["optimal_added_global_correction_um"],
                 minimax_residual_um=r["saved_grid_metrics"]["minimax_residual_um"],
                 constrained_minimax_residual_um=r["saved_grid_metrics"]["constrained_minimax_residual_um"])
            for r in saved if r["saved_grid_metrics"]["optimal_correction_outside_50um_scenario"]],
        budget_counts={str(b): dict(
            pass_with_unconstrained_correction=sum(m["minimax_residual_um"] <= b for m in metrics),
            pass_with_50um_correction_scenario=sum(m["constrained_minimax_residual_um"] <= b for m in metrics),
            saved_denominator=len(saved), all_attempts_denominator=len(results)) for b in BUDGETS},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    research = args.repository / "research"
    observe_bytes = gzip.decompress(read_pinned(research / "scan-dynamic-caller-results.jsonl.gz"))
    original_summary_bytes = (research / "scan-dynamic-caller-summary.json").read_bytes()
    original_summary = json.loads(original_summary_bytes)
    assert original_summary["results_sha256"] == RAW_HASHES["observe"]
    assert original_summary["fixed_model"]["steps_per_mm"] == STEPS_PER_MM
    assert original_summary["fixed_model"]["surface_um"] == TRUTH_UM
    active, active_manifest = read_archive(research / "scan-contact-witness-active-results.tar.gz")
    late, late_manifest = read_archive(research / "scan-contact-witness-late-release-results.tar.gz")
    assert active_manifest["observe_uncompressed_sha256"] == RAW_HASHES["observe"]
    active_summaries = {m: json.loads(active[m + "/witness-summary.json"])
                        for m in ("directional_both", "directional_repeat_both")}
    late_summaries = {m: json.loads(late[m + "/witness-summary.json"])
                      for m in ("observe", "directional_both", "directional_repeat_both")}
    for summary in active_summaries.values():
        assert summary["results_sha256"] == RAW_HASHES[summary["mode"]]
        assert summary["source_commit"] == active_manifest["source_commit"]
    for summary in late_summaries.values():
        assert summary["results_sha256"] == RAW_HASHES["late_release_all_modes"]
        assert summary["source_commit"] == late_manifest["source_commit"]
    raw = {"observe": parse_raw(observe_bytes, "observe")}
    raw.update({m: parse_raw(active[m + "/caller-results.jsonl"], m) for m in active_summaries})
    results = {m: [analyze_row(row) for row in rows] for m, rows in raw.items()}
    assert all(len(rows) == 63 for rows in results.values())
    challenge_rows = parse_raw(late["caller-results.jsonl"], "late_release_all_modes")
    assert len(challenge_rows) == 1 and late_manifest["raw_identical_across_all_three_modes"]
    challenge = analyze_row(challenge_rows[0])
    cm = challenge["saved_grid_metrics"]
    assert cm["error_distribution"] == [
        dict(error_um=0.390625, count=99), dict(error_um=24.609375, count=1)]
    assert cm["peak_to_valley_um"] == 24.21875
    assert cm["optimal_added_global_correction_um"] == -12.5
    assert cm["minimax_residual_um"] == 12.109375
    # Engineering scenarios derived from the owner's operating description.
    # These are explicit choices and geometric illustrations, not measured
    # physical bounds or newly selected firmware acceptance thresholds.
    fractions = (0.10, 0.20)
    bead_factor = 1 - math.pi / 4
    bead_area = 100 * (400 - bead_factor * 100)
    wave_curvature = 50 * (2 * math.pi / 100) ** 2
    challenge_errors = [entry["error_um"]
                        for entry in cm["error_distribution"]
                        for _ in range(entry["count"])]
    engineering_scenarios = dict(
        status="Derived engineering targets and geometric examples, not measured printer capability",
        nominal_gap_um=100,
        typical_intentional_offset_um=[-50, 50],
        intentional_offset_is_error_allowance=False,
        typical_offset_is_confirmed_UI_limit_or_resolution=False,
        relative_error_choices=list(fractions),
        gap_budgets=[dict(target_gap_um=h,
                         absolute_budgets_um={str(f): f * h for f in fractions})
                     for h in (50, 100, 150)],
        proposed_working_allocation=dict(
            total_remaining_gap_error_um=10,
            original_node_scan_shape_error_um=5,
            remaining_all_other_error_terms_um=5,
            scope="Proposed conservative sum budget, not achieved bounds; 10% at 100um and 20% at 50um",
            firmware_threshold_selected=False),
        bead_example=dict(
            source="https://manual.slic3r.org/advanced/flow-math",
            formula="A=h*w-(1-pi/4)*h*h; w=A/h+(1-pi/4)*h",
            assumptions="Ideal flattened bead, gap approximated by bead height, fixed volume per unit length",
            nominal_height_um=100, nominal_width_um=400,
            constant_area_um2=bead_area,
            rows=[dict(gap_um=h, width_um=bead_area/h+bead_factor*h,
                       width_change_percent=100*((bead_area/h+bead_factor*h)/400-1))
                  for h in (80, 90, 100, 110, 120)]),
        interpolation_example=dict(
            assumptions="Illustrative 1D cosine; no measured RFx000 bed curvature",
            amplitude_um=50, wavelength_mm=100,
            curvature_bound_um_per_mm2=wave_curvature,
            bilinear_bound="Mx*dx*dx/8 + My*dy*dy/8 for C2 surface inside measured cell",
            rows=[dict(spacing_mm=spacing,
                       curvature_bound_um=wave_curvature*spacing*spacing/8,
                       exact_error_at_cosine_max_um=50*(1-math.cos(math.pi*spacing/100)))
                  for spacing in (20, 10)],
            arithmetic_error_bound_strict_zsteps=2,
            arithmetic_bound_scope="Additional truncation vs ideal bilinear interpolation on same validated integer coordinates; excludes coordinate and mechanical errors",
            model_z_step_um=1000/STEPS_PER_MM),
        challenge_statistics=dict(
            mean_error_um=sum(challenge_errors)/len(challenge_errors),
            rms_error_um=math.sqrt(sum(e*e for e in challenge_errors)/len(challenge_errors)),
            maximum_absolute_error_um=max(map(abs, challenge_errors)),
            minimized_maximum_error_um=cm["minimax_residual_um"],
            illustrates="A small mean/RMS does not establish the same uniform pointwise tolerance"))
    inspected_paths = (
        "tools/scan-dynamic-caller.py", "tools/scan-scaled-caller.py",
        "Repetier/BedMeshGrid.h", "Repetier/BedMeshInterpolation.h",
        "Repetier/BedMeshStorage.h", "Repetier/HeatBedScan.cpp",
        "Repetier/ScanProbe.cpp", "tests/heat-bed-scan.cpp", "tests/scan-dynamic-plant.h")
    inspected = {p: sha256((args.repository / p).read_bytes()) for p in inspected_paths}
    # The current dynamic caller includes documented orchestration changes.
    # Its frame/error logic is inspected and independently checked against each
    # archived final_frame_error_um above; do not relabel old runs as current.
    for path in inspected_paths:
        if path != "tools/scan-dynamic-caller.py":
            assert inspected[path] == original_summary["input_sha256"][path], path
            assert all(inspected[path] == s["input_sha256"][path]
                       for s in (*active_summaries.values(), *late_summaries.values())), path
    output = dict(
        schema_version=1,
        method=dict(
            operation="Offline post-processing of archived raw data; no firmware or plant execution",
            formula="e_i = 1000 * z_steps_i / 1280 + H_final - truth_um_i; all H_final = 0",
            minimax="c_star = -(min(e)+max(e))/2; R_star = (max(e)-min(e))/2",
            constrained_minimax="c_50 = clamp(c_star,-50,50); R_50 = max(abs(min(e)+c_50),abs(max(e)+c_50))",
            points="100 original measured nodes in each successfully saved complete grid",
            reference="Final modeled homing frame; no later print or physical gap prediction",
            user_nominal_first_layer_gap_um=100,
            correction_scenario_bound_um=CORRECTION_BOUND,
            correction_scenario_scope="Typical adjustment scenario only, not a verified UI limit or step resolution",
            correction_resolution="Ideal continuous constant, no menu quantization or motion rounding",
            budgets_um=BUDGETS,
            budget_scope="Sensitivity comparisons, no selected production acceptance tolerance"),
        provenance=dict(
            analysis_script_sha256=sha256(Path(__file__).read_bytes()),
            compressed_input_sha256=EXPECTED,
            uncompressed_raw_sha256=RAW_HASHES,
            observe_summary_sha256=sha256(original_summary_bytes),
            original_observe_source=original_summary["source_commit"],
            active_manifest=active_manifest, late_release_manifest=late_manifest,
            inspected_source_sha256=inspected,
            dynamic_caller_source_hashes=dict(
                original=original_summary["input_sha256"]["tools/scan-dynamic-caller.py"],
                active=active_summaries["directional_both"]["input_sha256"]["tools/scan-dynamic-caller.py"],
                challenge=late_summaries["observe"]["input_sha256"]["tools/scan-dynamic-caller.py"],
                inspected=inspected["tools/scan-dynamic-caller.py"])),
        summaries={mode: summarize(rows) for mode, rows in results.items()},
        engineering_scenarios=engineering_scenarios,
        grids=results,
        late_release_challenge=dict(
            modes=["observe", "directional_both", "directional_repeat_both"],
            identical_raw_result=challenge),
        limitations=[
            "All geometric truths are the fixed model plane -499.609375 um; no empirical surface map.",
            "The actual extracted prepareGrid and save admission ran in the archived experiment; raw JSON is not a full prepared-grid dump.",
            "The save mock asserts that all 100 original values survive into the prepared mesh; padding repeats boundary heights and does not normalize the grid.",
            "The RF1000 fixture uses 13x13 storage with 12x12 depth support positions; the 100 measured points are the inner 10x10 grid.",
            "Bounds and counts here are measured-node results; interpolation truth errors and later first-layer printing were not executed by this analysis.",
            "Height error and instantaneous free gap differ under the existing play/compliance model and must not be substituted.",
            "Final-frame error recomputation is checked against every archived metric with points, but there is no nonzero home-shift dataset in this corpus.",
            "EEPROM transport is mocked and all saved rows have reloaded_at_ms = -1; no physical reload or future homing qualification.",
            "The fixed 63-case corpus is not a probability sample and passing fractions are not reliability estimates.",
            "The separate late-release challenge is not included in the original 63-case denominators.",
            "No new model sweep, firmware build, CI run, parameter adjustment, hardware action, or release qualification.",
        ])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output),
                      "sha256": sha256(args.output.read_bytes()),
                      "summaries": output["summaries"],
                      "late_release_challenge": cm}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
