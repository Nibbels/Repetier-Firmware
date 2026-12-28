#!/usr/bin/env python3
"""Synthetic GCC7 scan dispatch. The final table word looks like STS to objdump."""
import runpy
import unittest
from pathlib import Path
from struct import pack

tables = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            "tools/task0034/recovery-link.py"))["proven_parser_tables"]
SCAN = "dispatchScanWork(bool) [clone .lto_priv.7]"
WAIT = "Commands::waitForMotion(Commands::MotionWait, Commands::PauseWait)"
START = 0x12000
END = START + 20
CALLEE = 0x24000


def fixture(count=10, *, clear=False):
    rows = []
    end = START + 2 * count

    def emit(pc, opcode, op, args="", owner=SCAN):
        raw = pack("<H", opcode) if isinstance(opcode, int) else pack("<HH", *opcode)
        rows.append((pc, raw, op, args, owner))

    for i, (op, code) in enumerate(zip(
            ("add", "adc", "adc", "out", "elpm", "elpm", "mov", "eijmp"),
            (0x0fee, 0x1fff, 0x1f88, 0xbf8b, 0x9007, 0x91f6, 0x2de0, 0x9419))):
        emit(0x600 + 2*i, code, op, owner="__tablejump2__")
    emit(START-26, (0x91e0, 0x200), "lds")
    emit(START-22, 0x50e1, "subi")
    emit(START-20, {10: 0x30ea, 21: 0x31e5}[count], "cpi")
    emit(START-18, 0xf008, "brcs", hex(START-14))
    emit(START-16, 0xc000 | (count+14), "rjmp", hex(end+14))
    emit(START-14, 0xe0f0, "ldi")
    emit(START-12, 0x2788, "eor")
    # Negated word base -(START/2) = 0xff7000 in 24 bits.
    emit(START-10, 0x50e0, "subi")
    emit(START-8, 0x47f0, "sbci")
    emit(START-6, 0x4f8f, "sbci")
    emit(START-4, (0x940c, 0x300), "jmp", "0x600 <__tablejump2__>")
    emit(START, end//2, ".word")
    for pc in range(START+2, end-2, 2):
        emit(pc, (end+14)//2, ".word")
    if clear:
        emit(end-2, (0x9220, 0x9210), "sts", "0x9210, r2")
        emit(end+2, 0x200, ".word")
    else:
        emit(end-2, (0x9220, 0xe061), "sts", "0xE061, r2")
        emit(end+2, 0xe070, "ldi", "r23, 0x00")
    emit(end+4, 0xe081, "ldi", "r24, 0x01")
    emit(end+6, 0xe090, "ldi", "r25, 0x00")
    emit(end+8, (0x940f, (CALLEE//2) & 0xffff), "call", f"{CALLEE:#x} <{WAIT}>")
    emit(end+12, 0x2388, "and", "r24, r24")
    emit(end+14, 0x9508, "ret")
    emit(2*0x9220, 0x9508, "ret")
    emit(CALLEE, 0, "nop", owner=WAIT)
    emit(CALLEE+2, 0x9508, "ret", owner=WAIT)
    return rows


class ScanBoundaryTest(unittest.TestCase):
    def test_only_split_false_sts(self):
        rows = fixture()
        i = next(i for i, x in enumerate(rows) if x[0] == END-2)
        expected = rows[:i] + [(END-2, pack("<H", 0x9220), ".word", "", SCAN),
                               (END, pack("<H", 0xe061), "ldi", "r22, 0x01", SCAN)] + rows[i+1:]
        self.assertEqual(tables(rows), [(START, END)])
        self.assertEqual(rows, expected)

    def test_existing_clear_consumes_operand(self):
        rows = fixture(clear=True)
        self.assertEqual(tables(rows), [(START, END)])
        self.assertEqual([(pc, raw, op) for pc, raw, op, _, _ in rows if END <= pc < END+4],
                         [(END, pack("<HH", 0x9210, 0x200), "sts")])

    def test_wrong_table_length(self):
        with self.assertRaises(AssertionError):
            tables(fixture(21))

    def test_reject_changed_boundary_or_link(self):
        for name, changes in (
            ("other first case", {START: {1: pack("<H", (END+14)//2)}, START+2: {1: pack("<H", END//2)}}),
            ("different r22", {END-2: {1: pack("<HH", 0x9220, 0xe060)}}),
            ("different r23", {END+2: {1: pack("<H", 0xe071)}}),
            ("different r24", {END+4: {1: pack("<H", 0xe080)}}),
            ("different r25", {END+6: {1: pack("<H", 0xe091)}}),
            ("different result test", {END+12: {1: pack("<H", 0x2399)}}),
            ("wrong encoded target", {END+8: {1: pack("<HH", 0x940f, 0x2001)}}),
            ("wrong printed target", {END+8: {3: f"{CALLEE+2:#x} <{WAIT}+0x2>"}}),
            ("call into function", {END+8: {1: pack("<HH", 0x940f, 0x2001), 3: f"{CALLEE+2:#x} <{WAIT}+0x2>"}}),
            ("wrong callee", {CALLEE: {4: "other()"}}),
            ("foreign case", {2*0x9220: {4: "other()"}}),
            ("jump into data", {END+14: {1: pack("<H", 0xcfee), 2: "rjmp", 3: hex(START)}}),
        ):
            rows = [tuple(changes.get(x[0], {}).get(k, v) for k, v in enumerate(x)) for x in fixture()]
            with self.subTest(name=name), self.assertRaises(AssertionError):
                tables(rows)


if __name__ == "__main__":
    unittest.main()
