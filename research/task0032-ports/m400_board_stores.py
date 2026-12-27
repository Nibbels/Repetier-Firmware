"""Re-link trusted official #2992 and #2995 objects and compare four boards.

Inputs in order are the 1b16d032 checkout, Arduino #2992 and #2995 ZIPs,
and Arduino AVR GCC 7.3.0 bin directory. Requires Python 3.11+, pyelftools
and networkx 3.4.2. Only a review aid. Does not write any identity or gate.
"""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
from zipfile import ZipFile

from solo_archive import BASE, OLD_ZIP, file_sha, fingerprint, sha
from solo_m400_ownership import CTOR, FIX, ZIPS
from solo_relocation import target, transfer

# Offset of M400's first argument and GCC's constructor suffix before M400.
ENTRY = {"RF1000": (0xC0E, 22671), "RF2000": (0x3D0, 23188),
         "RF2000v2": (0x3D0, 23187), "RF2000-X44": (0x3CE, 22845)}


# Fixed GCC-generated destination names, old -> new. Only the M400
# dispatcher changed these tags. Keep all other text, offsets, opcodes,
# store roles and source-level destination fields in the comparison.
DUAL = {133: 138, 143: 148, 162: 167, 441: 446, 749: 755,
        831: 837, 883: 889, 1205: 1214, 972: 979}
TEMPORARIES = {
    "RF1000": {131: 136, 160: 165, 421: 426, 440: 445, 486: 491,
               533: 538, 887: 893, 1372: 1385, 917: 924},
    "RF2000-X44": {133: 138, 162: 167, 441: 446, 505: 510, 551: 556,
                   865: 871, 918: 924, 1415: 1424, 959: 966},
    "RF2000": DUAL, "RF2000v2": DUAL,
}


def relative(board, current, code, labels, ins):
    ordered = sorted(labels)
    entry, suffix = ENTRY[board]
    timer, = [p for p, n in labels.items() if n == "__vector_17"]
    gate = timer + 0x1E6
    pattern = bytes.fromhex("7894") + bytes(6 if current else 2) + bytes.fromhex(
        "f894 00906e00 01fe 05c0 a99b 03c0 7894 0000 f894")
    assert code[gate:gate+len(pattern)] == pattern
    dispatch, = [p for p, n in labels.items() if n.startswith(
        "GCodeCommands::(anonymous namespace)::dispatchMachine(")]
    ctor, = [p for p, n in labels.items() if n.startswith(CTOR)]
    assert labels[ctor] == CTOR + str(suffix+2*current)
    start = dispatch + entry
    assert code[start:start+8] == bytes.fromhex("70e0 60e0 81e0 90e0")
    assert labels[transfer(code, start+8, call=True)].startswith("Commands::waitForMotion(")
    assert ins[start+12+44*current][1] == "rjmp"
    if current:
        assert code[start+12:start+16] == bytes.fromhex("8823 09f4")
        assert labels[transfer(code, start+44, call=True)] == "recalculateZCompensation()"
        assert labels[transfer(code, start+48, call=True)] == "Printer::needsCMPwait()"
        assert code[start+52:start+56] == bytes.fromhex("8111 e4cf")

    dual = board in ("RF2000", "RF2000v2")
    if dual:
        # The dual-tool dispatchers grew a second word at one exit.
        # Both jump forms lead to the same relative instruction.
        jump = dispatch + 4148 + 44*current
        op = "jmp" if current else "rjmp"
        assert ins[jump][1] == op and target(code, jump, op) == dispatch+130

    def site(pc):
        first = ordered[bisect_right(ordered, pc)-1]
        name = labels[first] if first != ctor else CTOR + str(suffix)
        offset = pc - first
        if current:
            if first == timer and pc >= gate+4:
                assert pc >= gate+8
                offset -= 4
            if first == dispatch and pc >= start+12:
                assert pc >= start+56
                offset -= 44
                if dual and pc > jump:
                    assert pc >= jump+4
                    offset -= 2
        return name, offset, code[pc:pc+ins[pc][0]].hex()

    aliases = TEMPORARIES[board]
    assert len(aliases) == len(set(aliases.values())) == 9
    temporary = list(aliases)[-1]
    expected = Counter({k: 4 for k in aliases})
    expected[temporary] = 2
    expected[441 if dual or board == "RF2000-X44" else 421] = 7
    expected[160 if board == "RF1000" else 162] = 2
    expected[883 if dual else 551 if board == "RF2000-X44" else 533] = 1
    seen = Counter()

    def destination(pc, value, count):
        if ordered[bisect_right(ordered, pc)-1] != dispatch:
            return value

        def rename(match):
            tag, raw = match.groups()
            ident = int(raw)
            if ident not in aliases:
                return match[0]
            assert tag == ("tmp" if ident == temporary else "_")
            if count:
                seen[ident] += 1
            return tag + str(aliases[ident])

        return value if current else re.sub(r"(_|tmp)([0-9]+)\b", rename, value)

    return site, destination, seen, expected


def audit(z, current, board, tools, modules):
    import linked_ownership as owner
    import linked_response as response
    import linked_structure as structure
    report = json.loads(z.read("a73-linked.json"))
    assert report["merge"] == (FIX if current else BASE)
    row = report["boards"][board]
    elf = z.read(board+"/build/Repetier.ino.elf")
    listing = z.read(board+"/disassembly.txt")
    symbols = z.read(board+"/symbols.txt")
    assert row["hashes"]["build/Repetier.ino.elf"] == sha(elf)
    if not current:
        assert structure.IMAGES[board][sha(elf)] == sha(symbols+b"\0"+listing.split(b"\n", 2)[2])
    with tempfile.TemporaryDirectory() as work:
        code, sites = modules["replay"](z, board, tools, Path(work))
    ins, _, labels = modules["decode_linked"](listing.decode(), board, code)
    site, destination, seen, expected = relative(board, current, code, labels, ins)
    roles = owner.indirect(board, code, ins, labels)
    counts, volatile = modules["classify"](sites, ins, roles)
    if not current:
        assert owner.digest(volatile) == modules["VOLATILE"][board]
    direct = Counter()
    for pc, (_, op, arg) in ins.items():
        if pc >= int(row["crt"]["constructorTable"][1], 16) and op in ("sts", "out", "sbi", "cbi"):
            addr = int(arg.split(",")[0], 0) + (0 if op == "sts" else 32)
            if addr < 512:
                direct[site(pc) + (op, addr)] += 1
    irq = {int(k): v for k, v in row["interrupts"].items()}
    writes = response.direct_writes(row["foregroundMask"], irq)
    assert len(writes) == 115 and len(sites) == sum(counts.values())
    lto = Counter(site(pc)+(destination(pc, v[2].lstrip("; ").split(",")[0], True),)
                  for pc, v in sites.items())
    if not current:
        assert seen == expected and sum(seen.values()) == 32, (seen, expected)
    return dict(direct=direct, indirect=Counter(site(pc)+(v,) for pc, v in roles.items()),
                system=Counter(site(pc)+(r, op, tuple(c)) for (pc, r, op), c in writes.items()),
                lto=lto, volatile=Counter(site(pc)+(destination(pc, v, False),) for pc, v in volatile))


def load(root):
    cfg = root / "tools/task0034"
    assert fingerprint(cfg.glob("*.py")) == "51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d"
    sys.path[:0] = [str(cfg), str(cfg.parent / "task0032")]
    modules = runpy.run_path(str(cfg / "review-lto-stores.py"))
    modules["decode_linked"] = runpy.run_path(str(cfg / "foreground-stack-depth.py"))["decode_linked"]
    return modules


def main(root, old, new, tools):
    assert (file_sha(old), file_sha(new)) == (OLD_ZIP, ZIPS[1])
    modules = load(root)
    with ZipFile(old) as a, ZipFile(new) as b:
        for board in ENTRY:
            before = audit(a, False, board, tools.resolve(), modules)
            after = audit(b, True, board, tools.resolve(), modules)
            for key, sites in before.items():
                assert sites == after[key], (board, key)
            print(board, {key: sum(v.values()) for key, v in before.items()}, flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("Supply 1b16d032 checkout, #2992 ZIP, #2995 ZIP and AVR tools with assertions enabled")
    main(*map(Path, sys.argv[1:]))
