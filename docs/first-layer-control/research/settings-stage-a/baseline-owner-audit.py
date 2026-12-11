#!/usr/bin/env python3
"""Read-only baseline owner/resource evidence for the Stage A review.

Usage: baseline-owner-audit.py canonical.zip native.zip previous-canonical.zip
Audits exact #2676/#1112 and #2670 evidence. Direct static instruction
references only: not a pointer-alias proof, candidate link or timing bound.
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

HEAD = "e84973289075cc4321ddc7c4859a4f3f46dd7ce6"
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
EXPECTED = (
    "5f15be27a79c36a018724458c6fa3e576682039c198a1747e3993028bfea3b37",
    "61326171acd860c15871ffb3bc7a8d045d11693dfcaffb2139141058dce8116f",
    "a49fe63cd2f4f6e79a193cfa56f1cdc5d1cfdc7086ac89bf2230ea3bf84fdcb6",
)
LOGS = {
    "host/task0043-cmp-selection.txt": "452cd632c43ac741fcaf82ee061de3a1434cfa3120ba9e42087fc7c239690d45",
    "host/task0043-m3909-selection.txt": "a99aafb1e57247cda0abfe0b6a2bc8ce8439166cb9610e4df84c9b25feb987bc",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def audit_board(z, board):
    symbols = z.read(board + "/symbols.txt").decode().splitlines()
    obj, = [l.split() for l in symbols if l.endswith(" D Printer::senseOffsetControl")]
    act, = [l for l in symbols if " T SenseOffsetControl::activateStoredLimits()" in l]
    addr = int(obj[0], 16) & 0xFFFF
    size = int(obj[1], 16)
    activation = act.split(" T ")[1]
    assert size == 21 and int(act.split()[1], 16) == 96
    body = {}
    labels = {}
    fn = None
    for line in z.read(board + "/disassembly.txt").decode().splitlines():
        label = re.match(r"^([0-9a-f]+) <(.*)>:$", line)
        if label:
            fn = label[2]
            labels[int(label[1], 16)] = fn
            body[fn] = []
        ins = re.match(r"^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2}\s+)+([a-z][a-z0-9]*)\s*(.*)$", line)
        if ins and fn is not None:
            body[fn].append((int(ins[1], 16), ins[2], ins[3]))
    # Resolve absolute addresses first, including assembler aliases such
    # as __EEPROM_REGION_LENGTH__ at 0x10000 inside executable code.
    instruction_owner = {pc: fn for fn, instructions in body.items() for pc, op, args in instructions}
    edges = collections.defaultdict(set)
    calls = collections.defaultdict(list)
    unresolved = collections.defaultdict(list)
    indirect = collections.defaultdict(list)
    stores = collections.defaultdict(list)
    for fn, instructions in body.items():
        for pc, op, args in instructions:
            if op in ("call", "rcall", "jmp", "rjmp") or op.startswith("br"):
                # objdump's absolute target comment is authoritative; target
                # addresses inside this same symbol are intra-function edges.
                m = re.search(r";\s*(?:0x)?([0-9a-f]+)\s+<(.+)>\s*$", args)
                if m:
                    dest = int(m[1], 16)
                    named = re.sub(r"\+0x[0-9a-f]+$", "", m[2])
                    target = instruction_owner.get(dest, labels.get(dest, named if named in body else None))
                    if target is None:
                        unresolved[fn].append([hex(pc), op, args])
                    elif target != fn:
                        edges[fn].add(target)
                        calls[target].append([fn, hex(pc), op])
                elif op in ("call", "rcall", "jmp", "rjmp"):
                    unresolved[fn].append([hex(pc), op, args])
            if op in ("ijmp", "eijmp", "icall", "eicall"):
                indirect[fn].append([hex(pc), op])
            if op == "sts":
                m = re.match(r"0x([0-9a-fA-F]+),", args)
                if m and addr <= int(m[1], 16) < addr + size:
                    stores[fn].append([hex(pc), int(m[1], 16) - addr])
    roots = sorted(fn for fn in body if re.fullmatch(r"__vector_\d+", fn))
    visited = set(roots)
    pending = collections.deque(roots)
    parent = {fn: None for fn in roots}
    while pending:
        fn = pending.popleft()
        for target in sorted(edges[fn]):
            if target not in visited:
                visited.add(target)
                parent[target] = fn
                pending.append(target)

    def path(fn):
        chain = [fn]
        while parent[chain[-1]] is not None:
            chain.append(parent[chain[-1]])
        return list(reversed(chain))

    reached_stores = {fn: {"path": path(fn), "stores": stores[fn]} for fn in sorted(visited) if stores[fn]}
    reached_indirect = {fn: indirect[fn] for fn in sorted(visited) if indirect[fn]}
    reached_unresolved = {fn: unresolved[fn] for fn in sorted(visited) if unresolved[fn]}
    assert set(reached_stores) == {activation}, reached_stores
    assert len(stores[activation]) == 4
    assert set(offset for pc, offset in stores[activation]) == {0, 1, 2, 3}
    assert set(c[0] for c in calls[activation]) == {"StepExecutor::performQueueMove()", "Printer::admitPrintMotion()"}
    assert len(calls[activation]) == 2
    assert not reached_indirect, reached_indirect
    assert not reached_unresolved, reached_unresolved
    return {
        "controllerBytes": size,
        "controllerAddress": hex(addr),
        "activationBytes": int(act.split()[1], 16),
        "activationCallSites": sorted(calls[activation]),
        "distinctVectorLabels": roots,
        "reachableSymbols": len(visited),
        "directStoreSitesBySymbol": {fn: len(stores[fn]) for fn in sorted(stores) if stores[fn]},
        "reachableControllerStores": reached_stores,
        "reachableIndirectTransfers": reached_indirect,
        "reachableUnresolvedTransfers": reached_unresolved,
    }


def main():
    files = [Path(p) for p in sys.argv[1:]]
    assert len(files) == len(EXPECTED)
    assert tuple(digest(p.read_bytes()) for p in files) == EXPECTED
    with zipfile.ZipFile(files[0]) as z, zipfile.ZipFile(files[1]) as n, zipfile.ZipFile(files[2]) as previous:
        assert z.testzip() is None and n.testzip() is None
        canonical, native, old = (json.loads(a.read("summary.json")) for a in (z, n, previous))
        assert canonical["sha"] == native["sha"] == HEAD
        assert not canonical["failures"] and not native["failures"]
        pair = json.loads(n.read("build-comparison.json"))
        assert pair["testedMerge"] == HEAD and pair["arduinoSha256"] == EXPECTED[0]
        assert set(pair["boards"]) == set(BOARDS)
        assert all(v["allDifferencesResolved"] for v in pair["boards"].values())
        logs = lambda a: {x for x in a.namelist() if x.startswith("host/task0043-") and x.endswith(".txt")}
        common = logs(previous)
        assert len(common) == 23 and common <= logs(z)
        assert logs(z) - common == set(LOGS)
        assert all(z.read(x) == previous.read(x) for x in common)
        assert all(digest(z.read(x)) == d for x, d in LOGS.items())
        result = {"testedMerge": HEAD, "archiveSha256": EXPECTED, "members": [len(z.namelist()), len(n.namelist())],
                  "pairSha256": digest(n.read("build-comparison.json")), "pairInputNativeSha256": pair["nativeSha256"],
                  "commonUnchangedTask0043Logs": len(common), "newExactLogs": LOGS, "boards": {}}
        for b in BOARDS:
            a = audit_board(z, b)
            before, after = old["targets"][b], canonical["targets"][b]
            a["flashBytes"] = after["flash_bytes"]
            a["globalSramBytes"] = after["global_sram_bytes"]
            a["flashDeltaFrom2670"] = a["flashBytes"] - before["flash_bytes"]
            a["globalSramDeltaFrom2670"] = a["globalSramBytes"] - before["global_sram_bytes"]
            a["recoveryPaddingBytes"] = after["recovery_verification"]["padding_bytes"]
            result["boards"][b] = a
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
