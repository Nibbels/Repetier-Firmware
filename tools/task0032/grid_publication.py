"""Passive backward-lookahead byte oracle shared by linked observers.

The CPU adapter must expose the pre-store SRAM mirror, flag(7), current
queue base/index addresses and a monotonically increasing IRQ-cycle epoch,
or an explicit epoch identifying a continuous interrupt mask.
The optional slot_identity maps each live slot to a unique incarnation
(or logical-command tuple); None is never a live identity. Callers must
bind begin/finish to the real linked suffix call and validate continuous
mask intervals if they require stronger evidence than IRQ non-interference.
This helper neither permits repeat/pair stores nor proves grid eligibility.
"""
import struct

import printline_layout as pl

EXIT = pl.PRINT_LINE[1][None] + pl.LOOKAHEAD[1]["invFullSpeed"]
GRID, REPEAT = 64, 32


class PostStoreQueue:
    """Read the exact pre-store view without writing the observed CPU.

    The joint G1 hook runs after the CPU store. Only the overwritten byte
    must be substituted, including when a multibyte get() covers it.
    """
    def __init__(self, cpu, base, address, old):
        assert base <= address < base + pl.QUEUE_METADATA
        assert 0 <= old <= 255
        self.cpu, self.base, self.address, self.old = cpu, base, address, old
        self.write_index = base + pl.MOVE_QUEUE[1]['writeIndex_']
        self.count_address = base + pl.QUEUE_COUNT

    def flag(self, bit):
        return self.cpu.flag(bit)

    def get(self, address, size=1):
        value = self.cpu.get(address, size)
        if address <= self.address < address+size:
            shift = 8*(self.address-address)
            value = (value & ~(255 << shift)) | (self.old << shift)
        return value


class GridWrites:
    """Check each live suffix transaction, including intermediate stores.

    Independently minimize all downstream speed and stopping constraints.
    No cached grid energy or successor gain supplies the expected result.
    The separate rolling fixture also checks completeness of the pass.
    """
    def __init__(self, slot_identity=None):
        self.slot_identity = slot_identity
        self.open = False
        self.expected = {}
        self.commits = self.longest = self.tight = self.wrapped = 0

    def begin(self):
        assert not self.open and not self.expected
        self.open = True
        self.links = 0
        self.committed_suffix = None

    def finish(self):
        assert self.open and not self.expected, "partial grid publication"
        self.open = False

    def store(self, c, addr, value, *, mask_epoch=None):
        assert self.open and not c.flag(7)
        n = pl.QUEUE_CAPACITY
        count = c.get(c.count_address)
        read, write = c.get(c.write_index-1), c.get(c.write_index)
        assert 4+self.links <= count <= n and (read+count) % n == write
        slot = (write-2-self.links) % n
        assert (slot-read) % n == count-2-self.links >= 2
        a = c.base + slot*pl.SLOT_SIZE
        assert c.get(c.base+pl.QUEUE_METADATA, 2) in (0, c.base+read*pl.SLOT_SIZE)
        assert a <= addr < a+pl.SLOT_SIZE
        suffix_slots = tuple((slot+j) % n for j in range(self.links+2))
        identities = (tuple(self.slot_identity(i) for i in suffix_slots)
                      if self.slot_identity is not None else suffix_slots)
        assert None not in identities and len(set(identities)) == len(identities)
        suffix = tuple(zip(suffix_slots, identities))
        if self.committed_suffix is not None:
            assert suffix[1:] == self.committed_suffix, "suffix generation changed between edges"
        epoch = c.timer.irq_cycles if mask_epoch is None else mask_epoch
        guard = (read, write, count, epoch, suffix)
        if not self.expected:
            self.guard = guard
            energy = 0
            limit = c.get(a+pl.V_MAX, 2)
            bounds = []
            grid = GRID
            exit_at = a+EXIT
            for j in range(1, self.links+2):
                b = c.base + ((slot+j) % n)*pl.SLOT_SIZE
                speed = c.get(b+pl.V_MAX, 2)
                bounds.append(energy+min(limit, speed)**2)
                steps = c.get(b+4+4*c.get(b+2), 4)
                copies = 2 if c.get(b+1) & REPEAT else 1
                gain = min(1 << 30, 2*c.get(b+pl.ACCELERATION, 4)*steps*copies)
                if j == 1:
                    if not self.links:
                        self.expected.update(enumerate(struct.pack("<I", gain), exit_at+4))
                    else:
                        assert c.get(exit_at+4, 4) == gain
                energy += gain
                limit = speed
            target = min(energy, min(bounds))
            flags = c.get(a)
            if flags & grid:
                assert target > c.get(exit_at, 4)
            else:
                assert not self.links
            self.expected.update(enumerate(struct.pack("<I", target), exit_at))
            self.expected[a] = flags | grid
        assert self.guard == guard, "grid transaction generation or mask epoch changed"
        assert addr in self.expected and self.expected.pop(addr) == value, (addr, value, slot)
        if not self.expected:
            self.committed_suffix = suffix
            self.commits += 1
            self.tight += count == 4+self.links
            self.wrapped += slot > (write-1) % n
            self.links += 1
            self.longest = max(self.longest, self.links)

