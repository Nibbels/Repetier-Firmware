#!/usr/bin/env python3
"""Trace only point 33 of the retained N=1 current/noise comparison case.

Reuse the pinned Community/current generator; add observation-only statements
in generated copies. The complete 100-point output must equal retained CI,
including every original point field and derived summary. No firmware edits,
additional scenarios or changes to ADC, timing, mechanics or decisions.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_RAW_SHA256 = "cb15285c058a57ead65b618fed63cb270457f1a6d2ee08bbb6e47348eb78791f"
PHASES = {0: "Baseline", 1: "FirstApproach", 2: "ApproachCoarse",
          3: "ReleaseCoarse", 4: "ApproachFine", 5: "ReleaseFine"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def substitute(text, before, after):
    assert text.count(before) == 1, (before, text.count(before))
    return text.replace(before, after, 1)


def reference(path):
    with zipfile.ZipFile(path) as archive:
        raw_names = [n for n in archive.namelist() if n.endswith("/results.jsonl")]
        json_names = [n for n in archive.namelist() if n.endswith("/results.json")]
        assert len(raw_names) == len(json_names) == 1
        raw = archive.read(raw_names[0])
        report = json.loads(archive.read(json_names[0]))
    assert sha256(raw) == REFERENCE_RAW_SHA256
    rows = [json.loads(line) for line in raw.splitlines()]
    assert len(rows) == 20 and rows == report["results"]
    candidates = [r for r in rows if (r["arm"], r["scenario"], r["stiffness_digits_per_um"],
        r["requested_points"], r["prelude_ms"]) == ("current", "noise", 65.536, 100, 0)]
    assert len(candidates) == 1
    return report, candidates[0]


def instrument(source_root, directory):
    host = (source_root / 'tests/scan-community-comparison.cpp').read_text()
    host = substitute(host, 'static bool checkedReady = false;', '''static bool checkedReady = false;
static unsigned tracePoint = UINT32_MAX;
static const char* traceStage = "none";
static uint64_t activeSingleStartUs = 0;
static void traceEvent(const char* event, int phase = -1, int digits = INT32_MIN,
    int baseline = INT32_MIN, int moveDelta = 0, uint32_t started = 0, uint32_t read = 0);''')
    host = substitute(host, '    if (legacyMode) continuous.advance(plant, us);',
        '    const unsigned beforeCompletions = singleCompletions;\n    if (legacyMode) continuous.advance(plant, us);')
    host = substitute(host, '    HAL::now = uint32_t(elapsedUs / 1000);', '''    HAL::now = uint32_t(elapsedUs / 1000);
    if (singleCompletions != beforeCompletions)
        traceEvent("adc_complete", -1, single.result());''')
    host = substitute(host, '#include "settings.inc"', '''static void traceEvent(const char* event, int phase, int digits,
    int baseline, int moveDelta, uint32_t started, uint32_t read) {
    if (tracePoint != 33) return;
    std::fprintf(stderr,
        "{\\"event\\":\\"%s\\",\\"stage\\":\\"%s\\",\\"point\\":%u,\\"at_us\\":%llu,"
        "\\"phase\\":%d,\\"digits\\":%d,\\"baseline\\":%d,\\"move_delta\\":%d,"
        "\\"z_steps\\":%ld,\\"actual_z_um\\":%.12g,\\"free_gap_um\\":%.12g,"
        "\\"force_digits\\":%.12g,\\"sample_start_ms\\":%u,\\"sample_read_ms\\":%u,"
        "\\"last_adc_start_us\\":%llu,\\"completed_conversions\\":%u,\\"last_unquantized\\":%.17g}\\n",
        event, traceStage, tracePoint, (unsigned long long)elapsedUs,
        phase, digits, baseline, moveDelta, Printer::zMotion.position,
        plant.actualZ(), plant.actualZ()-plant.freeSurface(), plant.force(),
        started, read, (unsigned long long)activeSingleStartUs, singleCompletions,
        single.unquantized());
}
#include "settings.inc"''')
    host = substitute(host, '        ++singleStarts;', '''        ++singleStarts;
        activeSingleStartUs = elapsedUs;
        traceEvent("adc_start");''')
    host = substitute(host, 'void updateDigitCompensation(int16_t) {',
        'void updateDigitCompensation(int16_t digits) {')
    host = substitute(host, '    ++acceptedSamples;', '''    ++acceptedSamples;
    traceEvent("accepted", -1, digits, INT32_MIN, 0, sample.startedAtMs, sample.readAtMs);''')
    host = substitute(host, '    moveCommon(Printer::zMotion.position, n, true);', '''    traceEvent("move_begin", -1, INT32_MIN, INT32_MIN, n);
    moveCommon(Printer::zMotion.position, n, true);
    traceEvent("move_end", -1, INT32_MIN, INT32_MIN, n);''')
    host = substitute(host, '        for (unsigned i = 0; i < count; ++i) {', '''        for (unsigned i = 0; i < count; ++i) {
            tracePoint = i;
            traceStage = "prepare";
            traceEvent("point_begin");''')
    host = substitute(host, '            out.prepareUs = elapsedUs - phaseStart;', '''            out.prepareUs = elapsedUs - phaseStart;
            traceEvent("prepare_end");
            traceStage = "measure";''')
    host = substitute(host, '            out.measureUs = elapsedUs - phaseStart;', '''            out.measureUs = elapsedUs - phaseStart;
            traceEvent("measure_end");
            traceStage = "retreat";''')
    host = substitute(host, '            out.retreatUs = elapsedUs - phaseStart;', '''            out.retreatUs = elapsedUs - phaseStart;
            traceEvent("retreat_end");''')
    (directory / 'trace-comparison.cpp').write_text(host)

    probe = (directory / 'probe.inc').read_text()
    probe = substitute(probe, '    releaseMax_ = baseline + retryDelta;', '''    releaseMax_ = baseline + retryDelta;
    traceEvent("baseline", int(pointPhase_), baseline, baseline);''')
    probe = substitute(probe, '    if (contactOverload(digits, idleDigits_)) {', '''    traceEvent("decision", int(pointPhase_), digits, idleDigits_);
    if (contactOverload(digits, idleDigits_)) {''')
    probe = substitute(probe, '''    if (digits > contactMax_ || digits < contactMin_)
        return ProbeProgress::Done;''', '''    if (digits > contactMax_ || digits < contactMin_) {
        traceEvent(fine ? "contact_fine" : "contact_coarse", int(pointPhase_), digits, idleDigits_);
        return ProbeProgress::Done;
    }''')
    probe = substitute(probe, '''    if (digits < releaseMax_ && digits > releaseMin_) {
        releaseStarted_ = false;''', '''    if (digits < releaseMax_ && digits > releaseMin_) {
        traceEvent(divisor == 8 ? "released_fine" : "released_coarse", int(pointPhase_), digits, idleDigits_);
        releaseStarted_ = false;''')
    probe = substitute(probe, '            measuredZ_ = Printer::zMotion.scanSteps();', '''            measuredZ_ = Printer::zMotion.scanSteps();
            traceEvent("measured", int(pointPhase_), digits, idleDigits_);''')
    (directory / 'probe.inc').write_text(probe)
    return directory / "trace-comparison.cpp"


def noise_average(start_us, end_us):
    """Independent arithmetic check, not another Plant execution."""
    at, area = start_us, 0.0
    while at < end_us:
        bin_index = at // 73000
        stop = min(end_us, (bin_index + 1) * 73000)
        mask = (1 << 32) - 1
        x = (bin_index & mask) ^ (((bin_index >> 32) * 0x9e3779b9) & mask) ^ 7
        x ^= x >> 16
        x = (x * 0x7feb352d) & mask
        x ^= x >> 15
        x = (x * 0x846ca68b) & mask
        x ^= x >> 16
        area += 8 * (2 * x / 4294967295 - 1) * (stop - at)
        at = stop
    return 500 + area / (end_us - start_us)


def summarize_trace(events, result):
    conversions = {r["completed_conversions"]: r for r in events if r["event"] == "adc_complete"}
    decisions = {r["at_us"]: PHASES[r["phase"]] for r in events if r["event"] == "decision"}
    point_begin = next(r["at_us"] for r in events if r["event"] == "point_begin")
    samples, last_move = [], None
    for row in events:
        if row["event"] == "move_end":
            last_move = row["at_us"]
        if row["event"] != "accepted":
            continue
        adc = conversions[row["completed_conversions"]]
        start = adc["last_adc_start_us"]
        assert start // 1000 == row["sample_start_ms"]
        assert row["at_us"] // 1000 == row["sample_read_ms"]
        sample = {
            "stage": row["stage"], "phase": (
                "Baseline / first approach reuse" if row["stage"] == "prepare" and row["at_us"] in decisions
                else "Baseline" if row["stage"] == "prepare"
                else decisions.get(row["at_us"], row["stage"])),
            "aperture_start_us": start, "aperture_end_us": start + 125000,
            "accepted_us": row["at_us"], "firmware_sample_start_ms": row["sample_start_ms"],
            "firmware_sample_read_ms": row["sample_read_ms"], "digits": row["digits"],
            "unquantized_digits": adc["last_unquantized"], "z_steps": row["z_steps"],
            "gap_um": row["free_gap_um"], "force_digits": row["force_digits"],
            "start_after_previous_move_us": None if last_move is None else start-last_move,
            "start_after_point_begin_us": start-point_begin,
        }
        assert last_move is None or start > last_move
        if row["stage"] == "prepare":
            assert start >= point_begin + 265000  # 250 ms settle + 15 ms spacing in pinned source.
        assert sample["force_digits"] == 0
        assert int(sample["unquantized_digits"] + .5) == sample["digits"]
        samples.append(sample)
    discrepancy = max(abs(noise_average(s["aperture_start_us"], s["aperture_end_us"])
                          - s["unquantized_digits"]) for s in samples)
    assert discrepancy < 1e-8
    baseline = [r["digits"] for r in samples if r["stage"] == "prepare"]
    assert baseline == [495, 498, 496]
    critical = [r for r in events if r["event"] in (
        "baseline", "contact_coarse", "released_coarse", "contact_fine", "released_fine", "measured")]
    assert [(r["event"], r["digits"], r["z_steps"]) for r in critical] == [
        ("baseline", 496, -383), ("contact_coarse", 507, -456),
        ("released_coarse", 498, -456), ("contact_fine", 507, -491),
        ("released_fine", 500, -490), ("measured", 500, -490)]
    return {
        "point": result["points"][33], "local_zero_codes": baseline,
        "local_zero_integer": 496, "contact_if_below": 486, "contact_if_above": 506,
        "release_strictly_between": [491, 501], "critical_events": critical,
        "accepted_samples": samples, "independent_noise_integral_max_difference": discrepancy,
        "force_at_every_logged_event_zero": all(r["force_digits"] == 0 for r in events),
        "all_after_step_apertures_start_after_logged_previous_movement": True,
        "all_baseline_apertures_start_after_point_begin_plus_settle_and_spacing": True,
        "baseline_last_move_note": "The preceding point's retreat is outside the logged point. "
            "Baseline starts are checked against point begin +250ms settle +15ms spacing; "
            "there is no motion during this preparation phase.",
    }


def markdown(evidence):
    lines = ["# Retained N=1 noise case: point 33", "",
        "The complete 100-point output equals retained CI. All logged forces are zero.",
        "Local zero: integer mean of 495, 498, 496 is 496. Contact: code <486 or >506; "
        "release: 491<code<501. The returned height has +116.796875 um geometric error.", "",
        "Times are physical model milliseconds; every aperture lasts 125 ms. "
        "The JSON separately retains firmware integer-millisecond start/read timestamps.", "",
        "| Phase | ADC aperture (ms) | Accepted (ms) | Code | Z steps | Gap (um) |",
        "|---|---:|---:|---:|---:|---:|"]
    for r in evidence["accepted_samples"]:
        lines.append(f"| {r['phase']} | {r['aperture_start_us']/1000:.3f}-"
            f"{r['aperture_end_us']/1000:.3f} | {r['accepted_us']/1000:.3f} | "
            f"{r['digits']} | {r['z_steps']} | {r['gap_um']:.6f} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--legacy-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference-archive", type=Path)
    args = parser.parse_args()
    source_root = args.repo_root.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    archive = args.reference_archive or source_root / "research/scan-community-comparison-results.zip"
    report, expected = reference(archive)
    for name, digest in report["provenance"]["current_inputs_sha256"].items():
        assert sha256((source_root / name).read_bytes()) == digest, name
    # Import the existing generator without writing bytecode into the source tree.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("community_comparison_reference",
                                                  source_root / "tools/scan-community-comparison.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    _, provenance = base.build(args.legacy_root.resolve(), output)
    assert provenance["generated_includes"] == report["provenance"]["generated_includes"]
    directory = output / "build"
    host = instrument(source_root, directory)
    command = provenance["compile_command"][:]
    command[command.index(str(source_root / "tests/scan-community-comparison.cpp"))] = str(host)
    binary = directory / "noise-trace"
    command[-1] = str(binary)
    subprocess.run(command, check=True)
    run = subprocess.run([str(binary), "current", "noise", "65.536", "100", "0"],
                         text=True, capture_output=True, check=True, timeout=60)
    result = base.summarize(json.loads(run.stdout))
    assert result == expected, "Observation-only replay changed original CI fields"
    assert len(result["points"]) == 100
    events = [json.loads(line) for line in run.stderr.splitlines()]
    assert all(r["point"] == 33 for r in events)
    evidence = summarize_trace(events, result)
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    (output / "point33-trace.jsonl").write_text(run.stderr)
    (output / "point33-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    table = markdown(evidence)
    (output / "point33-summary.md").write_text(table)
    for name, digest in report["provenance"]["current_inputs_sha256"].items():
        assert sha256((source_root / name).read_bytes()) == digest, name
    manifest = {
        "schema": "scan-pressure-noise-trace-v1", "reference_raw_sha256": REFERENCE_RAW_SHA256,
        "reference_archive_sha256": sha256(archive.read_bytes()),
        "reference_source_commit": report["provenance"]["source_commit"],
        "original_provenance": provenance, "compile_command": command,
        "replay_case": ["current", "noise", 65.536, 100, 0], "logged_point_index": 33,
        "all_original_100_point_and_summary_fields_equal_ci": result == expected,
        "original_source_hashes_verified_before_and_after": True,
        "phase_enum": PHASES, "unset_integer_sentinel": -2147483648,
        "raw_event_adc_start_note": "last_adc_start_us may refer to a newly started conversion; "
            "accepted sample windows are joined to adc_complete by completed_conversions in evidence JSON",
        "raw_event_adc_completion_note": "at_us is observed advance end; exact end is aperture start +125000us",
        "generated_observation_sha256": {str(p.relative_to(output)): sha256(p.read_bytes())
            for p in (host, directory / "probe.inc")},
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "outputs_sha256": {name: sha256((output / name).read_bytes()) for name in (
            "result.json", "point33-trace.jsonl", "point33-evidence.json", "point33-summary.md")},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(table, end="")
    print("Complete 100-point result and summaries identical to retained CI: yes")


if __name__ == "__main__":
    main()
