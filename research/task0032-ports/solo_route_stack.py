"""Finite check of each AVR-GCC SPH/SREG/SPL sequence in #2994.

    python3 -B solo_route_stack.py ci-2994.zip

Use the same import paths as solo_route. Run three real OUT instructions
with a synthetic stack-pointer page crossing and a pending TX-empty IRQ.
Check admission up to the first vector entry only. For the control, use
Trial.write as before the route-specific delay. No claim that these input
registers or the selected IRQ occur at each site in an actual journey.
"""

from solo_archive import BOARD, file_sha
from solo_compare import CI_SHA
from solo_route import Route, cold_boot, start
from pathlib import Path
import sys


class Stop(Exception):
    pass


class Cut(Route):
    def __init__(self, img, p, flag, mode):
        cold_boot.linked.CPU.__init__(self, img)
        self.ready = True
        self.skip = False
        self.restores = 0
        self.sph = self.loop = None
        self.deferred = []
        self.rows = {26: []}
        self.t = self.b = self.o = self.tx_empty = 10000000
        self.host, self.fifo, self.irq = [], [], []
        # A caller's three-byte return address. The mixed SP would overwrite it.
        self.sp = 0x21A4
        self.pushreturn(0x1FCC2)
        self.sp = 0x20A4
        self.setpair(28, 0x2112)
        self.r[0] = flag
        self.mem[0xC0] = self.mem[0xC1] = 32
        self.end = p + 6
        self.mode = mode

    def write(self, a, v):
        if self.mode == "legacy":
            return start.Trial.write(self, a, v)
        return super().write(a, v)

    def boundary(self, pc):
        if start.Trial.boundary(self, pc) or pc == self.end:
            raise Stop()


def check(img, p, flag, mode):
    c = Cut(img, p, flag, mode)
    try:
        c.run(p, 6)
    except Stop:
        pass
    intact = c.mem[0x21A2:0x21A5] == bytes.fromhex("00 fe 61")
    assert intact == (mode != "legacy")
    if not flag:
        assert not c.irq and c.sp == 0x2112 and c.pc == p + 6 and c.cy == 3 and not c.skip
    elif mode == "legacy":
        assert c.return_stack == [0x1FCC2, p + 4] and c.sp == 0x21A4 - 3 and c.cy == 7
    else:
        assert c.return_stack == [0x1FCC2, p + 6] and c.sp == 0x2112 - 3 and c.cy == 8
        assert c.restores == 1 and c.deferred == [(2, p + 4, 0x21A4, 0x2112)]


def exercise(img):
    seq = bytes.fromhex("debf 0fbe cdbf")
    cases = [p for p in img.code if p >= 0x5094 and img.flash[p : p + len(seq)] == seq]
    sph = {
        pc
        for pc, (_, op, args, _) in img.code.items()
        if pc >= 0x5094 and op == "out" and args[0] == "0x3e"
    }
    assert len(cases) == 204 and sph == set(cases) | {0x509C}
    assert img.code[0x509E][1:3] == ("out", ("0x3d", "r28"))
    start = img.find("dispatchMachine(GCode*)")
    assert start in (0x5D60, 0xAF78)
    assert start + 0x30 in cases and start + 0x8A in cases
    for p in cases:
        for mode, flag in (("current", 128), ("current", 0), ("legacy", 128), ("delayed", 128)):
            check(img, p, flag, mode)
    print("SPH/SREG/SPL", len(cases), "sites", 4 * len(cases), "checks")


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if not __debug__:
        raise RuntimeError("Run without -O")
    assert file_sha(path) == CI_SHA
    img = cold_boot.linked.Image(path, BOARD)
    exercise(img)
