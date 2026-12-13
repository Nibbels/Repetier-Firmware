#!/usr/bin/env python3
"""RF1000 x-quarter-96 first suffix, plus negative store controls."""
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True

if not __debug__:
    sys.exit("Assertions required")
here = Path(__file__).resolve().parents[1] / "tools" / "task0032"
sys.path.insert(0, str(here))
import printline_layout as pl
from grid_publication import GridWrites, PostStoreQueue


class Queue:
    base = 0x0cc9 - 3*pl.SLOT_SIZE - 44
    write_index = base + pl.QUEUE_METADATA + 3
    count_address = write_index+1

    def get(self, address, size=1):
        return int.from_bytes(self.mem[address:address+size], 'little')

    def flag(self, bit):
        assert bit == 7
        return self.unmasked


def check(fault=None, *, after_store=False):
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
        if after_store:
            old = c.mem[addr]
            c.mem[addr] = value
            view = PostStoreQueue(c, c.base, addr, old)
            witness.store(view, addr, value, mask_epoch=2 if fault == "mask-gap" and i else 1)
        else:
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

# Multi-edge suffix across the ring boundary. The last move is a repeated
# three-step slot, so its independent braking contribution is 120, not 60.
# Earlier links have already published their successor gain. Only the
# first edge may update that field in this pass.
def multi_edge(fault=None):
    c = Queue()
    c.mem = bytearray(c.count_address+1)
    c.timer = SimpleNamespace(irq_cycles=0)
    c.unmasked = False
    read, write, count = 37, 3, 6
    struct.pack_into('<HBBB', c.mem, c.base+pl.QUEUE_METADATA,
                     c.base+read*pl.SLOT_SIZE, read, write, count)
    identities = {slot: 100+i for i, slot in enumerate((37,38,39,0,1,2))}
    for slot in identities:
        p = c.base + slot*pl.SLOT_SIZE
        c.mem[p] = 0xc7 if slot in (39,0) else 0x87
        c.mem[p+1] = 32 if slot == 2 else 0
        struct.pack_into('<I', c.mem, p+4, 3)
        struct.pack_into('<I', c.mem, p+pl.ACCELERATION, 10)
        struct.pack_into('<H', c.mem, p+pl.V_MAX, 1000)
        if slot in (39,0):
            struct.pack_into('<II', c.mem, p+40, 10, 60)
    if fault == "duplicate-generation":
        identities[2] = identities[1]
    if fault == "unknown-generation":
        del identities[2]
    witness = GridWrites(slot_identity=identities.get)
    witness.begin()
    for depth, slot in enumerate((1,0,39)):
        a = c.base + slot*pl.SLOT_SIZE
        if depth == 1 and fault == "stale-suffix":
            identities[2] += 100
        if depth == 1 and fault == "stale-gain":
            struct.pack_into('<I', c.mem, a+44, 61)
        if depth == 1 and fault == "retire-between":
            struct.pack_into('<HBBB', c.mem, c.base+pl.QUEUE_METADATA,
                             c.base+38*pl.SLOT_SIZE, 38, write, 5)
            del identities[37]
        if depth == 2 and fault == "retire-between":
            break
        writes = list(enumerate(struct.pack('<I', 120), a+44)) if depth == 0 else []
        writes.extend(enumerate(struct.pack('<I', 120+depth*60), a+40))
        writes.append((a, 0xc7))
        if depth == 0 and fault == "repeat-as-single":
            writes[0] = (a+44, 60)
        if depth == 1 and fault == "rewrite-gain":
            writes.insert(0, (a+44, 60))
        if depth == 1 and fault == "missing-edge-byte":
            writes.pop()
        for i, (addr, value) in enumerate(writes):
            if depth == 0 and i == 1 and fault == "reuse-in-transaction":
                identities[slot] += 100
            witness.store(c, addr, value)
            c.mem[addr] = value
        if depth == 1 and fault == "missing-edge-byte":
            break
    witness.finish()
    return witness.commits, witness.longest, witness.tight, witness.wrapped


assert multi_edge() == (3,3,1,1)
assert multi_edge("retire-between") == (2,2,1,0)
bad = ("duplicate-generation", "unknown-generation", "reuse-in-transaction",
       "stale-suffix", "stale-gain", "repeat-as-single", "rewrite-gain",
       "missing-edge-byte")
for fault in bad:
    try:
        multi_edge(fault)
    except AssertionError:
        continue
    raise AssertionError(fault)
print("Grid suffix generation/rollover/repetition: two positive and eight negative controls PASS")

# Joint G1 store hook is after the actual write. Check the same transaction
# and reject an interrupt-mask break even if no interrupt ran in the gap.
assert check(after_store=True) == 1
try:
    check("mask-gap", after_store=True)
except AssertionError:
    pass
else:
    raise AssertionError("mask-gap")
print("Post-store view and continuous mask epoch: positive and negative controls PASS")
