"""Reconcile Solo #2994 and #2995 in code space and verify the M400 loop.

Python 3.11+, pyelftools and networkx 3.4.2. Pass the original 1b16d032
source tree and both complete, unmodified Arduino ZIPs in run order.
No execution-time or release decision. Assumes the same valid-object, AVR
ABI, EIND=0, table index and register restoration premises as solo_relocation.
"""
from bisect import bisect_right
from collections import Counter
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from elftools.elf.elffile import ELFFile
from solo_archive import BOARD, TEST, file_sha, fingerprint, sha, sources
from solo_relocation import (FIRST, PAD, TRAMP, VECTORS, Image, address, layout,
                             pointers, stores, target, transfer, word)
from solo_start_stop import check_hex

FIX = "1b16d0320fe91624862b47eaf07987b5c74c0f00"
ZIPS = ("3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4",
        "c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61")
DISPATCH = "GCodeCommands::(anonymous namespace)::dispatchMachine(GCode*) [clone .lto_priv.1170]"
CTOR = "global constructors keyed to 65535_0_AvrClock.cpp.o."


def image(z, revision, decode):
    prefix = BOARD + "/"
    report = json.loads(z.read("a73-linked.json"))
    summary = json.loads(z.read("summary.json"))
    assert report["merge"] == summary["sha"] == revision and not summary["failures"]
    row = report["boards"][BOARD]
    binary = z.read(prefix + "build/Repetier.ino.elf")
    assert sha(binary) == row["hashes"]["build/Repetier.ino.elf"] == summary["targets"][BOARD]["elf_sha256"]
    elf = ELFFile(BytesIO(binary))
    code = elf.get_section_by_name(".text").data()
    data = elf.get_section_by_name(".data").data()
    check_hex(z.read(prefix + "build/Repetier.ino.hex"), code + data)
    sram = sorted(l for l in z.read(prefix + "symbols.txt").decode().splitlines() if l.startswith("0080"))
    ins, tables, labels = decode(z.read(prefix + "disassembly.txt").decode(), BOARD, code)
    names = {name: p for p, name in labels.items() if p >= FIRST}
    assert len(names) == sum(p >= FIRST for p in labels) == 731
    return Image(code, data, sram, ins, tables, labels, names, row,
                 {int(k): v for k, v in row["interrupts"].items()})


def match(a, b):
    # The old unconditional return jump follows the new loop. Keep it
    # mapped to that same exit. No other old instruction is omitted.
    assert a.names.keys() - b.names.keys() == {CTOR + "22845"}
    assert b.names.keys() - a.names.keys() == {CTOR + "22847"}
    first = sorted(a.names.values())
    old = layout(a)
    new = layout(b)
    result = {}
    for p in old:
        if p in PAD:
            result[p] = p
            continue
        start = first[bisect_right(first, p)-1]
        name = a.labels[start]
        if name == CTOR + "22845":
            name = CTOR + "22847"
        shift = 44 if name == DISPATCH and p >= start+986 else 0
        result[p] = b.names[name] + p-start + shift
    # GCC swapped two M104 P-bit blocks and exchanged taken/fallthrough
    # jump slots in each. Map the OR and branch by predicate and each JMP
    # by its original destination. Check both flag values in compare().
    for old_pc, new_pc in ((0x7E6A, 0xD0BA), (0x7E76, 0xD0AE)):
        for off, dst in ((0, 0), (2, 2), (4, 8), (8, 4)):
            result[old_pc+off] = new_pc+dst
    lo = b.names[DISPATCH] + 986
    inserted = {p for p in new if lo <= p < lo+44}
    assert len(inserted) == 17 and len(result) + len(inserted) == len(new)
    assert set(result.values()) == new - inserted
    return result


def endpoint(img):
    code = img.code
    d = img.names[DISPATCH]
    start = d + 974
    end = d + 130
    assert code[start-12:start-2] == bytes.fromhex("20e9 e216 21e0 f206 09f0")
    assert code[start:start+8] == bytes.fromhex("70e0 60e0 81e0 90e0")
    assert code[start+12:start+16] == bytes.fromhex("8823 09f4")
    # zMotion + 42 and printJob + 5, followed by the commandsBlocked test.
    assert code[start+18:start+26] == bytes.fromhex("8091 8804 8823 09f4")
    assert code[start+28:start+34] == bytes.fromhex("8091 a20a 8111")
    assert code[start+40:start+42] == code[start+52:start+54] == bytes.fromhex("8111")
    for off in (-2, 16, 26, 34, 42, 56):
        assert target(code, start+off, "rjmp") == end
    assert target(code, start+54, "rjmp") == start
    for off, name in ((8, "Commands::waitForMotion(Commands::MotionWait, Commands::PauseWait)"),
                      (36, "PrintJob::commandsBlocked() const [clone .constprop.640]"),
                      (44, "recalculateZCompensation()"), (48, "Printer::needsCMPwait()")):
        assert transfer(code, start+off, call=True) == img.names[name]
    return start


def compare(a, b, pairs):
    assert a.data == b.data and len(a.data) == 680 and a.sram == b.sram and len(a.sram) == 202
    assert a.code[VECTORS.stop:TRAMP.start] == b.code[VECTORS.stop:TRAMP.start]
    assert a.code[TRAMP.stop:FIRST-2] == b.code[TRAMP.stop:FIRST-2]
    for img in (a, b):
        assert img.code[PAD.start:PAD.stop] == bytes(len(PAD))
        assert address(img.code, 0x50D4, [(0xE000, r) for r in (30, 31, 16)]) == len(img.code)
    start = endpoint(b)
    old, tabs = pointers(a)
    new, tabs2 = pointers(b)
    assert [pairs[t] for t in old] == new
    assert {pairs[p]: [pairs[t] for t in vs] for p, vs in tabs.items()} == tabs2
    entries = set(old).union(*tabs.values())
    encoded = set(range(0x50D4, 0x50DA, 2))
    for p in tabs:
        encoded.update(range(p-6, p, 2))
    changed = Counter()
    control = Counter()
    for p, q in pairs.items():
        w, op, _ = a.ins[p]
        if p in (0x7E6C, 0x7E78):
            assert a.code[p-2:p] == b.code[q-2:q] == bytes.fromhex("ef28")
            assert {word(a.code,p), word(b.code,q)} == {0xF011, 0xF411}
            for zero in (False, True):
                old_taken = zero == (word(a.code,p) == 0xF011)
                new_taken = zero == (word(b.code,q) == 0xF011)
                assert pairs[p+(6 if old_taken else 2)] == q+(6 if new_taken else 2)
            entries.add(p+6)
            control["inverted"] += 1
            continue
        assert b.ins[q][:2] == (w, op)
        dest = target(a.code, p, op)
        if dest is not None:
            assert (dest in pairs and dest not in PAD) or (op == "jmp" and dest == 0)
            assert target(b.code, q, op) == (pairs[dest] if dest else 0), (hex(p), hex(q), hex(dest))
            entries.add(dest)
            control["direct"] += 1
        if op not in ("jmp", "rjmp", "ret", "reti", "eijmp") and p not in PAD:
            assert pairs[p+w] == q+w+(44 if q == start+8 else 0)
            control["next"] += 1
        if a.code[p:p+w] != b.code[q:q+w]:
            assert p in encoded or op in ("call", "jmp", "rjmp"), (hex(p), op)
            changed[op] += 1
    old_exit = a.names[DISPATCH] + 986
    assert old_exit not in entries and target(a.code, old_exit, "rjmp") == a.names[DISPATCH]+130
    new_entries = {pairs[t] if t else 0 for t in entries}
    new_entries.update((0xD0B6, 0xD0C2))
    for pc in range(start+12, start+56, 2):
        if pc in b.ins:
            dest = target(b.code, pc, b.ins[pc][1])
            if dest is not None:
                new_entries.add(dest)
    return entries, new_entries, control, changed


def controls(a, b, pairs):
    start = endpoint(b)
    cases = [start-12, start, start+10, start+14, start+20, start+30,
             start+38, start+42, start+46, start+50, start+52, start+54, start+56]
    for pc in cases + [0xD0B1, 0xD0B6+2, 0x50D4, 0x1183]:
        code = bytearray(b.code)
        code[pc] ^= 4 if pc == 0xD0B1 else 1
        damaged = replace(b, code=bytes(code))
        try:
            if pc in cases:
                endpoint(damaged)
            else:
                compare(a, damaged, pairs)
        except AssertionError:
            continue
        raise AssertionError(("undetected change", hex(pc)))
    return len(cases)+4


def main(checkout, old, new):
    cfg = checkout / "tools/task0034"
    assert fingerprint(cfg.glob("*.py")) == "51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d"
    sys.path[:0] = [str(cfg), str(cfg.parent / "task0032")]
    decode = runpy.run_path(str(cfg / "foreground-stack-depth.py"))["decode_linked"]
    assert (file_sha(old), file_sha(new)) == ZIPS
    with ZipFile(old) as left, ZipFile(new) as right:
        before, after = sources(left), sources(right)
        assert before.keys() == after.keys()
        assert {k for k in before if before[k] != after[k]} == {"GCodeMotion.cpp"}
        body = right.read(BOARD + "/build/sketch/GCodeMotion.cpp").split(b"\n", 1)[1]
        assert body == (checkout / "Repetier/GCodeMotion.cpp").read_bytes()
        a, b = image(left, TEST, decode), image(right, FIX, decode)
    pairs = match(a, b)
    old_entries, new_entries, counts, changed = compare(a, b, pairs)
    direct, ptr, system, literal = stores(a, old_entries)
    direct2, ptr2, system2, literal2 = stores(b, new_entries)
    assert {pairs[p]: v for p, v in direct.items()} == direct2
    assert {pairs[p]: v for p, v in ptr.items()} == ptr2
    assert {(pairs[p], r, op): v for (p, r, op), v in system.items()} == system2
    assert literal == literal2
    print(BOARD, "matched", len(pairs), "inserted", 17, "start", hex(endpoint(b)))
    print("control", dict(counts), "changed encodings excluding inverted conditions", dict(changed))
    print("direct", len(direct), "indirect", len(ptr), "system", len(system), "literal", sum(literal.values()))
    print("rejected", controls(a, b, pairs), "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply 1b16d032 checkout, #2994 ZIP, #2995 ZIP with assertions enabled")
    main(*map(Path, sys.argv[1:]))
