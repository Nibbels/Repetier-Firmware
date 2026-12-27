"""Read-only RF2000-X44 comparison of #2992 and #2994. Python 3.11+, pyelftools, networkx.

    python3 -B solo_relocation.py /path/to/92c853c8 ci-2994.zip ci-2992.zip

Resolve all code moves in the two pinned images. Compare direct control
flow, IRQ vectors, table dispatch, pointer constants and MMIO writers.
This is comparative review material only, never a release decision. Assume
valid objects and stack, AVR ABI, transparent interrupt register restores,
EIND=0 and the existing bounds proofs for dispatch. No proof of runtime values,
temporal equivalence, arbitrary dynamic control flow or interrupt order.
"""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, replace
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from solo_archive import BOARD, BASE, TEST, INPUTS, fingerprint, sources
from solo_start_stop import load, word, transfer

FIRST = 0x5094  # instruction following the constructor table
PAD = range(0x1FF00, 0x20000)  # fixed recovery boundary
TRAMP = range(0x102, 0x3C6, 4)
VECTORS = range(0, 0xE4, 4)
TIMER = "__vector_17"
OFF = 0x1E6
SKIP = {"sbic", "sbis", "sbrc", "sbrs", "cpse"}


@dataclass
class Image:
    code: bytes
    data: bytes
    sram: list
    ins: dict
    tables: dict
    labels: dict
    names: dict
    row: dict
    irq: dict

    @property
    def gate(self):
        return self.names[TIMER] + OFF


def bind(source, new, old):
    cfg = source / "tools/task0034"
    assert fingerprint(cfg.glob("*.py")) == INPUTS[TEST][0]
    root = source / "Repetier"
    files = [p for p in root.iterdir() if p.suffix in (".cpp", ".c", ".ino", ".h", ".hpp", ".S")]
    assert len(files) == 200 and fingerprint(files) == INPUTS[TEST][3]
    sys.path[:0] = [str(cfg), str(cfg.parent / "task0032")]
    decode = runpy.run_path(str(cfg / "foreground-stack-depth.py"))["decode_linked"]
    # load() pins both complete ZIPs and the ELF hashes, verifies HEX == .text + .data.
    a, b = read(old, 0, decode), read(new, 1, decode)
    prefix = BOARD + "/build/sketch/"
    with ZipFile(old) as left, ZipFile(new) as right:
        before, after = sources(left), sources(right)
        assert before.keys() == after.keys()
        assert [k for k in before if before[k] != after[k]] == ["HAL.cpp"]
        for p in files:
            head = b'#line 1 "/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/'
            body = head + p.name.encode() + b'"\n' + p.read_bytes()
            suffix = ""
            if p.suffix == ".ino":
                body = b"#include <Arduino.h>\n" + body + b"\n"
                suffix = ".cpp"
            assert right.read(prefix + p.name + suffix) == body, p

        def hal(z):
            return [
                line
                for line in z.read(prefix + "HAL.cpp").splitlines()
                if line.strip() and not line.lstrip().startswith(b"//")
            ]

        one = rb'asm volatile("sei\n\tnop\n\tcli" ::: "memory");'
        three = one.replace(rb"\tnop\n", rb"\tnop\n" * 3)
        lines = hal(left)
        assert sum(one in line for line in lines) == 1
        assert [line.replace(one, three) for line in lines] == hal(right)
    return a, b


def read(path, index, decode):
    import linked_ownership
    import linked_structure

    code, data, symbols, row = load(path, index)
    irq = {int(k): v for k, v in row["interrupts"].items()}
    with ZipFile(path) as z:
        report = json.loads(z.read("a73-linked.json"))
        summary = json.loads(z.read("summary.json"))
        assert report["merge"] == summary["sha"] == (BASE, TEST)[index]
        target = summary["targets"][BOARD]
        elf = z.read(BOARD + "/build/Repetier.ino.elf")
        listing = z.read(BOARD + "/disassembly.txt").decode()
        checks = report["p0SoftwareGate"]["boardChecks"][BOARD]
        baseline = index == 0
        assert linked_structure.matches(BOARD, row, target, elf) == baseline
        assert linked_ownership.accepted(BOARD, row, irq) == baseline
        assert checks["exactReviewedSourceElfMmio"] is report["releaseProof"] is baseline
        assert len(checks) == 11 and sum(checks.values()) == (11, 4)[index]
    ins, tables, labels = decode(listing, BOARD, code)
    assert labels[FIRST] == "__ctors_end" and labels[FIRST - 2] == "__ctors_start"
    names = {name: p for p, name in labels.items() if p >= FIRST}
    assert len(names) == sum(p >= FIRST for p in labels) == 731
    sram = sorted(line for line in symbols.splitlines() if line.startswith("0080"))
    return Image(code, data, sram, ins, tables, labels, names, row, irq)


def width(w):
    # Two-word CALL, JMP, LDS and STS in the ATmega2560 instruction set.
    return 4 if w & 0xFE0E in (0x940C, 0x940E) or w & 0xFE0F in (0x9000, 0x9200) else 2


def literal(w):
    return (w & 15) | ((w >> 4) & 240)


def address(code, pc, pattern):
    v = 0
    for i, (op, r) in enumerate(pattern):
        w = word(code, pc + 2 * i)
        assert w & 0xF0F0 == op | (r - 16) << 4
        v |= literal(w) << (8 * i)
    return v


def layout(image):
    code = image.code
    assert code[PAD.start : PAD.stop] == bytes(len(PAD))
    pcs = set()
    p = FIRST
    while p < len(code):
        w = width(word(code, p))
        assert w == image.ins[p][0]
        pcs.add(p)
        p += w + 2 * len(image.tables.get(p, ()))
    assert p == len(code) and pcs == {k for k in image.ins if k >= FIRST}
    assert set(image.names.values()) <= pcs
    assert len(image.tables) == 13 and sum(map(len, image.tables.values())) == 269
    ranges = sorted([k + 4, k + 4 + 2 * len(v)] for k, v in image.tables.items())
    assert ranges == image.row["verifiedSwitchTableRanges"]
    return pcs


def constant_regions(a, b):
    assert a.sram == b.sram and len(a.sram) == 202
    assert a.data == b.data and len(b.data) == 680
    assert a.code[VECTORS.stop : TRAMP.start] == b.code[VECTORS.stop : TRAMP.start]
    for img, day, n in ((a, b"26", 1), (b, b"27", 3)):
        # Only computed call and jump. The constructor and switch tables
        # share the same ELPM helper, with word addresses and EIND = 0.
        assert img.code[0x21BF4:0x21BFA] == bytes.fromhex("f0e0 e0e0 1995")
        helper = img.names["__tablejump2__"]
        assert img.code[helper : helper + 16] == bytes.fromhex("ee0f ff1f 881f 8bbf 0790 f691 e02d 1994")
        assert img.code[0x1183:0x1199] == b"COMPILED:Dec " + day + b" 2026 F"
        expected = bytes.fromhex("7894") + bytes(2 * n) + bytes.fromhex("f894")
        assert img.code[img.gate : img.gate + len(expected)] == expected
        # CRT builds the byte address of initial SRAM data immediately after .text.
        assert address(img.code, 0x50D4, [(0xE000, r) for r in (30, 31, 16)]) == len(img.code)
    assert a.code[TRAMP.stop : 0x1191] == b.code[TRAMP.stop : 0x1191]
    assert a.code[0x1192 : FIRST - 2] == b.code[0x1192 : FIRST - 2]


def correspondence(a, b):
    assert a.names.keys() == b.names.keys()
    first = sorted(a.names.values())
    result = {}
    for p in layout(a):
        if p in PAD:
            result[p] = p
            continue
        start = first[bisect_right(first, p) - 1]
        name = a.labels[start]
        extra = 4 if name == TIMER and p >= a.gate + 4 else 0
        result[p] = b.names[name] + p - start + extra
    after = layout(b)
    assert len(result) + 2 == len(after)
    assert set(result.values()) == after - {b.gate + 4, b.gate + 6}
    return result


def resolved(img, t):
    if TRAMP.start <= t < TRAMP.stop:
        assert t in TRAMP
        t = transfer(img.code, t)
    assert t >= FIRST and t in img.ins and t not in PAD
    return t


def pointers(img):
    code = img.code
    vectors = [resolved(img, transfer(code, p)) for p in VECTORS]
    ramps = [resolved(img, transfer(code, p)) for p in TRAMP]
    ctor = resolved(img, 2 * word(code, FIRST - 2))
    tables = {}
    for p, entries in img.tables.items():
        assert transfer(code, p) == img.names["__tablejump2__"]
        # SUBI r30, SBCI r31, SBCI r24 add the flash word address to Z and r24.
        delta = address(code, p - 6, [(0x5000, 30), (0x4000, 31), (0x4000, 24)])
        assert (-delta & 0xFFFFFF) * 2 == p + 4
        raw = [2 * word(code, p + 4 + i * 2) for i in range(len(entries))]
        assert raw == list(entries)
        tables[p] = [resolved(img, t) for t in raw]
    return [*vectors, *ramps, ctor], tables


def sign(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


def target(code, p, op):
    if op in ("jmp", "call"):
        return transfer(code, p, call=op == "call")
    w = word(code, p)
    if op in ("rjmp", "rcall"):
        assert w >> 12 == (12 if op == "rjmp" else 13)
        return p + 2 + 2 * sign(w & 0xFFF, 12)
    if op.startswith("br"):
        assert w & 0xF800 == 0xF000
        return p + 2 + 2 * sign((w >> 3) & 127, 7)
    if op in SKIP:
        return p + 2 + width(word(code, p + 2))
    return None


def flow(a, b, pairs):
    old, tabs = pointers(a)
    new, tabs2 = pointers(b)
    assert [pairs[t] for t in old] == new
    assert {pairs[p]: [pairs[t] for t in vs] for p, vs in tabs.items()} == tabs2
    entries = set(old).union(*tabs.values())
    encoded = set(range(0x50D4, 0x50DA, 2))
    for p in tabs:
        encoded.update(range(p - 6, p, 2))
    helper = a.names["__tablejump2__"]
    callers = set()
    changed = Counter()
    control = Counter()
    for p, q in pairs.items():
        w, op, _ = a.ins[p]
        assert b.ins[q][:2] == (w, op)
        t = target(a.code, p, op)
        if t is not None:
            assert (t in pairs and t not in PAD) or (op == "jmp" and t == 0), (hex(p), op, hex(t))
            assert (pairs[t] if t else 0) == target(b.code, q, op), hex(p)
            if t == helper:
                callers.add(p)
            entries.add(t)
            control["direct"] += 1
        if op in ("ijmp", "icall", "eijmp", "eicall"):
            control[op] += 1
        if op not in ("jmp", "rjmp", "ret", "reti", "eijmp") and p not in PAD:
            assert pairs[p + w] == q + w + (4 if p == a.gate + 2 else 0), hex(p)
            control["next"] += 1
        if a.code[p : p + w] != b.code[q : q + w]:
            assert p in encoded or op in ("call", "jmp", "rjmp"), (hex(p), op)
            changed[op] += 1
    assert callers == a.tables.keys() | {0x50FA}
    assert not entries.intersection(range(helper + 2, helper + 16, 2))
    assert not entries.intersection({0x21BF6, 0x21BF8})
    assert {k: v for k, v in control.items() if k.startswith(("i", "ei"))} == {"eicall": 1, "eijmp": 1}
    return dict(control), dict(changed), entries


def raw_store(code, p):
    """Classify by AVR encoding, independently of the listing mnemonic."""
    w = word(code, p)
    if w & 0xFE0F == 0x9200:
        return "sts", word(code, p + 2)
    if w & 0xF800 == 0xB800:
        return "out", 32 + (w & 15) + ((w >> 5) & 48)
    if w >> 8 in (0x98, 0x9A):
        return ("sbi" if w >> 8 == 0x9A else "cbi"), 32 + ((w >> 3) & 31)
    if w & 0xD200 == 0x8200 or w & 0xFE0F in (0x9201, 0x9202, 0x9209, 0x920A, 0x920C, 0x920D, 0x920E):
        return "indirect", None
    return None, None


def infer_literals(img, entries, expected):
    """Evaluate the five linear prefixes, with unknown initial registers.

    The review table supplies only the end points and comparison values.
    Recover the actual pointer from LDI/MOVW and the store instruction.
    Refuse any known transfer into a prefix after its entry point.
    """
    starts = sorted(img.names.values())
    last = {}
    for p in sorted(expected):
        last[starts[bisect_right(starts, p) - 1]] = p
    assert len(last) == 5
    computed = {}
    for start, end in last.items():
        regs = [None] * 32
        pc = start
        while pc <= end:
            assert pc == start or pc not in entries
            width_, op, args = img.ins[pc]
            w = word(img.code, pc)
            if op == "ldi":
                assert w >> 12 == 14
                regs[16 + ((w >> 4) & 15)] = literal(w)
            elif op == "movw":
                assert w >> 8 == 1
                d, s = ((w >> 4) & 15) * 2, (w & 15) * 2
                regs[d : d + 2] = regs[s : s + 2]
            elif op == "st":
                pair = {0x920C: 26, 0x8208: 28, 0x8200: 30}.get(w & 0xFE0F)
                assert pair is not None
                lo, hi = regs[pair : pair + 2]
                assert None not in (lo, hi)
                computed[pc] = (hi << 8) | lo
                assert 0x20 <= computed[pc] < 0x200
            elif op == "call":
                dest = transfer(img.code, pc, call=True)
                assert img.labels[dest] == "(anonymous namespace)::drv8711Transmit(unsigned int)"
                for r in (0, 1, *range(18, 28), 30, 31):
                    regs[r] = None
            elif op in ("in", "ld", "andi", "ori", "mov", "eor", "swap", "or"):
                if op == "ld":
                    assert w & 0xFE0F in (0x900C, 0x8008, 0x8000)  # no pointer update
                d = (w >> 4) & 31
                if op in ("andi", "ori"):
                    d |= 16
                assert args.split(",")[0] == f"r{d}"
                regs[d] = None
            else:
                assert op in ("cli", "out", "sbi", "cbi", "sts", "push")
            pc += width_
    assert computed == expected and len(computed) == 26
    return dict(sorted(Counter(hex(addr) for addr in computed.values()).items()))


def stores(img, entries):
    import linked_ownership as owner
    import linked_response
    import system_register_sites

    all_direct, all_indirect, system = {}, set(), set()
    for pc, (_, op, args) in img.ins.items():
        if pc < FIRST:
            continue
        kind, addr = raw_store(img.code, pc)
        if kind == "indirect":
            assert op in ("st", "std")
            all_indirect.add(pc)
        elif kind:
            assert op == kind and addr == int(args.split(",")[0], 0) + (0 if op == "sts" else 32)
            if addr < 0x200:
                assert addr >= 0x20
                all_direct[pc] = (kind, addr)
                site = system_register_sites.register_site(pc, op, args)
                if site and site[1] != "SREG":
                    system.add((pc, site[1], op))
        else:
            assert op not in ("st", "std", "sbi", "cbi", "out", "sts")
    roles = owner.indirect(BOARD, img.code, img.ins, img.labels)
    assert all_indirect == roles.keys() and len(roles) == 4778
    assert len(all_direct) == 1300
    direct = linked_response.direct_writes(img.row["foregroundMask"], img.irq)
    assert len(direct) == 115
    assert system == direct.keys() | {(0x50B4, "WDTCSR", "sts"), (0x50B8, "WDTCSR", "sts")}
    expected = {p: role for p, role in roles.items() if isinstance(role, int)}
    literals = infer_literals(img, entries, expected)
    return all_direct, roles, direct, literals


def controls(a, b, pairs, new_entries, roles):
    """After verification of archive hashes, reject local changes to the decoded image."""
    caught = []

    def reject(name, fn, at, mask=1):
        changed = bytearray(b.code)
        changed[at] ^= mask
        try:
            fn(replace(b, code=bytes(changed)))
        except AssertionError:
            caught.append(name)
        else:
            raise AssertionError(name)

    for name, pc in (("insert", b.gate + 4), ("constant", 0x1192), ("crt", 0x50D4)):
        reject(name, lambda img: constant_regions(a, img), pc)
    table = min(b.tables)
    reject("tableBase", pointers, table - 6)
    reject("tableWord", pointers, table + 4)
    for name, pc in (("trampoline", TRAMP.start + 2), ("vector", 2), ("ctor", FIRST - 2)):
        reject(name, lambda img: flow(a, img, pairs), pc)
    mmio = next(p for p in pairs.values() if raw_store(b.code, p) == ("sts", 0x60))
    reject("mmio", lambda img: stores(img, new_entries), mmio + 2)
    expected = {p: r for p, r in roles.items() if isinstance(r, int)}
    (usb,) = [p for p, label in b.labels.items() if label == "UsbSerial::begin()"]
    reject("pointer", lambda img: infer_literals(img, new_entries, expected), usb)
    call = next(q for p, q in pairs.items() if a.ins[p][1] == "call")
    reject("call", lambda img: flow(a, img, pairs), call + 2)
    return caught


def main(source, new, old):
    if not __debug__:
        raise RuntimeError("Run without -O")
    a, b = bind(source, new, old)
    constant_regions(a, b)
    pairs = correspondence(a, b)
    counts, changed, entries = flow(a, b, pairs)
    new_entries = {pairs[t] if t else 0 for t in entries}
    direct, roles, system, literal = stores(a, entries)
    direct2, roles2, system2, literal2 = stores(b, new_entries)
    assert {pairs[p]: v for p, v in direct.items()} == direct2
    assert {pairs[p]: v for p, v in roles.items()} == roles2
    assert {(pairs[p], r, op): v for (p, r, op), v in system.items()} == system2
    assert literal == literal2
    caught = controls(a, b, pairs, new_entries, roles2)
    print(
        json.dumps(
            dict(
                board=BOARD,
                before=BASE,
                after=TEST,
                textBytes=[len(a.code), len(b.code)],
                dataBytes=len(a.data),
                sramSymbols=len(a.sram),
                matchedLabels=len(a.names),
                instructionPairsIncludingPadding=len(pairs),
                paddingWords=len(PAD) // 2,
                gate=[hex(a.gate), hex(b.gate)],
                addedNops=2,
                changedEncodings=changed,
                vectors=len(VECTORS),
                trampolines=len(TRAMP),
                switchTables=len(a.tables),
                switchEntries=sum(map(len, a.tables.values())),
                transfers=counts,
                directMmio=len(direct),
                indirectWriters=len(roles),
                systemWriters=len(system),
                literalDestinations=literal,
                rejectedControls=caught,
                exactReviewedSourceElfMmio=False,
                releaseProof=False,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
