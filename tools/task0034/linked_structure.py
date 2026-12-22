"""Reviewed structural checks for the four canonical Task0032 images.

Only the CRT/dispatch, terminal dominance and separate IRQ inventory have
been rechecked here. No MMIO ownership, response, stack, service or release
decision. The linked verifiers must still run before this comparison.
"""
from collections import Counter
import hashlib
import re


# Canonical #2979 and #2983. Bind each complete ELF to its own
# SHA-256 of symbols + NUL + objdump body. They differ in one M115
# build-date byte. No date wildcard and no ownership certificate.
IMAGES = {
    "RF1000": {
        "b3a6f722c56393aab150f5f86dc6acc79b8a36f6a64266583cb4c62c3b82b6fc":
            "beb1856d8fb2969a71647f7f99e663b5f086c544ee014625315c1c87cae12f35",
        "f4140a2ce4210710fdfba53245b199c81b8c282415e0eb9f2e3672a8a9703885":
            "99418cfa8e66fc3a8aaae1ec021a1913f1c28ec839d70e75fabde544e5f7b26b",
    },
    "RF2000": {
        "4056ebe7c86802a188664bdcd51e4a5499d2bd12c8ecb3656cc51e8dd6e96733":
            "f044b892838e6a8e53f12877adc07ffabf2423938fff1387fe610bb573659f37",
        "ec06cb505f387b61ad54e8d246dfff852e3fe35625116406be625b5a28d42d1a":
            "95e67d4b78826548b83ceef141bacc58e57fdd36bb5da10c0d6a1e3b5fde0761",
    },
    "RF2000v2": {
        "5c36d3838cc6bc8434108440e5c4d06cbeff8fe67118098efd8c8b35b66ba0bf":
            "9a5a7cb4d0d94225b8adb7bcaff7091342a61213ea71b754af7af8953dc0a0a4",
        "8eafad55a0311f138986beb4bff33c7ad6891ef3f1dfd361041567d5eab2823e":
            "933acd8455ef091a61b0ec30feb0ef67ba73eed553499be161806e5127ad95d4",
    },
    "RF2000-X44": {
        "ca51812726ee0641120e210bc2fcceca4b2556d072d6f3902e5f49b2ed805212":
            "eb1bd1817c1287854933f9c4f447a0f4790f2db0ea37890a44b5888e75bb2fc8",
        "f8135f8ca24b35e1bb44a1a24c4e51d7b8e78b29fab64e671012a12bddab5603":
            "a54fd473c18ff8aadc0d9ddb9afec0ce75b25068307cbca5ab764cefa5dcb2d4",
    },
}
SOURCE = "0905946af65a879cdb98fd394399d667670db1ea6bfb2f6501741209e356e44b"
# Startup table, trampoline, constructor, instruction count, first terminal
# endpoint, cycles from entry until heaters, STEP, enables and all outputs.
START_STOP = {
    "RF1000": (0x4e7c, 0x26e, 0x3ab94, 236, 0x6c78, (29, 66, 79, 83)),
    "RF2000": (0x52fc, 0x25e, 0x3c6a4, 234, 0x712e, (31, 67, 82, 108)),
    "RF2000v2": (0x52de, 0x1f2, 0x3c67c, 234, 0x710e, (31, 67, 82, 108)),
    "RF2000-X44": (0x50a8, 0x1ee, 0x3b29e, 234, 0x6e94, (24, 56, 69, 95)),
}
# Timer1 admission, COMPA body, lease handler, PWM base and event costs.
DUAL = (1378, 273, 110, 385, (207, 73, 865, 246))
IRQ = {
    "RF1000": (1383, 255, 106, 365, (175, 73, 630, 246)),
    "RF2000": DUAL, "RF2000v2": DUAL,
    "RF2000-X44": (1378, 252, 101, 387, (167, 73, 712, 246)),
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
