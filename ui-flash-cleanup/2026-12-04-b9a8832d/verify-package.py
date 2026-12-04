#!/usr/bin/env python3
"""Verify the final archive tree, all solid-container members and cross-bindings."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tarfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ui_archive_prep", ROOT / "canonical/reproduce/prepare.py")
prep = importlib.util.module_from_spec(spec); spec.loader.exec_module(prep)


def records():
    result = {}
    for path in sorted(ROOT.rglob("*")):
        relative = str(path.relative_to(ROOT))
        if not path.is_file() or relative == "manifest.json":
            continue
        raw = path.read_bytes()
        result[relative] = {"bytes": len(raw), "sha256": prep.sha(raw),
            "git_blob_sha1": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
    return result


def verify_tar(root, info):
    path = root / prep.safe_name(info["file"])
    prep.require(path.stat().st_size == info["bytes"] and prep.file_sha(path) == info["sha256"],
                 "tar.xz mismatch: " + str(path))
    seen = set()
    with tarfile.open(path, "r:xz") as archive:
        for item in archive:
            prep.require(item.isfile() and item.name not in seen, "duplicate or non-file member")
            expected = info["members"][prep.safe_name(item.name)]
            raw = archive.extractfile(item).read()
            prep.require(len(raw) == expected["bytes"] and prep.sha(raw) == expected["sha256"],
                         "tar member mismatch: " + item.name)
            seen.add(item.name)
    prep.require(seen == set(info["members"]), "tar member set mismatch")
    return len(seen)


def main():
    manifest = json.loads((ROOT / "manifest.json").read_text())
    actual_files = records()
    prep.require(actual_files == manifest["files"], "package file set, lengths or hashes differ")
    canonical = prep.verify(ROOT / "canonical/manifest.json")
    second = json.loads((ROOT / "failure-d920/manifest.json").read_text())
    binding = json.loads((ROOT / "failure-d920/final-binding.json").read_text())
    local = json.loads((ROOT / "local-diagnosis/manifest.json").read_text())
    prep.require(binding["failed_manifest_sha256"] == prep.file_sha(ROOT / "failure-d920/manifest.json"),
                 "cross-bound failure manifest differs")
    prep.require(binding["all_image_payloads_identical"] and binding["original_member_reconstruction_complete"],
                 "failed original member reconstruction not closed")
    extra = verify_tar(ROOT / "failure-d920", second["retained"]) + verify_tar(ROOT / "local-diagnosis", local["retained"])
    archives = canonical["archives_verified"] + 2
    if binding["difference_supplement"]:
        supplement = binding["difference_supplement"]
        prep.require(set(supplement["members"]) == set(binding["different_original_members"]),
                     "difference supplement member set differs")
        for name, row in supplement["members"].items():
            prep.require(row == second["original_image_and_analysis_members"][name], "supplement member differs from original")
        extra += verify_tar(ROOT / "failure-d920", supplement); archives += 1
    restore = json.loads((ROOT / "reports/final-restoration-verification.json").read_text())
    prep.require(restore["pair_check_exit_code"] == 0 and restore["pair_report_identical_except_two_container_digests"],
                 "restored pair outcome mismatch")
    prep.require(restore["restored_pair_report_sha256"] == prep.file_sha(ROOT / "reports/final-restored-native-pair.json"),
                 "restored pair report digest mismatch")
    result = {"payload_files": len(actual_files), "payload_bytes": sum(x["bytes"] for x in actual_files.values()),
              "solid_archives_verified": archives, "selected_member_hashes_verified": canonical["member_hashes_verified"] + extra,
              "canonical_support_files_verified": canonical["support_files_verified"], "manifest_sha256": prep.file_sha(ROOT / "manifest.json")}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, tarfile.TarError) as error:
        print("package verification refused:", error, file=sys.stderr); raise SystemExit(1)
