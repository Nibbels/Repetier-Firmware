"""Offline RF2000 Solo route from application entry. No physical inputs.

Trace writer for solo_route_check.py. The model drives switch levels from
the direction and step pins. The firmware owns the controller and all motion.
The trace includes home and two moves or attempted moves, in ASCII mode.
"""

from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch
import joint_auto
import joint_dated
import joint_three_start as base
from joint_three_start import s, start, cold_boot, recovery_panel
from joint_reach_capture import validate
from solo_mesh_fixture import external_mesh, verify_mesh, GRID


class Route(start.Trial):
    def __init__(self, boot, bank, mode):
        super().__init__(boot, bank, 0, True)
        # Replace the four-command startup heater test with a cold route.
        self.at_loop = self.loop
        self.loop = None
        self.mode = mode
        self.xyz = [36, 28, 40]
        self.closed = [False] * 3
        self.trigger = []
        self.pulses = []
        self.commands = []
        self.old = 0
        self.states = []
        self.sender = []
        self.dpos = 0
        self.moment = 0
        self.tag = self.img.symbols["Commands::executeGCode(GCode*)"]
        self.idx = 0
        self.batches = [
            b"G28\n",
            b"G1 Z0.2 F300\nG1 X35 F2400\nM400\nM114\n",
            b"G1 X1 F2400\nM400\nM114\n",
        ]
        self.next_disp = [1, 5, 8]
        assert mode in ("mesh", "blank", "stuck", "corrupt", "level", "delayed")
        if mode != "blank":
            self.external[:] = external_mesh(mode == "level")
        if mode == "corrupt":
            self.external[GRID + 44] ^= 1
        self.original = bytes(self.external)
        self.dms = 0
        self.sph = None
        self.restores = 0
        self.deferred = []

    def snapshot(self):
        if self.mode in ("mesh", "stuck", "level", "delayed"):
            verify_mesh(self, self.mode == "level")
        self.states.append(
            dict(
                at=self.cy,
                commands=len(self.commands),
                edges=len(self.pulses),
                xyz=self.xyz.copy(),
                xyref=self.mem[0x800],
                xy=struct.unpack_from("<4i", self.mem, 0xA46),
                z=struct.unpack_from("<5i", self.mem, 0x45E),
                zref=self.mem[0x45E + 41],
                cmp=self.mem[0x45E + 42],
                active=self.mem[0x6CC],  # movementUnlocked_, independent of queue count
                lines=self.mem[0x168F],
                queued=self.mem[0x16EC],
                terminal=self.mem[0xAA2],
                loss=self.mem[0x629],
                e=self.get(0xA35, 4),
                dms=self.dms,
                tx=len(self.output),
            )
        )

    def transfer(self, v):
        dms = self.frame == [0x93]
        if dms and v & 16:
            assert self.dpos == 3
            self.dms += 1
            self.dpos = 0
        result = super().transfer(v)
        if dms and not v & (16 | 32):
            self.mem[0xBB] = (0, 20, 0x1C)[self.dpos]
            self.dpos += 1
        return result

    def read(self, a):
        v = super().read(a)
        if a == 0x26:
            for i, mask in enumerate((4, 1, 64)):
                if self.closed[i]:
                    assert not self.mem[a + 1] & mask
                    v &= ~mask
        return v

    def write(self, a, v):
        # Match nested_e_linked.NestedE for the compiler's three OUTs.
        # pc has already advanced. In the delayed case every I-bit
        # restore also protects the next instruction.
        if a == 0x5E:
            self.sph = (self.pc, self.cy)
        if (
            a == 0x5F
            and v & 128
            and not self.flag(7)
            and self.sph == (self.pc - 2, self.cy - 1)
        ):
            code = self.img.code
            if (
                code[self.pc - 4][1:3] == ("out", ("0x3e", "r29"))
                and code[self.pc - 2][1:3] == ("out", ("0x3f", "r0"))
                and code[self.pc][1:3] == ("out", ("0x3d", "r28"))
            ):
                self.skip = True
                self.restores += 1
                if (
                    self.cy >= min(self.b, self.t, self.o)
                    or self.fifo
                    or self.mem[0xC1] & self.mem[0xC0] & 32
                ):
                    self.deferred.append((self.cy, self.pc, self.sp, self.pair(28)))
        if self.mode == "delayed" and a == 0x5F and v & 128 and not self.flag(7):
            self.skip = True
        if a == 0x6E:
            assert not v & 2
        if a in (0x31, 0x2B, 0x108):
            # Admit only the three XYZ enables and STEP pins excluded
            # from the cold-start fixture. E and heater guards remain.
            if a == 0x31:
                changed = v ^ self.mem[a]
                if changed & 0x49:
                    assert self.irq and self.irq[-1][0] == 17
                    for i, (bit, diraddr, dirbit, enaddr, enbit) in enumerate(
                        (
                            (1, 0x31, 2, 0x2B, 128),
                            (64, 0x31, 128, 0x31, 4),
                            (8, 0x10B, 2, 0x108, 1),
                        )
                    ):
                        if not (changed & bit):
                            continue
                        positive = bool(self.mem[diraddr] & dirbit) ^ (not i)
                        assert self.mem[enaddr] & enbit and self.mem[a - 1] & bit
                        self.pulses.append(
                            (
                                self.cy,
                                i,
                                positive,
                                bool(v & bit),
                                self.pc,
                                len(self.commands),
                            )
                        )
                        if v & bit:
                            self.xyz[i] += 1 if positive else -1
                            closed = self.xyz[i] <= 0 or (
                                self.closed[i] and self.xyz[i] < 3
                            )
                            if i == 0 and self.mode == "stuck" and self.closed[i]:
                                closed = True
                            if self.closed[i] != closed:
                                self.trigger.append((self.cy, i, closed, *self.xyz))
                                print(
                                    "SWITCH",
                                    self.trigger[-1],
                                    len(self.pulses),
                                    flush=True,
                                )
                            self.closed[i] = closed
                            assert min(self.xyz) >= -16 and max(self.xyz) < 20000
            return cold_boot.linked.CPU.write(self, a, v)
        super().write(a, v)

    def send(self):
        self.snapshot()
        first = self.cy + 10000
        assert not self.host and not self.fifo
        line = self.batches[self.idx]
        self.sender.append((first, line.decode()))
        self.host.extend((first + 640 * i, v) for i, v in enumerate(line))
        self.idx += 1
        print("HOST", self.cy, line, flush=True)

    def boundary(self, pc):
        if pc == self.at_loop and not self.skip:
            if not self.started:
                self.started = True
                print(
                    "START",
                    self.cy,
                    self.trace,
                    bytes(self.output),
                    struct.unpack("<4f", self.mem[0x489:0x499]),
                    flush=True,
                )
                self.send()
            elif (
                len(self.commands) == self.next_disp[self.idx - 1]
                and not self.host
                and not self.fifo
            ):
                if self.moment == 0:
                    self.snapshot()
                    self.moment = self.cy
                    print(
                        "FINISH",
                        self.cy,
                        self.xyz,
                        bytes(self.output[self.old :]),
                        self.mem[0x45E:0x489].hex(),
                        flush=True,
                    )
                    self.old = len(self.output)
                if self.cy - self.moment > 240000:
                    self.moment = 0
                    if self.idx == len(self.batches):
                        self.snapshot()
                        raise cold_boot.Done
                    self.send()
        acted = super().boundary(pc)
        if not acted and pc == self.tag:
            self.commands.append(self.cy)
            print("DISPATCH", len(self.commands), self.cy, self.xyz, flush=True)
        return acted

    def check_power(self):
        assert not self.x4 and not self.grants

    def record(self, bank):
        assert (
            self.external == self.original
            and self.ee == bank
            and not self.writes
            and not self.programs
        )
        assert not self.irq and not self.host and not self.fifo
        assert not self.mem[0x71] and not self.mem[0x6E] & 2
        self.check_power()
        self.t0.advance(self.cy - self.zero)
        # Before W1C the masked B matches are intentionally discarded.
        # From the first enabled match on, each must have its own service.
        discarded = sum(self.zero + t < self.trace["w1c"] for t in self.t0.events[4])
        assert not self.t0.coalesced[1] and self.t0.coalesced[4] == discarded - 1
        return dict(
            mode=self.mode,
            discarded=discarded,
            restores=self.restores,
            deferred=self.deferred,
            minsp=self.minsp,  # includes intermediate SPH, not a stack estimate
            w1c=self.trace["w1c"],
            zero=self.zero,
            t0pending=[self.o, self.b],
            states=self.states,
            commands=self.commands,
            sender=self.sender,
            reads=self.reads,
            received=self.received,
            tx=bytes(self.output).decode("latin1"),
            switches=self.trigger,
            pulses=self.pulses,
            rows=self.rows,
            published=self.published,
            polls=len(self.polls),
            restarts=len(self.restarts),
            x44=self.fan,
            external=sha256(self.external).hexdigest(),
            bank=sha256(bank).hexdigest(),
        )


def run(source, archive, loader, objdump, root, official, mode, target):
    validate(root, official)
    simulate(source, archive, loader, objdump, root, mode, target, joint_dated.PINS, 0x3B2C0)


def simulate(source, archive, loader, objdump, root, mode, target, pins, constructor, trial=Route):
    assert (
        sha256(archive.read_bytes()).hexdigest()
        == "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
    )
    model = Path(sys.modules["avr_peripherals"].__file__)
    assert (
        sha256(model.read_bytes()).hexdigest()
        == "1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636"
    )
    ref = s.candidate_image(archive)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(joint_auto.PINS, pins))
        img = base.image(root, objdump, ref, constructor)
        base.observers(stack, ref, img)
        s.attach(img, loader, objdump)
        boot = s.timeout(img)
        boot.candidate = True
        assert (
            sha256(bytes(boot.r) + bytes(boot.mem)).hexdigest()
            == "bf2c1550570be9e55b27aa872ffd2f1b6e71377c445f24932df21ab7f34298f0"
        )
        saved, *_ = recovery_panel.first_boot(boot)
        assert (
            sha256(saved).hexdigest()
            == "8d7d8cf5bebd46ff42cb7b53540cb8d19446f56ce4816aaa9ed702a9c0ff1a2a"
        )
        bank = start.synthetic(saved, source)
        t = trial(boot, bank, mode)
        try:
            t.run(0, 225000000)
        except cold_boot.Done:
            target.write_text(json.dumps(t.record(bank), separators=(",", ":")) + "\n")
        else:
            raise AssertionError("incomplete route")
        finally:
            print(
                "RESULT",
                t.cy,
                hex(t.pc),
                t.xyz,
                len(t.pulses),
                t.pulses[-2:],
                bytes(t.output[-360:]),
                t.dms,
                len(t.commands),
                t.mem[0xAA2],
                t.mem[0x629],
                flush=True,
            )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 9:
        raise SystemExit(
            "Supply FW CI2992 BOOT OBJDUMP prepared-Solo-dir CI2994 MODE trace.json"
        )
    run(*(Path(x).resolve() for x in sys.argv[1:7]), sys.argv[7], Path(sys.argv[8]))
