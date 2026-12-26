"""Compare four application startups at serial handoff and the first command loop.

Use the canonical #2989 and successor Arduino ZIPs, in order. The GPIO checks
use actual AVR latches. As in cold_boot, clocks, ADC, TWI, EEPROM and TX
availability are synthetic. No external pin, elapsed time or motion proof.
"""
import hashlib
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import cold_boot as cold


PREVIOUS = "13c0ada2dd10c40e06dda2abf6f4d2d51837a0c64ee345e71faa74fa8f5b39e2"
# All three interpreter inputs. Drop only the variable objdump path header.
CURRENT = {
    "RF1000": "b44254bb8e597ba20aa3150755f22af316a415a9b1ea483b63b71cada7b9fc06",
    "RF2000": "afd47f0c4bbccd5c575abf1d915db41a890d928276557f2815c4a226d86d3e17",
    "RF2000v2": "bed6534e8da83815fabf52da320593f2abb4cd15f94bcc1b11374cc64e461936",
    "RF2000-X44": "108646bbcc9f6c33762722f020e75761f249ccb9c3cd636d2708c4217dec9683",
}
# PORT address -> (active-high enable mask, logical axis).
ENABLE = {0x2B: (128, 1), 0x31: (4, 2), 0x108: (1, 4)}


def idle(board):
    pins = dict(cold.NEVER_HIGH)
    if board == "RF1000":
        pins.pop(0x28)  # no X42/X44
        pins.pop(0x2E)  # PE5 endstop
        pins[0x102] |= 32  # bed on PH5
        pins[0x31] &= ~8
        pins[0x10B] = 8  # PL3 Z step
    if board in ("RF2000", "RF2000v2"):
        pins[0x28] |= 0x82  # second extruder
    return pins


class Startup(cold.Probe):
    def __init__(self, img, new, bank):
        super().__init__(img, img.board != "RF1000", bank, 0)
        self.new = new
        self.mem[0xC0:0xC6] = bytes([32, 24, 6, 0, 16, 0])
        self.mem[0x5C] = 1
        self.sreg = 0x82
        self.begin = img.symbols["UsbSerial::begin()"]
        self.on = False
        self.clocks = {img.symbols[k]: k for k in ("delayMicroseconds", "micros", "delay", "millis")}
        self.stop = img.find("serviceTransportFailure()")
        self.snapshots = []
        self.outputs = 0
        self.latches = 0
        self.before = 0

    def snapshot(self):
        img = self.img
        fields = {
            n: bytes(self.mem[img.addr(n):img.addr(n) + img.sizes[n]])
            for n, pc in img.symbols.items()
            if pc >= 0x800200 and img.sizes[n] and (n.startswith("Printer::") or n == "motorWake")
        }
        assert fields["motorWake"] == bytes(6)
        assert fields["Printer::xyMotion"] == bytes(36)
        assert all(fields["Printer::" + key] for key in ("layers", "zMotion", "pause"))
        assert self.outputs == 7 and not self.edges
        for port, (mask, _) in ENABLE.items():
            assert self.mem[port - 1] & mask and not self.mem[port] & mask
        self.snapshots.append(fields)

    def write(self, a, v):
        if a in ENABLE and not self.on:
            mask, axis = ENABLE[a]
            assert not v & mask
            if not self.mem[a - 1] & mask:
                self.latches |= axis
        if a + 1 in ENABLE:
            mask, axis = ENABLE[a + 1]
            if v & mask:
                assert not self.mem[a + 1] & mask
                assert not self.new or self.latches & axis
                self.outputs |= axis
        if not self.on and a == 0xC1 and v & 32:
            self.before += 1
            assert not self.new
        super().write(a, v)

    def boundary(self, pc):
        if pc in self.clocks:
            name = self.clocks[pc]
            self.time += 60
            if name == "delayMicroseconds":
                self.time += self.pair(24)
            elif name == "delay":
                self.time += int.from_bytes(self.r[22:26], "little") * 1000
            else:
                value = self.time if name == "micros" else self.time // 1000
                self.r[22:26] = value.to_bytes(4, "little")
            self.pc = self.popreturn()
            return True
        if pc == self.begin:
            assert not self.on and not self.output and self.before == (0 if self.new else 1)
            assert bool(self.symget("UsbSerial::blockingTxFailed_")) != self.new
            self.snapshot()
            self.on = True
        if pc == self.stop:
            assert self.on and self.output.startswith(b"\r\nstart\r\n")
            assert self.mem[0xC1] == 0x98 and not self.symget("UsbSerial::blockingTxFailed_")
            self.snapshot()
            raise cold.Done()
        # This comparison assumes no TX retirement with the transmitter
        # disconnected. startup_serial.py exercises the actual UDRE gate.
        if self.interrupted is not None and len(self.return_stack) == self.interrupted:
            self.interrupted = None
        if self.interrupted is None and self.flag(7) and self.mem[0xC1] & 40 == 40:
            self.interrupted = len(self.return_stack)
            self.setflag(7, False)
            self.pushreturn(pc)
            self.pc = 26 * 4
            return True
        return False


def run(img, new, bank):
    cpu = Startup(img, new, bank)
    with patch.object(cold, "NEVER_HIGH", idle(img.board)):
        try:
            cpu.run(0, 6000000)
        except cold.Done:
            pass
    assert len(cpu.snapshots) == 2
    return cpu


def both(old, new, board):
    previous = cold.linked.Image(old, board)
    current = cold.linked.Image(new, board)
    bank = bytes([255]) * 4096
    for repeat in (False, True):
        a, b = run(previous, False, bank), run(current, True, bank)
        assert a.ee == b.ee and a.output == b.output and a.frames == b.frames
        assert a.programs == b.programs and bool(b.programs) != repeat
        bank = bytes(b.ee)
        # Three runtime shutdowns used to mark idle SenseOffset evidence
        # dirty before EEPROM setup. This difference must be gone by the
        # first command loop, including after a repeat boot.
        before, after = a.snapshots[0], b.snapshots[0]
        field = "Printer::senseOffsetControl"
        assert before[field][7] == 3 and after[field][7] == 0
        expected = before[field][:7] + bytes(1) + before[field][8:]
        assert {**before, field: expected} == after
        assert a.snapshots[1] == b.snapshots[1]
        print("START_AXES", board, "repeat", repeat, "writes", b.programs,
              "fields", len(after), "PASS releaseProof=False", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Supply previous and current Arduino ZIPs with assertions enabled")
    old, new = map(Path, sys.argv[1:])
    with old.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == PREVIOUS
    with ZipFile(new) as z:
        assert len(set(z.namelist())) == len(z.namelist())
        for board, digest in CURRENT.items():
            root = board + "/"
            payload = z.read(root + "build/Repetier.ino.hex") + z.read(root + "symbols.txt")
            blank, header, body = z.read(root + "disassembly.txt").split(b"\n", 2)
            assert not blank and header.endswith(b"Repetier.ino.elf:     file format elf32-avr")
            assert hashlib.sha256(payload + body).hexdigest() == digest
    for board in CURRENT:
        both(old, new, board)
