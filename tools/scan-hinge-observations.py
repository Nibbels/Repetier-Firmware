#!/usr/bin/env python3
"""Observation-only N=1/N=2 tuples from the retained point-kernel corpus.

Reuses the original comparison build and exact point-33 observer, extending
the observer to every original current point and annotating pressure windows.
No measurement, move, plant, decision or original result is changed. Model
geometry/force is kept only in the scoring fields of the derived tuples.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
REFERENCE_SHA256 = "ae9e53f6dc0ab5c147df75d672995415000a0675ce0a559007524d09c0939d10"
RAW_SHA256 = {1: "cb15285c058a57ead65b618fed63cb270457f1a6d2ee08bbb6e47348eb78791f",
              2: "4eea2b7a0823424f47b59db51479cdd307221777db7681e11bfec3ea55cd9e3c"}
PHASES = {0: "Baseline", 1: "FirstApproach", 2: "ApproachCoarse",
          3: "ReleaseCoarse", 4: "ApproachFine", 5: "ReleaseFine"}
MOTION_BRANCHES = ("ApproachCoarse", "ReleaseCoarse", "ApproachFine", "ReleaseFine")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def replace_once(text, before, after):
    assert text.count(before) == 1, (before, text.count(before))
    return text.replace(before, after, 1)


def instrument(trace, source_root, directory):
    """Extend existing observer only; use actual record result for window labels."""
    host_path = trace.instrument(source_root, directory)
    host = host_path.read_text()
    host = replace_once(host, 'static const char* traceStage = "none";',
        'static const char* traceStage = "none";\nstatic int tracePhase = 0;\nstatic unsigned traceSampleSequence = 0;')
    host = replace_once(host, '    if (tracePoint != 33) return;',
        '    if (tracePoint == UINT32_MAX) return;')
    host = replace_once(host, '        "\\\"phase\\\":%d,\\\"digits\\\":%d,',
        '        "\\\"phase\\\":%d,\\\"sample_sequence\\\":%u,\\\"digits\\\":%d,')
    host = replace_once(host, '        phase, digits, baseline, moveDelta, Printer::zMotion.position,',
        '        phase, traceSampleSequence, digits, baseline, moveDelta, Printer::zMotion.position,')
    host = replace_once(host, '    traceEvent("accepted", -1, digits, INT32_MIN, 0, sample.startedAtMs, sample.readAtMs);',
        '    traceSampleSequence = sample.sequence;\n    traceEvent("accepted", tracePhase, digits, INT32_MIN, 0, sample.startedAtMs, sample.readAtMs);')
    host = replace_once(host, '            tracePoint = i;\n            traceStage = "prepare";',
        '            tracePoint = i;\n            tracePhase = 0;\n            traceStage = "prepare";')
    host_path.write_text(host)

    path = directory / "probe.inc"
    probe = path.read_text()
    phase_assignments = re.findall(r'pointPhase_ = PointPhase::\w+;', probe)
    assert len(phase_assignments) == 6, phase_assignments
    probe = re.sub(r'(pointPhase_ = PointPhase::\w+;)',
                   r'{ \1 tracePhase = int(pointPhase_); }', probe)
    probe = replace_once(probe,
        '    if (measurement.record(sample.startedAtMs, sample.readAtMs, digits))\n        updateDigitCompensation(digits);',
        '''    if (measurement.record(sample.startedAtMs, sample.readAtMs, digits)) {
        updateDigitCompensation(digits);
        if (measurement.result() == PressureMeasurement::Result::Stable)
            traceEvent("window_stable", tracePhase, measurement.average());
        else if (measurement.result() == PressureMeasurement::Result::Unstable)
            traceEvent("window_failed", tracePhase);
        else if (measurement.minimum() == INT16_MAX)
            traceEvent("window_discard", tracePhase);
    }''')
    path.write_text(probe)
    return host_path


def support(samples, ids):
    values = [samples[i] for i in ids]
    coordinates = sorted({s["z_steps"] for s in values})
    return {
        "samples": len(values), "distinct_z": len(coordinates),
        "z_span_um": (coordinates[-1] - coordinates[0]) * 1000 / 1280 if coordinates else 0,
        "oracle_only": {
            "free_distinct_z": len({s["z_steps"] for s in values if s["scoring"]["force_digits"] == 0}),
            "loaded_distinct_z": len({s["z_steps"] for s in values if s["scoring"]["force_digits"] > 0}),
        },
    }


def derive(events, result):
    """Extract exact fresh tuples; branch policy is explicit and independent of force."""
    conversions = {r["completed_conversions"]: r for r in events if r["event"] == "adc_complete"}
    by_point, pending, last_move, window_id = {}, [], None, 0
    for event_index, row in enumerate(events):
        point = by_point.setdefault(row["point"], {"point_index": row["point"],
            "samples": [], "decisions": [], "windows": [], "events": []})
        point["events"].append({"event": row["event"], "at_us": row["at_us"],
            "phase": row["phase"], "stage": row["stage"], "z_steps": row["z_steps"],
            "move_delta": row["move_delta"]})
        if row["event"] == "point_begin":
            assert not pending
            point["begin_us"] = row["at_us"]
        if row["event"] == "move_end":
            last_move = row["at_us"]
        if row["event"] == "accepted":
            adc = conversions[row["completed_conversions"]]
            start = adc["last_adc_start_us"]
            assert start // 1000 == row["sample_start_ms"]
            assert row["at_us"] // 1000 == row["sample_read_ms"]
            assert last_move is None or start > last_move
            phase = "Baseline" if row["stage"] == "prepare" else (
                "Retreat" if row["stage"] == "retreat" else PHASES[row["phase"]])
            sample = {
                "sample_index": len(point["samples"]), "event_index": event_index,
                "phase": phase, "phase_id": row["phase"], "stage": row["stage"],
                "firmware_sequence": row["sample_sequence"],
                "model_conversion_id": row["completed_conversions"],
                "aperture_start_us": start, "aperture_end_us": start + 125000,
                "accepted_us": row["at_us"],
                "firmware_started_ms": row["sample_start_ms"],
                "firmware_read_ms": row["sample_read_ms"],
                "start_after_previous_move_us": None if last_move is None else start-last_move,
                "z_steps": row["z_steps"], "x_compression_um": -row["z_steps"] * 1000 / 1280,
                "digits": row["digits"], "p_compression_digits": -row["digits"],
                "window_id": window_id, "window_status": "pending",
                "scoring": {"actual_z_um": row["actual_z_um"], "free_gap_um": row["free_gap_um"],
                    "force_digits": row["force_digits"], "unquantized_adc_digits": adc["last_unquantized"]},
            }
            assert sample["aperture_end_us"] <= sample["accepted_us"]
            if phase == "Baseline":
                assert start >= point["begin_us"] + 265000
            point["samples"].append(sample)
            pending.append(sample)
        if row["event"] in ("window_stable", "window_discard", "window_failed"):
            assert pending and len({s["z_steps"] for s in pending}) == 1
            status = row["event"].removeprefix("window_")
            for sample in pending:
                sample["window_status"] = status
            window = {"id": window_id, "status": status,
                "sample_indices": [s["sample_index"] for s in pending],
                "z_steps": pending[0]["z_steps"], "phase": pending[0]["phase"],
                "ended_us": row["at_us"], "decision_mean": row["digits"] if status == "stable" else None}
            if status == "stable":
                assert int(sum(s["digits"] for s in pending)/len(pending)) == row["digits"]
            point["windows"].append(window)
            pending = []
            window_id += 1
        if row["event"] == "decision":
            point["decisions"].append({"at_us": row["at_us"], "phase": PHASES[row["phase"]],
                "digits": row["digits"], "baseline": row["baseline"], "z_steps": row["z_steps"],
                "latest_sample_index": len(point["samples"])-1,
                "latest_firmware_sequence": row["sample_sequence"]})
    output = []
    for point in sorted(by_point.values(), key=lambda p:p["point_index"]):
        samples = point["samples"]
        assert len({s["model_conversion_id"] for s in samples}) == len(samples)
        point["original_result"] = result["points"][point["point_index"]]
        point["strict_branches"] = {phase: [i for i,s in enumerate(samples) if s["phase"] == phase]
                                    for phase in MOTION_BRANCHES}
        point["boundary_seeded_branches"] = {}
        for phase in MOTION_BRANCHES:
            ids = point["strict_branches"][phase][:]
            phase_id = next(k for k,v in PHASES.items() if v == phase)
            # Keep the entire preceding stable observation window at the
            # reversal/boundary, with equal weight per raw sample. Selection
            # uses window status, event order and phase, never physical force.
            preceding = [i for i,s in enumerate(samples) if s["stage"] != "retreat"
                         and s["phase_id"] < phase_id and s["window_status"] == "stable"
                         and (not ids or i < ids[0])]
            if preceding and (ids or any(d["phase"] == phase for d in point["decisions"])):
                window = samples[preceding[-1]]["window_id"]
                seed = [i for i in preceding if samples[i]["window_id"] == window]
                assert seed == next(w["sample_indices"] for w in point["windows"] if w["id"] == window)
                ids = seed + ids
            point["boundary_seeded_branches"][phase] = ids
            coordinates = [samples[i]["z_steps"] for i in ids]
            sign = -1 if phase.startswith("Approach") else 1
            assert all(sign*(b-a) >= 0 for a,b in zip(coordinates,coordinates[1:])), (phase, coordinates)
        # Diagnostic extension: final fine release and later clearance retreat
        # share the upward direction, but cross the actual measured/publication
        # boundary. Never count them as extra samples used by current firmware.
        release = point["boundary_seeded_branches"]["ReleaseFine"]
        retreat = [i for i,s in enumerate(samples) if s["phase"] == "Retreat"]
        extended = release + retreat if release else []
        coordinates = [samples[i]["z_steps"] for i in extended]
        assert all(b>=a for a,b in zip(coordinates,coordinates[1:]))
        point["release_plus_retreat_diagnostic"] = extended
        point["support"] = {
            "strict": {p:support(samples,ids) for p,ids in point["strict_branches"].items()},
            "boundary_seeded": {p:support(samples,ids) for p,ids in point["boundary_seeded_branches"].items()},
            "release_plus_retreat_diagnostic": support(samples,extended),
        }
        output.append(point)
    assert len(output) == len(result["points"])
    return output


def summarize(points):
    rows = {}
    for kind in ("strict", "boundary_seeded"):
        for phase in MOTION_BRANCHES:
            values = [p["support"][kind][phase] for p in points]
            rows[kind+"/"+phase] = {
                "points":len(values), "min_distinct_z":min(v["distinct_z"] for v in values),
                "max_distinct_z":max(v["distinct_z"] for v in values),
                "at_least_six_distinct_z":sum(v["distinct_z"]>=6 for v in values),
                "oracle_three_free_and_three_loaded":sum(v["oracle_only"]["free_distinct_z"]>=3 and
                    v["oracle_only"]["loaded_distinct_z"]>=3 for v in values),
            }
    extended = [p["support"]["release_plus_retreat_diagnostic"] for p in points]
    rows["release_plus_retreat_diagnostic"] = {
        "points":len(extended), "max_distinct_z":max(v["distinct_z"] for v in extended),
        "oracle_three_free_and_three_loaded":sum(v["oracle_only"]["free_distinct_z"]>=3 and
            v["oracle_only"]["loaded_distinct_z"]>=3 for v in extended),
    }
    return rows


def dump_gzip(path, value):
    raw = "".join(json.dumps(row,separators=(",",":"))+"\n" for row in value).encode()
    path.write_bytes(gzip.compress(raw, mtime=0))
    return {"sha256":sha256(path.read_bytes()), "uncompressed_sha256":sha256(raw),
            "bytes":path.stat().st_size, "uncompressed_bytes":len(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--legacy-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference-archive", type=Path)
    args = parser.parse_args()
    source = args.repo_root.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True,exist_ok=True)
    archive_path = args.reference_archive or source / "research/scan-pressure-window-results.zip"
    archive_bytes = archive_path.read_bytes()
    assert sha256(archive_bytes) == REFERENCE_SHA256
    base = module("hinge_base", source / "tools/scan-community-comparison.py")
    windows = module("hinge_windows", source / "tools/scan-pressure-window-research.py")
    trace = module("hinge_trace", source / "tools/scan-pressure-noise-trace.py")
    base.ROOT = source
    manifest = {"schema":"scan-hinge-observations-v1", "source_commit":os.environ.get("GITHUB_SHA"),
        "script_sha256":sha256(Path(__file__).read_bytes()),
        "reference_archive_sha256":sha256(archive_bytes), "variants":[],
        "scope":"Observation-only current point-kernel corpus, no full caller, no new movement or model input",
        "fit_input_fields":["x_compression_um","p_compression_digits","z_steps","digits",
            "aperture_start_us","aperture_end_us","accepted_us","firmware_sequence","phase","window_status"],
        "scoring_only":"All tuple scoring fields and original geometry results; never control acquisition or fit selection",
        "branch_policy":{
            "strict":"Each actual approach/release phase separately, retaining raw fresh samples including discarded windows",
            "boundary_seeded":"Strict branch plus all raw members of last completed stable window from preceding phase; equal raw-sample weights; monotonicity asserted",
            "release_plus_retreat":"Diagnostic only: final release plus post-publication clearance samples; control/wait boundary retained",
            "no_hidden_oracle_selection":True,
        },
        "limitations":["Every original result must remain identical; this cannot demonstrate accuracy of an active fit-based scan",
            "N=2 produces additional temporal values at existing positions, not additional spatial support",
            "Physical model time excludes logging/computation wall time and does not qualify AVR execution costs",
            "Per-window status distinguishes raw samples from unstable discarded windows and stable means",
            "Model-only free/loaded support counts diagnose observability; they are unavailable to production firmware"],
    }
    with zipfile.ZipFile(archive_path) as archive:
        for n in (1,2):
            member = next(name for name in archive.namelist() if name.endswith(f"/n{n}/results.jsonl"))
            raw_reference = archive.read(member)
            assert sha256(raw_reference) == RAW_SHA256[n]
            reference = [json.loads(line) for line in raw_reference.splitlines()]
            community_raw = b"".join(line for line in raw_reference.splitlines(keepends=True)
                if json.loads(line)["arm"] == "community")
            if n == 1:
                (output/"community-reference.jsonl").write_bytes(community_raw)
                manifest["community_reference"] = {"sha256":sha256(community_raw),
                    "rows":len(community_raw.splitlines()), "executed_by_this_observer":False,
                    "scope":"Unchanged archived controls, retained for comparison, not a new legacy execution"}
            else:
                assert community_raw == (output/"community-reference.jsonl").read_bytes()
                manifest["community_reference"]["n1_n2_archived_bytes_identical"] = True
            report_name = next(name for name in archive.namelist() if name.endswith(f"/n{n}/results.json"))
            reference_report = json.loads(archive.read(report_name))
            for name,digest in reference_report["provenance"]["current_inputs_sha256"].items():
                assert sha256((source/name).read_bytes()) == digest, name
            directory = output/f"n{n}"
            binary,provenance,patch = windows.compile_variant(base,args.legacy_root.resolve(),directory,n)
            host = instrument(trace,source,directory/"build")
            command = provenance["compile_command"][:]
            command[command.index(str(source/"tests/scan-community-comparison.cpp"))] = str(host)
            binary = directory/"build/hinge-observations"
            command[-1] = str(binary)
            subprocess.run(command,check=True)
            variant = {"readings":n,"reference_raw_sha256":sha256(raw_reference),
                "physical_model":reference_report["physical_model"],
                "original_provenance":provenance,"sampling_patch":patch,"compile_command":command,
                "generated_observer_sha256":{str(p.relative_to(directory)):sha256(p.read_bytes())
                    for p in (host,directory/"build/probe.inc")},"cases":[]}
            current_raw = []
            for case_index,expected in enumerate(reference):
                if expected["arm"] != "current":
                    continue
                run = subprocess.run([str(binary)]+[str(v) for v in windows.row_key(expected)],
                    capture_output=True,text=True,check=True,timeout=60)
                actual = base.summarize(json.loads(run.stdout))
                assert actual == expected, (n,case_index,"observer changed original result")
                current_raw.append(actual)
                events = [json.loads(line) for line in run.stderr.splitlines()]
                points = derive(events,actual)
                stem = f"case-{case_index:02d}"
                event_path = directory/(stem+"-events.jsonl.gz")
                observation_path = directory/(stem+"-observations.jsonl.gz")
                info = {"case_index":case_index,"key":list(windows.row_key(actual)),
                    "original_result_equal":True,"original_result":actual,
                    "event_file":str(event_path.relative_to(output)),
                    "event_archive":dump_gzip(event_path,events),
                    "observation_file":str(observation_path.relative_to(output)),
                    "observation_archive":dump_gzip(observation_path,points),
                    "original_points":len(points), "raw_accepted_samples":sum(len(p["samples"]) for p in points),
                    "discarded_windows":sum(w["status"]=="discard" for p in points for w in p["windows"]),
                    "support":summarize(points)}
                variant["cases"].append(info)
                print(f"N={n} case={case_index:02d} {actual['scenario']} K={actual['stiffness_digits_per_um']} "
                    f"points={len(points)} raw={info['raw_accepted_samples']} original_equal=yes",flush=True)
            raw = b"".join(json.dumps(r,separators=(",",":" )).encode()+b"\n" for r in current_raw)
            expected_raw = b"".join(line for line in raw_reference.splitlines(keepends=True)
                if json.loads(line)["arm"] == "current")
            assert raw == expected_raw
            (directory/"current-results.jsonl").write_bytes(raw)
            variant["original_current_subset_byte_identical"] = True
            variant["current_raw_sha256"] = sha256(raw)
            manifest["variants"].append(variant)
            for name,digest in reference_report["provenance"]["current_inputs_sha256"].items():
                assert sha256((source/name).read_bytes()) == digest, name
    manifest["imported_tools_sha256"] = {name:sha256((source/"tools"/name).read_bytes()) for name in
        ("scan-community-comparison.py","scan-pressure-window-research.py","scan-pressure-noise-trace.py")}
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    summary = [{"readings":v["readings"],"cases":[{k:c[k] for k in
        ("case_index","key","original_points","raw_accepted_samples","discarded_windows","support")}
        for c in v["cases"]]} for v in manifest["variants"]]
    (output/"support-summary.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__ == "__main__":
    main()
