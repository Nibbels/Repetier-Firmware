#!/usr/bin/env python3
"""RF1000 x-quarter-96 first suffix, plus negative store controls."""
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace

if not __debug__:
    sys.exit("Assertions required")
here = Path(__file__).resolve().parents[1] / "tools" / "task0044"
sys.path.insert(0, str(here))
probe = runpy.run_path(str(here / "task0044-timed-admission.py"))
GridWrites, pl = probe["GridWrites"], probe["pl"]


class Queue:
    base = 0x0cc9 - 3*pl.SLOT_SIZE - 44
    write_index = base + pl.QUEUE_METADATA + 3
    count_address = write_index+1

    def get(self, address, size=1):
        return int.from_bytes(self.mem[address:address+size], 'little')

    def flag(self, bit):
        assert bit == 7
        return self.unmasked


def check(fault=None):
    c = Queue()
    c.mem = bytearray(c.count_address+1)
    c.timer = SimpleNamespace(irq_cycles=0)
    c.unmasked = False
    # Active slot 0, reserved slot 1, new tail 4. Only the relevant
    # fields of slots 3 and 4 are needed to reproduce this transaction.
    struct.pack_into('<HBBB', c.mem, c.base+pl.QUEUE_METADATA, c.base, 0, 5, 5)
    a = c.base + 3*pl.SLOT_SIZE
    for p, speed, flags in ((a, 84, 0x87), (a+pl.SLOT_SIZE, 103, 0x85)):
        c.mem[p] = flags
        struct.pack_into('<I', c.mem, p+4, 1)
        struct.pack_into('<I', c.mem, p+pl.ACCELERATION, 228570)
        struct.pack_into('<H', c.mem, p+pl.V_MAX, speed)
    writes = list(enumerate(struct.pack('<I', 457140), a+44))
    writes.extend(enumerate(struct.pack('<I', 7056), a+40))
    writes.append((a, 0xc7))
    if fault == "retired":
        struct.pack_into('<HBB', c.mem, c.base+pl.QUEUE_METADATA, c.base+2*pl.SLOT_SIZE, 2, 5)
        c.mem[c.count_address] = 3
    if fault == "duplicate":
        writes.insert(1, writes[0])
    if fault == "partial":
        writes.pop()
    witness = GridWrites()
    witness.begin()
    for i, (addr, value) in enumerate(writes):
        if i == 1:
            if fault == "unmasked":
                c.unmasked = True
            if fault == "interrupted":
                c.timer.irq_cycles += 1
            if fault == "reserved":
                addr -= 2*pl.SLOT_SIZE
        if fault == "gain" and i == 0 or fault == "exit" and i == 4 or fault == "flag" and i == 8:
            value ^= 1
        witness.store(c, addr, value)
        c.mem[addr] = value
    witness.finish()
    return witness.commits


assert check() == 1
bad = ("retired", "reserved", "duplicate", "partial", "unmasked", "interrupted", "gain", "exit", "flag")
for fault in bad:
    try:
        check(fault)
    except AssertionError:
        continue
    raise AssertionError(fault)
print("G1 6 grid publication in slot 3 and nine negative store controls PASS")
