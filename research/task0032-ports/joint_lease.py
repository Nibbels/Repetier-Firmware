"""One-board conditional heater lease and terminal output timing, RF2000-X44.

    python3 "$R/joint_lease.py" "$THREE" "$AUTO" "$NEW" lease.json

Use the clean joint_build.py candidate and its automatic build. NEW is
the original #2992 ZIP. Use a new report directory outside both trees.
No port, changes to reviewed pins, ownership decision or release authority.
"""
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from zipfile import ZipFile

import joint_gate
from joint_motion import BOARD, CANDIDATE, Capture


def relative_sites(symbols, text, sites):
    """Match exact sized text symbols, including clone suffixes. No offset fixes."""
    spans = [(int(pc, 16), int(size, 16), name) for pc, size, name in re.findall(
        r"^([0-9a-f]{8}) ([0-9a-f]{8}) [tT] (.+)$", symbols, re.M)]
    result = {}
    for (pc, register, opcode), owners in sorted(sites.items()):
        width = {"out": 2, "sbi": 2, "cbi": 2, "sts": 4}[opcode]
        containing = [(lo, name) for lo, n, name in spans if lo <= pc and pc+width <= lo+n]
        assert len(containing) == 1, (hex(pc), containing)
        lo, name = containing[0]
        key = name, pc-lo
        assert key not in result and pc+width <= len(text)
        result[key] = dict(pc=hex(pc), register=register, opcode=opcode,
                           owners=list(owners), raw=text[pc:pc+width].hex())
    assert len(result) == len(sites) == 115
    return result


def compare_sites(before, after):
    assert before.keys() == after.keys()
    rows = []
    for name, offset in sorted(before):
        a, b = before[name, offset], after[name, offset]
        assert dict(a, pc=b["pc"]) == b, (name, hex(offset), a, b)
        rows.append(dict(symbol=name, offset=offset, referencePc=a["pc"], **b))
    return rows


def controls(before, after, code, symbols, terminal, ins, labels, target, cost, row):
    import linked_response
    import terminal_reset_proof
    from lease_response_bound import compose

    def reject(check):
        try:
            check()
        except AssertionError:
            return
        raise AssertionError("altered timing evidence accepted")

    # Losing a site or changing its owners must fail even when the peak
    # blackout and all timing scalars would remain the same.
    key = next(iter(after))
    reject(lambda: compare_sites(before, {k: v for k, v in after.items() if k != key}))
    for field in ("owners", "raw", "opcode", "register"):
        changed = {**after, key: {**after[key], field: None}}
        reject(lambda: compare_sites(before, changed))
    altered = bytearray(code)
    altered[terminal["leaf"]+10] ^= 1  # PB4 cut
    reject(lambda: linked_response.raw_cuts(BOARD, altered, symbols, terminal))
    pc = terminal["machineLeaf"] + 8  # first X STEP cut
    assert ins[pc][:2] == (2, "cbi")
    bad = {**ins, pc: (2, "sbi", ins[pc][2])}
    reject(lambda: terminal_reset_proof.verify(BOARD, bad, labels, symbols, target, cost))
    reject(lambda: compose(dict(row, foregroundMask=dict(row["foregroundMask"], unresolvedContexts=1))))
    vectors = row["interrupts"]
    reject(lambda: compose(dict(row, interrupts={**vectors, 25: dict(vectors[25], interruptOpenSites=1)})))
    return 9


def walk(c, reference):
    import linked_response
    import linked_structure
    import terminal_reset_proof
    from lease_gpio_latency import gpio_latency
    from lease_response_bound import compose, self_test

    def tool(name):
        return runpy.run_path(str(c.cfg / (name + ".py")))

    with reference.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == joint_gate.ARCHIVE
    startup = tool("startup-stack")
    with ZipFile(reference) as z:
        a73 = json.loads(z.read("a73-linked.json"))
        assert a73["merge"] == joint_gate.SHA
        old = a73["boards"][BOARD]
        old_irq = {int(k): v for k, v in old["interrupts"].items()}
        old_writes = linked_response.direct_writes(old["foregroundMask"], old_irq)
        assert linked_response.digest(old_writes) == linked_response.WRITES[BOARD]
        previous = z.read(BOARD + "/build/Repetier.ino.elf")
        assert hashlib.sha256(previous).hexdigest() == old["hashes"]["build/Repetier.ino.elf"]
        before = relative_sites(z.read(BOARD + "/symbols.txt").decode(),
                                startup["elf_text"](previous), old_writes)
    fg = tool("contextual-stack-diagnostic")["fg"]
    irq = tool("irq-mask-cfg")
    masks = tool("foreground-irq-masks")
    self_test()
    masks["self_test"](irq)  # includes the terminal dominance controls
    text = startup["elf_text"](c.elf.read_bytes())
    listing = c.read(BOARD + "/disassembly.txt").decode()
    symbols = c.read(BOARD + "/symbols.txt").decode()
    startup["verify"](BOARD, text, listing, symbols, fg)
    ins, tables, labels = fg.decode_linked(listing, BOARD, text)
    assert len(tool("switch-table-guards")["prove_tables"](ins, tables, labels, fg.target)["tables"]) == 13
    # Same unrestricted PWM inventory used by A73. Do not use the narrower
    # wrap-correlated snapshot or the coherent sample diagnostic.
    vectors = irq["inventory"](c, BOARD, constant_pwm=True)
    assert linked_structure.inventory(BOARD, vectors)
    assert not any(v["maskedDelayReturnChains"] for v in vectors.values())
    assert vectors[17]["interruptOpenSites"] == 53
    assert all(v["acyclicAdmissionMaskedBodyCycles"] == v["ownCpuBodyCycles"]
               for index, v in vectors.items() if index != 17)
    mask = masks["inventory"](c, BOARD, fg, irq, price_eeprom=True)
    assert all(not r["maskedLocalCycles"] and not r["unknownRestores"] and
               not r["unclosedMaskedCalls"] for r in mask["rows"])
    terminal = terminal_reset_proof.verify(BOARD, ins, labels, symbols, fg.target, irq["cost"])
    assert terminal == mask["terminalHeaterOffProof"] and linked_structure.terminal(BOARD, mask)
    gpio = gpio_latency(BOARD, ins, labels, fg.target, require_priority_fallback=True)
    assert gpio == linked_response.raw_cuts(BOARD, text, symbols, terminal) == old["leaseGpio"] | {
        "priorityFallback": gpio["priorityFallback"]}
    for vector, pins in gpio["priorityFallback"].items():
        assert pins == dict(old["leaseGpio"]["priorityFallback"][vector], flagReadSite=pins["flagReadSite"])
    linked_response.timers(text, symbols, ins, tables, fg.target, mask, vectors)
    writes = linked_response.direct_writes(mask, vectors)
    after = relative_sites(symbols, text, writes)
    rows = compare_sites(before, after)
    moved = sum(v["pc"] != v["referencePc"] for v in rows)
    digest = linked_response.digest(writes)
    assert moved == 114 and digest != linked_response.WRITES[BOARD]
    print("Direct writes", len(rows), "same symbol+offset, bytes, register and owners. Relocated", moved, flush=True)

    ee = sorted(hex(pc) for pc, reg, _ in writes if reg == "EECR")
    assert len(ee) == 5 and mask["eepromAdmission"] == dict(
        sites=ee, extraPerVisit=4, largestClosedLocalCycles=994,
        maxInFlightInstructionCycles=6, continuousForegroundHeaterResponseCycles=1000)
    assert mask["largestClosedLocalCycles"] == max(r["localPlusClosedCalleeCycles"] for r in mask["rows"]) == 994
    assert mask["continuousForegroundHeaterResponseCycles"] == 999
    row = dict(interrupts=vectors, foregroundMask=mask, leaseGpio=gpio)
    results = {}
    for name, data, expected in (("primary", row, 22350), ("pricedEeprom", linked_response.charged(row), 22357)):
        bound = compose(data)
        assert bound["fromCompareEqualityCycles"] == linked_response.envelope(
            data["foregroundMask"], vectors, gpio) == expected
        assert not bound["releaseProof"] and bound["timerOwnershipReviewRequired"]
        results[name] = bound
    renewal = tool("renew-bound")["audit"](listing)
    assert renewal == c.stats["renewal_bound"] == old["renewBound"]
    progress = tool("progress-grant-bound")["verify"](ins, labels, fg.target, irq["cost"], mask)
    assert progress["guardSatisfied"] and progress["guardCycles"] == renewal["guard_cycles"] == 1024
    for name in ("progressCheckToGrantCycles", "progressCheckToWdiCycles", "pwmProgressToLastHighCycles"):
        assert 0 < progress[name] == old["progressGrantBound"][name] < 1024
    negative = controls(before, after, text, symbols, terminal, ins, labels, fg.target, irq["cost"], row)
    # The reviewed list and absolute-address checks remain unchanged. No
    # checkedLeaseResponse or progressGrantBound from a different image.
    assert c.digest not in linked_structure.IMAGES[BOARD]
    assert not linked_response.accepted(BOARD, row, vectors, tool("p0-release-gate")["REVIEWED_LIMITS"][BOARD][-1])
    return dict(response=results, gpio=gpio, renewal=renewal, progressDiagnostic=progress,
                terminal=terminal, terminalContexts=mask["terminalHeaterOffContexts"],
                eeprom=mask["eepromAdmission"], negativeControls=negative,
                directWritesSha256=digest, priorDirectWritesSha256=linked_response.WRITES[BOARD],
                relocatedSites=moved, symbols=len({r["symbol"] for r in rows}), writes=rows,
                reviewedImageMatched=False, releaseProof=False,
                scope="Conditional PORT timing. Terminal upper clocks cover the reset branch "
                      "from function entry, excluding interrupts. No upstream command latency, "
                      "indirect alias proof, physical output or mechanical stopping bound.")


def main(source, auto, reference, output):
    assert not output.exists() and output.parent.is_dir()
    assert all(p not in output.parents for p in (source, auto, Path(__file__).resolve().parents[2]))
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip() == CANDIDATE
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "Repetier", "tools"], cwd=source)
    c = Capture(source, auto)
    result = walk(c, reference)
    with output.open("x") as f:
        json.dump(dict(board=BOARD, candidate=CANDIDATE, elfSha256=c.digest, referenceSha256=joint_gate.ARCHIVE,
                       results=result, releaseProof=False), f, indent=2)
        f.write("\n")
    print("Lease response", result["response"]["pricedEeprom"]["fromCompareEqualityCycles"],
          "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("Supply candidate checkout, joint_build output, original #2992 ZIP and new report path")
    main(*(Path(v).resolve() for v in sys.argv[1:]))
