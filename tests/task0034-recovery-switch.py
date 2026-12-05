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
print("Recovery switch WDR inventory: both bounded tables and five rejection controls passed")
