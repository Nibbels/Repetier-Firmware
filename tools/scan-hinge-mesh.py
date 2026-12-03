#!/usr/bin/env python3
"""Bounded same-tuple A/B research: mesh shape and a frozen manual offset.

Analytic fixtures, NOT the production probe, motion planner, ADC controller,
EEPROM or a real printer. True geometry places the fixture windows; the fit
receives only sampled (commanded compression coordinate, pressure) pairs.
Time is recorded and determines drift/noise before the common A/B input.
No fit result in this study authorizes physical contact or publication.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import statistics
import sys

STEP_UM = 1000 / 1280
APERTURE_S = 0.125
RELATIVE_X_UM = [-48, -36, -24, -12, -6, -2, 2, 6, 12, 24, 36, 48]
SCAN_START_S = [0.0, 17.31, 101.73, 210.97, 318.29, 402.03]
TRAIN_SCANS = [0, 1]
HOLDOUT_SCANS = [2, 3, 4, 5]
SCENARIOS = [
    "sharp_quiet",
    "rounded_uniform",
    "rounded_spatial",
    "rounded_global_history",
    "linear_spatial_trend",
    "linear_time_drift_uniform_speed",
    "linear_time_drift_irregular",
    "rounded_correlated_noise",
    "rounded_window_shift",
]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def round_away(value):
    return math.floor(value + 0.5) if value >= 0 else math.ceil(value - 0.5)


def quantize_x(value):
    return round_away(value / STEP_UM) * STEP_UM


def compression_shape(u, width):
    """Zero, quadratic transition, then unit slope; first contact at u=0."""
    if u <= 0:
        return 0.0
    if width == 0 or u >= width:
        return u - width / 2
    return u * u / (2 * width)


def mean(values):
    return statistics.fmean(values)


def span(values):
    return max(values) - min(values)


def rms(values):
    return math.sqrt(mean([v * v for v in values]))


def geometries():
    meshes = {}
    for kind in ("tilted_plane", "tilted_bowl_with_local_bump"):
        nodes = []
        for iy, y in enumerate((-1, 0, 1)):
            for ix, x in enumerate((-1, 0, 1)):
                c = 120 + 18 * x - 11 * y
                if kind != "tilted_plane":
                    c += 10 * (x * x + y * y)
                    c += 12 * math.exp(-((x - 0.7)**2 + (y + 0.4)**2) / 0.2)
                nodes.append({"node": iy * 3 + ix, "xy": [x, y], "truth_um": c})
        meshes[kind] = nodes
    return meshes


def fixture(scenario, node, repeat):
    index = node["node"]
    c = node["truth_um"]
    k = (32.768, 65.536, 131.072)[index % 3]
    baseline = (-600, 50, 700)[(index // 3) % 3]
    width = 16.0 if scenario.startswith("rounded") else 0.0
    if scenario == "rounded_spatial":
        width = 8.0 + 2.0 * index
    root_shift = ([0.0, 2.0, -8.0, 12.0, -4.0, 6.0][repeat]
                  if scenario == "rounded_global_history" else 0.0)
    window_shift = (-12.0, 0.0, 12.0)[index % 3] if scenario == "rounded_window_shift" else 0.0
    spatial_trend = ([2.0, 4.0, -4.0, 4.0, 8.0, -8.0][repeat]
                     if scenario == "linear_spatial_trend" else 0.0)
    time_drift = 4.0 if scenario.startswith("linear_time_drift") else 0.0
    # This is a fixed fixture schedule. It is not a guard-admitted motor plan.
    xs = sorted([quantize_x(c + rel + window_shift) for rel in RELATIVE_X_UM], reverse=True)
    start = SCAN_START_S[repeat] + index * 6.0
    rows = []
    for j, x in enumerate(xs):
        elapsed = (xs[0] - x) / 25.0 + APERTURE_S
        if scenario == "linear_time_drift_irregular":
            # An extra hold after two positions invalidates affine t(x).
            elapsed += (0.8 if j >= 3 else 0.0) + (0.6 if j >= 8 else 0.0)
        t_end = start + elapsed
        t_start = t_end - APERTURE_S
        u = x - c - root_shift
        modeled_compression = k * compression_shape(u, width)
        time_term = time_drift * (elapsed - APERTURE_S / 2)
        noise = 0.0
        if scenario == "rounded_correlated_noise":
            omega = 2 * math.pi / 1.7
            noise = 8 * (math.cos(omega * t_start) - math.cos(omega * t_end)) / (omega * APERTURE_S)
        unquantized = baseline + modeled_compression + spatial_trend * (x - c) + time_term + noise
        rows.append({"x_um": x, "aperture_start_s": t_start,
                     "aperture_end_s": t_end, "pressure_digits": round_away(unquantized),
                     "prequantized_pressure_digits": unquantized,
                     "score_only_compression_digits": modeled_compression})
    assert len(set(r["x_um"] for r in rows)) == 12
    assert all(rows[i + 1]["aperture_start_s"] >= rows[i]["aperture_end_s"] - 1e-12
               for i in range(len(rows) - 1))
    return {
        "baseline_digits": baseline, "stiffness_digits_per_um": k,
        "rounding_width_um": width, "root_shift_um": root_shift,
        "window_shift_um": window_shift, "spatial_trend_digits_per_um": spatial_trend,
        "time_drift_digits_per_s": time_drift, "samples": rows,
        "fixture_elapsed_s": rows[-1]["aperture_end_s"] - start,
    }


def compact_fit(result):
    out = {key: result.get(key) for key in (
        "status", "c", "b", "m", "q", "sse", "null_sse",
        "contact_qualified", "physical_positive_loaded_slope")}
    best = result.get("best_fit") or {}
    out.update(lower_slope=best.get("lower_slope"), upper_slope=best.get("upper_slope"))
    return out


def summarize(rows, model, rounding):
    successful = [r for r in rows if r["fits"][model]["status"] == "fitted"]
    key = "error_um" if rounding == "float" else "rounded_mark_error_um"
    scans = []
    for repeat in range(6):
        rs = [r for r in successful if r["repeat"] == repeat]
        complete = len(rs) == 9
        errors = [r["fits"][model][key] for r in rs]
        scan = {"repeat": repeat, "training": repeat in TRAIN_SCANS,
                "mathematically_fitted_nodes": len(rs), "complete": complete}
        if complete:
            g = mean(errors)
            shape = [e - g for e in errors]
            scan.update(global_offset_um=g, shape_rms_um=rms(shape),
                        shape_max_abs_um=max(map(abs, shape)), shape_ptv_um=span(shape))
        scans.append(scan)
    training = [r for r in successful if r["repeat"] in TRAIN_SCANS]
    offset = mean([r["fits"][model][key] for r in training]) if len(training) == 18 else None
    test_scans = [s for s in scans if s["repeat"] in HOLDOUT_SCANS and s["complete"]]
    test_rows = [r for r in successful if r["repeat"] in HOLDOUT_SCANS]
    out = {"mark_representation": rounding, "fitted_nodes": len(successful),
           "attempted_nodes": len(rows), "complete_scans": sum(s["complete"] for s in scans),
           "attempted_scans": len(scans), "scans": scans,
           "training_offset_to_subtract_um": offset,
           "holdout_complete_scans": len(test_scans), "holdout_attempted_scans": 4}
    if len(test_scans) == 4 and offset is not None:
        globals_ = [s["global_offset_um"] for s in test_scans]
        fixed_errors = [r["fits"][model][key] - offset for r in test_rows]
        by_node = []
        for node in range(9):
            svalues = []
            evalues = []
            for r in test_rows:
                if r["node"] != node:
                    continue
                error = r["fits"][model][key]
                g = next(s["global_offset_um"] for s in test_scans if s["repeat"] == r["repeat"])
                svalues.append(error - g)
                evalues.append(error)
            by_node.append({"node": node, "shape_repeat_std_um": statistics.pstdev(svalues),
                            "shape_repeat_ptv_um": span(svalues),
                            "raw_error_repeat_std_um": statistics.pstdev(evalues),
                            "raw_error_repeat_ptv_um": span(evalues)})
        out.update(holdout_global_mean_um=mean(globals_),
                   holdout_global_std_um=statistics.pstdev(globals_),
                   holdout_global_ptv_um=span(globals_),
                   holdout_worst_shape_max_abs_um=max(s["shape_max_abs_um"] for s in test_scans),
                   holdout_worst_shape_ptv_um=max(s["shape_ptv_um"] for s in test_scans),
                   holdout_worst_shape_rms_um=max(s["shape_rms_um"] for s in test_scans),
                   holdout_fixed_offset_max_abs_um=max(map(abs, fixed_errors)),
                   holdout_fixed_offset_rms_um=rms(fixed_errors),
                   holdout_worst_node_shape_repeat_std_um=max(n["shape_repeat_std_um"] for n in by_node),
                   holdout_worst_node_shape_repeat_ptv_um=max(n["shape_repeat_ptv_um"] for n in by_node),
                   node_repeatability=by_node)
    # The counts remain visible when a complete fixed-offset comparison cannot be formed.
    return out


def exact_counterexamples(fit):
    rows = []
    xs = [-60, -45, -30, -15, 40, 55, 70, 85]
    for width in (8, 16, 24, 40):
        ys = [500 + 32 * compression_shape(x, width) for x in xs]
        fits = {m: fit(list(zip(xs, ys)), model=m) for m in ("A", "B")}
        for m, f in fits.items():
            assert f["status"] == "fitted", (width, m, f)
            assert abs(f["c"] - width / 2) < 1e-8, (width, m, f)
            assert f["sse"] < 1e-12, (width, m, f)
        rows.append({"case": "unobserved_rounded_transition", "first_contact_um": 0,
                     "width_um": width, "expected_fit_mark_um": width / 2,
                     "samples": list(zip(xs, ys)), "fits": {m: compact_fit(f) for m, f in fits.items()}})
    # A pure time-dependent signal can exactly mimic a spatial hinge on a monotone path.
    # No current probe state-machine acceptance is claimed by this estimator-only example.
    xs = [-80, -60, -40, -20, 20, 40, 60, 80]
    ts = [(x + 80) / 20 for x in xs]
    ys = [500 + 2 * max(0, t - 4) for t in ts]
    fits = {m: fit(list(zip(xs, ys)), model=m) for m in ("A", "B")}
    for m, f in fits.items():
        assert f["status"] == "fitted" and abs(f["c"]) < 1e-8, (m, f)
        assert f["sse"] < 1e-12
    rows.append({"case": "force_free_temporal_hinge", "physical_contact": False,
                 "signal_range_digits": span(ys), "pressure_law": "500+2*max(0,t-4)",
                 "motion_law": "x=-80+20*t", "samples": list(zip(xs, ts, ys)),
                 "fits": {m: compact_fit(f) for m, f in fits.items()},
                 "interpretation": "Mathematical fit only. This is not a false publication through the production caller."})
    xs = [-40, -30, -20, 10, 20, 30]
    for v in (-8, 8):
        ys = [500 + v*x + 64*max(0, x) for x in xs]
        fits = {m: fit(list(zip(xs, ys)), model=m) for m in ("A", "B")}
        expected_a = v * (-30) / (64 + v)
        assert fits["A"]["status"] == fits["B"]["status"] == "fitted"
        assert abs(fits["A"]["c"] - expected_a) < 1e-8
        assert abs(fits["B"]["c"]) < 1e-8 and fits["B"]["sse"] < 1e-12
        for m, original in fits.items():
            transformed = fit([(x, 7.5*y - 1200) for x, y in zip(xs, ys)], model=m)
            assert transformed["status"] == "fitted"
            assert abs(transformed["c"] - original["c"]) < 1e-8
        rows.append({"case": "exact_linear_spatial_trend", "truth_um": 0,
                     "free_mean_x_um": -30, "load_increment_slope": 64,
                     "common_spatial_trend": v, "expected_A_bias_um": expected_a,
                     "samples": list(zip(xs, ys)), "fits": {m: compact_fit(f) for m, f in fits.items()},
                     "gain_offset_invariance_checked": "same x; p transformed to 7.5*p-1200 without re-quantization"})
    return rows


def cross_state_reference(rows):
    """One rounded-uniform training bias, reused across changed test states."""
    output = []
    for mesh in geometries():
        for model in ("A", "B"):
            for representation, key in (("float", "error_um"), ("integer_step", "rounded_mark_error_um")):
                reference = [r for r in rows if r["mesh"] == mesh and r["scenario"] == "rounded_uniform"
                             and r["repeat"] in TRAIN_SCANS and r["fits"][model]["status"] == "fitted"]
                record = {"mesh": mesh, "model": model, "representation": representation,
                          "reference_scenario": "rounded_uniform", "reference_repeats": TRAIN_SCANS,
                          "reference_fitted_nodes": len(reference), "reference_attempted_nodes": 18,
                          "frozen_offset_um": None, "holdout_states": []}
                if len(reference) == 18:
                    offset = mean([r["fits"][model][key] for r in reference])
                    record["frozen_offset_um"] = offset
                    for scenario in SCENARIOS:
                        if not scenario.startswith("rounded"):
                            continue
                        selected = [r for r in rows if r["mesh"] == mesh and r["scenario"] == scenario
                                    and r["repeat"] in HOLDOUT_SCANS and r["fits"][model]["status"] == "fitted"]
                        state = {"scenario": scenario, "fitted_nodes": len(selected), "attempted_nodes": 36}
                        if len(selected) == 36:
                            errors = [r["fits"][model][key] - offset for r in selected]
                            state.update(fixed_offset_max_abs_um=max(map(abs, errors)),
                                         fixed_offset_rms_um=rms(errors),
                                         fixed_offset_mean_um=mean(errors))
                        record["holdout_states"].append(state)
                output.append(record)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-module", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("hinge_fit_under_review", args.fit_module)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    fit = module.fit_hinge
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    rows, summaries = [], []
    input_hash = hashlib.sha256()
    mesh_defs = geometries()
    # Distinct fixed phases: avoid counting periodic aliases as new phases.
    phases = [t % 1.7 for t in SCAN_START_S]
    assert all(abs(a-b) > 1e-8 for i, a in enumerate(phases) for b in phases[i+1:])
    for scenario in SCENARIOS:
        for mesh, nodes in mesh_defs.items():
            group = []
            for repeat in range(6):
                for node in nodes:
                    data = fixture(scenario, node, repeat)
                    samples = [(r["x_um"], r["pressure_digits"]) for r in data["samples"]]
                    encoded = json.dumps(samples, separators=(",", ":")).encode()
                    input_hash.update(encoded + b"\n")
                    row = {"scenario": scenario, "mesh": mesh, "repeat": repeat,
                           "training": repeat in TRAIN_SCANS, **node, **data,
                           "same_ab_input_sha256": sha256(encoded), "fits": {}}
                    for m in ("A", "B"):
                        f = fit(samples, model=m, min_distinct_per_side=3)
                        reduced = compact_fit(f)
                        if f["status"] == "fitted":
                            reduced["error_um"] = f["c"] - node["truth_um"]
                            reduced["rounded_mark_um"] = quantize_x(f["c"])
                            reduced["rounded_mark_error_um"] = reduced["rounded_mark_um"] - node["truth_um"]
                        row["fits"][m] = reduced
                    rows.append(row)
                    group.append(row)
            summaries.append({"scenario": scenario, "mesh": mesh,
                              "results": {m: {rep: summarize(group, m, rep) for rep in ("float", "integer_step")}
                                          for m in ("A", "B")}})
    raw = b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in rows)
    (out / "same-tuple-mesh-results.jsonl").write_bytes(raw)
    examples = exact_counterexamples(fit)
    report = {
        "schema": "scan-hinge-same-tuple-mesh-v1",
        "source_commit": os.environ.get("GITHUB_SHA", "local-diagnostic"),
        "kind": "Analytic estimator fixtures; no firmware, caller or hardware execution",
        "fit_module_sha256": sha256(args.fit_module.read_bytes()),
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "raw_results_sha256": sha256(raw),
        "ordered_same_tuple_inputs_sha256": input_hash.hexdigest(),
        "point_fixtures": len(rows), "fits": 2 * len(rows),
        "measurement_tuples_per_fixture": 12,
        "training_repeats": TRAIN_SCANS, "holdout_repeats": HOLDOUT_SCANS,
        "fixed_start_times_s": SCAN_START_S,
        "source_geometry": mesh_defs, "motor_step_um": STEP_UM,
        "aperture_s": APERTURE_S, "nominal_relative_coordinates_um": RELATIVE_X_UM,
        "quantization": "nearest integer ADC digit and motor step, ties away from zero",
        "coordinate": "x increases toward compression; signed errors reverse under physical-Z orientation",
        "stats": "Population standard deviation over fixed deterministic holdouts, not a population reliability estimate",
        "training_policy": "Within-state: one mean bias from two reference scans per mesh/scenario/method/representation, never refit on holdout. Cross-state: use rounded_uniform reference only for every rounded test state.",
        "maximum_fixture_compression_digits": max(s["score_only_compression_digits"] for r in rows for s in r["samples"]),
        "summaries": summaries, "cross_state_fixed_reference": cross_state_reference(rows),
        "exact_counterexamples": examples,
        "limitations": [
            "Same tuples isolate the estimators. There is no current/Community full-scan performance comparison here.",
            "True geometry centers fixture windows; a production acquisition plan must obtain its windows without that oracle.",
            "Sample time is a fixture schedule, not validated planner or ADC service chronology.",
            "Fitted means a mathematical result only; contact_qualified is false and no publication guard is tested.",
            "Positive spatial scaling invariance does not imply invariance of an adaptive acquisition path.",
            "The quadratic transition and root shifts are sensitivity fixtures, not fitted polymer or printer properties.",
            "The 4-digit/s drift case is an illustrative input, not a measured bound on this printer.",
            "The +/-8-digit/um spatial-trend case is deliberately diagnostic, not inferred thermal drift.",
            "Integer-step mark rounding is isolated arithmetic; mesh preparation, EEPROM and application are not run.",
            "No extra fitted plane or tilt is removed; only one scalar mean is used for shape diagnostics.",
            "Complete and missing-fit counts accompany error summaries; failed fits are not filled with truth.",
            "No AVR Flash, SRAM, stack or runtime cost and no printer accuracy is established by this study.",
        ],
    }
    (out / "same-tuple-mesh-summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"point_fixtures": len(rows), "fits": 2 * len(rows),
                      "raw_results_sha256": sha256(raw), "exact_counterexamples": len(examples)}))
    for g in summaries:
        compact = {"scenario": g["scenario"], "mesh": g["mesh"]}
        for m in ("A", "B"):
            s = g["results"][m]["float"]
            compact[m] = {k: s.get(k) for k in ("fitted_nodes", "holdout_global_ptv_um",
                          "holdout_worst_shape_max_abs_um", "holdout_fixed_offset_max_abs_um")}
        print(json.dumps(compact))


if __name__ == "__main__":
    main()
