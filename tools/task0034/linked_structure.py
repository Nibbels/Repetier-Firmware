"""Reviewed structural checks for the four canonical Task0032 images.

Only the CRT/dispatch, terminal dominance and separate IRQ inventory have
been rechecked here. No MMIO ownership, response, stack, service or release
decision. The linked verifiers must still run before this comparison.
"""
from collections import Counter
import hashlib
import re


# RF2000 single shares one program for X19 On and X44 Auto. Pin each
# complete ELF and the SHA-256 of symbols + NUL + objdump body.
IMAGES = {
    "RF1000": {
        "821fbb5c93d4940484d095363a4124713cf6b18bfa2d27f41d9c964a7cf3c62f":
            "273c2b815d14ef78b5ac79892943cec13def54da16ddc6c246db9017a934d71b",
    },
    "RF2000": {
        "e4c793b4055b6e24f3b3af9cf012547b771d9fdb52fb8ba5bc4ff59b442c3716":
            "4b7544fe1aa6b917fcd20ea386c0ab59bdb8549807c9476b5db8e6d9dc5edb68",
    },
    "RF2000v2": {
        "fb7727140eadcf7c35f153dbf06dcdb723cd8877e931d4eb552b792254331dc9":
            "62a71f0324e5815fa4abab3dc26dd0eecf0d979de0e7b3cbb6c0bc039183f63a",
    },
    "RF2000-X44": {
        "5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8":
            "2c0d952a6165a08b9e6ac7c2a8002b961155d6c06e51d12a2d00c61a91a512b9",
    },
}
SOURCE = "c94f30e7469d05e64b681d7aa005cbed0b11cd49e5b52ad8a3ffb2fd82f08461"

# In both single-tool images the startup table now points directly to
# the constructor. The dual-tool images still use low-flash trampolines.
START_STOP = {
    'RF1000': (0x4e78, 0xb888, 0xb888, 236, 0xe78c, (29, 66, 79, 83)),
    'RF2000': (0x52e2, 0x332, 0x3c726, 234, 0x7364, (31, 67, 82, 108)),
    'RF2000v2': (0x52c4, 0x346, 0x3c6fe, 234, 0x21c40, (31, 67, 82, 108)),
    'RF2000-X44': (0x5092, 0xbb08, 0xbb08, 234, 0x21bf2, (24, 56, 69, 95)),
}
# Timer1 admission, COMPA body, lease handler, PWM base and event costs.
DUAL = (1378, 273, 110, 385, (207, 73, 865, 246))
IRQ = {
    "RF1000": (1383, 255, 106, 365, (175, 73, 630, 246)),
    "RF2000": DUAL, "RF2000v2": DUAL,
    "RF2000-X44": (1378, 252, 101, 361, (165, 73, 712, 246)),
}


def listing_digest(board, row):
    return IMAGES[board][row["hashes"]["build/Repetier.ino.elf"]]


def matches(board, row, target, elf):
    image = hashlib.sha256(elf).hexdigest()
    return (image in IMAGES[board] and image == target["elf_sha256"] ==
            row["hashes"]["build/Repetier.ino.elf"]
            and row["sourceOwnershipFingerprint"] == SOURCE)


def startup(board, row):
    start, trampoline, ctor, count, _, _ = START_STOP[board]
    # The table walker pushes the three-byte PC. The single constructor
    # saves both bytes of Y. startup-stack.py checks the matching restores.
    expected = dict(constructorTable=[hex(start), hex(start+2)],
                    constructorEntry=hex(trampoline), constructor=hex(ctor),
                    constructorInstructions=count, preMainStackBytes=5,
                    interruptsEnabledBeforeMain=False, mainReturnPcAlreadyCounted=True)
    ranges = row["verifiedSwitchTableRanges"]
    return (row["crt"] == expected and row["verifiedSwitchTables"] == len(ranges) == 13
            and all(0 < lo < hi and lo % 2 == hi % 2 == 0 for lo, hi in ranges)
            and all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:]))
            and sorted((hi-lo)//2 for lo, hi in ranges) ==
            [7, 10, 11, 11, 11, 12, 12, 20, 20, 21, 21, 32, 81])


def terminal(board, mask):
    *_, loop, limits = START_STOP[board]
    proof = mask["terminalHeaterOffProof"]
    keys = ("entryToAllLowCycles", "entryToAllStepsLowCycles",
            "entryToAllEnablesLowCycles", "entryToAllOutputsSetCycles")
    if (tuple(proof[k] for k in keys) != limits or proof["loop"] != loop
            or proof["restart"] != loop+6 or proof["normalReturn"] != loop+10
            or proof["requiredPrefix"] != [loop-i for i in (34,32,28,26,24,22,18,14,10,6,2)]
            or proof["cutCall"] != loop-18 or proof["machineCutCall"] != loop-10):
        return False

    # classify_graph has checked dominance separately for each reachable
    # context. Require the serial CLI entry as well as both open entries.
    stop = "Commands::emergencyStop()+0x0"
    contexts = mask["terminalHeaterOffContexts"]
    seen = []
    for c in contexts:
        if c["sites"] != [hex(loop), hex(loop+6)]:
            return False
        name = re.sub(r" \[clone \.constprop\.\d+\]", "", c["function"])
        seen.append((name, c["entryI"]))
        rows = [r for r in mask["rows"] if r["function"] == c["function"]
                and r["entryI"] == c["entryI"]]
        if len(rows) != 1:
            return False
        calls = [r for r in rows[0]["maskedCalls"] if r["entryI"] == 0]
        for leaf in ("failHeaterLease()", "cutMachineOutputsForReset()"):
            if sum(r["function"].startswith("(anonymous namespace)::"+leaf) for r in calls) != 1:
                return False
    return sorted(seen) == [(stop, 0), (stop, 1), ("UIDisplay::executeAction(int)+0x0", 1)]


def inventory(board, irq):
    # This gate records the actual unresolved components. The Timer1
    # invocation WCET remains unknown. Never treat admission as a body bound.
    admission, e, lease, base, extra = IRQ[board]
    t = irq[17]
    sizes = Counter(c["states"] for c in t["ownCpuCyclesComponents"])
    if (t["ownCpuBodyCycles"] is not None or t["unresolvedOwnCpuCycles"] != 116
            or sizes != {4:42, 6:11, 13:14, 18:14, 19:33, 800:2}
            or t["acyclicAdmissionMaskedBodyCycles"] != admission):
        return False
    bodies = {21:e, 22:base+sum(extra), 23:77, 25:76, 26:80, 32:lease}
    if set(irq) != {17, *bodies} or not all(
            irq[v]["ownCpuBodyCycles"] == cycles and irq[v]["unresolvedOwnCpuCycles"] == 0
            for v, cycles in bodies.items()):
        return False
    if irq[26]["txEventBodyCycles"] != {"emptyRing":54, "byteDelivered":80}:
        return False
    pwm = irq[22]["eventCostDiagnostic"]
    increments = dict(zip(("heaterFrame","compensation","adcPublication","keyScan"), extra))
    if (pwm["eventSurchargeCycles"] != increments or pwm["baseBodyCycles"] != base
            or pwm["peakBodyCycles"] != bodies[22] or pwm["entryCyclesExcluded"] is not True
            or pwm["releaseProof"] is not False):
        return False
    seen = set()
    for path in pwm["pathClasses"]:
        events = frozenset(path["events"])
        if (events in seen or len(events) != len(path["events"]) or not events <= increments.keys()
                or path["bodyCycles"] != base + sum(increments[k] for k in events)):
            return False
        seen.add(events)
    return len(seen) == 16


def self_test(row, check):
    """Reject stale counts and changes that leave counts unchanged."""
    from copy import deepcopy

    crt = "crtAndSwitchTargets"
    stop = "terminalOffDominance"
    costs = "separateThroughputEvidence"
    original = check(row)
    assert all(original[k] for k in (crt, stop, costs))
    key = int if 17 in row["interrupts"] else str
    def irq(r, n):
        return r["interrupts"][key(n)]
    def contexts(r):
        return r["foregroundMask"]["terminalHeaterOffContexts"]
    def pwm(r):
        return irq(r, 22)["eventCostDiagnostic"]["pathClasses"]

    cases = (
        (crt, lambda r: r.update(sourceOwnershipFingerprint="")),
        (crt, lambda r: r["hashes"].update({"build/Repetier.ino.elf": "0"*64})),
        (crt, lambda r: r["crt"].update(preMainStackBytes=3)),
        (crt, lambda r: r["crt"].update(constructorEntry="0x0")),
        (crt, lambda r: r["verifiedSwitchTableRanges"][0].reverse()),
        (crt, lambda r: r.update(verifiedSwitchTables=16)),
        (stop, lambda r: contexts(r).pop()),
        (stop, lambda r: contexts(r)[0].update(contexts(r)[1])),
        (stop, lambda r: contexts(r)[0]["sites"].reverse()),
        (stop, lambda r: r["foregroundMask"]["terminalHeaterOffProof"]["requiredPrefix"].pop()),
        (stop, lambda r: r["foregroundMask"]["terminalHeaterOffProof"].update(entryToAllLowCycles=1)),
        (costs, lambda r: irq(r, 17).update(ownCpuBodyCycles=1378)),
        (costs, lambda r: irq(r, 17).update(unresolvedOwnCpuCycles=25)),
        (costs, lambda r: irq(r, 17)["ownCpuCyclesComponents"][0].update(states=0)),
        (costs, lambda r: irq(r, 26)["txEventBodyCycles"].update(byteDelivered=68)),
        (costs, lambda r: irq(r, 25).update(unresolvedOwnCpuCycles=1)),
        (costs, lambda r: pwm(r)[1].update(pwm(r)[0])),
        (costs, lambda r: pwm(r)[0].update(bodyCycles=1)),
    )
    for k, mutate in cases:
        damaged = deepcopy(row)
        mutate(damaged)
        assert check(damaged)[k] is False, ("accepted structural mutation", k)
    return len(cases)
