"""X44 archive controls. Arguments in order: #2994, #2995, #2997, #2999."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_auto_build as builds

ARCHIVES = (
    "3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4",
    "c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61",
    "47ad5c08122c866c3744d55097444b50421ae90fbbb17a026231f45fafe94aa6",
    "89a9f33fd0f6ddb6fd2af646b6d9e241b2c0cdb64abf734c56a715b786f4c53c",
)


def published(old, reference, same, dated):
    change = builds.compare(old, reference)
    equal = builds.compare(reference, same)
    date = builds.compare(reference, dated)
    assert tuple(row["archiveSha256"] for row in (
        change["reference"], equal["reference"], equal["candidate"], date["candidate"])) == ARCHIVES
    assert change["candidate"] == equal["reference"] == date["reference"]
    assert all(not row["releaseProof"] for row in (change, equal, date))
    assert change["classification"] == "changed-image" and not change["reusable"]
    code = change["codeRegions"]
    assert code["counts"] == {"same": 7, "moved": 203, "changed": 520, "added": 1, "removed": 1}
    assert len(code["absoluteTargetsOnly"]) == 506
    assert "__vector_17" in code["absoluteTargetsOnly"]
    assert "Commands::executeGCode(GCode*)" not in code["absoluteTargetsOnly"]
    assert set(code["affectedEntries"]) == {"main"} | {f"__vector_{i}" for i in (17,21,22,23,25,26,32)}
    assert equal["classification"] == "same-inputs" and equal["reusable"]
    assert equal["reference"]["inputSha256"] == equal["candidate"]["inputSha256"]
    assert equal["reference"]["sourceFiles"] == 200 and not equal["changedInputs"]
    assert date["classification"] == "firmware-date" and not date["reusable"]
    assert date["reference"]["inputSha256"] != date["candidate"]["inputSha256"]
    assert date["firmwareDate"] == dict(symbol="Com::tFirmware", before="Dec 27 2026",
                                        after="Dec 28 2026", flashOffsets=["0x1191"])
    assert date["codeRegions"]["counts"] == equal["codeRegions"]["counts"] == {"same": 731}
    print("X44_BUILDS", code["counts"], "absolute-targets", len(code["absoluteTargetsOnly"]),
          "input", equal["candidate"]["inputSha256"], "date", date["firmwareDate"])


def changed_report(raw):
    doc = json.loads(raw)
    doc["boards"][builds.BOARD]["max_cycles"] -= 1
    return json.dumps(doc).encode()


def controls(reference, same):
    # Mutate only in memory. Keep the candidate's actual ELF and HEX for
    # source, symbol and timing-report controls.
    base = builds.BOARD + "/"
    original = ZipFile.read
    cases = (
        (base+"build/sketch/HAL.cpp", lambda raw: raw+b" ", "sketch"),
        (base+"symbols.txt", lambda raw: raw+b" ", "symbols"),
        ("task0032/compare-tail.json", changed_report, "compare-tail"),
        (base+"build/Repetier.ino.elf", lambda raw: raw[:-1], "ELF hash"),
        (base+"build/Repetier.ino.hex", lambda raw: raw[:-1], "HEX hash"),
        (base+"disassembly.txt", lambda raw: raw+b" ", "UART listing"),
        (base+"verification.json", lambda _: b"{}", "verification"),
    )
    for member, mutate, reason in cases:
        def altered(z, name):
            raw = original(z, name)
            return mutate(raw) if Path(z.filename) == same and name == member else raw
        with patch.object(ZipFile, "read", altered):
            try:
                result = builds.compare(reference, same)
            except ValueError as exc:
                assert str(exc) == reason
            else:
                assert result["changedInputs"] == [reason]
                assert result["classification"] == "changed-inputs" and not result["reusable"]
    a = builds.inspect(reference)
    flash = bytearray(a.flash)
    flash[0x92aa] ^= 1
    code = builds.classify(a, replace(a, flash=bytes(flash)))
    assert list(code["changes"]) == ["Commands::serviceStrainGauge()"]
    assert code["affectedEntries"] == ["main"] and len(code["dependentLabels"]) == 123
    assert not code["absoluteTargetsOnly"]
    # A direct target with a different label or offset cannot be grouped
    # with a relocation. Nor can an additional changed instruction.
    old, new = bytes.fromhex("0e9400020895"), bytes.fromhex("0e9400030895")
    sites = {0: (b"call", "function", 0)}
    assert builds.only_targets(old, new, sites, sites)
    assert not builds.only_targets(old, new, sites, {0: (b"call", "other", 0)})
    assert not builds.only_targets(old, new, sites, {0: (b"call", "function", 2)})
    assert not builds.only_targets(old, new[:4]+b"\0\0", sites, sites)
    print("X44_BUILD_CONTROLS", len(cases), "archive cases, DMS and three target controls",
          "releaseProof=False")


def member_guard(reference, same):
    with builds.track_reads(reference) as reads, ZipFile(reference) as z:
        for name in z.namelist():
            if name in builds.MEMBERS or builds.is_source(name):
                z.read(name)
    assert len(reads) == 210
    for path, name, reason in (
        (reference, "task0032/uart-wire-bound.json", "unbound TX input"),
        (reference, builds.SKETCH+"HAL.cpp.o", "unbound TX input"),
        (same, "summary.json", "unexpected ZIP"),
    ):
        try:
            with builds.track_reads(reference), ZipFile(path) as z:
                z.read(z.getinfo(name))
        except ValueError as exc:
            assert str(exc).startswith(reason)
        else:
            raise AssertionError(name)
    print("X44_TX_READS", len(reads), "members, three excluded inputs")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit(__doc__)
    paths = [Path(p).resolve() for p in sys.argv[1:]]
    published(*paths)
    controls(paths[1], paths[2])
    member_guard(paths[1], paths[2])
