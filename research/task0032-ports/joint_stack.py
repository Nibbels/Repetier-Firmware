"""One-image stack diagnostics for the RF2000-X44 joint_build candidate.

From a new report directory outside both trees and the build:
    python3 "$R/joint_stack.py" "$THREE" "$AUTO" stack.json

$THREE is clean d2be5cec649a1002d8c705218560e2c287bae441. $AUTO comes from
joint_build.py using that checkout. No pin changes, device access or release
authority. The one-board input intentionally cannot pass the full P0 gate.
"""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from joint_motion import BOARD, CANDIDATE, Capture


def walk(c):
    """Run the numeric A73 walks without assigning any reviewed identity.

    linked_stack.verify only accepts a reviewed ELF and listing. Keep that
    contract intact. The original P0 path runs separately in p0().
    """
    import linked_stack

    context = runpy.run_path(str(c.cfg / "contextual-stack-diagnostic.py"))
    startup = runpy.run_path(str(c.cfg / "startup-stack.py"))
    fg = context["fg"]
    elf = c.elf.read_bytes()
    text = startup["elf_text"](elf)
    symbols = c.read(BOARD + "/symbols.txt").decode()
    listing = c.read(BOARD + "/disassembly.txt").decode()
    static = linked_stack.allocated(elf, symbols)
    assert c.stats["global_sram_bytes"] == static == 5594
    assert c.stats["sram_remaining_before_stack_bytes"] == 8192 - static
    crt = startup["verify"](BOARD, text, listing, symbols, fg)
    assert crt == dict(constructorTable=["0x5092", "0x5094"], constructorEntry="0x39e",
                       constructor="0x3b2c0", constructorInstructions=234, preMainStackBytes=5,
                       interruptsEnabledBeforeMain=False, mainReturnPcAlreadyCounted=True)
    ins, tables, labels = fg.decode_linked(listing, BOARD, text)
    # The table stores a word address. Its JMP trampoline preserves
    # the three-byte PC already saved by the CRT table walker.
    assert text[0x5092:0x5094] == bytes.fromhex("cf 01")
    assert text[0x39e:0x3a2] == bytes.fromhex("0d 94 60 d9")
    assert text[0x3b2c0:0x3b2c4] == bytes.fromhex("cf 93 df 93")
    assert ins[0x39e][:2] == (4, "jmp") and fg.target(ins[0x39e][2]) == 0x3b2c0
    switch = runpy.run_path(str(c.cfg / "switch-table-guards.py"))
    assert len(switch["prove_tables"](ins, tables, labels, fg.target)["tables"]) == 13
    print("CRT", crt, flush=True)
    regular = context["inventory"](c, BOARD, False, False)
    assert regular["completionOwnerWithoutExtraPruning"]
    assert not regular["phaseHypothesesApplied"] and not regular["reviewedLifetimeCallers"]
    print("Contextual", regular["diagnosticBytes"], flush=True)
    trace = {}
    raw = fg.inventory(c, BOARD, True, trace=trace)
    assert not raw["errors"] and not raw["weakGuardDiagnostics"]
    guards = linked_stack.check_guards(BOARD, ins, labels, symbols, trace,
                                       {"foreground": regular}, fg.target)
    assert guards == 6
    frame = fg.inventory(c, BOARD, True, split_lcd_row_tail=True)
    peak, states = linked_stack.foreground(frame)
    print("Conservative", peak, states, guards, flush=True)
    assert (regular["diagnosticBytes"], peak, states) == (1684, 1734, 8743)
    peaks = {int(v): row["stackBytesIncludingPc"] for v, row in c.irq.items()}
    assert peaks == {17: 103, 21: 19, 22: 41, 23: 12, 25: 12, 26: 11, 32: 22}
    assert [v for v, row in c.irq.items() if row["interruptOpenSites"]] == ["17"]
    assert c.irq["17"]["selfMask"]["statePairs"] > 0
    nested = peaks[17] + max(size for v, size in peaks.items() if v != 17)
    assert nested == 144
    contextual = regular["diagnosticBytes"]
    assert crt["preMainStackBytes"] <= contextual <= peak < 8192 - static - nested
    # Negative controls operate only on in-memory diagnostic inputs.
    def rejected(check, *args):
        try:
            check(*args)
        except AssertionError:
            return
        raise AssertionError("Invalid stack input was accepted")

    rejected(linked_stack.allocated, elf, symbols.replace("__stack", "missingStack"))
    rejected(linked_stack.check_guards, BOARD, ins, labels, symbols, trace,
             {"foreground": dict(regular, phaseHypothesesApplied=True)}, fg.target)
    rejected(linked_stack.foreground, dict(frame, calls=[]))
    return dict(staticBytes=static, startup=crt, guardSites=guards, contextStates=states,
                negativeControls=3,
                contextualBytes=contextual, conservativeBytes=peak, irqPeakBytes=peaks,
                nestedBytes=nested, contextualFreeBytes=8192-static-contextual-nested,
                conservativeFreeBytes=8192-static-peak-nested)


def p0(c, trial):
    import linked_structure

    a73 = runpy.run_path(str(c.cfg / "global-a73-evidence.py"))
    # Mirror the per-image artifact bindings for a local one-board report.
    # Do not present it as a full archive or add missing host results.
    summary = dict(c.summary, host_requested=False, avr_requested=True)
    files = {"build/Repetier.ino.elf": c.digest, "build/firmware.map": c.stats["map_sha256"]}
    files.update({"build/" + name: sha for name, sha in c.stats["image_sha256"].items()})
    for name, digest in files.items():
        assert hashlib.sha256(c.read(BOARD + "/" + name)).hexdigest() == digest
    raw = c.read(BOARD + "/disassembly.txt")
    files["disassembly.txt"] = hashlib.sha256(raw).hexdigest()
    listing = raw.decode()
    derive = a73["landmark"](listing,
        r"if \(updatederived\)\s*\n[^\n]*\n\s*Printer::updateDerivedParameter\(\);\s*\n\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<Printer::updateDerivedParameter\(\)>")
    poll = a73["landmark"](listing,
        r"while \(next == tx_\.tail\) \{\s*\n\s*([0-9a-f]+):[^\n]*\blds\b[^\n]*<UsbSerial::tx_\+0x41>")
    row = dict(hashes=files, staticFree=c.stats["sram_remaining_before_stack_bytes"],
               microstepDerivedCall=derive, txTailPoll=poll)
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work) / "solo.zip"
        with ZipFile(archive, "w") as z:
            z.writestr("summary.json", json.dumps(summary))
            for name in sorted(c.namelist()):
                z.write(c.auto / name, name)
        report = dict(merge=CANDIDATE, archiveFailures=[], boards={BOARD: row},
                      archiveSha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        # This is the unmodified linked_analysis, including qualify and
        # self_test. The release-side filters remain exactly as shipped.
        a73["linked_analysis"](archive, report, False)
    gate = report["p0SoftwareGate"]
    checks = gate["boardChecks"][BOARD]
    print("P0", checks, flush=True)
    assert not report["releaseProof"] and not gate["releaseProof"]
    assert not gate["sharedChecks"]["completeBoardSet"] and not gate["sharedChecks"]["reviewedHostInventory"]
    for key in ("allForegroundAdmissionComponentsClosed", "allIrqAdmissionComponentsClosed",
                "renewalGuard", "recoveryAndWatchdog"):
        assert checks[key] is True, key
    assert checks["conservativeStackAndSram"] is False
    assert checks["crtAndSwitchTargets"] is False
    assert not linked_structure.matches(BOARD, row, c.stats, c.elf.read_bytes())
    assert "conservativeStack" not in row
    assert row["crt"] == trial["startup"]
    assert row["foreground"]["diagnosticBytes"] == trial["contextualBytes"]
    assert row["conditionalInterruptBytes"] == trial["nestedBytes"]
    assert row["conditionalFreeBytes"] == trial["contextualFreeBytes"]
    assert {v: item["stackBytesIncludingPc"] for v, item in row["interrupts"].items()} == trial["irqPeakBytes"]
    assert row["reviewedImageOwnership"]["reviewedImageMatched"] is False
    assert row["verifiedSwitchTables"] == 13
    return dict(p0SoftwareGate=gate, sourceOwnershipFingerprint=row["sourceOwnershipFingerprint"],
                verifiedSwitchTables=row["verifiedSwitchTables"], reviewedImageMatched=False)


def main(source, auto, output):
    assert not output.exists() and output.parent.is_dir()
    assert all(p not in output.parents for p in (source, auto, Path(__file__).resolve().parents[2]))
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip() == CANDIDATE
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "Repetier", "tools"], cwd=source)
    c = Capture(source, auto)
    result = walk(c)
    result.update(p0(c, result))
    with output.open("x") as f:
        json.dump(dict(board=BOARD, candidate=CANDIDATE, elfSha256=c.digest,
                       results=result, releaseProof=False), f, indent=2)
        f.write("\n")
    print("Conditional free bytes", result["contextualFreeBytes"], result["conservativeFreeBytes"],
          "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply clean candidate source, joint_build output and a new report filename")
    main(*(Path(v).resolve() for v in sys.argv[1:]))
