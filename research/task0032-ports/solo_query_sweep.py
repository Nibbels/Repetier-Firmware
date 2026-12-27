"""Move one complete temperature query across the final Z pulse in the heated trip.

Same inputs as solo_endpoint.py, without MODE. The unshifted trip must match
the original. Each shifted branch stops at the dispatch of the first M114.
"""
from hashlib import sha256
from pathlib import Path
import struct
import sys

from joint_rx import snapshot
import solo_endpoint as profile
from solo_route import simulate, cold_boot


class Sweep(profile.Heated):
    pivot = None
    branch = False

    def boundary(self, pc):
        if self.query is not None and not self.branch and self.pivot is None:
            self.pivot = snapshot(self)
        result = super().boundary(pc)
        if self.branch and len(self.commands) == 6:
            raise cold_boot.Done
        return result

    def exercise(self, first):
        trial = snapshot(self.pivot)
        trial.branch = True
        assert trial.cy < first and trial.xyz == [5333, 0, 249]
        assert len(trial.commands) == 5 and not trial.fifo
        assert bytes(v for _, v in trial.host) == b"M105\n"
        trial.query = first
        trial.host = [(first + i * 640, b) for i, (_, b) in enumerate(trial.host)]
        try:
            trial.run(trial.pc, 100000)
        except cold_boot.Done:
            pass
        assert len(trial.commands) == 6 and trial.xyz == [5333, 0, 248]
        assert trial.mem[0x25] & 16 and trial.mem[0x71] == 2 and not trial.mem[0x629]
        assert not trial.mem[0xAA2] and not trial.irq and not trial.fifo and not trial.host
        assert struct.unpack_from("<5i", trial.mem, 0x45E) == (248, 256, 0, -8, -8)
        assert len(trial.reads) == len(self.pivot.reads) + 5
        assert [(a, b) for a, _, b in trial.reads] == trial.received
        assert bytes(v for _, _, v in trial.reads[-5:]) == b"M105\n"
        rise, = [t for t, axis, sign, high, _, _ in trial.pulses[len(self.pivot.pulses):]
                 if axis == 2 and not sign and high]
        assert rise < trial.commands[-1] and trial.reads[-1][1] < trial.commands[-1]
        if first == self.query:
            assert self.commands[:6] == trial.commands
            assert self.reads[:len(trial.reads)] == trial.reads
            assert self.pulses[:len(trial.pulses)] == trial.pulses
        ages = [t - end for end, t, _ in trial.reads[-5:]]
        assert min(ages) >= 33 and max(ages) < 1280
        return [first, rise, trial.commands[-1], *ages]

    def record(self, bank):
        trace = super().record(bank)
        base = self.exercise(self.query)
        # One byte-wide interval centred on the Z transition in the control.
        rows = [self.exercise(t) for t in range(base[1]-320, base[1]+320)]
        trace["querySweep"] = rows
        print("HEATED QUERY", len(rows), "max age", max(max(row[3:]) for row in rows),
              "min margin", min(row[2]-row[1] for row in rows),
              "first completion before rise", sum(row[0] < row[1] for row in rows),
              "digest", sha256(b"".join(struct.pack("<8I", *r) for r in rows)).hexdigest())
        return trace


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit("Supply FW2992 ZIP2992 BOOT OBJDUMP M400-dir new-trace.json")
    *args, root, target = (Path(arg).resolve() for arg in sys.argv[1:])
    assert not target.exists()
    assert sha256((root/"RF2000-X44/build/Repetier.ino.elf").read_bytes()).hexdigest() in (profile.ELF, profile.LOCAL)
    simulate(*args, root, "heated", target, profile.PINS, 0x3B2EC, Sweep)
