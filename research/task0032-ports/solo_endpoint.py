"""RF2000-X44 M400 regression. All peripherals and motion are simulated."""
from hashlib import sha256
from pathlib import Path
import sys
import solo_route

from solo_endpoint_inputs import PINS, FLASH, ELF, LOCAL


class Heated(solo_route.Route):
    """Cold homing, then synthetic heating and an overlapping M105 on the last X step."""
    def __init__(self, boot, bank, mode):
        assert mode == "heated"
        super().__init__(boot, bank, "mesh")
        self.batches[1] = b"M104 S160\nG1 Z0.2 F300\nG1 X35 F5880\nM400\nM114\n"
        self.batches[2] = b"G1 X1 F5880\nM400\nM114\nM104 S0\n"
        self.next_disp = [1, 7, 11]
        self.query = None

    def write(self, a, v):
        super().write(a, v)
        if a == 0x31 and self.xyz[0] == 5333 and self.query is None:
            assert self.pulses[-1][:4] == (self.cy, 0, True, True)
            assert not self.host and not self.fifo
            self.query = self.cy + 640
            self.host.extend((self.query + i * 640, b) for i, b in enumerate(b"M105\n"))

    def check_power(self):
        assert self.query and self.grants and not self.mem[0x25] & 16
        assert [on for _, on in self.x4] == [True, False]
        assert self.commands[1] < self.x4[0][0] < self.query < self.commands[10] < self.x4[1][0]

    def record(self, bank):
        trace = super().record(bank)
        trace["sender"].insert(2, (self.query, "M105\n"))
        trace.update(mode="heated", x4=self.x4, grants=self.grants, leaseMask=self.mask,
                     timer3=self.epochs[3], wrap=self.first_wrap)
        return trace


def run(source, archive, loader, objdump, root, mode, target):
    assert not target.exists()
    digest = sha256((root/"RF2000-X44/build/Repetier.ino.elf").read_bytes()).hexdigest()
    assert digest in (ELF, LOCAL)
    trial = Heated if mode == "heated" else solo_route.Route
    solo_route.simulate(source, archive, loader, objdump, root, mode, target, PINS, 0x3B2EC, trial)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit("Supply FW2992 ZIP2992 BOOT OBJDUMP M400-dir MODE new-trace.json")
    run(*(Path(x).resolve() for x in sys.argv[1:6]), sys.argv[6], Path(sys.argv[7]))
