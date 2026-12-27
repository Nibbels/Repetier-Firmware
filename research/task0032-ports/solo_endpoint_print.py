"""One application run with a warm X5 input, mesh and extrusion. Simulation only."""
from pathlib import Path
from functools import partial
from unittest.mock import patch
import sys
import solo_route
from solo_endpoint_inputs import PINS
from solo_endpoint_packets import validate


class Print(solo_route.Route):
    adc13 = 107  # type 3 table at 200 C, firmware reports 190 C after correction

    def __init__(self, boot, bank, mode):
        super().__init__(boot, bank, mode)
        self.batches = [
            b"G28\n",
            b"M104 S210\nM105\nG1 Z0.2 F300\nG1 X35 E0.5 F5880\nM400\nM114\n",
            b"G1 X1 E1 F5880\nM400\nM114\nG1 E0.9 F1200\nM400\nM114\nM104 S0\n",
        ]
        self.next_disp = [1, 7, 14]
        self.rows[21] = []
        self.e_edges = []
        self.e_controls = []
        self.checkpoints = []
        self.next_a = None
        self.nete = 0

    def write(self, a, v):
        if a == 0x22:
            assert not v & 0x28  # X19, X24
            if (v ^ self.mem[a]) & 0x54:
                self.e_controls.append((self.cy, v, self.pc))
            if (v ^ self.mem[a]) & 16:
                assert self.irq[-1][0] == 21 and v & 4 and self.mem[0x21] & 16
                sign = 1 if v & 64 else -1
                self.e_edges.append((self.cy, sign, bool(v & 16), len(self.commands)))
                if v & 16:
                    self.nete += sign
            return solo_route.cold_boot.linked.CPU.write(self, a, v)
        if a == 0x47 and self.t0:
            self.t0.write_ocr(0, v, self.cy-self.zero)
            self.next_a = self.zero + self.t0.due(2)
        if a == 0x35 and v == 2 and self.t0:
            assert not self.mem[0x6e] & 2 or (self.irq and self.irq[-1][0] == 21)
            self.t0.clear(2, self.cy-self.zero, "W1C")
            self.next_a = self.zero + self.t0.next_flag(2)
            return
        if a == 0x6e and v & 2:
            assert v == 7 and self.next_a is not None
            self.t0.advance(self.cy-self.zero)
            assert self.next_a == self.zero+self.t0.due(2)
            return solo_route.cold_boot.linked.CPU.write(self, a, v)
        super().write(a, v)

    def boundary(self, pc):
        action = super().boundary(pc)
        if not action and pc == self.tag:
            record = (len(self.commands), self.cy, *self.xyz, self.nete, len(self.e_edges))
            self.checkpoints.append(record)
            print("AT", record, flush=True)
        return action

    def check_power(self):
        assert self.x4 and self.grants and not self.mem[0x25] & 16
        assert self.commands[1] < self.x4[0][0] < self.x4[-1][0] and not self.x4[-1][1]

    def record(self, bank):
        trace = super().record(bank)
        trace.update(mode="print", x4=self.x4, grants=self.grants, leaseMask=self.mask,
                     timer3=self.epochs[3], wrap=self.first_wrap, checkpoints=self.checkpoints,
                     extruder=self.e_edges, controls=self.e_controls, finalE=self.nete,
                     adc13=self.adc13, adcLost=self.adc.lost_locked)
        return trace


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 9 or sys.argv[1] not in ("both", "hotend"):
        raise SystemExit("Supply both|hotend FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-trace.json")
    *args, root, archive, target = (Path(x).resolve() for x in sys.argv[2:])
    assert not target.exists()
    validate(root, archive)
    start = solo_route.start
    with patch.object(start, 'synthetic', partial(start.synthetic, with_bed_pid=sys.argv[1]=='both')):
        solo_route.simulate(*args, root, "mesh", target, PINS, 0x3B2EC, Print)
