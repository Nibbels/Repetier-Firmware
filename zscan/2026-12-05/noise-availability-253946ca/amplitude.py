#!/usr/bin/env python3
"""Replay a fixed amplitude/seed grid with the pinned RFx000 host point kernel."""
import argparse
import hashlib
import importlib.util
import json
import lzma
import os
from pathlib import Path
import shutil
import tempfile


def load_suite(root):
    spec = importlib.util.spec_from_file_location("dynamics", root / "tests/scan-beta-dynamics.py")
    suite = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(suite)
    return suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.checkout.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    suite = load_suite(source)
    amplitudes = range(1, 9)
    seeds = (7, 11, 23, 47)
    inputs = {name: suite.sha256(source / name) for name in suite.SOURCE_INPUTS}
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        variant = base / "variant"
        for name in suite.SOURCE_INPUTS:
            destination = variant / name
            destination.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source / name, destination)
        driver = variant / "tests/scan-beta-dynamics.cpp"
        original = driver.read_text()
        anchor = 'config.noiseAmplitude = scenario == "noise" ? 8 : 1;'
        assert original.count(anchor) == 1
        driver.write_text(original.replace(anchor, 'config.noiseAmplitude = std::atoi(std::getenv("SCAN_MODEL_AMPLITUDE"));'))

        common = {}
        rows_by_id = {}
        for label, root in (("reference", source), ("sweep", variant)):
            build = base / label
            build.mkdir()
            suite.ROOT = root
            binary, common[label] = suite.build(build)
            if label == "reference":
                for spec in suite.cases():
                    if spec["case_id"] in ("owner-quiet-noise", "preflight-noise", "core-noise-kernel"):
                        rows_by_id[spec["case_id"]] = suite.execute(binary, spec)
                continue
            for amplitude in amplitudes:
                os.environ["SCAN_MODEL_AMPLITUDE"] = str(amplitude)
                for seed in seeds:
                    for gate in (True, False):
                        spec = suite.case(f"a{amplitude}-seed{seed}-gate{int(gate)}", "noise",
                                          points=100, gate=gate, seed=seed, group="amplitude")
                        row = suite.execute(binary, spec)
                        # Each historical endpoint must match the unmodified driver, including
                        # every point, stop record, and modeled time. Only case labels differ.
                        if seed == 7:
                            reference = ({(1, True): "owner-quiet-noise", (8, True): "preflight-noise",
                                          (8, False): "core-noise-kernel"}).get((amplitude, gate))
                            if reference:
                                control = rows_by_id[reference]
                                exclude = {"scenario", "group", "case_id"}
                                assert {k:v for k,v in row.items() if k not in exclude} == {
                                    k:v for k,v in control.items() if k not in exclude}
                        row["amplitude_digits"] = amplitude
                        rows.append(row)
        assert common["reference"] == common["sweep"]

    compressed = output / "observations.jsonl.xz"
    with lzma.open(compressed, "wt", encoding="utf-8") as stream:
        for row in rows:
            stream.write(suite.encoded(row) + "\n")
    summary = []
    for amplitude in amplitudes:
        for gate in (True, False):
            subset = [r for r in rows if r["amplitude_digits"] == amplitude and r["preflight"] == gate]
            errors = [p["error_um"] for r in subset for p in r["points"]]
            summary.append({
                "amplitude": amplitude, "preflight": gate, "seeds": list(seeds),
                "points_by_seed": [r["completed"] for r in subset],
                "gate_time_ms_by_seed": [r["preflight_ms"] for r in subset],
                "gate_timeouts": sum(r["status"] == "preflight-failed" for r in subset),
                "point_retry_stops": sum(r["retry"] for r in subset),
                "completed_series": sum(r["completed"] == 100 for r in subset),
                "published_points": len(errors), "requested_points": 100 * len(subset),
                "false_accepts": sum(r["false_accepts"] for r in subset),
                "errors_um": suite.errors(errors),
            })
    result = {"inputs_sha256": inputs, "extracted_code_sha256": common["sweep"],
              "raw_sha256": hashlib.sha256(compressed.read_bytes()).hexdigest(),
              "endpoint_controls": sorted(rows_by_id), "cases": len(rows), "groups": summary}
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
