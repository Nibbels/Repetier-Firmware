#!/usr/bin/env python3
"""Select and verify UI evidence locally; never download, publish or build firmware.

Profiles deliberately distinguish a resource/A73 reference, the RF1000 failure,
native result reports, and a complete rerunnable native pair input. ZIP upload
hashes are provenance; solid tar.xz selections have their own hashes. Restored
ZIPs reproduce selected member bytes, not the original ZIP container.
"""
import argparse
import ast
from collections import Counter
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
# These large motion traces are unrelated to the UI acceptance decision. Their
# original hashes remain in the manifest; this is not a full Task0032 archive.
OMIT_MOTION_TRACES = {
    "task0032/linked-advance-debt.json",
    "task0032/linked-z-chain.json",
    "task0032/joint-chain-window.json",
}
PROFILES = {"canonical-pass", "canonical-failure-rf1000", "native-reports", "native-pair"}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def safe_name(name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
            f"unsafe member name: {name}")
    return name


def solid_order(name):
    # Adjacent board variants of the same large object/disassembly compress
    # together. No change to member bytes or their original archive paths.
    parts = name.split("/", 1)
    return (parts[1], parts[0]) if parts[0] in BOARDS and len(parts) == 2 else (name, "")


def solid_archive(path, names, read):
    members = {}
    names = sorted(names, key=solid_order)
    if path.exists():
        # Already handed-off blobs are immutable. Reuse only after comparing
        # every byte with the requested source selection; never overwrite.
        wanted = set(names)
        with tarfile.open(path, "r:xz") as existing:
            for item in existing:
                require(item.isfile() and item.name in wanted and item.name not in members,
                        f"existing frozen archive has unexpected member: {item.name}")
                raw = existing.extractfile(item).read()
                require(raw == read(item.name), f"existing frozen member changed: {item.name}")
                members[item.name] = {"bytes": len(raw), "sha256": sha(raw)}
        require(set(members) == wanted, "existing frozen selection differs; use a new output directory")
        return {"file": path.name, "bytes": path.stat().st_size, "sha256": file_sha(path),
                "members": dict(sorted(members.items()))}
    with tarfile.open(path, "w:xz", format=tarfile.PAX_FORMAT, preset=6) as target:
        for name in names:
            data = read(safe_name(name))
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            target.addfile(info, io.BytesIO(data))
            members[name] = {"bytes": len(data), "sha256": sha(data)}
    return {"file": path.name, "bytes": path.stat().st_size, "sha256": file_sha(path),
            "members": dict(sorted(members.items()))}


def load_comparator(path):
    spec = importlib.util.spec_from_file_location("ui_resource_compare", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_images(z, summary):
    checked = 0
    require(set(summary["targets"]) == set(BOARDS), "missing board in original upload")
    for board, stats in summary["targets"].items():
        require(json.loads(z.read(board + "/verification.json")) ==
                {"status": "verified", "recovery": True}, f"unverified {board}")
        files = {"Repetier.ino.elf": stats["elf_sha256"], "firmware.map": stats["map_sha256"],
                 **stats["image_sha256"]}
        for name, expected in files.items():
            require(sha(z.read(f"{board}/build/{name}")) == expected, f"image mismatch: {board}/{name}")
            checked += 1
    return checked


def verify_native(z, summary, spec):
    pair = json.loads(z.read("build-comparison.json"))
    require(pair["testedMerge"] == spec["tested_merge"], "native pair SHA mismatch")
    require(pair["arduinoSha256"] == spec["canonical_zip_sha256"], "native/canonical upload mismatch")
    require(set(pair["boards"]) == set(BOARDS) and
            all(row["allDifferencesResolved"] for row in pair["boards"].values()), "unresolved native pair")
    objects = []
    for board in BOARDS:
        stats = summary["targets"][board]
        cmake = json.loads(z.read(f"cmake-reports/{board}.json"))
        require(cmake["sha"] == spec["tested_merge"] and not cmake["failures"] and
                set(cmake["targets"]) == {board}, f"invalid CMake report: {board}")
        require(cmake["targets"][board]["image_sha256"] == stats["image_sha256"],
                f"CMake/native image mismatch: {board}")
        raw = z.read(board + "/native-input-audit.json")
        require(sha(raw) == stats["native_input_audit_sha256"], f"native audit mismatch: {board}")
        audit = json.loads(raw)
        require(audit["map_sha256"] == stats["map_sha256"] and audit["arduino_core_input"] is False,
                f"invalid native input audit: {board}")
        for name, expected in audit["objects"].items():
            full = board + "/" + name
            require(sha(z.read(full)) == expected, f"native object mismatch: {full}")
            objects.append(full)
    return {"pair_input_native_zip_sha256": pair["nativeSha256"],
            "canonical_zip_sha256": pair["arduinoSha256"], "checked_native_objects": len(objects),
            "cmake_reports_verified": 4, "native_objects": objects}


def select(z, profile, resource, validation):
    names = {i.filename for i in z.infolist() if not i.is_dir()}
    selected = set(resource["minimum_member_selection"]) if resource else set()
    boards = set(BOARDS if profile != "canonical-failure-rf1000" else ("RF1000",))
    for name in names:
        parts = name.split("/", 1)
        if len(parts) == 1 and name.endswith((".json", ".txt", ".log")):
            selected.add(name)
        if name.startswith("cmake-reports/") or name.startswith("replay-fixture/"):
            selected.add(name)
        if profile.startswith("canonical"):
            if name.startswith("host/") and name.endswith(".txt"):
                selected.add(name)
            if name.startswith("task0032/") and name not in OMIT_MOTION_TRACES:
                if name.endswith((".json", ".log", ".inc", ".cpp")):
                    selected.add(name)
            if name.startswith("layout-evidence/") and any("/" + b + "-layout-" in name for b in boards):
                selected.add(name)
        elif profile == "native-pair" and name.startswith("layout-evidence/"):
            selected.add(name)
        elif profile == "native-reports" and name.startswith("layout-evidence/") and name.endswith("/stats.json"):
            selected.add(name)
        if parts[0] not in boards or len(parts) < 2:
            continue
        rest = parts[1]
        if profile == "native-reports":
            if rest in {"native-input-audit.json", "verification.json", "commands.txt", "properties-with-linker.txt",
                        "avr6-recovery.x", "build/compile_commands.json"} or rest.endswith("-version.txt"):
                selected.add(name)
            continue
        # All top-level board reports are small or direct image evidence.
        if "/" not in rest and rest.endswith((".txt", ".json", ".x", ".bin")):
            selected.add(name)
        if rest.startswith("build/") and rest.count("/") == 1 and rest.endswith(
                (".elf", ".map", ".hex", ".bin", ".eep", ".json")):
            selected.add(name)
        if rest.startswith("build/sketch/") and (profile == "native-pair" or not rest.endswith(".o")):
            selected.add(name)
    if profile == "native-pair":
        require(set(validation["native_objects"]) <= selected, "pair objects omitted by selection")
    require(selected <= names, "selected member absent from original")
    return sorted(selected)


def source_references(spec, repository):
    revision = spec["tested_merge"]
    paths = ["Repetier", "tests", "tools/task0003-baseline.py", "tools/task0034", "tools/task0039-compare-builds.py",
             "tools/task0039-native-build.py", "research/task0032-step-output", ".github/workflows/firmware-check.yml",
             ".github/workflows/task0039-native.yml", ".github/workflows/task0032-simulation.yml"]
    return {p: f"https://github.com/{repository}/{'blob' if p.endswith(('.py', '.yml')) else 'tree'}/{revision}/{p}"
            for p in paths}


def verify_run_metadata(spec, metadata):
    artifacts = [a for a in metadata["artifact_metadata"] if a["id"] == spec["artifact_id"]]
    require(len(artifacts) == 1, "missing/duplicate original artifact metadata")
    artifact = artifacts[0]
    require(artifact["name"] == spec["artifact_name"] and artifact["size_in_bytes"] == spec["zip_bytes"] and
            artifact["digest"] == "sha256:" + spec["zip_sha256"], "artifact/configuration identity mismatch")
    require(artifact["workflow_run"]["id"] == spec["run_id"] and
            artifact["workflow_run"]["head_sha"] == spec["source_sha"], "run/source SHA mismatch")
    runs = [r for r in metadata["job_metadata"] if r["run_id"] == spec["run_id"]]
    require(len(runs) == 1 and runs[0]["jobs"], "missing completed run metadata")
    jobs = runs[0]["jobs"]
    require(all(j["status"] == "completed" for j in jobs), "run still pending")
    conclusions = [j["conclusion"] for j in jobs]
    require((spec["outcome"] == "success" and all(c == "success" for c in conclusions)) or
            (spec["outcome"] == "failure" and "failure" in conclusions),
            "declared outcome differs from original job metadata")


def pack_input(spec, config_dir, output, comparator, repository):
    require(spec["profile"] in PROFILES, "unknown retention profile")
    require(re.fullmatch(r"[0-9a-f]{40}", spec["source_sha"]) and
            re.fullmatch(r"[0-9a-f]{40}", spec["tested_merge"]), "full Git SHAs required")
    original = (config_dir / spec["path"]).resolve()
    require(file_sha(original) == spec["zip_sha256"], f"upload digest mismatch: {original}")
    require(original.stat().st_size == spec["zip_bytes"], f"upload length mismatch: {original}")
    resource = None
    if spec["profile"] == "canonical-pass":
        require(spec["outcome"] == "success", "pending/failed canonical cannot qualify as a reference")
        resource = comparator.read_archive(original, spec["tested_merge"], spec["zip_sha256"], True)
    with zipfile.ZipFile(original) as z:
        require(z.testzip() is None, "original ZIP CRC failure")
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        require(len(names) == len(set(names)), "duplicate original ZIP members")
        for name in names:
            safe_name(name)
        summary = json.loads(z.read("summary.json"))
        require(summary["sha"] == spec["tested_merge"] and not summary["failures"], "summary identity/build failure")
        validation = {"original_zip_crc_verified": True, "image_members_checked": verify_images(z, summary),
                      "summary_sha_verified": True, "summary_failures": summary["failures"],
                      "artifact_and_job_metadata_verified": True}
        if spec["profile"].startswith("native"):
            require(spec["outcome"] == "success", "native reference must be complete")
            validation.update(verify_native(z, summary, spec))
        elif spec["profile"] == "canonical-failure-rf1000":
            require(spec["outcome"] == "failure" and not z.read("a73-linked.json"), "wrong failure artifact")
            validation["a73_report"] = "empty: diagnostic failed after successful host and four AVR builds"
        selected = select(z, spec["profile"], resource, validation)
        retained = solid_archive(output / (spec["id"] + ".tar.xz"), selected, z.read)
        omitted = [i for i in z.infolist() if not i.is_dir() and i.filename not in set(selected)]
        omitted_reports = {i.filename: {"bytes": i.file_size, "sha256": sha(z.read(i))}
                           for i in omitted if i.filename in OMIT_MOTION_TRACES}
        categories = Counter()
        for item in omitted:
            category = "motion traces outside UI scope" if item.filename in OMIT_MOTION_TRACES else (
                "other boards outside RF1000 failure scope" if spec["profile"] == "canonical-failure-rf1000" and
                item.filename.split("/")[0] in set(BOARDS) - {"RF1000"} else "unneeded build intermediates/other inputs")
            categories[category] += item.file_size
    # Object names are already recorded with their selected member hashes.
    validation.pop("native_objects", None)
    result = {k: v for k, v in spec.items() if k != "path"}
    result.update({"original_zip_name": original.name, "retained": retained, "validation": validation,
                   "source_references": source_references(spec, repository),
                   "omitted_member_count": len(omitted), "omitted_uncompressed_bytes_by_scope": dict(categories),
                   "omitted_large_report_hashes": omitted_reports})
    return result, resource


def failure_context(config, config_dir, output):
    extra = config.get("failure_context")
    if not extra:
        return None
    payloads, origins = {}, {}
    for item in extra["logs"]:
        path = (config_dir / item["path"]).resolve()
        raw = path.read_bytes()
        require(sha(raw) == item["sha256"], f"failure log digest mismatch: {path.name}")
        payloads[item["name"]] = raw
        origins[item["name"]] = {k: v for k, v in item.items() if k != "path"}
    canonical = payloads[extra["canonical_log"]].decode()
    matches = [line.split("AssertionError: ", 1)[1] for line in canonical.splitlines()
               if "AssertionError: ('foreground admission not closed'," in line]
    require(len(matches) == 1, "expected one original A73 mask assertion")
    assertion, mask = ast.literal_eval(matches[0])
    require(assertion == "foreground admission not closed" and mask["unresolvedContexts"] == 1,
            "failure mask shape changed")
    require("assert img.sizes['uid']==(117 if img.board=='RF1000' else 121)" in canonical,
            "missing independent obsolete UID-size fixture failure")
    payloads["derived/foreground-mask.json"] = json_bytes(mask)
    payloads["derived/failure-summary.json"] = json_bytes({
        "tested_merge": extra["tested_merge"], "source_sha": extra["source_sha"],
        "derived_from_log_sha256": sha(payloads[extra["canonical_log"]]),
        "mask_derivation": "ast.literal_eval of the sole original foreground-admission AssertionError tuple",
        "unresolvedContexts": mask["unresolvedContexts"],
        "unresolved_parser_rows": [r for r in mask["rows"] if r["maskedLocalCycles"]],
        "independent_fixture_failure": "foreground_fixture.py expected UID sizes 117/121 after they changed to 103/111",
        "secondary_native_failure": "A73-dependent downstream stage consumed the empty failed A73 JSON",
        "status": "failed intermediate candidate; not a qualified resource comparison",
    })
    return {"scope": extra["scope"], "origins": origins,
            "retained": solid_archive(output / "failure-context.tar.xz", payloads, payloads.__getitem__)}


def verify(manifest_path):
    manifest = json.loads(manifest_path.read_text())
    packages = [item["retained"] for item in manifest["inputs"]]
    if manifest.get("failure_context"):
        packages.append(manifest["failure_context"]["retained"])
    total = 0
    for package in packages:
        path = manifest_path.parent / safe_name(package["file"])
        require(path.stat().st_size == package["bytes"] and file_sha(path) == package["sha256"],
                f"selected container mismatch: {path.name}")
        seen = set()
        with tarfile.open(path, "r:xz") as tar:
            for item in tar:
                require(item.isfile() and item.name not in seen, "nonregular or duplicate retained member")
                expected = package["members"][safe_name(item.name)]
                raw = tar.extractfile(item).read()
                require(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"],
                        f"retained member mismatch: {item.name}")
                seen.add(item.name)
        require(seen == set(package["members"]), "retained member set differs from manifest")
        total += len(seen)
    for name, expected in manifest["local_support_files"].items():
        path = manifest_path.parent / safe_name(name)
        require(path.stat().st_size == expected["bytes"] and file_sha(path) == expected["sha256"],
                f"support file mismatch: {name}")
    return {"archives_verified": len(packages), "member_hashes_verified": total,
            "support_files_verified": len(manifest["local_support_files"])}


def restore(manifest_path, role, output):
    verify(manifest_path)
    manifest = json.loads(manifest_path.read_text())
    rows = [r for r in manifest["inputs"] if r["id"] == role]
    require(len(rows) == 1, "unknown or duplicate evidence role")
    package = rows[0]["retained"]
    require(not output.exists(), "restore destination already exists")
    with tarfile.open(manifest_path.parent / package["file"], "r:xz") as tar, \
            zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for item in tar:
            info = zipfile.ZipInfo(item.name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, tar.extractfile(item).read())
    return {"restored_selected_zip": str(output), "bytes": output.stat().st_size, "sha256": file_sha(output),
            "original_upload_zip_sha256": rows[0]["zip_sha256"],
            "note": "Pass the restored digest to existing analyzers. Member bytes are original; the ZIP container is new."}


def pack(config_path, output):
    config = json.loads(config_path.read_text())
    metadata = json.loads((config_path.parent / config["metadata"]).read_text())
    for spec in config["inputs"]:
        verify_run_metadata(spec, metadata)
    output.mkdir(parents=True, exist_ok=True)
    comparator_path = (config_path.parent / config["comparator"]).resolve()
    comparator = load_comparator(comparator_path)
    manifest = {"schema": "rfx000-ui-selected-ci-evidence-v1", "repository": config["repository"],
                "archive_rules": config["archive_rules"], "scope": config["scope"],
                "inputs": [], "pending": config.get("pending", []),
                "published_archive_commit": None, "local_support_files": {}}
    resources = {}
    for spec in config["inputs"]:
        row, resource = pack_input(spec, config_path.parent, output, comparator, config["repository"])
        manifest["inputs"].append(row)
        if resource:
            resources[spec["id"]] = resource
        print(json.dumps({"selected": spec["id"], "original_bytes": row["zip_bytes"],
                          "retained_bytes": row["retained"]["bytes"],
                          "members": len(row["retained"]["members"])}), flush=True)
    manifest["failure_context"] = failure_context(config, config_path.parent, output)
    comparison = config.get("comparison")
    if comparison and all(comparison[k] in resources for k in ("baseline", "candidate")):
        value = comparator.compare(resources[comparison["baseline"]], resources[comparison["candidate"]])
        value["comparison_script_sha256"] = file_sha(comparator_path)
        (output / "comparison.json").write_bytes(json_bytes(value))
        manifest["local_support_files"]["comparison.json"] = {
            "bytes": (output / "comparison.json").stat().st_size, "sha256": file_sha(output / "comparison.json")}
    else:
        manifest["comparison_status"] = "pending qualified candidate; no final resource delta produced"
    support = {"prepare.py": Path(__file__), "ui-resource-compare.py": comparator_path,
               "configuration.json": config_path, "README.template.md": HERE / "README.template.md"}
    for name in config.get("support_files", []):
        support[Path(name).name] = config_path.parent / name
    (output / "reproduce").mkdir(exist_ok=True)
    for name, source in support.items():
        dest = output / "reproduce" / name
        shutil.copyfile(source, dest)
        manifest["local_support_files"][str(dest.relative_to(output))] = {"bytes": dest.stat().st_size, "sha256": file_sha(dest)}
    qualified_candidate = all(any(row["id"] == role and row["outcome"] == "success" for row in manifest["inputs"])
                              for role in ("candidate-canonical", "candidate-native-pair"))
    qualification = ("The final Canonical and Native candidates have completed successful exact-merge CI. "
                     "The archive publication commit is recorded separately by the owner; this script does not publish."
                     if qualified_candidate else
                     "The exact archive commit and final qualification are pending. This package is not published by this script.")
    rows = ["# Selected UI CI evidence", "", config["scope"], "", qualification, "",
            "| Role | Outcome | Original ZIP bytes | Retained tar.xz bytes | Members |",
            "| --- | --- | ---: | ---: | ---: |"]
    for item in manifest["inputs"]:
        rows.append(f"| {item['id']} | {item['outcome']} | {item['zip_bytes']} | {item['retained']['bytes']} | {len(item['retained']['members'])} |")
    rows.extend(["", "The manifest separates original uploaded ZIP hashes from retained container and member hashes.",
                 "The selected canonical sets retain four-board UI resource/A73 inputs and all host text logs.",
                 "Large unrelated Task0032 motion traces are identified by hash but not duplicated here.",
                 "The failure set retains RF1000 linked inputs and both original job logs; it is not a four-board accepted candidate.",
                 "Native reports alone cannot rerun the object audit. A native-pair profile retains every audited object and dependency.",
                 "See reproduce/README.template.md for scope, restoration and the final handover checklist.", ""])
    (output / "README.md").write_text("\n".join(rows))
    manifest["local_support_files"]["README.md"] = {"bytes": (output / "README.md").stat().st_size, "sha256": file_sha(output / "README.md")}
    manifest_path = output / "manifest.json"
    manifest_path.write_bytes(json_bytes(manifest))
    print(json.dumps(verify(manifest_path)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("pack"); p.add_argument("configuration", type=Path); p.add_argument("output", type=Path)
    p = commands.add_parser("verify"); p.add_argument("manifest", type=Path)
    p = commands.add_parser("restore"); p.add_argument("manifest", type=Path); p.add_argument("role"); p.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "pack":
        pack(args.configuration.resolve(), args.output.resolve())
    elif args.command == "verify":
        print(json.dumps(verify(args.manifest.resolve())))
    else:
        print(json.dumps(restore(args.manifest.resolve(), args.role, args.output.resolve())))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, tarfile.TarError) as error:
        print(f"evidence preparation refused: {error}", file=sys.stderr)
        raise SystemExit(1)
