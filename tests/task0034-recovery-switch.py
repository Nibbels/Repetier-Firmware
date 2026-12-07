#!/usr/bin/env python3
"""Check that the recovery WDR inventory excludes only verified GCC7 switch data."""
from pathlib import Path
import runpy

tables = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            "tools/task0034/recovery-link.py"))["proven_parser_tables"]

# A 0x95a8 table word is an AVR function-local word address, or a WDR when
# decoded as executable code. Keep the two uses in the same fixture.
TABLE = 0x12998
CASE = 2 * 0x95a8


def fixture(count, *, first_target=CASE, external_target=None, guard_branch=0x1298a):
    rows = []
    owner = "dispatchScanWork(bool)"

    def row(pc, raw, op, args="", name=owner):
        rows.append((pc, bytes.fromhex(raw), op, args, name))

    row(0x128f4, "0895", "ret")
    row(0x1297e, "e0912709", "lds", "r30, 0x0927")
    row(0x12982, "e150", "subi", "r30, 0x01")
    compare = 0x30e0 | (count & 15) | ((count & 0xf0) << 4)
    row(0x12984, compare.to_bytes(2, "little").hex(), "cpi", f"r30, 0x{count:02x}")
    row(0x12986, "08f0", "brcs", f"0x{guard_branch:x}")
    row(0x12988, "b5cf", "rjmp", "0x128f4")
    row(0x1298a, "f0e0", "ldi", "r31, 0")
    row(0x1298c, "8827", "eor", "r24, r24")
    row(0x1298e, "e453", "subi", "r30, 0x34")
    row(0x12990, "fb46", "sbci", "r31, 0x6b")
    row(0x12992, "8f4f", "sbci", "r24, 0xff")
    row(0x12994, "0d94caeb", "jmp", "0x3d794 <__tablejump2__>")
    for index in range(count):
        raw = (first_target // 2 if not index else CASE // 2).to_bytes(2, "little")
        row(TABLE + 2 * index, raw.hex(), "wdr" if raw == b"\xa8\x95" else ".word")
    row(CASE, "a895", "wdr")
    for offset, raw in enumerate(("ee0f", "ff1f", "881f", "8bbf", "0790", "f691", "e02d", "1994")):
        row(0x3d794 + 2 * offset, raw, ".word", name="__tablejump2__")
    if external_target is not None:
        row(0x10000, "0c94" + (external_target // 2).to_bytes(2, "little").hex(),
            "jmp", f"0x{external_target:x}", name="caller")
    return sorted(rows)


def rejected(**kwargs):
    try:
        tables(fixture(21, **kwargs))
    except AssertionError:
        return
    raise AssertionError(f"unverified table accepted: {kwargs}")


for count in (21, 40):
    rows = fixture(count)
    data = tables(rows)
    assert data == [(TABLE, TABLE + 2 * count)]
    executable_wdr = [pc for pc, raw, _, _, _ in rows if raw == b"\xa8\x95" and
                      not any(start <= pc < end for start, end in data)]
    assert executable_wdr == [CASE]
assert not tables(fixture(22))
rejected(first_target=TABLE)
rejected(guard_branch=0x1298c)
rejected(external_target=TABLE + 8)
rejected(external_target=0x1298c)
# Real linked RF1000 witness: PR #174, merge ba64e335a21cac97d4a5bbc86bf205323407f7cd,
# native artifact 16016754154, disassembly SHA256
# 95658f219e2b8bed162a113d5ea1697b938c5266e4a13910a050ceba397bb1fd.
# Retain the actual guard, helper, all 21 destinations, two incoming
# RJMPs and the crossed boundary. Only non-control operands are elided.
def rf1000_crossing():
    rows = [
        (0xb114, "ee0f", "add", ""),
        (0xb116, "ff1f", "adc", ""),
        (0xb118, "881f", "adc", ""),
        (0xb11a, "8bbf", "out", ""),
        (0xb11c, "0790", "elpm", ""),
        (0xb11e, "f691", "elpm", ""),
        (0xb120, "e02d", "mov", ""),
        (0xb122, "1994", "eijmp", ""),
        (0x11d3a, "a196", "adiw", ""),
        (0x11d9c, "35c0", "rjmp", "0x11e08"),
        (0x11da4, "31c0", "rjmp", "0x11e08"),
        (0x11dc4, "e091ac08", "lds", ""),
        (0x11dc8, "e150", "subi", ""),
        (0x11dca, "e531", "cpi", ""),
        (0x11dcc, "08f0", "brcs", "0x11dd0"),
        (0x11dce, "b5cf", "rjmp", "0x11d3a"),
        (0x11dd0, "f0e0", "ldi", ""),
        (0x11dd2, "8827", "eor", ""),
        (0x11dd4, "e151", "subi", ""),
        (0x11dd6, "f147", "sbci", ""),
        (0x11dd8, "8f4f", "sbci", ""),
        (0x11dda, "0c948a58", "jmp", "0xb114 <__tablejump2__>"),
        (0x11dde, "358f", "std", ""),
        (0x11de0, "568f", "std", ""),
        (0x11de2, "608f", "std", ""),
        (0x11de4, "a28f", "std", ""),
        (0x11de6, "cb8f", "std", ""),
        (0x11de8, "0f90", "pop", ""),
        (0x11dea, "a590", "lpm", ""),
        (0x11dec, "0191", "ld", ""),
        (0x11dee, "0691", "elpm", ""),
        (0x11df0, "0b91", ".word", ""),
        (0x11df2, "3891", ".word", ""),
        (0x11df4, "3d91", "ld", ""),
        (0x11df6, "4691", "elpm", ""),
        (0x11df8, "4991", "ld", ""),
        (0x11dfa, "5691", "elpm", ""),
        (0x11dfc, "0e8f", "std", ""),
        (0x11dfe, "5392", ".word", ""),
        (0x11e00, "7992", "st", ""),
        (0x11e02, "7d92", "st", ""),
        (0x11e04, "7a94", "dec", ""),
        (0x11e06, "bf948091", "call", "0x2f2300"),
        (0x11e0a, "3f0a", "sbc", ""),
        (0x11e0c, "8823", "and", ""),
        (0x11e1c, "8091f80b", "lds", ""),
        (0x11e6a, "61e0", "ldi", ""),
        (0x11eac, "81e0", "ldi", ""),
        (0x11ec0, "e090f003", "lds", ""),
        (0x11f44, "0e94336e", "call", "0xdc66"),
        (0x11f96, "1092c208", "sts", ""),
        (0x1201e, "80902b02", "lds", ""),
        (0x1214a, "6091b108", "lds", ""),
        (0x12202, "8cea", "ldi", ""),
        (0x1220c, "8cea", "ldi", ""),
        (0x12216, "e090f403", "lds", ""),
        (0x12270, "8cea", "ldi", ""),
        (0x1227a, "85e0", "ldi", ""),
        (0x1228c, "0f94e094", "call", "0x329c0"),
        (0x12292, "8091c408", "lds", ""),
        (0x122ac, "c090d108", "lds", ""),
        (0x124a6, "20e0", "ldi", ""),
        (0x124f2, "83e1", "ldi", ""),
        (0x124fa, "4091540a", "lds", ""),
        (0x128f4, "0e94336e", "call", "0xdc66"),
        (0x1297e, "0e940ee6", "call", "0x1cc1c"),
    ]
    return [(pc, bytes.fromhex(raw), op, args,
             "__tablejump2__" if pc < 0x11d3a else "dispatchScanWork(bool)")
            for pc, raw, op, args in rows]


rows = rf1000_crossing()
assert tables(rows) == [(0x11dde, 0x11e08)]
by_addr = {x[0]: x for x in rows}
assert by_addr[0x11e06][1:3] == (bytes.fromhex("bf94"), ".word")
assert by_addr[0x11e08][1:4] == (bytes.fromhex("80913f0a"), "lds", "r24, 0x0a3f")
assert 0x11e0a not in by_addr

def rejected_crossing(changes):
    rows = [(pc, bytes.fromhex(changes[pc]) if pc in changes else raw, op, args, fn)
            for pc, raw, op, args, fn in rf1000_crossing()]
    try:
        tables(rows)
    except AssertionError:
        return
    raise AssertionError(f"unverified crossing accepted: {changes}")

# Wrong raw branch targets despite unchanged objdump text, unexpected
# reconstructed opcode, missing consumer, and destination into table.
rejected_crossing({0x11d9c: "34c0", 0x11da4: "30c0"})
rejected_crossing({0x11e06: "bf949091"})
rejected_crossing({0x11e0c: "0000"})
rejected_crossing({0x11dde: "ef8e"})  # 0x8eef * 2 = 0x11dde
print("Recovery switch WDR inventory: bounded tables, linked RF1000 crossing and rejection controls passed")

