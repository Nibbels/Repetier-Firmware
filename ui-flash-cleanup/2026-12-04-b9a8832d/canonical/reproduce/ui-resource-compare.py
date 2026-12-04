#!/usr/bin/env python3
"""Compare two verified canonical RFx000 CI archives without building firmware.

Usage:
  python3 ui-resource-compare.py BASELINE.zip CANDIDATE.zip \
    --baseline-sha FULL_COMMIT --candidate-sha FULL_COMMIT \
    [--baseline-sha256 ARCHIVE_DIGEST --candidate-sha256 ARCHIVE_DIGEST] \
    [--ui-symbols] > comparison.json

Only Python's standard library is needed. The output includes a retention
manifest: preserve those members, this script, the original archive digests,
and the pinned Git commits. Copied sketch sources and intermediate objects
are not required to repeat these resource calculations. Re-running the full
software qualification needs the complete canonical evidence and its tools.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile


BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
HOST_LOGS = (
    "commands", "compiler-version", "boot-eye", "lcd-gpio", "ui-numbers", "ui-workflows",
    "ui-formatter-fields", "ui-sensor-selection", "task0034-lcd-status-width",
    "task0034-lcd-confirmation", "task0034-lcd-reset-tail", "task0034-panel-dispatch",
    "thermal-emergency-panel", "thermal-emergency-unwind",
)
METRICS = ("probe_flash_bytes", "final_flash_bytes", "layout_padding_bytes",
           "global_sram_bytes", "sram_remaining_before_stack_bytes")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def interval_bytes(intervals):
    total, end = 0, -1
    for start, size in sorted(set(intervals)):
        total += max(0, start + size - max(start, end))
        end = max(end, start + size)
    return total


def elf_sections(data):
    require(data[:6] == b"\x7fELF\x01\x01", "expected little-endian ELF32")
    header = struct.unpack_from("<HHIIIIIHHHHHH", data, 16)
    require(header[1] == 83 and header[10] == 40, "expected AVR ELF section schema")
    sections = [struct.unpack_from("<IIIIIIIIII", data, header[5] + i * header[10])
                for i in range(header[11])]
    strings = sections[header[12]]
    names = data[strings[4]:strings[4] + strings[5]]
    sizes = {names[section[0]:].split(b"\0", 1)[0].decode(): section[5] for section in sections}
    return sections, sizes


def elf_symbol_types(data):
    """Use ELF32 symbol types: avr-nm's T/t also labels PROGMEM objects."""
    sections, _ = elf_sections(data)
    result = defaultdict(set)
    for section in sections:
        if section[1] != 2:  # SHT_SYMTAB
            continue
        require(section[9] == 16, "unexpected ELF symbol size")
        for offset in range(section[4], section[4] + section[5], section[9]):
            _, address, size, info, _, _ = struct.unpack_from("<IIIBBH", data, offset)
            if size:
                result[(address, size)].add(info & 15)
    return result


def direct_ui_symbols(symbols, elf):
    """A conservative named subset, not the complete transitive LCD footprint."""
    kinds = elf_symbol_types(elf)
    groups = defaultdict(lambda: defaultdict(list))
    categories = defaultdict(list)
    count = 0
    for line in symbols.decode().splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+(\S)\s+(.+)", line)
        if not match:
            continue
        address, size = int(match[1], 16), int(match[2], 16)
        name = re.sub(r" \[clone [^\]]+\]", "", match[4])
        name = re.sub(r"\.lto_priv\.\d+$", "", name)
        # Some LTO-private local globals remain mangled despite avr-nm -C.
        local = re.match(r"_ZL(\d+)", name)
        if local:
            name = name[local.end():local.end() + int(local[1])]
        owned = name.startswith(("UIDisplay::", "UIMenuEntry::", "ui_")) or name == "uid"
        if not owned or not size:
            continue
        types = kinds[(address, size)]
        if 2 in types and name.startswith(("UIDisplay::", "UIMenuEntry::")):
            category = "code"
            # Group overload/signature/clone changes by owning method. An
            # outlined lambda is grouped with that method, not counted twice.
            group = name.split("(", 1)[0]
        elif 1 in types:
            category = "sram_data" if address >= 0x800000 else "flash_data"
            group = name.split("(", 1)[0] + "::<locals>" if "(" in name else name
        else:
            continue
        count += 1
        categories[category].append((address, size))
        groups[category][group].append((address, size))
    return {
        "scope": "ELF functions/objects named UIDisplay::, UIMenuEntry::, ui_* or uid",
        "exclusions": "shared helpers, anonymous LCD data and inlined code attributed to other owners",
        "normalization": "method name ignores parameters/clones; same/overlapping storage counted once per subtotal",
        "symbol_records_selected": count,
        "categories": {category: {
            "bytes": interval_bytes(categories[category]),
            "groups": {name: interval_bytes(spans) for name, spans in sorted(groups[category].items())},
        } for category in ("code", "flash_data", "sram_data")},
        "caution": "Groups can alias or move under LTO; neither group deltas nor this subset measure savings of individual features.",
    }


def read_archive(path, expected_sha, expected_digest, ui_symbols):
    actual_digest = file_digest(path)
    if expected_digest:
        require(actual_digest == expected_digest, f"archive digest mismatch: {path}")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate archive member names")
        names = set(names)
        members = {}

        def member(name):
            require(name in names, f"missing required member: {name}")
            data = archive.read(name)
            members[name] = {"sha256": digest(data), "bytes": len(data)}
            return data

        def document(name):
            return json.loads(member(name))

        summary = document("summary.json")
        require(summary["sha"] == expected_sha, f"summary SHA mismatch in {path.name}")
        require(summary["failures"] == [], f"archive reports failures: {path.name}")
        require(summary["avr_requested"] and summary["host_requested"], "requires canonical AVR + host run")
        require(set(summary["targets"]) == set(BOARDS), "requires all four canonical boards")
        a73 = document("a73-linked.json")
        require(a73["merge"] == expected_sha and a73["archiveFailures"] == [], "A73 provenance/failures mismatch")
        require(set(a73["boards"]) == set(BOARDS), "missing A73 board")
        for name in ("commands.txt", "arduino-cli-version.txt", "arduino-cores.txt", "arduino-libraries.txt"):
            member(name)

        targets = {}
        for board in BOARDS:
            stats = summary["targets"][board]
            require(document(f"{board}/verification.json")["status"] == "verified", f"unverified {board}")
            elf = member(f"{board}/build/Repetier.ino.elf")
            map_data = member(f"{board}/build/firmware.map")
            require(digest(elf) == stats["elf_sha256"], f"ELF digest mismatch: {board}")
            require(digest(map_data) == stats["map_sha256"], f"map digest mismatch: {board}")
            symbols = member(f"{board}/symbols.txt")
            for name in ("size.txt", "sections.txt", "commands.txt", "compile.txt", "avr6-recovery.x",
                         "properties-with-linker.txt", "recovery-text.bin", "avr-gcc-version.txt",
                         "avr-g++-version.txt", "avr-size-version.txt", "avr-nm-version.txt",
                         "avr-objdump-version.txt"):
                member(f"{board}/{name}")
            # A73's archiveSha256 refers to its input archive, before the report
            # was bundled. Verify its referenced members, not that self-hash.
            for name, expected in a73["boards"][board]["hashes"].items():
                require(digest(member(f"{board}/{name}")) == expected, f"A73 member digest mismatch: {board}/{name}")
            for name, expected in stats["image_sha256"].items():
                require(digest(member(f"{board}/build/{name}")) == expected, f"image digest mismatch: {board}/{name}")

            _, sections = elf_sections(elf)
            for name in (".text", ".data", ".bss", ".noinit"):
                require(sections.get(name, 0) == stats["sections"].get(name, 0), f"ELF section mismatch: {board}/{name}")
            final_flash = sections[".text"] + sections[".data"]
            sram = sum(sections.get(section, 0) for section in (".data", ".bss", ".noinit"))
            require(final_flash == stats["flash_bytes"], f"Flash sections mismatch: {board}")
            require(sram == stats["global_sram_bytes"], f"SRAM sections mismatch: {board}")
            require(sram + stats["sram_remaining_before_stack_bytes"] == 8192, f"SRAM capacity mismatch: {board}")
            require(a73["boards"][board]["staticFree"] == stats["sram_remaining_before_stack_bytes"],
                    f"A73 static SRAM mismatch: {board}")
            layout = stats["recovery_layout_retry"]
            probe_flash, padding = layout["probe_used"], layout["padding"]
            require(probe_flash + padding == layout["projected_used"] == final_flash,
                    f"probe + recovery layout padding does not equal final Flash: {board}")
            require(stats["recovery_verification"]["padding_bytes"] == padding, f"recovery padding mismatch: {board}")
            probe_names = sorted(name for name in names if re.fullmatch(
                rf"layout-evidence/[^/]+/{re.escape(board)}-layout-probe-lto\d+/stats\.json", name))
            require(len(probe_names) == 1, f"expected one successful layout-probe stats member: {board}")
            probe_name = probe_names[0]
            probe = document(probe_name)
            require(probe["flash_bytes"] == probe_flash and probe["global_sram_bytes"] == sram,
                    f"probe statistics differ from summary: {board}")
            require(probe["sections"][".text"] + probe["sections"][".data"] == probe_flash,
                    f"probe section sizes mismatch: {board}")
            for name in ("firmware.map", "avr6-recovery.x", "compile.txt", "properties-with-linker.txt"):
                data = member(probe_name.rsplit("/", 1)[0] + "/" + name)
                if name == "firmware.map":
                    require(digest(data) == probe["map_sha256"], f"probe map digest mismatch: {board}")
            target = {
                "probe_flash_bytes": probe_flash, "final_flash_bytes": final_flash,
                "layout_padding_bytes": padding, "global_sram_bytes": sram,
                "sram_remaining_before_stack_bytes": stats["sram_remaining_before_stack_bytes"],
                "sections": {key: sections.get(key, 0) for key in (".text", ".data", ".bss", ".noinit")},
                "lto_partitions_requested": layout["lto_partitions_requested"],
                "layout_fill_named_text": layout["fill_named_text"],
                "layout_partition_order": layout["partitions"],
                "probe_stats_member": probe_name,
                "compiled_source_fingerprint_sha256": a73["boards"][board].get("sourceOwnershipFingerprint"),
            }
            if ui_symbols:
                target["direct_ui_symbol_subset"] = direct_ui_symbols(symbols, elf)
            targets[board] = target

        missing_host_logs = []
        for name in HOST_LOGS:
            member_name = f"host/{name}.txt"
            if member_name in names:
                member(member_name)
            else:
                missing_host_logs.append(member_name)
        return {
            "archive": path.name, "archive_sha256": actual_digest,
            "expected_archive_digest_verified": bool(expected_digest),
            "commit": expected_sha, "summary_failures": [], "a73_archive_failures": [],
            "build_profile": summary["build_profile"], "fqbn": summary["fqbn"],
            "arduino_core_required": summary["arduino_core_required"],
            "targets": targets, "missing_selected_host_logs": missing_host_logs,
            "minimum_member_selection": sorted(members), "members": dict(sorted(members.items())),
        }


def compare(baseline, candidate):
    for key in ("build_profile", "fqbn", "arduino_core_required"):
        require(baseline[key] == candidate[key], f"build inputs differ: {key}")
    for member in baseline["members"]:
        if member in ("arduino-cores.txt", "arduino-libraries.txt") or re.search(
                r"(?:avr-(?:gcc|g\+\+|nm|objdump|size)|arduino-cli)-version\.txt$", member):
            require(baseline["members"][member]["sha256"] == candidate["members"][member]["sha256"],
                    f"tool version differs: {member}")
    changes = {}
    for board in BOARDS:
        before, after = baseline["targets"][board], candidate["targets"][board]
        require(before["lto_partitions_requested"] == after["lto_partitions_requested"],
                f"probe LTO partition setting differs: {board}")
        delta = {key: after[key] - before[key] for key in METRICS}
        if "direct_ui_symbol_subset" in before:
            subset = {}
            for category in ("code", "flash_data", "sram_data"):
                old = before["direct_ui_symbol_subset"]["categories"][category]
                new = after["direct_ui_symbol_subset"]["categories"][category]
                subset[category] = {
                    "baseline_bytes": old["bytes"], "candidate_bytes": new["bytes"],
                    "delta_bytes": new["bytes"] - old["bytes"],
                    "changed_groups": {name: new["groups"].get(name, 0) - old["groups"].get(name, 0)
                        for name in sorted(set(old["groups"]) | set(new["groups"]))
                        if new["groups"].get(name, 0) != old["groups"].get(name, 0)},
                }
            delta["direct_ui_symbol_subset"] = subset
        changes[board] = delta
    return {
        "schema": "rfx000-ui-resource-comparison-v1", "delta_convention": "candidate minus baseline; negative means fewer bytes",
        "baseline": baseline, "candidate": candidate, "changes": changes,
        "interpretation": [
            "probe_flash_bytes is the measured unpadded layout-probe .text + .data, not a feature-level source-size estimate.",
            "final_flash_bytes includes recovery placement padding; differences in padding are shown separately.",
            "global_sram_bytes includes .data + .bss + .noinit; remaining SRAM is before stack, not proven safe headroom.",
            "Whole-image changes include LTO, layout and other changes between the pinned commits; individual feature savings are not additive.",
            "Missing selected host logs are reported, not invented; new tests can be absent from an older baseline.",
            "This script verifies evidence consistency and reports measurements; it does not rerun or certify software/hardware qualification.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--baseline-sha", required=True)
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--baseline-sha256")
    parser.add_argument("--candidate-sha256")
    parser.add_argument("--ui-symbols", action="store_true", help="include conservative directly named UI symbol subtotals")
    args = parser.parse_args()
    for name in ("baseline_sha", "candidate_sha"):
        require(re.fullmatch(r"[0-9a-f]{40}", getattr(args, name)), f"{name} must be a full lowercase Git SHA")
    for name in ("baseline_sha256", "candidate_sha256"):
        value = getattr(args, name)
        require(value is None or re.fullmatch(r"[0-9a-f]{64}", value), f"{name} must be a lowercase SHA-256")
    baseline = read_archive(args.baseline, args.baseline_sha, args.baseline_sha256, args.ui_symbols)
    candidate = read_archive(args.candidate, args.candidate_sha, args.candidate_sha256, args.ui_symbols)
    result = compare(baseline, candidate)
    result["comparison_script_sha256"] = file_digest(Path(__file__))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, struct.error) as error:
        print(f"resource comparison refused: {error}", file=sys.stderr)
        sys.exit(1)
