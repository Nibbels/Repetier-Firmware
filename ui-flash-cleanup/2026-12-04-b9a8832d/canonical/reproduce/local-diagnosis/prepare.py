#!/usr/bin/env python3
"""Retain local A73 repair diagnostics; never promote them to hosted CI evidence."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ui_archive_prep", HERE.parent / "prepare.py")
prep = importlib.util.module_from_spec(spec); spec.loader.exec_module(prep)
require, sha = prep.require, prep.sha
IMAGE_SHA = "d92034eae9309ce9757d10b96847bebfa9afcf35"
ARCHIVE_SHA256 = "4acf3894fede97542068d27e8eb7142bb5316498f490da7b2937ee1d87a8a7bf"
REPAIR_SOURCE_SHA = "2e3c9b2dc202211f52132e3a39612c922e0d0a3a"


def stream_sha(stream):
    result = hashlib.sha256()
    for data in iter(lambda: stream.read(1024 * 1024), b""):
        result.update(data)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path); parser.add_argument("output", type=Path)
    args = parser.parse_args(); workspace = args.workspace.resolve()
    snapshot = workspace / "a73-ui-snapshot"
    downstream = workspace / "evidence/ui-post-a73-validation"
    original = workspace / "evidence/ui-candidate-d92034ea.zip"
    summary = json.loads((downstream / "validation-summary.json").read_text())
    comparison = json.loads((snapshot / "a73-baseline-comparison.json").read_text())
    analyzers = json.loads((snapshot / "analyzer-file-hashes.json").read_text())
    a73_bytes = (snapshot / "a73-linked-d92034ea.json").read_bytes(); a73 = json.loads(a73_bytes)
    require(prep.file_sha(original) == ARCHIVE_SHA256, "original diagnostic image upload changed")
    require(a73["merge"] == IMAGE_SHA and a73["archiveSha256"] == ARCHIVE_SHA256 and
            a73["archiveFailures"] == [] and a73["releaseProof"] is False, "local A73 binding differs")
    require(sha(a73_bytes) == summary["newLocalA73ReportSha256"] == comparison["reportSha256"], "A73 digest mismatch")
    require(a73_bytes == (downstream / "reports/a73-linked.json").read_bytes(), "downstream A73 copy differs")
    require(summary["testedImageMerge"] == IMAGE_SHA and summary["originalUploadArchiveSha256"] == ARCHIVE_SHA256,
            "downstream image binding differs")
    require(not comparison["priorTrueRegressions"] and not comparison["missingPriorTrue"] and
            not comparison["newDiagnosticErrors"], "local baseline comparison reports regression")
    require(len(summary["reports"]) == 9, "expected nine local follow-up gates")
    for name, row in summary["reports"].items():
        path = downstream / row["path"]
        require(path.stat().st_size == row["bytes"] and prep.file_sha(path) == row["sha256"] and
                row["cliExitCode"] == 0 and set(row["boards"]) == set(prep.BOARDS), f"local report differs: {name}")
    for board, row in a73["boards"].items():
        masks = row["foregroundMask"]
        require(masks["unresolvedContexts"] == masks["changedReturnIContexts"] == 0 and
                masks["maskedCalleesAllClosed"] and row["progressGrantDiagnostic"]["verified"], f"A73 diagnostic failed: {board}")
    for name, row in analyzers.items():
        path = snapshot / "current-tools/tools/task0034" / name; raw = path.read_bytes()
        require(sha(raw) == row["sha256"] and
                hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["gitBlob"],
                f"A73 generator source identity differs: {name}")
    for name, digest in summary["toolFilesSha256"].items():
        require(prep.file_sha(downstream / name) == digest, f"downstream tool snapshot differs: {name}")
    clarification = json.loads((downstream / "provenance-clarification.json").read_text())
    require(clarification["sourceGitRevision"] == IMAGE_SHA and
            clarification["consumedA73Report"]["sha256"] == sha(a73_bytes), "tool clarification provenance differs")
    require(len(clarification["directlyFetchedToolCopies"]) == 11, "expected eleven LF-qualified tool copies")
    for row in clarification["directlyFetchedToolCopies"]:
        raw = (downstream / row["path"]).read_bytes()
        require(sha(raw) == row["actualSha256"] and len(raw) == row["actualBytes"] and raw.endswith(b"\n"),
                "actual local tool differs from LF clarification")
        # Compare in memory only; the used local files retain their exact bytes.
        git_raw = raw[:-1]
        require(hashlib.sha1(b"blob " + str(len(git_raw)).encode() + b"\0" + git_raw).hexdigest() ==
                row["storedD920GitBlobSha1"] == row["gitBlobSha1AfterRemovingExactlyOneFinalLf"],
                "documented one-LF relationship does not match the stored Git blob")
    require(len(clarification["unusedGeneratorCopies"]) == 2 and
            all(row["executedByNinePostA73GateClis"] is False for row in clarification["unusedGeneratorCopies"]),
            "unused generator classification differs")
    inputs = json.loads((downstream / "input-manifest.json").read_text())
    derived = json.loads((downstream / "derived-container-manifest.json").read_text())
    require(inputs["originalContainerSha256"] == derived["originalContainerSha256"] == ARCHIVE_SHA256 and
            derived["a73ReportSha256"] == sha(a73_bytes), "input manifest provenance differs")
    expected = dict(inputs["reusedMembers"])
    for name, digest in derived["members"].items():
        if name == "a73-linked.json":
            require(digest == sha(a73_bytes), "derived A73 member differs")
            continue
        require(name not in expected or expected[name] == digest, "input manifests disagree")
        expected[name] = digest
    with zipfile.ZipFile(original) as z:
        require(z.read("a73-linked.json") == b"", "original failed A73 was changed")
        for name, digest in expected.items():
            with z.open(name) as stream:
                require(stream_sha(stream) == digest, f"reused original member mismatch: {name}")
        stream_proof = json.loads((downstream / "joint-stream-proof.json").read_text())
        with z.open(stream_proof["member"]) as stream:
            digest = stream_sha(stream)
        require(digest == stream_proof["expectedMemberSha256"] == stream_proof["actualMemberSha256"] and
                z.getinfo(stream_proof["member"]).file_size == stream_proof["bytes"] and
                stream_proof["match"] and stream_proof["cliExitCode"] == 0, "joint FIFO proof input differs")
    paths = {snapshot / name for name in ("analyzer-file-hashes.json", "a73-baseline-comparison.json", "a73-linked-d92034ea.json")}
    paths.update(snapshot.glob("*.patch"))
    paths.update(snapshot.glob("parents/*.py"))
    paths.update(snapshot.glob("current-tools/**/*.py"))
    paths.update(downstream / name for name in ("validation-summary.json", "input-manifest.json",
        "derived-container-manifest.json", "joint-stream-proof.json", "provenance-clarification.json", "README.md", "run_joint_stream.py"))
    paths.update(downstream / name for name in summary["toolFilesSha256"])
    paths.update(p for p in (downstream / "reports").iterdir() if p.is_file() and p.name != "joint-chain-window.json")
    payloads = {str(path.relative_to(workspace)): path.read_bytes() for path in paths}
    payloads["LOCAL-DIAGNOSIS.md"] = (HERE / "README.md").read_bytes()
    args.output.mkdir(parents=True, exist_ok=True)
    retained = prep.solid_archive(args.output / "local-a73-repair-diagnostics.tar.xz", payloads, payloads.__getitem__)
    require(retained == prep.solid_archive(args.output / retained["file"], payloads, payloads.__getitem__), "retained diagnosis verification differs")
    manifest = {
        "schema": "rfx000-ui-local-a73-diagnosis-v1", "local_diagnosis_only": True,
        "qualification": "Not hosted CI, not a new firmware build, not a release proof",
        "tested_image_merge": IMAGE_SHA, "original_failed_upload_sha256": ARCHIVE_SHA256,
        "repair_source_head_provided_by_owner": REPAIR_SOURCE_SHA,
        "a73_report_sha256": sha(a73_bytes), "retained": retained,
        "verified_original_input_members": len(expected), "verified_downstream_reports": 9,
        "verified_downstream_tool_snapshots": len(summary["toolFilesSha256"]),
        "verified_additional_final_lf_relationships": 11,
        "provenance_clarification_sha256": prep.file_sha(downstream / "provenance-clarification.json"),
        "omitted_detailed_joint_output": summary["reports"]["joint-chain-window"],
        "omitted_large_joint_input": stream_proof,
        "tool_provenance_note": "A73 generator ownership hashes and downstream tool snapshots are separate. A copied tool inventory is not evidence that every listed script was executed or equals the repair head.",
        "script_sha256": prep.file_sha(Path(__file__)), "helper_sha256": prep.file_sha(HERE.parent / "prepare.py"),
    }
    (args.output / "manifest.json").write_bytes(prep.json_bytes(manifest))
    print(json.dumps({"file": str(args.output / retained["file"]), "bytes": retained["bytes"],
        "sha256": retained["sha256"], "members": len(retained["members"]),
        "original_input_members_verified": len(expected), "local_gate_reports_verified": 9}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as error:
        print(f"local diagnosis retention refused: {error}", file=sys.stderr); raise SystemExit(1)
