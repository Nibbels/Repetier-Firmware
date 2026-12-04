#!/usr/bin/env python3
"""Preserve the d920 analyzer-name failure without duplicating firmware images.

Image omission remains conditional until bind-final verifies exact member hashes
against the qualified final canonical reference. All operations are local.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result
prep = module("ui_archive_prep", HERE.parent / "prepare.py")
resource_path = next(p for p in (HERE.parent / "ui-resource-compare.py", HERE.parent.parent / "ui-resource-compare.py") if p.is_file())
resource = module("ui_resource_compare", resource_path)
SHA = "d92034eae9309ce9757d10b96847bebfa9afcf35"
SOURCE = "474f4ba409894b92f9ae784516b9a78a0e101ce8"
UPLOAD_SHA256 = "4acf3894fede97542068d27e8eb7142bb5316498f490da7b2937ee1d87a8a7bf"
UPLOAD_BYTES = 56739023
CANONICAL_LOG_SHA256 = "7628be7b66670f4c9f5a5e8e2fba6ccfdadf214ac67a2d34b0759625501ff3db"
NATIVE_LOG_SHA256 = "1b057daf00deda878321636815cc6f5dfa8b196b1eca9b40d26f127a2c92efb7"
require, sha = prep.require, prep.sha


def image_members(z, summary):
    result = {}
    prep.verify_images(z, summary)
    for board, stats in summary["targets"].items():
        # Map, symbols and disassembly are also bound. If even one differs,
        # the small package alone cannot claim full original replay inputs.
        files = {"build/Repetier.ino.elf": stats["elf_sha256"],
                 "build/firmware.map": stats["map_sha256"],
                 **{"build/" + n: h for n, h in stats["image_sha256"].items()}}
        for name in ("symbols.txt", "disassembly.txt", "recovery-text.bin", "build/sketch/HAL.cpp"):
            files[name] = sha(z.read(board + "/" + name))
        for name, digest in files.items():
            full = board + "/" + name
            data = z.read(full)
            require(sha(data) == digest, f"original member mismatch: {full}")
            result[full] = {"bytes": len(data), "sha256": digest}
    return result


def clock_witness(z, board):
    symbols = z.read(board + "/symbols.txt").decode()
    rows = [r for r in symbols.splitlines() if "heaterClockSnapshot(" in r]
    require(len(rows) == 1, f"clock symbol not unique: {board}")
    match = re.fullmatch(r"([0-9a-f]+) ([0-9a-f]+) \w (.+)", rows[0])
    address, size, name = int(match[1], 16), int(match[2], 16), match[3]
    require(size == 68, f"unexpected clock body size: {board}")
    listing = z.read(board + "/disassembly.txt").decode()
    label = re.search(r"^" + format(address, "08x") + r" <" + re.escape(name) + r">:\n", listing, re.M)
    require(label, f"matching disassembly label missing: {board}")
    next_label = re.search(r"^[0-9a-f]+ <.+>:\n", listing[label.end():], re.M)
    end = label.end() + next_label.start() if next_label else len(listing)
    excerpt = listing[label.start():end].encode()
    byte_map = {}
    for row in excerpt.decode().splitlines():
        instruction = re.match(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*\t", row)
        if instruction:
            at = int(instruction[1], 16)
            for offset, value in enumerate(bytes.fromhex(instruction[2])):
                if address <= at + offset < address + size:
                    byte_map[at + offset] = value
    require(set(byte_map) == set(range(address, address + size)), f"incomplete clock disassembly: {board}")
    code = bytes(byte_map[pc] for pc in range(address, address + size))
    elf = z.read(board + "/build/Repetier.ino.elf")
    sections, _ = resource.elf_sections(elf)
    executable = [s for s in sections if s[1] == 1 and s[2] & 4 and
                  s[3] <= address and address + size <= s[3] + s[5]]
    require(len(executable) == 1, f"ambiguous ELF code section: {board}")
    start = executable[0][4] + address - executable[0][3]
    require(elf[start:start + size] == code, f"clock disassembly differs from ELF: {board}")
    return {"symbol_line": rows[0], "name": name, "address": hex(address), "bytes": size,
            "code_hex": code.hex(), "code_sha256": sha(code), "disassembly_matches_elf": True,
            "exact_old_name_matches": name == "(anonymous namespace)::heaterClockSnapshot(unsigned int&)"}, excerpt


def native_pair_from_log(raw):
    text = "\n".join(re.sub(r"^\d{4}-\d\d-\d\dT\S+Z ", "", line) for line in raw.decode().splitlines())
    needle = '"testedMerge": "' + SHA + '"'
    require(text.count(needle) == 1, "native pair log JSON is not unique")
    start = text.rfind("\n{", 0, text.index(needle)) + 1
    value, end = json.JSONDecoder().raw_decode(text[start:])
    require(value["testedMerge"] == SHA and value["arduinoSha256"] == UPLOAD_SHA256, "logged pair provenance mismatch")
    require(set(value["boards"]) == set(prep.BOARDS) and
            all(v["allDifferencesResolved"] for v in value["boards"].values()), "logged pair failed")
    return value, (text[start:start + end] + "\n").encode()


def pack(args):
    require(args.archive.stat().st_size == UPLOAD_BYTES and prep.file_sha(args.archive) == UPLOAD_SHA256,
            "wrong original canonical upload")
    logs = {"canonical-job-144759024713.log": args.canonical_log.read_bytes(),
            "native-job-144756916896.log": args.native_log.read_bytes()}
    require(sha(logs["canonical-job-144759024713.log"]) == CANONICAL_LOG_SHA256, "canonical log mismatch")
    require(sha(logs["native-job-144756916896.log"]) == NATIVE_LOG_SHA256, "native log mismatch")
    metadata_bytes = args.metadata.read_bytes(); metadata = json.loads(metadata_bytes)
    require(metadata["source_head"] == SOURCE and metadata["tested_merge"] == SHA, "metadata SHA mismatch")
    artifact, = [a for a in metadata["canonical_artifacts"] if a["id"] == 15801540610]
    require(artifact["digest"] == "sha256:" + UPLOAD_SHA256 and artifact["size_in_bytes"] == UPLOAD_BYTES,
            "artifact metadata mismatch")
    for kind in ("canonical_jobs", "native_jobs"):
        require(all(j["status"] == "completed" and j["conclusion"] == "failure" for j in metadata[kind]),
                "failed job outcome mismatch")
    canonical = logs["canonical-job-144759024713.log"].decode()
    require('labels.get(k[0])=="(anonymous namespace)::heaterClockSnapshot(unsigned int&)"' in canonical and
            "ValueError: not enough values to unpack (expected 1, got 0)" in canonical, "primary failure not found")
    require("advance_service.py" in canonical and "joint-chain-window.py" in canonical and
            canonical.count("json.decoder.JSONDecodeError: Expecting value") == 2, "canonical downstream failures differ")
    native = logs["native-job-144756916896.log"].decode()
    require("task0039-overflow-readiness.py" in native and
            native.count("json.decoder.JSONDecodeError: Expecting value") == 1, "native downstream failure differs")
    pair, pair_bytes = native_pair_from_log(logs["native-job-144756916896.log"])
    with zipfile.ZipFile(args.archive) as z:
        require(z.testzip() is None, "original ZIP CRC failure")
        summary = json.loads(z.read("summary.json"))
        require(summary["sha"] == SHA and summary["failures"] == [], "original build summary differs")
        require(z.read("a73-linked.json") == b"", "failed A73 must remain empty")
        identities = image_members(z, summary)
        selected = {"summary.json", "a73-linked.json", "task0032/tool-motion-linked.json"}
        selected.update(n for n in z.namelist() if n.startswith("task0032/") and n.endswith(".log"))
        selected.update("host/" + n + ".txt" for n in resource.HOST_LOGS if "host/" + n + ".txt" in z.namelist())
        clocks, excerpts = {}, {}
        for board in prep.BOARDS:
            selected.update((board + "/symbols.txt", board + "/verification.json"))
            clocks[board], excerpts["derived/clock-" + board + ".txt"] = clock_witness(z, board)
        require([b for b in prep.BOARDS if not clocks[b]["exact_old_name_matches"]] == ["RF1000", "RF2000-X44"],
                "unexpected boards affected by exact-name rejection")
        motion = json.loads(z.read("task0032/tool-motion-linked.json"))
        require(motion["candidate_sha"] == SHA and motion["releaseProof"] is False, "tool-motion report identity differs")
        for board in prep.BOARDS:
            row = motion["images"][board]
            for field, name in (("elfSha256", "build/Repetier.ino.elf"), ("symbolsSha256", "symbols.txt"),
                                ("disassemblySha256", "disassembly.txt")):
                require(row[field] == identities[board + "/" + name]["sha256"], "tool-motion image binding mismatch")
        counts = dict(Counter(r["board"] for r in motion["directCases"]))
        require(counts == {"RF1000": 2, "RF2000": 3, "RF2000v2": 3, "RF2000-X44": 2} and
                len(motion["resetCases"]) == 4, "tool-motion case counts differ")
        payloads = {name: z.read(name) for name in selected}
    original_members = {name: {"bytes": len(data), "sha256": sha(data)} for name, data in payloads.items()}
    facts = {
        "source_head": SOURCE, "tested_merge": SHA, "workflow_outcome": "failure",
        "canonical_build_and_host_summary_failures": [], "a73_report_bytes": 0,
        "primary_failure": "snapshot_wrap_cover requires exact unmangled clock symbol, but RF1000/X44 use LTO clone suffixes",
        "canonical_secondary_failures": ["advance_service.py reads empty A73 JSON", "joint-chain-window.py reads empty A73 JSON"],
        "native_secondary_failure": "task0039-overflow-readiness.py reads empty A73 JSON after successful native/CMake/pair stages",
        "tool_motion_report": {"direct_cases_per_board": counts, "direct_case_total": 10,
                               "reset_case_total": 4, "releaseProof": False},
        "native_pair_logged_result": {"all_four_boards_resolved": True, "negative_checks": pair["negativeChecks"]},
        "scope_limit": "Finite C1 initializer/Direct-start and reset checks; no general motion, physical or release claim",
    }
    payloads.update({"logs/" + n: data for n, data in logs.items()})
    payloads.update(excerpts)
    payloads["derived/clock-symbol-evidence.json"] = prep.json_bytes(clocks)
    payloads["derived/failure-facts.json"] = prep.json_bytes(facts)
    payloads["derived/native-pair-report-from-log.json"] = pair_bytes
    payloads["job-and-artifact-metadata.json"] = metadata_bytes
    args.output.mkdir(parents=True, exist_ok=True)
    retained = prep.solid_archive(args.output / "second-failure-d920.tar.xz", payloads, payloads.__getitem__)
    # Verify the selected bytes independently against the payloads just read.
    retained_again = prep.solid_archive(args.output / retained["file"], payloads, payloads.__getitem__)
    require(retained == retained_again, "retained archive verification differs")
    manifest = {
        "schema": "rfx000-ui-second-failure-v1", "source_head": SOURCE, "tested_merge": SHA,
        "canonical_run_id": 47248185570, "canonical_artifact_id": 15801540610,
        "canonical_zip_sha256": UPLOAD_SHA256, "canonical_zip_bytes": UPLOAD_BYTES,
        "native_run_id": 47248185566, "native_artifact_id": 15803400163,
        "native_artifact_downloaded": False,
        "retained": retained, "original_zip_members": original_members,
        "original_image_and_analysis_members": identities,
        "source_tool": "https://github.com/Nibbels/Repetier-Firmware/blob/" + SHA + "/tools/task0034/foreground-irq-masks.py",
        "native_pair_derivation": "Unique testedMerge JSON object from original native job log, timestamps removed; not asserted as downloaded native artifact member",
        "script_sha256": prep.file_sha(Path(__file__)),
        "shared_archive_helper_sha256": prep.file_sha(HERE.parent / "prepare.py"),
        "firmware_payload_reuse": {"status": "pending final reference", "required_exact_member_count": len(identities),
            "requirement": "Run bind-final against the qualified final canonical archive. If any linked/image member differs, retain the differing original inputs; do not claim borrowed identical bytes."},
    }
    (args.output / "manifest.json").write_bytes(prep.json_bytes(manifest))
    print(json.dumps({"file": str(args.output / retained["file"]), "bytes": retained["bytes"],
                      "sha256": retained["sha256"], "members": len(retained["members"]),
                      "pending_image_identity_checks": len(identities), "facts": facts}, indent=2))


def bind_final(args):
    manifest = json.loads(args.manifest.read_text())
    resource.read_archive(args.final_archive, args.final_sha, args.final_sha256, False)
    compared = {}
    with zipfile.ZipFile(args.final_archive) as z:
        for name, original in manifest["original_image_and_analysis_members"].items():
            raw = z.read(name)
            compared[name] = {"sha256": sha(raw), "bytes": len(raw),
                              "identical": sha(raw) == original["sha256"] and len(raw) == original["bytes"]}
    different = [name for name, row in compared.items() if not row["identical"]]
    supplement = None
    if different and args.original_archive:
        require(args.original_archive.stat().st_size == UPLOAD_BYTES and
                prep.file_sha(args.original_archive) == UPLOAD_SHA256, "wrong original failed upload for differences")
        with zipfile.ZipFile(args.original_archive) as z:
            for name in different:
                raw = z.read(name); expected = manifest["original_image_and_analysis_members"][name]
                require(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"],
                        f"differing original member does not match preserved identity: {name}")
            path = args.output.parent / ("second-failure-d920-differences-to-" + args.final_sha[:8] + ".tar.xz")
            supplement = prep.solid_archive(path, different, z.read)
            require(supplement == prep.solid_archive(path, different, z.read), "difference supplement verification differs")
    result = {"schema": "rfx000-ui-second-failure-final-image-binding-v1",
              "failed_manifest_sha256": prep.file_sha(args.manifest), "failed_tested_merge": SHA,
              "failed_zip_sha256": UPLOAD_SHA256, "final_tested_merge": args.final_sha,
              "final_zip_sha256": args.final_sha256, "final_run_id": args.run_id, "final_artifact_id": args.artifact_id,
              "all_members_identical": all(r["identical"] for r in compared.values()), "members": compared,
              "all_image_payloads_identical": all(row["identical"] for name, row in compared.items()
                  if name.endswith((".elf", ".hex", ".eep", ".bin"))),
              "different_original_members": different, "difference_supplement": supplement,
              "original_member_reconstruction_complete": not different or supplement is not None,
              "member_sources": {name: ("qualified final reference" if row["identical"] else
                  "original-byte difference supplement" if supplement else "original bytes still required")
                  for name, row in compared.items()},
              "scope": "Exact linked member equality; successful complete CI outcome remains bound by the final reference metadata."}
    args.output.write_bytes(prep.json_bytes(result))
    require(result["original_member_reconstruction_complete"],
            "original linked members differ: supply the original upload to preserve only the differing files")
    print(json.dumps({"all_members_identical": result["all_members_identical"],
                      "all_image_payloads_identical": result["all_image_payloads_identical"],
                      "count": len(compared), "retained_differences": len(different), "output": str(args.output)}))


def main():
    p = argparse.ArgumentParser(description=__doc__); commands = p.add_subparsers(dest="command", required=True)
    c = commands.add_parser("pack")
    for name in ("archive", "canonical_log", "native_log", "metadata", "output"):
        c.add_argument(name, type=Path)
    c = commands.add_parser("bind-final"); c.add_argument("manifest", type=Path); c.add_argument("final_archive", type=Path)
    c.add_argument("--final-sha", required=True); c.add_argument("--final-sha256", required=True)
    c.add_argument("--run-id", type=int, required=True); c.add_argument("--artifact-id", type=int, required=True)
    c.add_argument("--original-archive", type=Path, help="preserve only differing original members, including temporary-path map differences")
    c.add_argument("--output", type=Path, required=True)
    args = p.parse_args(); pack(args) if args.command == "pack" else bind_final(args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as error:
        print(f"second-failure evidence refused: {error}", file=sys.stderr); raise SystemExit(1)
