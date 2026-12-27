#!/usr/bin/env python3
r"""Read-only RF2000-X44 diagnostic for the official Arduino #2994 ZIP.

Usage with Python 3.11+, networkx and trusted sources, archives and toolchain:
    python3 solo_archive.py "$SRC" "$ZIP2994" "$SHA2994" "$ZIP2992" report.json \
        --tools "$AVR_BIN" --compare-lto --h3 "$OBS/tools/task0032-h3-irq.py"

SRC is a clean checkout of 92c853c8. OBS uses 0e71ea8a. Provide an independent
GitHub SHA-256 for the complete ZIP. To reproduce the positive control, use
35798809 as SRC and #2992 as both archives with its own digest. The optional
--compare-lto makes an offline comparison for review, separate from the
unchanged production identity checks. Never pass untrusted input to the linker.

Use Arduino AVR GCC 7.3.0. Temporary LTO products are discarded. No release
identities are changed. Only the original four-board gate can qualify P0.
"""
import argparse
from bisect import bisect_right
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.dont_write_bytecode = True
BOARD = "RF2000-X44"
BASE = "357988099d0d52480b8ea785bb44b8549069eb46"
TEST = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
OLD_ZIP = "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
OBSERVER = "5a131d0a62fd2d74747090f5f0df9ba02450fffcd0dcb1fd7ad4d31c96bd3810"
# Bind the complete set of 45 Python audit modules as well as firmware inputs.
# This works for a content-checked scratch checkout without git metadata.
INPUTS = {
    BASE: ("663c998925b61662582638bb27ff644e5f1ca8c1e5a07bc3e0019e008b419a12",
           "989b1e79131aa00226f77b392c3be44e3eebb95bb964bddd83c816eed03427e6",
           "da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1",
           "0e29fcec1b1d71c73f56d4c6f42c042fe5ad1c89d530f846dbe825461cb0ad94"),
    TEST: ("51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d",
           "854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5",
           "371b1308dbf4d10de69b83b02c73d3fcfcc1a9cc68a41cc1a322e3591d3c12eb",
           "d506ed07c788d900f64f4cdea425611d34891df248e21f1666630043274e9aeb"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fingerprint(files):
    return sha(b"".join(p.name.encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest()
                        for p in sorted(files)))


def sources(z):
    p = BOARD + "/build/sketch/"
    result = {n[len(p):]: sha(z.read(n)) for n in z.namelist()
              if n.startswith(p) and n.endswith((".cpp", ".c", ".ino", ".h", ".hpp", ".S"))}
    assert len(result) == 200
    return result


def relative_sites(labels, ins, text, commit):
    ordered = sorted(labels)
    start, = (pc for pc, label in labels.items() if label == "__vector_17")
    three = commit == TEST
    gate = start + 0x1e6
    pattern = bytes.fromhex("7894") + bytes(6 if three else 2) + bytes.fromhex(
        "f894 00906e00 01fe 05c0 a99b 03c0 7894 0000 f894")
    assert text[gate:gate+len(pattern)] == pattern
    # Compare relative locations only. Retain all original addresses in
    # the actual data and in the unmodified board and review checks.
    def site(pc):
        first = ordered[bisect_right(ordered, pc)-1]
        name = labels[first]
        offset = pc - first
        if three and name == "__vector_17" and pc >= gate+8:
            offset -= 4
        return name, offset, text[pc:pc+ins[pc][0]].hex()

    return site, gate


def site_map(z, cfg, commit):
    """Match the two linked images by symbol, instruction offset, opcode and context."""
    import linked_ownership as owner
    import linked_response as response
    startup = runpy.run_path(str(cfg / "startup-stack.py"))
    fg = runpy.run_path(str(cfg / "contextual-stack-diagnostic.py"))["fg"]
    board = BOARD + "/"
    row = json.loads(z.read("a73-linked.json"))["boards"][BOARD]
    text = startup["elf_text"](z.read(board + "build/Repetier.ino.elf"))
    listing = z.read(board + "disassembly.txt").decode()
    symbols = z.read(board + "symbols.txt").decode()
    crt = startup["verify"](BOARD, text, listing, symbols, fg)
    assert crt == row["crt"]
    ins, tables, labels = fg.decode_linked(listing, BOARD, text)
    verified = runpy.run_path(str(cfg / "switch-table-guards.py"))["prove_tables"](ins, tables, labels, fg.target)
    assert len(verified["tables"]) == row["verifiedSwitchTables"] == 13
    irq = {int(v): r for v, r in row["interrupts"].items()}
    system = response.direct_writes(row["foregroundMask"], irq)
    indirect = owner.indirect(BOARD, text, ins, labels)
    entries = response.transfer_entries(ins, tables, fg.target)
    owner.pending_steps(text, ins, symbols, entries, indirect)
    pins = owner.step(BOARD, text, ins, symbols, entries)
    site, gate = relative_sites(labels, ins, text, commit)
    direct = Counter()
    for pc, (_, op, arg) in ins.items():
        if pc >= int(crt["constructorTable"][1], 16) and op in ("sts", "out", "sbi", "cbi"):
            addr = int(arg.split(",")[0], 0) + (0 if op == "sts" else 32)
            if addr < 0x200:
                direct[site(pc) + (op, addr)] += 1
    keys = dict(
        direct=direct,
        indirect=Counter(site(pc) + (role,) for pc, role in indirect.items()),
        system=Counter(site(pc) + (reg, op, tuple(contexts)) for (pc, reg, op), contexts in system.items()))
    return keys, dict(crt=crt, stepPins=pins, verifiedTables=len(tables),
                      timer1Entry=hex(gate), totals={k: sum(v.values()) for k, v in keys.items()})


def store_replay(z, tools, cfg, commit):
    """Compute review material only, never modify accepted identities or run a release action."""
    import linked_ownership as owner
    script = runpy.run_path(str(cfg / "review-lto-stores.py"))
    with tempfile.TemporaryDirectory() as work:
        image, sites = script["replay"](z, BOARD, tools, Path(work))
    fg = runpy.run_path(str(cfg / "foreground-stack-depth.py"))
    ins, _, labels = fg["decode_linked"](z.read(BOARD + "/disassembly.txt").decode(), BOARD, image)
    roles = owner.indirect(BOARD, image, ins, labels)
    counts, volatile = script["classify"](sites, ins, roles)
    site, _ = relative_sites(labels, ins, image, commit)
    dest = dict(volatile)
    assert len(dest) == len(volatile)
    relative = Counter(site(pc) + (roles[pc], dest.get(pc)) for pc in roles)
    normalized = sorted(site(pc) + (target,) for pc, target in volatile)
    report = dict(imageBytes=len(image), imageSha256=sha(image), indirectSites=len(roles),
                  markedLtoSites=len(sites), classes=dict(counts), volatileObjects=len(volatile),
                  volatileDigest=owner.digest(volatile), relativeVolatileDigest=owner.digest(normalized))
    return report, relative


def reference_lto(z, tools, cfg):
    """The baseline must already have an independently reviewed identity and volatile set."""
    import linked_structure as structure
    elf = sha(z.read(BOARD + "/build/Repetier.ino.elf"))
    listing = z.read(BOARD + "/disassembly.txt")
    symbols = z.read(BOARD + "/symbols.txt")
    assert structure.IMAGES[BOARD][elf] == sha(symbols + b"\0" + listing.split(b"\n", 2)[2])
    report, relative = store_replay(z, tools, cfg, BASE)
    script = runpy.run_path(str(cfg / "review-lto-stores.py"))
    assert report["volatileDigest"] == script["VOLATILE"][BOARD]
    return report, relative


def difference(left, right):
    added = right - left
    removed = left - right
    return dict(added=sum(added.values()), removed=sum(removed.values()),
                examplesAdded=list(added.elements())[:5],
                examplesRemoved=list(removed.elements())[:5])


def compare_lto(old, z, tools, cfg):
    """Separate analysis of the new link. No input to the production audit."""
    version = subprocess.check_output([tools/"avr-gcc", "--version"], text=True).splitlines()[0]
    assert version == "avr-gcc (GCC) 7.3.0"
    ref, before = reference_lto(old, tools, cfg)
    actual, after = store_replay(z, tools, cfg, TEST)
    return dict(compiler=version, reference=ref, candidate=actual,
                relativeStores=difference(before, after), absoluteVolatileMatch=(
                    actual["volatileDigest"] == ref["volatileDigest"]),
                relativeVolatileMatch=actual["relativeVolatileDigest"] == ref["relativeVolatileDigest"],
                status="Independent comparison only", releaseProof=False)


def inspect(z, cfg, commit, tools):
    import linked_structure as structure
    prefix = BOARD + "/"
    summary = json.loads(z.read("summary.json"))
    report = json.loads(z.read("a73-linked.json"))
    assert summary["sha"] == report["merge"] == commit
    assert summary["host_requested"] and summary["avr_requested"] and summary["p0_candidate"]
    assert summary["build_profile"] == "standard-recovery" and "compiler_experiment" not in summary
    assert summary["failures"] == report["archiveFailures"] == [] and report["reviewedOwners"] is False
    target, row = summary["targets"][BOARD], report["boards"][BOARD]
    verified = json.loads(z.read(prefix + "verification.json"))
    assert verified == dict(status="verified", recovery=True)
    for name, digest in row["hashes"].items():
        assert sha(z.read(prefix + name)) == digest, name
    assert target["map_sha256"] == row["hashes"]["build/firmware.map"]
    for name, digest in target["image_sha256"].items():
        assert row["hashes"]["build/" + name] == digest, name
    elf = z.read(prefix + "build/Repetier.ino.elf")
    listing = z.read(prefix + "disassembly.txt")
    symbols = z.read(prefix + "symbols.txt")
    identity = sha(symbols + b"\0" + listing.split(b"\n", 2)[2])
    assert sha(elf) == target["elf_sha256"] == row["hashes"]["build/Repetier.ino.elf"]
    assert target["image_sha256"]["Repetier.ino.hex"] == INPUTS[commit][2]
    assert sha(z.read(prefix + "build/sketch/HAL.cpp").split(b"\n", 1)[1]) == INPUTS[commit][1]
    context = runpy.run_path(str(cfg / "contextual-stack-diagnostic.py"))
    fingerprint = context["owner_fingerprint"](z, prefix)
    assert fingerprint == row["sourceOwnershipFingerprint"]
    gate = runpy.run_path(str(cfg / "p0-release-gate.py"))
    names, commands = gate["host_evidence"](z)
    assert gate["reviewed_host_inventory"](commit, report["merge"], names, commands)
    assert set(summary["targets"]) == set(report["boards"]) == set(gate["REVIEWED_LIMITS"])
    checks = gate["board_checks"](BOARD, row, target, elf, verified)
    assert checks == report["p0SoftwareGate"]["boardChecks"][BOARD]
    assert len(checks) == 11
    reviewed = structure.matches(BOARD, row, target, elf)
    result = dict(merge=commit, board=BOARD, elf=sha(elf), listingIdentity=identity, source=fingerprint,
                  hex=target["image_sha256"]["Repetier.ino.hex"], boardChecks=checks,
                  disabledUntilReview=not reviewed, hostLogs=len(names),
                  embeddedReleaseProof=report["releaseProof"], progress=row["progressGrantDiagnostic"],
                  status="Solo diagnostic only", releaseProof=False)
    print("P0", commit, checks, flush=True)
    if reviewed:
        assert structure.listing_digest(BOARD, row) == identity
        assert commit == BASE and all(checks.values()) and report["releaseProof"] is True
        if tools:
            result["lto"], _ = reference_lto(z, tools, cfg)
            print("LTO", result["lto"], flush=True)
    else:
        assert commit == TEST and not all(checks.values()) and report["releaseProof"] is False
        result["lto"] = "Production check unavailable pending independent ELF/listing review."
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("digest")
    parser.add_argument("baseline", type=Path, help="unchanged official #2992 archive")
    parser.add_argument("output", type=Path)
    parser.add_argument("--tools", type=Path, help="trusted Arduino AVR GCC 7.3.0 bin directory")
    parser.add_argument("--compare-lto", action="store_true", help="separate #2994 relink for review")
    parser.add_argument("--h3", type=Path, help="task0032-h3-irq.py from observer 0e71ea8a")
    args = parser.parse_args()
    assert not args.compare_lto or args.tools
    assert not args.output.exists() and args.output.parent.is_dir()
    assert file_sha(args.baseline) == OLD_ZIP and file_sha(args.archive) == args.digest
    cfg = args.source.resolve() / "tools/task0034"
    sys.path.insert(0, str(cfg))
    with ZipFile(args.archive) as z, ZipFile(args.baseline) as old:
        assert len(z.namelist()) == len(set(z.namelist()))
        commit = json.loads(z.read("summary.json"))["sha"]
        assert commit in INPUTS
        if commit == BASE:
            assert args.digest == OLD_ZIP
        pins = INPUTS[commit]
        modules = list(cfg.glob("*.py"))
        assert len(modules) == 45 and fingerprint(modules) == pins[0]
        files = [p for p in (args.source/"Repetier").iterdir()
                 if p.suffix in (".cpp", ".c", ".ino", ".h", ".hpp", ".S")]
        assert len(files) == 200 and fingerprint(files) == pins[3]
        assert file_sha(args.source/"Repetier/HAL.cpp") == pins[1]
        previous, current = sources(old), sources(z)
        assert current.keys() == previous.keys()
        changed = sorted(k for k in current if current[k] != previous[k])
        assert changed == (["HAL.cpp"] if commit == TEST else []), changed
        result = inspect(z, cfg, commit, args.tools.resolve() if args.tools else None)
        result.update(archiveSha256=args.digest, baselineArchiveSha256=OLD_ZIP,
                      auditModuleSha256=pins[0], sourceTreeSha256=pins[3], changedSketchFiles=changed)
        left, ref = site_map(old, cfg, BASE)
        right, actual = site_map(z, cfg, commit)
        delta = {k: difference(left[k], right[k]) for k in left}
        result.update(reference=ref, actual=actual, normalizedSiteDelta=delta)
        print("Sites", actual["totals"], delta, flush=True)
        if args.compare_lto and commit == TEST:
            assert result["disabledUntilReview"] and not result["embeddedReleaseProof"]
            result["independentLto"] = compare_lto(old, z, args.tools.resolve(), cfg)
            print("Independent LTO", result["independentLto"], flush=True)
    if args.h3:
        assert file_sha(args.h3) == OBSERVER
        output = subprocess.check_output([sys.executable, "-B", args.h3, args.archive, args.source,
                                          commit, args.digest, BOARD], text=True)
        assert "controls=10 releaseProof=False" in output
        result["independentH3"] = output.splitlines()
        print(output, end="")
    deltas = list(delta.values())
    if "independentLto" in result:
        deltas.append(result["independentLto"]["relativeStores"])
    changed = any(d["added"] or d["removed"] for d in deltas)
    result["relativeChangesDetected"] = changed
    with args.output.open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    if changed:
        raise SystemExit("Relative sites changed. Review the saved diagnostic.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions required")
    main()
