#!/usr/bin/env python3
"""Fit the same recorded fresh tuples without changing any probe decision.

The original current N=1/N=2 runs remain unchanged. A/B 3+3 is the primary
handover design; A 1+3 is an explicit weaker-support sensitivity, because a
constant plateau needs a level rather than an independently estimated slope.
No fit in this script is a production contact or save admission.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
PHASES = ("ApproachCoarse", "ReleaseCoarse", "ApproachFine", "ReleaseFine")
CONFIGURATIONS = (("A_3_3", "A", 3), ("B_3_3", "B", 3), ("A_1_3", "A", 1))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_module(path):
    spec = importlib.util.spec_from_file_location("passive_hinge_fit", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def metrics(errors):
    if not errors:
        return None
    mean = math.fsum(errors) / len(errors)
    shape = [value-mean for value in errors]
    return {
        "count": len(errors), "mean_offset_um": mean,
        "min_error_um": min(errors), "max_error_um": max(errors),
        "max_abs_error_um": max(abs(v) for v in errors),
        "rms_error_um": math.sqrt(math.fsum(v*v for v in errors)/len(errors)),
        "error_ptv_um": max(errors)-min(errors),
        "mean_centered_max_abs_um": max(abs(v) for v in shape),
        "mean_centered_rms_um": math.sqrt(math.fsum(v*v for v in shape)/len(shape)),
        "best_constant_minimax_um": (max(errors)-min(errors))/2,
    }


def fit_point(fitter, point, ids, selection, model, left, geometric_truth):
    chosen = [point["samples"][i] for i in ids
              if selection == "all_fresh" or point["samples"][i]["window_status"] == "stable"]
    # Only these two observed fields are ever passed to the estimator.
    observations = [(s["x_compression_um"], s["p_compression_digits"]) for s in chosen]
    options = {"model": model, "min_distinct_per_side": 3}
    if left != 3:
        options["min_left_distinct"] = left
    fit = fitter.fit_hinge(observations, **options)
    assert fit["contact_qualified"] is False
    # Moving relaxed/free surface is NOT geometric truth in the SLS model.
    # Both are scoring-only and are unavailable to the fitting function.
    free_surfaces = [s["scoring"]["actual_z_um"]-s["scoring"]["free_gap_um"]
                     for s in chosen]
    estimate = -fit["c"] if fit["status"] == "fitted" else None
    force = [s["scoring"]["force_digits"] for s in chosen]
    support = fit["support"]
    strict_design_support = (support is not None
        and support["distinct_strictly_below_c"] >= left
        and support["distinct_strictly_above_c"] >= 3)
    return {
        "point_index": point["point_index"], "sample_indices": [s["sample_index"] for s in chosen],
        "raw_samples": len(chosen), "distinct_z": len({s["z_steps"] for s in chosen}),
        "discarded_window_samples": sum(s["window_status"] == "discard" for s in chosen),
        "original_completed": point["original_result"]["completed"],
        "original_measured": point["original_result"]["measured"],
        "original_geometry_error_um": point["original_result"]["geometry_error_um"],
        "fit": fit, "strict_design_support": strict_design_support,
        "scoring_only": {
            "true_surface_um": geometric_truth,
            "moving_free_surface_min_um": min(free_surfaces) if free_surfaces else None,
            "moving_free_surface_max_um": max(free_surfaces) if free_surfaces else None,
            "estimated_mark_um": estimate,
            "mark_error_um": estimate-geometric_truth if estimate is not None else None,
            "all_selected_forces_zero": bool(force) and all(f == 0 for f in force),
            "selected_peak_force_digits": max(force) if force else None,
            "free_distinct_z": len({s["z_steps"] for s in chosen if s["scoring"]["force_digits"] == 0}),
            "loaded_distinct_z": len({s["z_steps"] for s in chosen if s["scoring"]["force_digits"] > 0}),
        },
    }


def summarize(rows, original):
    computed = [r for r in rows if r["fit"]["status"] == "fitted"]
    positive = [r for r in computed if r["fit"]["physical_positive_loaded_slope"]]
    strict = [r for r in positive if r["strict_design_support"]]
    errors = [r["scoring_only"]["mark_error_um"] for r in computed]
    assert all(value is not None for value in errors)
    return {
        "original_points": len(rows),
        "original_requested_points": original["requested_points"],
        "original_completed_points": original["completed_points"],
        "original_execution_status": original["execution_status"],
        "original_geometry_summary": original["geometry_summary"],
        "original_kernel_elapsed_us": original["kernel_elapsed_us"],
        "mathematical_status_counts": dict(sorted(Counter(r["fit"]["status"] for r in rows).items())),
        "mathematically_fitted": len(computed),
        "positive_loaded_slope": len(positive),
        "positive_and_strict_design_support": len(strict),
        "mathematical_marks_on_force_free_observations": sum(
            r["scoring_only"]["all_selected_forces_zero"] for r in computed),
        "fitted_mark_errors": metrics(errors),
        "positive_and_strict_support_mark_errors": metrics(
            [r["scoring_only"]["mark_error_um"] for r in strict]),
        "all_original_points_have_numeric_mark": len(computed) == len(rows),
        "complete_100_point_numeric_series": original["requested_points"] == 100
            and original["completed_points"] == 100 and len(computed) == 100,
        "max_raw_samples": max((r["raw_samples"] for r in rows), default=0),
        "max_distinct_z": max((r["distinct_z"] for r in rows), default=0),
        "no_production_acceptance_or_save_counts_changed": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--fit-module", type=Path, default=ROOT/"tools/scan-hinge-fit.py")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source = args.observations.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    fitter = load_module(args.fit_module.resolve())
    manifest_bytes = (source/"manifest.json").read_bytes()
    observed = json.loads(manifest_bytes)
    results, summaries, bindings = [], [], []
    for variant in observed["variants"]:
        n = variant["readings"]
        assert variant["original_current_subset_byte_identical"]
        physical_model = variant["physical_model"]
        truth = physical_model["fixed_surface_um"]
        steps_per_mm = physical_model["steps_per_mm"]
        for case in variant["cases"]:
            raw = (source/case["observation_file"]).read_bytes()
            assert digest(raw) == case["observation_archive"]["sha256"]
            uncompressed = gzip.decompress(raw)
            assert digest(uncompressed) == case["observation_archive"]["uncompressed_sha256"]
            points = [json.loads(line) for line in uncompressed.splitlines()]
            assert len(points) == case["original_points"]
            for point in points:
                original = point["original_result"]
                if original["measured"]:
                    recovered_truth = original["measured_steps"]*1000/steps_per_mm-original["geometry_error_um"]
                    assert abs(recovered_truth-truth) < 1e-8
            bindings.append({"path": case["observation_file"], "sha256": digest(raw)})
            for phase in PHASES+("ReleaseCoarseStrict", "ReleaseFineStrict", "ReleaseFinePlusRetreat"):
                for selection in ("stable_only", "all_fresh"):
                    for label, model, left in CONFIGURATIONS:
                        rows = []
                        for point in points:
                            if phase == "ReleaseFinePlusRetreat":
                                ids = point["release_plus_retreat_diagnostic"]
                            elif phase.endswith("Strict"):
                                ids = point["strict_branches"][phase.removesuffix("Strict")]
                            else:
                                ids = point["boundary_seeded_branches"][phase]
                            row = fit_point(fitter, point, ids, selection, model, left, truth)
                            row.update(readings=n, case_index=case["case_index"],
                                       phase=phase, selection=selection, estimator=label)
                            rows.append(row)
                        results.extend(rows)
                        summary = summarize(rows, case["original_result"])
                        summary.update(readings=n, case_index=case["case_index"], key=case["key"],
                                       phase=phase, selection=selection, estimator=label)
                        summaries.append(summary)
            print(f"N={n} case={case['case_index']} points={len(points)} unchanged acquisition; fits scored",
                  flush=True)
    raw_results = "".join(json.dumps(r,separators=(",",":"),allow_nan=False)+"\n"
                          for r in results).encode()
    compressed = gzip.compress(raw_results,mtime=0)
    (output/"passive-fit-results.jsonl.gz").write_bytes(compressed)
    metadata = {
        "schema": "scan-hinge-passive-v1",
        "source_commit": os.environ.get("GITHUB_SHA"),
        "script_sha256": digest(Path(__file__).read_bytes()),
        "fit_module_sha256": digest(args.fit_module.read_bytes()),
        "observation_manifest_sha256": digest(manifest_bytes),
        "observation_source_commit": observed["source_commit"],
        "observation_bindings": bindings,
        "configurations": [{"name":label,"model":model,"minimum_left_distinct":left,
                            "minimum_right_distinct":3} for label,model,left in CONFIGURATIONS],
        "result_records": len(results),
        "result_sha256": digest(compressed), "uncompressed_result_sha256": digest(raw_results),
        "summary": summaries,
        "scope": {
            "selection_uses_hidden_force_or_geometry": False,
            "fit_receives": ["x_compression_um", "p_compression_digits"],
            "original_runs_and_decisions_changed": False,
            "numeric_fit_is_contact_qualification": False,
            "active_full_caller_or_saved_mesh_experiment": False,
            "floating_marks_are_firmware_storage_values": False,
            "new_measurement_or_movement_cost_measured": False,
        },
        "limitations": [
            "These are repeated temporal probes of one flat modeled surface, not a spatial mesh.",
            "Each branch and observation-selection policy is scored separately; no best-of-phases oracle is chosen.",
            "ReleaseCoarseStrict/ReleaseFineStrict omit the preceding approach window; the same coordinate can carry a different relaxation state before release settling.",
            "A_1_3 is a declared weaker-support diagnostic; numerical identifiability is not physical validation.",
            "At a knot coinciding with a sample, strict left/right support may be smaller than the split labels.",
            "A free zero-force window can itself contain a mathematically identifiable nuisance kink.",
            "An absent estimate remains absent; statistics of computed marks alone do not describe full scan success.",
            "Post-publication retreat samples cannot retroactively qualify the original firmware decision.",
            "No new ADC, force, travel, retry, timing, storage or production threshold is selected.",
        ],
    }
    (output/"passive-fit-summary.json").write_text(json.dumps(metadata,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"records":len(results),"case_policy_summaries":len(summaries),
                      "compressed_bytes":len(compressed),"sha256":digest(compressed)},indent=2))


if __name__ == "__main__":
    main()
