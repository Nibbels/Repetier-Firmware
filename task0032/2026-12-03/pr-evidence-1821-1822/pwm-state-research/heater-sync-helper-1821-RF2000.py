#!/usr/bin/env python3
"""Independent, isolated two-call replay of the actual #1821 RF2000 helper.

Run with Python -B and the unchanged 9f70 candidate. Only --output is written.
This reproduces the earlier temporary 1024-case experiment; this saved file
is the exact driver of the accompanying reproducible result. It does not
run the PWM ISR, prove a timer schedule, or establish a global PWM WCET.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
SOURCE = "9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22"
IMAGE_SOURCE = "95e6c4f1a02da82ba81db09f2ee23fb4552f8d30"
BOARD = "RF2000"
HELPER = 0x2e348
SAMPLE = 0x06b0
PREVIOUS_SITES = (0x2e448, 0x2e458, 0x2e468, 0x2e478)
RESERVATION_SITES = (0x2e450, 0x2e460, 0x2e470, 0x2e480)
SOURCE_HASHES = {
    "Repetier/HAL.cpp": "5b58cd2e8a6c0369bb2083dd63c2c284ebd6122179cddb5e12903589ac38d811",
    "research/task0032-step-output/linked_timer1.py": "8ca974fd7bbcc05bacc3abd2889b6b726c5fe8d4c39c4d236b2e0e1c66fb2f2d",
    "tools/avr-motion-diagnostics/linked_motion.py": "d7f5eeda5bfd7d311f51c1794c00833e58a213e48ec553d8355b042ae3bf3910",
    "tools/task0032/finite-window-demand.py": "fe242bfa39fe06266a9f67b6797429c98ede63d4634c7cad4b936df6701581a4",
}
ARTIFACT_HASHES = {
    "summary.json": "5330a9ba528c5a3656878e7dff9782ba32428aced3c14407537273d81c0cd761",
    "RF2000/symbols.txt": "4c2d6e2897cc0dce3857e2b9e97e5e1036ff43be8dbd3220748805ed07a8400c",
    "RF2000/disassembly.txt": "c5d980f17fa55c65bc7ff4b088e1ab828a591612c455dd4a7e168da2772d4e2b",
    "RF2000/build/Repetier.ino.elf": "bcecd5231fdde814fe315b7d4a98b7b8cbb98e226637e57ee243097b21fc4949",
    "RF2000/build/Repetier.ino.hex": "8938d88a615301415fd88ac274656a5e058176f6fc14a19c0c7be8e5e0748ecc",
    "RF2000/build/sketch/HAL.cpp": "2c1621b2ae0c6b0f1dd2a541ae1cf439d20701a304a2eaf37230091139892f90",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def expected_transition(s, continuous):
    # Independent byte-level transcription of sampleStateAfterWrap.
    if not continuous:
        return s & 4
    if s & 32:
        s &= 0xcc
    elif s & 1:
        s |= 32
    if s & 64:
        s &= 0xa7
    elif s & 8:
        s |= 64
    return s


def elf_text(data):
    assert data[:7] == b"\x7fELF\x01\x01\x01", "ELF32 little-endian required"
    hdr = struct.unpack_from("<HHIIIIIHHHHHH", data, 16)
    assert hdr[1] == 83, "ELF machine must be AVR"
    shoff, shentsize, shnum, shstrndx = hdr[5], hdr[10], hdr[11], hdr[12]
    assert shentsize == 40
    sections = [struct.unpack_from("<10I", data, shoff + i * shentsize)
                for i in range(shnum)]
    strings = sections[shstrndx]
    names = data[strings[4]:strings[4] + strings[5]]
    matches = [s for s in sections if names[s[0]:].split(b"\0", 1)[0] == b".text"]
    assert len(matches) == 1
    section = matches[0]
    assert section[3] == 0
    return data[section[4]:section[4] + section[5]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    repo, evidence = args.repo.resolve(), args.evidence.resolve()
    output = args.output.resolve()
    assert repo != output and repo not in output.parents, "write evidence outside repository"
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    assert head == SOURCE, (head, SOURCE)
    for base, manifest in ((repo, SOURCE_HASHES), (evidence, ARTIFACT_HASHES)):
        for name, digest in manifest.items():
            assert sha256((base / name).read_bytes()) == digest, name
    summary = json.loads((evidence / "summary.json").read_text())
    assert summary["sha"] == IMAGE_SOURCE
    assert summary["targets"][BOARD]["elf_sha256"] == ARTIFACT_HASHES[BOARD + "/build/Repetier.ino.elf"]
    archived_hal = (evidence / BOARD / "build/sketch/HAL.cpp").read_text()
    assert archived_hal.startswith('#line 1 "')
    assert archived_hal.split("\n", 1)[1] == (repo / "Repetier/HAL.cpp").read_text()
    ledger_source = (repo / "tools/task0032/finite-window-demand.py").read_text()
    assert re.search(r"^ENTRY = 10$", ledger_source, re.M)

    spec = importlib.util.spec_from_file_location(
        "independent_linked_timer1", repo / "research/task0032-step-output/linked_timer1.py")
    linked = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(linked)
    module = linked.load_interpreter()
    # Same pinned TraceCPU as the previous direct-energy loader; no motion
    # setup wrapper is needed because only the helper is invoked directly.
    with tempfile.NamedTemporaryFile(suffix=".zip") as archive:
        with zipfile.ZipFile(archive.name, "w") as z:
            for name in (BOARD + "/symbols.txt", BOARD + "/disassembly.txt",
                         BOARD + "/build/Repetier.ino.hex"):
                z.writestr(name, (evidence / name).read_bytes())
        img = module.Image(archive.name, BOARD)
    assert img.find("synchronizeHeaterSamples()") == HELPER
    names = [name for name in img.symbols if "heaterSampleState" in name]
    assert len(names) == 1 and img.addr(names[0]) == SAMPLE and img.sizes[names[0]] == 4
    assert img.find("heaterClockSnapshot(") == 0x2e526
    text = elf_text((evidence / BOARD / "build/Repetier.ino.elf").read_bytes())
    assert bytes(img.flash[:len(text)]) == text, "HEX and ELF .text disagree"
    disassembly = (evidence / BOARD / "disassembly.txt").read_text()
    checked_instructions = 0
    for line in disassembly.splitlines():
        match = re.match(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*([a-z]+)", line)
        if match and HELPER <= int(match[1], 16) < HELPER + 0x16a:
            pc, raw = int(match[1], 16), bytes.fromhex(match[2])
            assert text[pc:pc + len(raw)] == raw, (hex(pc), "disassembly/ELF mismatch")
            checked_instructions += 1
    assert checked_instructions > 0
    for pc in PREVIOUS_SITES + RESERVATION_SITES:
        width, op, operands, _ = img.code[pc]
        assert width == 2 and op == "ori" and operands[0] == "r24"
        assert int(operands[1], 0) == (32 if pc in PREVIOUS_SITES else 64)

    class HelperCPU(module.CPU):
        def write(self, address, value):
            if address == 0x38:  # TIFR3 W1C, not an ordinary SRAM store.
                self.mem[address] &= ~(value & 255)
                return
            super().write(address, value)

    counts = Counter()
    first_sites, second_sites = Counter(), Counter()
    trace_digest = hashlib.sha256()
    examples = []
    for initial in range(256):
        for continuous_first in (False, True):
            for continuous_second in (False, True):
                cpu = HelperCPU(img)
                cpu.put(0x06ad, 1)     # heaterLeaseReady
                cpu.put(0x0804, 0)     # heaterLeaseFailed
                cpu.put(0x71, 2)       # TIMSK3 OCIE3A
                cpu.put(0x94, 100, 2)  # fixed, coherent TCNT3
                cpu.put(0x98, 1000, 2) # live OCR3A deadline
                for address in range(0x0679, 0x067e):
                    cpu.put(address, 0)
                for address in range(SAMPLE, SAMPLE + 4):
                    cpu.put(address, initial)
                paths, outputs = [], []
                expected = initial
                for continuous in (continuous_first, continuous_second):
                    cpu.put(0x0679, int(continuous))
                    cpu.put(0x38, 1)  # grant a TOV3 observation for this call
                    cpu.timeline = []
                    cpu.run(HELPER)
                    pcs = [row[1] for row in cpu.timeline if row[1] != 0x3fffe]
                    paths.append(set(pcs))
                    assert not any(row[2] for row in cpu.timeline), "unexpected I-open state"
                    expected = expected_transition(expected, continuous)
                    actual = [cpu.get(address) for address in range(SAMPLE, SAMPLE + 4)]
                    assert actual == [expected] * 4, (initial, continuous_first, continuous_second, actual, expected)
                    assert cpu.get(0x38) == 0 and cpu.r[1] == 0
                    counts["byteTransitions"] += 4
                    counts["helperInvocations"] += 1
                    outputs.append(actual[0])
                    trace_digest.update(json.dumps([initial, continuous, actual, pcs], separators=(",", ":")).encode() + b"\n")
                for label, sites in (("SamplePrevious", PREVIOUS_SITES),
                                     ("ReservationPrevious", RESERVATION_SITES)):
                    repeated = paths[0] & paths[1] & set(sites)
                    counts["repeated" + label + "SetterSites"] += len(repeated)
                    assert not repeated, (initial, continuous_first, continuous_second, repeated)
                    for pc in sites:
                        first_sites[hex(pc)] += int(pc in paths[0])
                        second_sites[hex(pc)] += int(pc in paths[1])
                if PREVIOUS_SITES[0] in paths[0] and RESERVATION_SITES[0] in paths[0]:
                    counts["casesWithBothSettersInFirstByteFirstCall"] += 1
                if initial in (0x09, 0x0d) and continuous_first and continuous_second:
                    examples.append({"initial": hex(initial), "afterFirst": hex(outputs[0]),
                                     "afterSecond": hex(outputs[1]), "continuity": [True, True]})
                counts["cases"] += 1
    assert counts["cases"] == 1024 and counts["byteTransitions"] == 8192
    assert counts["helperInvocations"] == 2048
    assert counts["casesWithBothSettersInFirstByteFirstCall"] == 32
    report = {
        "status": "PASS",
        "scope": "Independent isolated two-call sample-state counterexample check; no PWM WCET or release proof",
        "sourceSha": SOURCE, "imageSourceSha": IMAGE_SOURCE, "workflowRunNumber": 1821,
        "board": BOARD, "repo": str(repo), "evidence": str(evidence),
        "pythonVersion": platform.python_version(),
        "driver": str(Path(__file__).resolve()), "driverSha256": sha256(Path(__file__).read_bytes()),
        "sourceFileSha256": SOURCE_HASHES, "artifactFileSha256": ARTIFACT_HASHES,
        "archivedHalEqualsCandidateAfterLeadingLineDirectiveRemoved": True,
        "elfTextMatchesLoadedHex": True, "helperDisassemblyInstructionsMatchedToElf": checked_instructions,
        "helperAddress": hex(HELPER), "snapshotAddress": "0x2e526",
        "snapshotSynchronizationCallSites": ["0x2e52e", "0x2e54c"],
        "sampleAddresses": [hex(address) for address in range(SAMPLE, SAMPLE + 4)],
        "SamplePreviousSetterSites": [hex(pc) for pc in PREVIOUS_SITES],
        "ReservationPreviousSetterSites": [hex(pc) for pc in RESERVATION_SITES],
        "results": dict(counts), "firstCallSetterHits": dict(first_sites),
        "secondCallSetterHits": dict(second_sites), "orderedTraceSha256": trace_digest.hexdigest(),
        "examples": examples,
        "premises": [
            "All 256 initial byte values are admitted, including reserved or inconsistent bits; all four physical linked byte copies receive that value.",
            "The matrix is 256 x 2 x 2 = 1024 cases, two calls and four byte transitions per call; it is not enumeration of 256^4 joint sample vectors.",
            "The inspected helper transforms each sample byte independently. No sample-byte reset or publication is inserted between calls.",
            "Both continuity booleans are independently granted by changing requestedDuty[0]; this deliberately allows more than a proven live hardware schedule.",
            "Ready=1, failed=0, TIMSK3=2, fixed TCNT3=100, OCR3A=1000, other requested duties zero; TIFR3 is seeded with TOV3 before each call and obeys W1C.",
            "No nested interrupt, DMA, corruption or other SRAM writer; valid ABI, zero r1 and nonaliasing stack. The actual PWM graph's closure is reviewed separately.",
            "This directly calls the outlined helper after its caller's TOV3 test; it does not execute heaterClockSnapshot or establish the timing of an old TOV3 plus a new wrap.",
            "Granting two synchronization calls preserves the counterexample question; the result never removes the second call in general.",
            "The real helper's four sample transitions are compared with an independent byte transform, and executed ORI program counters are compared across both calls."
        ],
        "conclusion": "A SamplePrevious or ReservationPrevious setter cannot execute twice for the same byte in these two consecutive helper calls without an intervening sample writer. Both setters in both calls is therefore inconsistent with retained SRAM state.",
        "costAccounting": {
            "irqLedgerEntryAllowanceCycles": 10,
            "entrySource": "tools/task0032/finite-window-demand.py: ENTRY = 10",
            "correction": "For later composition use body/prefix + ENTRY10. A +5 hardware-entry figure alone omits the vector/ledger allowance and is not the project's invocation charge.",
            "isolatedHelperRunIncludesRet": True,
            "isolatedHelperRunIncludesCallerCallOrVectorEntry": False,
            "derivesGlobalPwmWcet": False,
            "derivesUartNoLossOrDORWitness": False,
            "derivesTimerOrHeaterSafetyQualification": False
        },
        "reproductionArgv": ["python3", "-B", str(Path(__file__).resolve()), "--repo", str(repo),
                             "--evidence", str(evidence), "--output", str(output)],
    }
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "output": str(output),
                      "results": report["results"], "driverSha256": report["driverSha256"],
                      "reportSha256": sha256(output.read_bytes())}, indent=2))


if __name__ == "__main__":
    main()
