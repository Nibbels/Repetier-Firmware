#!/usr/bin/env python3
"""Research fresh two-/three-conversion point decisions on the fixed corpus.

Reuses the Community/current point-kernel generator and physical fixture.
Only the generated host copy of ScanPressure::afterStep is substituted.
No production source is edited; the original single-shot ADC, caller timing,
settling, freshness, protection code, geometry and nuisance process remain.
More readings also change decision time and physical dwell: this is not an
isolated hardware-continuous-versus-single-shot comparison.
"""
import argparse
import copy
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_RAW_SHA256 = "cb15285c058a57ead65b618fed63cb270457f1a6d2ee08bbb6e47348eb78791f"
CALLER_ARCHIVE_SHA256 = "a25a42341261b3e079f5b11ad8b9136929e2b2f1f33a690055f4793ecd2ab683"
CALLER_RAW_SHA256 = "d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3"
CALLER_OLD_RAW_SHA256 = "2287c29d05effd553aee24dc5ae318f64a755c573e45f98f41c1ac8eb74f2d0e"
ORIGINAL_LINE = "    return measure(digits, settleMs, {1, 0, 1});"
FUNCTION_PREFIX = """PressureResult ScanPressure::afterStep(short& digits, uint16_t settleMs, bool synchronize) {
    unloadedBaseline_ = false;
    synchronize_ = synchronize;
"""
SAMPLING_LIMITATIONS = [
    "N=2/3 changes sample count AND stability range tolerance from 1 to the configured 15 digits; N=1 is the exact original reference",
    "Longer decisions change physical dwell, ADC phase and later nuisance timing; no isolated estimate of a continuous ADC hardware effect",
    "Absolute per-sample overload checks remain unchanged. Relative overload and movement budgeting receive the returned decision mean; unchanged code alone is not proof of identical threshold response",
    "No residue/filament rheology or bed-cleaning model; measured force peaks do not establish residue removal",
    "Host research only; no new AVR or hardware qualification",
]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_reference(path):
    with zipfile.ZipFile(path) as archive:
        raw_names = [name for name in archive.namelist() if name.endswith("/results.jsonl")]
        report_names = [name for name in archive.namelist() if name.endswith("/results.json")]
        assert len(raw_names) == len(report_names) == 1
        raw = archive.read(raw_names[0])
        report = json.loads(archive.read(report_names[0]))
    assert sha256(raw) == REFERENCE_RAW_SHA256, "The fixed CI reference raw file changed"
    rows = [json.loads(line) for line in raw.splitlines()]
    assert len(rows) == 20 and rows == report["results"]
    return raw, rows, report


def row_key(row):
    return tuple(row[name] for name in (
        "arm", "scenario", "stiffness_digits_per_um", "requested_points", "prelude_ms"))


def substitute_after_step(before, readings):
    original_function = FUNCTION_PREFIX + ORIGINAL_LINE + "\n}\n"
    assert before.count(original_function) == 1
    assert before.count(ORIGINAL_LINE) == 1
    replacement = ORIGINAL_LINE if readings == 1 else (
        "    return measure(digits, settleMs, {" + str(readings)
        + ", 0, uint16_t(probeSettings().pressureTolerance)});")
    after = before.replace(ORIGINAL_LINE, replacement, 1)
    assert after.replace(replacement, ORIGINAL_LINE, 1) == before
    patch = {
        "readings": readings,
        "function": "ScanPressure::afterStep",
        "before": ORIGINAL_LINE,
        "after": replacement,
        "before_sha256": sha256(before.encode()),
        "after_sha256": sha256(after.encode()),
        "only_exact_one_line_substitution": True,
        "unchanged_for_n1": readings == 1 and before == after,
    }
    return after, patch


def compile_variant(base, legacy_root, directory, readings):
    binary, provenance = base.build(legacy_root, directory)
    probe_path = directory / "build/probe.inc"
    after, patch = substitute_after_step(probe_path.read_text(), readings)
    patch["host_only_file"] = "build/probe.inc"
    if readings != 1:
        probe_path.write_text(after)
        subprocess.run(provenance["compile_command"], check=True)
    provenance["generated_includes"]["probe.inc"] = {
        "sha256": sha256(probe_path.read_bytes()),
        "git_blob": base.blob_sha1(probe_path.read_bytes()),
    }
    return binary, provenance, patch


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def caller_worker(source_root, output, readings):
    """One fresh process owns one dynamic generator's mutable instrumentation."""
    dynamic = load_module("pressure_window_dynamic", source_root / "tools/scan-dynamic-caller.py")
    original_probe = dynamic.base.instrument_probe
    original_build = dynamic.base.build
    patch = {}
    generated = {}

    def probe(source):
        after, description = substitute_after_step(original_probe(source), readings)
        patch.update(description)
        patch["host_only_file"] = "scan-pressure-firmware.inc (generated via instrument_probe)"
        return after

    def build(path):
        binary = original_build(path)
        for item in sorted(path.iterdir()):
            if item.suffix in (".inc", ".cpp"):
                generated[item.name] = {"sha256": sha256(item.read_bytes()), "bytes": item.stat().st_size}
        return binary

    dynamic.base.instrument_probe = probe
    dynamic.base.build = build
    sys.argv = [str(source_root / "tools/scan-dynamic-caller.py"), "--output-dir", str(output)]
    dynamic.main(policy_ids=(0,))
    (output / "sampling-hook.json").write_text(json.dumps({
        "readings": readings, "fresh_process": True, "policy_ids": [0],
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "patch": patch, "generated_sources": generated,
    }, indent=2) + "\n")


def run_callers(source_root, output):
    archive_path = source_root / "research/scan-dynamic-caller-results.jsonl.gz"
    archive = archive_path.read_bytes()
    assert sha256(archive) == CALLER_ARCHIVE_SHA256
    raw_all = gzip.decompress(archive)
    assert sha256(raw_all) == CALLER_RAW_SHA256
    raw_old = b"".join(line for line in raw_all.splitlines(keepends=True)
                       if json.loads(line)["policy"] == "old")
    assert sha256(raw_old) == CALLER_OLD_RAW_SHA256
    expected_rows = [json.loads(line) for line in raw_old.splitlines()]
    assert len(expected_rows) == 21
    original_summary_path = source_root / "research/scan-dynamic-caller-summary.json"
    original_summary = json.loads(original_summary_path.read_text())
    analysis_path = source_root / "research/scan-first-layer-gap-budget-analysis.py"
    analysis = load_module("pressure_window_gap_budget", analysis_path)
    result = {
        "reference_archive_sha256": sha256(archive),
        "reference_all_raw_sha256": sha256(raw_all),
        "reference_old_subset_sha256": sha256(raw_old),
        "reference_summary_sha256": sha256(original_summary_path.read_bytes()),
        "geometry_analysis_sha256": sha256(analysis_path.read_bytes()),
        "geometry_definition": "1000*z_steps/1280 + final modeled home origin - geometric truth; analyze complete saved grids only; instantaneous free gap remains separate",
        "policy_meaning": "old/0 is the unchanged current request policy; this corpus does not execute the historical Community caller",
        "limitations": original_summary["limitations"] + SAMPLING_LIMITATIONS,
        "case_count_per_variant": 21, "policy_ids": [0], "variants": [],
    }
    case_fields = ("case_id", "policy", "scenario", "stiffness", "wave_onset_ms", "seed",
                   "home_wait_ms", "home_shift_um", "timed_xy")
    for readings in (1, 2, 3):
        directory = output / f"n{readings}/caller"
        directory.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, str(Path(__file__).resolve()), "--repo-root", str(source_root),
                   "--output-dir", str(directory), "--_caller-worker", str(readings)]
        with (directory / "run.log").open("w") as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
        raw = (directory / "caller-results.jsonl").read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        assert len(rows) == len(expected_rows)
        for row, expected in zip(rows, expected_rows):
            assert tuple(row[key] for key in case_fields) == tuple(expected[key] for key in case_fields)
        if readings == 1:
            assert raw == raw_old, "N=1 full-caller must reproduce the original old-policy bytes"
        analyzed = [analysis.analyze_row(row) for row in rows]
        summary = analysis.summarize(analyzed)
        (directory / "gap-budget.json").write_text(json.dumps({"summary": summary, "results": analyzed}, indent=2) + "\n")
        caller_provenance = json.loads((directory / "caller-summary.json").read_text())
        source_changes = {
            name: {"reference": digest, "current": caller_provenance["input_sha256"][name]}
            for name, digest in original_summary["input_sha256"].items()
            if caller_provenance["input_sha256"][name] != digest
        }
        # The maintained dynamic driver now accepts policy_ids; bind and
        # disclose that source difference. No other original input may drift.
        assert set(source_changes) <= {"tools/scan-dynamic-caller.py"}, source_changes
        variant = {
            "readings": readings, "raw_sha256": sha256(raw),
            "reference_raw_byte_identical": raw == raw_old,
            "hook": json.loads((directory / "sampling-hook.json").read_text()),
            "provenance": caller_provenance, "original_reference_input_differences": source_changes,
            "geometry_summary": summary,
        }
        result["variants"].append(variant)
        print(f"Full caller N={readings}: saved={summary['saved']}/21 aborted={summary['aborted']} "
              f"worst_minimax_um={summary['maximum_minimax_residual_um']} "
              f"within5um={summary['budget_counts']['5']['pass_with_unconstrained_correction']}/21", flush=True)
    (output / "caller-manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def compact(row):
    names = ("arm", "scenario", "stiffness_digits_per_um", "requested_points", "prelude_ms",
             "completed_points", "execution_status", "elapsed_endpoint", "kernel_elapsed_us",
             "phase_totals_us", "peak_force_digits", "adc_max_magnitude", "adc_completed",
             "measured_without_physical_contact", "geometry_summary", "failed_phase",
             "abort_reason", "retry_requested", "timed_out")
    return {name: row[name] for name in names if name in row}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-root", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=ROOT,
                        help="Unchanged source checkout; default is this script's repository")
    parser.add_argument("--reference-archive", type=Path)
    parser.add_argument("--corpus", choices=("point", "caller", "both"), default="both")
    parser.add_argument("--_caller-worker", type=int, choices=(1, 2, 3), help=argparse.SUPPRESS)
    args = parser.parse_args()
    source_root = args.repo_root.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if args._caller_worker:
        caller_worker(source_root, output, args._caller_worker)
        return
    if args.corpus == "caller":
        run_callers(source_root, output)
        return
    assert args.legacy_root, "--legacy-root is required for the point comparison"
    generator_path = source_root / "tools/scan-community-comparison.py"
    spec = importlib.util.spec_from_file_location("community_comparison_reference", generator_path)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    archive_path = args.reference_archive or source_root / "research/scan-community-comparison-results.zip"
    raw_reference, reference_rows, reference_report = load_reference(archive_path)
    # Bind the full original generator, fixture and firmware inputs to the
    # retained CI source before making any generated-copy intervention.
    for name, expected in reference_report["provenance"]["current_inputs_sha256"].items():
        assert sha256((source_root / name).read_bytes()) == expected, f"Reference input changed: {name}"
    manifest = {
        "schema": "scan-pressure-window-research-v1",
        "execution_source_commit": os.environ.get("GITHUB_SHA"),
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "reference_archive_sha256": sha256(archive_path.read_bytes()),
        "reference_raw_sha256": sha256(raw_reference),
        "reference_source_commit": reference_report["provenance"]["source_commit"],
        "legacy_commit": base.LEGACY_COMMIT,
        "case_count_per_variant": len(reference_rows),
        "case_keys": [list(row_key(row)) for row in reference_rows],
        "physical_model": reference_report["physical_model"],
        "scope": reference_report["scope"],
        "limitations": reference_report["limitations"] + SAMPLING_LIMITATIONS,
        "variants": [],
    }
    summaries = []
    for readings in (1, 2, 3):
        directory = output / f"n{readings}"
        binary, provenance, patch = compile_variant(base, args.legacy_root.resolve(), directory, readings)
        rows = []
        for expected in reference_rows:
            command = [str(binary)] + [str(value) for value in row_key(expected)]
            run = subprocess.run(command, capture_output=True, text=True, timeout=60)
            if run.returncode:
                raise RuntimeError(f"{command}: exit {run.returncode}\n{run.stderr}")
            row = base.summarize(json.loads(run.stdout))
            assert row_key(row) == row_key(expected)
            if row["arm"] == "community":
                assert row == expected, "The historical arm changed"
            assert sum(row["phase_totals_us"].values()) == row["kernel_elapsed_us"]
            rows.append(row)
            if row["arm"] == "current":
                geometry = row.get("geometry_summary", {})
                print(f"N={readings} {row['scenario']} K={row['stiffness_digits_per_um']} "
                      f"points={row['requested_points']} prelude={row['prelude_ms']}: "
                      f"complete={row['completed_points']} elapsed_us={row['kernel_elapsed_us']} "
                      f"max_error_um={geometry.get('max_abs_um')} "
                      f"minimax_um={geometry.get('minimax_residual_um')} "
                      f"contactless={row['measured_without_physical_contact']} "
                      f"status={row['execution_status']}", flush=True)
        raw = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows).encode()
        if readings == 1:
            assert raw == raw_reference, "N=1 must reproduce every byte of the retained CI raw file"
        (directory / "results.jsonl").write_bytes(raw)
        report = copy.deepcopy(reference_report)
        report["schema"] = "community-current-point-kernel-pressure-window-v1"
        report["provenance"] = provenance
        report["research_patch"] = patch
        report["limitations"] = manifest["limitations"]
        report["results"] = rows
        (directory / "results.json").write_text(json.dumps(report, indent=2) + "\n")
        manifest["variants"].append({
            "readings": readings, "patch": patch, "provenance": provenance,
            "raw_sha256": sha256(raw),
            "reference_raw_byte_identical": raw == raw_reference,
            "historical_rows_identical": True,
        })
        summaries.append({"readings": readings, "results": [compact(row) for row in rows]})
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
    if args.corpus == "both":
        manifest["full_caller"] = run_callers(source_root, output)
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
