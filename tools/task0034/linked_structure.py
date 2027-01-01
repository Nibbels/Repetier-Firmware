"""Reviewed structural checks for the four canonical Task0032 images.

Only the CRT/dispatch, terminal dominance and separate IRQ inventory have
been rechecked here. No MMIO ownership, response, stack, service or release
decision. The linked verifiers must still run before this comparison.
"""
from collections import Counter
from typing import NamedTuple
import hashlib
import re


# RF2000 single shares one program for X19 On and X44 Auto. Pin each
# complete ELF and the SHA-256 of symbols + NUL + objdump body.
# Second set: only the Com::tFirmware date changed, 27 to 28 Dec 2026.
IMAGES = {
    "RF1000": {
        "1f517337bd29e84bdcb9ce4a3c8cfa9cccc9356d6814f09d59e8edd7931705cd":
            "4c61132f63b4f48a7505a64104c6828e662bf51b610278d6956bb0bd4cab1d2b",
        "5808a750f995dca0929bcd65f9dd2a5610ae2ad1622feac2e5f3e936ae6b5b4c":
            "cf84697c7e223c73e78734759b3418c62d3511ad5a6f2d696499887f560a7cb1",
    },
    "RF2000": {
        "3123ecf806cdbf5c6763fd22625ab93a62a57daa22872d2d9856668b93420fd9":
            "6d3f8d1b88670b03196a83e0184e190cb41b3b82d77ced5fb1d46f29bf2120ab",
        "62a40948119f4f569beda8e64088ddf0b51c7de20d689fa2317c5a9ea8edc8ca":
            "8c07ba225871eddca77acde4b5ba81115f6b6b091ca2eeaf13c022e2d0a320ac",
    },
    "RF2000v2": {
        "40d5ee6571ec628191226c01d5c2cfdbf49b941397369a07943a5da8e3309f83":
            "21a96ba034da0646ac2a9ca9fada0ffa2fb2780852278f4af7887483619a3191",
        "626b71d0a00823f4cf0013386b5278252abb73074ac79275cd3fdf680b837ac5":
            "20403ed62d869376057b302df9d737f8d10882c1a93270bb2771172c4d7e6dda",
    },
    "RF2000-X44": {
        "f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b":
            "ca5b75c4c5d1d3c5268acb5456c5d6f7aa7d851207855542c38bca8d9b03be44",
        "1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09":
            "15c92142357ec01df2229b1f2e3fe744f41993c4bced97773d4e621bbb906b74",
    },
}
SOURCE = "49d77b757a168e9b7322620cbace6a3dfa73d3a021ff4231a0c810f28648bb99"

# The deposition-only ECMP and retained layer pair change SRAM and LTO
# placement. Keep each complete review separate from the earlier links.
class CrossingImage(NamedTuple):
    elf: str
    listing: str
    entry: int
    constructor: int
    loop: int
    flash: int
    static: int
    stack_states: int
    publication_start: int
    direct: str
    ownership: str
    volatile: str


CROSSING_SOURCE = 'cf133a872e42e0835fd11c00812f45df0dc2e2eb7baccd226692357a927f92b7'
CROSSING = {
    'RF1000': CrossingImage(
        'dd7de73bee72e08068d389f79be9a85f50618dc7fb09c881231c105c356b1b07',
        'd109ec8064f5bb9913a6e53cb7b0aa50d3c34d1089ac8625dc26eb06eefa96f3',
        0x112, 0x3ade8, 0x6eba, 246714, 5600, 8697, 0x23c36,
        '1debba51ba433aa7cdc77e93559a9f69c51936f3b68091072843bc7e1006ee32',
        '03cf466c3577adcd4b2242b12a78770e4a7f931d9d9a73b2c208b6a36a8bc4b8',
        'a73279122dd916fed2c2a013a68aef955fa92ca6d238a13240b5eaa076cf3124'),
    'RF2000': CrossingImage(
        'ae3bcf6cd8ef335955499637e816d8747955397bc3b91779454328899d6eb1c0',
        'cc98218ea811f1cd22a0c2e8bf6dc3d8e8afa32515e1f69159a7a1e734606e04',
        0x27a, 0x3c8d2, 0x7364, 253694, 5738, 8851, 0x27a28,
        'cc8ef7d659b71e931e7d1b2bdd2bb35359a5e6a1540dccd4f753b202e172a679',
        '44cb8841bf7a3820f206e447fe055dc57efad7e65495682101b3ef9ca412fd8b',
        'd7e4e652c9e1623ff57a23b6c215120012abb0a771ee48fce9afee23841cd349'),
    'RF2000v2': CrossingImage(
        'c11d0f2c28fd47cde879689353e36dc77bd42af09a2abb1cd6be172918d924c2',
        'ea01d36e6160471d240cc513086ae3e3df17225b520dd3523840a6772263f57a',
        0x3b6, 0x3c8aa, 0x7344, 253654, 5758, 8851, 0x10182,
        '2583abcab657c5fcf8d5ea006b4884a27e8f71cc1b7d00140c0f621312de40e7',
        '6e47fd0532bcf8b65eaffa2b835217e993877cd657b795b402e0d4c82ebb7b23',
        'cac6090e771fa90722d3afbfffb2dfb7566b370bdd6b2a1d85153f51ef2138c0'),
    'RF2000-X44': CrossingImage(
        'b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb',
        '9a15d035fbcf841113adb7a36de201ab7cdd690494d3d62ec55696a8f1bea60e',
        0xbb48, 0xbb48, 0xe818, 248392, 5602, 8788, 0x2bcc0,
        '8ed51e1ceeb91f7fe1f8697e2a80b4e26832da3249c107bdbb2bc0d456964bc3',
        '55da67dc3e9a66f85dea37f8b3fc2e6bec8d07907009e73e19255430c9ca9a61',
        '25d6f27e21f5bda9f87deec6c23fc9ed3806d0e5c5e23373ba211ce4b2040966'),
}

for _board, _entry in CROSSING.items():
    IMAGES[_board][_entry.elf] = _entry.listing


def crossing(board, row):
    image = CROSSING.get(board)
    if image and row and row["hashes"]["build/Repetier.ino.elf"] == image.elf:
        return image
    return None


# Earlier constructor tables use a low-flash trampoline. The new X44
# constructor already lies in the range of the two-byte word address.
START_STOP = {
    'RF1000': (0x4e78, 0x39a, 0x3ac60, 236, 0x6eba, (29, 66, 79, 83)),
    'RF2000': (0x52e2, 0x332, 0x3c758, 234, 0x21c42, (31, 67, 82, 108)),
    'RF2000v2': (0x52c4, 0x346, 0x3c730, 234, 0x7344, (31, 67, 82, 108)),
    'RF2000-X44': (0x5092, 0x39e, 0x3b2ec, 234, 0x70c4, (24, 56, 69, 95)),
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
            and row["sourceOwnershipFingerprint"] == (CROSSING_SOURCE if crossing(board, row) else SOURCE))


def startup(board, row):
    start, trampoline, ctor, count, _, _ = START_STOP[board]
    image = crossing(board, row)
    if image:
        trampoline, ctor = image.entry, image.constructor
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


def terminal(board, mask, row=None):
    *_, loop, limits = START_STOP[board]
    image = crossing(board, row)
    if image:
        loop = image.loop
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
        (crt, lambda r: r.update(sourceOwnershipFingerprint=(
            SOURCE if r["sourceOwnershipFingerprint"] == CROSSING_SOURCE else CROSSING_SOURCE))),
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
