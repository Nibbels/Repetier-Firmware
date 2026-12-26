"""Offline cold-start regression on the archived RF2000-X44 application.

One argument, the exact #2989 or #2988 Arduino ZIP. Execute byte zero,
CRT startup, the real recovery and command loop, PWM, RX and TX vectors.
All input is local to the interpreter. No serial device or upload support.

Functional test only. Assume released inputs, instantaneous I2C, internal
EEPROM, ADC and USART availability, a synthetic timebase and selected
interrupt invocations. No Timer1, overflow, watchdog expiry, LCD hardware,
electrical safety, bootloader, physical serial behavior or duration proof.
"""

import hashlib
import inspect
import json
from pathlib import Path
import sys
from zipfile import ZipFile

BOARD = "RF2000-X44"
PACKAGES = {
    "13c0ada2dd10c40e06dda2abf6f4d2d51837a0c64ee345e71faa74fa8f5b39e2": "9b6cb964735b47afbda15afed25a17e8fe996e81",
    "d54c0c85719cac0ee9d306e1fd1dc7a2a3d04f938aa0f8cca69046e920d152ef": "ce532c78757fd675aa8905cb166600bee2ee52e3",
}
ELF = "4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb"
HEX = "019d8209c40f0d118cc66a8f6a85e8781f331b3efb776eb8a3e89dbe84df7205"
INTERPRETER = "bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e"
PINS = (0x20, 0x23, 0x26, 0x29, 0x2C, 0x2F, 0x32, 0x100, 0x103, 0x106, 0x109)
# PORT latches. Keep X45 separate as Auto responds to stale sensors.
NEVER_HIGH = {
    0x22: 0x3C,  # PA2 E enable, PA3 X19, PA4 E step, PA5 X24
    0x25: 0x10,  # PB4 X4
    0x28: 0x30,  # PC4 X42, PC5 X44
    0x2B: 0x80,  # PD7 X enable
    0x2E: 0x24,  # PE2 X10, PE5 X39
    0x31: 0x4D,  # PF0 X step, PF2 Y enable, PF3 Z step, PF6 Y step
    0x102: 0x40,  # PH6 unused X8
    0x108: 0x01,  # PK0 Z enable
}


def image(path):
    with path.open("rb") as f:
        commit = PACKAGES[hashlib.file_digest(f, "sha256").hexdigest()]
    with ZipFile(path) as z:
        info = json.loads(z.read("summary.json"))
        assert info["sha"] == commit and not info["failures"]
        for extension, digest in [("elf", ELF), ("hex", HEX)]:
            data = z.read(f"{BOARD}/build/Repetier.ino.{extension}")
            assert hashlib.sha256(data).hexdigest() == digest
    print("COLD_INPUT", commit, BOARD, ELF, flush=True)
    return linked.Image(path, BOARD)


def boot_cpu():
    # Keep every linked opcode. Use a reset entry instead of a subroutine,
    # add instruction boundary observation, treat WDR as a one-cycle feed.
    body = inspect.getsource(linked.CPU.run)
    for old, new in (
        ("self.pc=pc;self.pushreturn(0x3fffe)", "self.pc=pc"),
        ("if pc==0x3fffe:break", "if self.boundary(pc):continue"),
        ("elif op=='nop'", "elif op in ('nop','wdr')"),
    ):
        assert body.count(old) == 1
        body = body.replace(old, new)
    scope = dict(linked=linked)
    exec("class Cpu(linked.CPU):\n" + body, scope)
    return scope["Cpu"]


tool = Path(__file__).resolve().parents[2] / "tools/avr-motion-diagnostics"
sys.path.insert(0, str(tool))
import linked_motion as linked

assert hashlib.sha256(Path(linked.__file__).read_bytes()).hexdigest() == INTERPRETER


class Done(Exception):
    pass


class Probe(boot_cpu()):
    # These are simulated inputs only, including deliberate rejection probes.
    requests = (b"M115", b"M105", b"M119", b"M105", b"M104 S100", b"M140 S60", b"G1 X1", b"M205")

    def __init__(self, img, present, bank, cause, markers=False):
        super().__init__(img)
        # Image also supports warm calls. Force the actual CRT to load .data.
        self.mem[0x200:] = bytes(len(self.mem) - 0x200)
        for pin in PINS:
            self.mem[pin] = 255
        self.mem[0x54] = cause
        self.cause = cause
        self.present = present
        self.output = bytearray()
        self.ee = bytearray(bank)
        self.programs = 0
        self.frames = []
        self.frame = []
        self.time = 0
        self.pending = bytearray()
        self.partitions = []
        self.rest = 0
        self.tick = 0
        # No valid mesh is needed to exercise version-marker revocation.
        self.markers = markers
        self.external = bytearray(b"\xff" * 32768)
        self.pointer = None
        self.writes = []
        if markers:
            # Leave one old version and two format-10 markers. Any other
            # external write, including a change to the selector, fails.
            for at, version in ((0x4000, 10), (0x4600, 9), (0x7600, 10)):
                self.external[at : at + 2] = bytes([version, 0])
        self.started = False
        self.interrupted = None
        self.case_on = False
        self.before_begin = False

    def read(self, a):
        if a in PINS:
            d = self.mem[a + 1]
            return (self.mem[a] & ~d) | (self.mem[a + 2] & d)
        return super().read(a)

    def transfer(self, v):
        # Finish each bus phase immediately. 0x51 board ID, 0x50 mesh,
        # 0x49 idle DMS. No write-cycle delay or electrical I2C claim.
        if v & 16:
            if self.frame and self.frame[0] == 0xA0 and len(self.frame) > 1:
                assert len(self.frame) in (3, 5)
                self.pointer = (self.frame[1] << 8) | self.frame[2]
                if len(self.frame) == 5:
                    assert self.markers and not self.started
                    assert self.pointer in (0x4000, 0x7600) and self.frame[3:] == [0, 0]
                    self.external[self.pointer : self.pointer + 2] = bytes(2)
                    self.writes.append(self.pointer)
            self.frames.append(self.frame)
            self.frame = []
            return 4
        if v & 32:
            assert not self.frame
            self.mem[0xB9] = 8
            return 132
        if not self.frame:
            d = self.mem[0xBB]
            assert d in (0xA2, 0xA0, 0xA1, 0x92, 0x93)
            self.frame.append(d)
            self.mem[0xB9] = 0x20 if d == 0xA2 and not self.present else (0x40 if d & 1 else 0x18)
        elif self.frame[0] & 1:
            if self.frame[0] == 0xA1:
                self.mem[0xBB] = self.external[self.pointer]
                self.pointer += 1
            else:
                self.mem[0xBB] = 255
            self.mem[0xB9] = 0x50 if v & 64 else 0x58
        else:
            self.frame.append(self.mem[0xBB])
            assert len(self.frame) <= (5 if self.frame[0] == 0xA0 else 3)
            self.mem[0xB9] = 0x28
        return v

    def write(self, a, v):
        v &= 255
        if a in NEVER_HIGH:
            assert not (v & NEVER_HIGH[a]), (hex(self.pc), hex(a), hex(v))
        if a == 0x31 and v & 16:
            self.case_on = True
        if 0x35 <= a <= 0x3A:
            self.mem[a] &= ~v
            return
        if a == 0x7A and v & 0x40:
            v = (v & ~0x40) | 0x10
            self.put(0x78, 977, 2)  # 23.0 C with the factory hotend and bed tables
        if a == 0x3F:
            offset = self.get(0x41, 2)
            if v & 1:
                self.mem[0x40] = self.ee[offset]
            if v & 2:
                assert 0x800 <= offset < 0xC00 and not self.started
                self.ee[offset] = self.mem[0x40]
                self.programs += 1
            v = 0
        if a == 0xBC and v & 128:
            v = self.transfer(v)
        if a == 0xC6:
            assert self.mem[0xC1] & 8
            self.output.append(v)
        super().write(a, v)

    def dialog(self):
        # UIDisplay 20x4, pinned against this image. Read actual Flash strings.
        ui = self.img.addr("uid")
        assert self.img.sizes["uid"] == 149 and self.get(ui + 2) == 1
        for offset, expected in zip(
            (130, 132, 134, 136),
            (b"Information:", b"EEPROM recovery", b"Verify defaults", b"OK to confirm"),
            strict=True,
        ):
            address = self.get(ui + offset, 2)
            assert self.img.flash[address : address + len(expected) + 1] == expected + b"\0"
        assert self.get(0x7C3) == 0  # outputsAdmitted

    def boundary(self, pc):
        if pc in (0x84A6, 0x84B4, 0x8516, 0x857C):
            # External clock inputs replace only delayMicroseconds, micros,
            # delay and millis. No inference about wall time or expiry.
            self.time += 1 if self.started else 60
            if pc == 0x84A6:
                self.time += self.pair(24)
            if pc == 0x8516:
                self.time += int.from_bytes(self.r[22:26], "little") * 1000
            if pc in (0x84B4, 0x857C):
                answer = self.time if pc == 0x84B4 else self.time // 1000
                self.r[22:26] = answer.to_bytes(4, "little")
            self.pc = self.popreturn()
            return True
        if pc == 0x3530C and not (self.mem[0xC1] & 32):
            assert not self.present
            raise Done
        if pc == 0x35620:
            # The three disable calls attempt position reports before
            # begin. With TX disabled, model no pre-init retirement.
            self.before_begin = bool(self.symget("UsbSerial::blockingTxFailed_"))
        if pc == 0x35AF6 and not self.started:
            self.dialog()
            self.started = True
            self.time = 1100000
        if self.interrupted is not None and len(self.return_stack) == self.interrupted:
            self.interrupted = None
        if self.interrupted is not None or not self.flag(7):
            return False
        if self.mem[0xC1] & 40 == 40:
            vector = 26
        elif self.started and self.tick < 391:
            vector = 22
            self.tick += 1
            self.time += 256
            self.put(0x94, self.tick * 16, 2)
        elif not self.pending:
            if pc != 0x35AF6:
                return False
            if self.rest:
                self.rest -= 1
                self.time += 112
                return False
            self.rest = 5
            self.dialog()
            self.partitions.append(len(self.output))
            i = len(self.partitions) - 1
            if i == len(self.requests):
                raise Done
            self.pending.extend(self.requests[i] + b"\n")
            vector = 25
        else:
            vector = 25
        if vector == 25:
            assert self.mem[0xC1] & 0x90 == 0x90
            self.mem[0xC6] = self.pending.pop(0)
        self.interrupted = len(self.return_stack)
        self.setflag(7, False)
        self.pushreturn(pc)
        self.pc = vector * 4
        return True

    def verify(self):
        try:
            self.run(0, 6000000)
        except Done:
            pass
        assert not self.edges and self.mem[0xC1] == 0x98
        assert self.mem[0xC2] == 6 and self.get(0xC4, 2) == 3
        assert not self.symget("UsbSerial::lossFlags_")
        assert not self.symget("UsbSerial::blockingTxFailed_")
        if not self.present:
            assert self.frames and all(f == [0xA2] for f in self.frames)
            assert not self.started and not self.programs
            assert self.output == b"Error:Wrong Firmware\r\n"
            return
        assert self.started and self.tick == 391 and self.case_on and not (self.mem[0x31] & 16)
        assert self.frames[0] == [0xA2]
        if self.markers:
            assert self.writes == [0x4000, 0x7600]
            assert self.external[0x4600:0x4602] == bytes([9, 0])
        else:
            assert [f for f in self.frames if f[0] == 0xA0] == [[0xA0, x, 0] for x in range(64, 125, 6)]
            assert self.frames.count([0xA1]) == 11
        expected = [
            "",
            "start",
            "Info:PowerUp" if self.cause else "Info:Unknown Reset",
            "Error:EEPROM recovery: verify defaults; acknowledge settings",
            "EEPROM alert mask: 4194303",
            "Bed max. Temp. unset; Configuration > Temperatures > Bed",
            "Start Watchdog",
            "Bed mesh has no valid slot selection. Select Off or scan a new mesh.",
        ]
        assert self.output[: self.partitions[0]].decode().splitlines() == expected
        replies = []
        for a, b in zip(self.partitions, self.partitions[1:]):
            ack, *reply = self.output[a:b].decode().splitlines()
            assert ack == "ok 0"
            replies.append(reply)
        version, temperature, endstops, throttled, hot, bed, move, settings = replies
        assert len(version) == 1 and version[0].startswith("FIRMWARE_NAME:Repetier_2.04.00 ")
        assert version[0].endswith(" MACHINE_TYPE:RF2000 EXTRUDER_COUNT:1 REPETIER_PROTOCOL:3")
        assert temperature == ["T:23.0 /0 @:0 B:23.0 /0 B@:0 C:24.2 /0 C@:0"]
        assert not throttled
        assert endstops == hot == bed == move == ["Error:EEPROM settings not acknowledged"]
        assert [line for line in settings if not line.startswith("EPR:")] == [
            "Error:Z-offset profile unavailable"
        ]
        for pos, value in (
            (2322, 3),
            (2386, 3),
            (2403, 0),
            (2787, 0),
            (2788, 0),
            (2789, 0),
            (2790, 2),
        ):
            assert sum(s.startswith(f"EPR:0 {pos} {value} ") for s in settings) == 1
        print(
            "COLD_RECOVERY",
            self.cause,
            "writes",
            self.programs,
            "preInitBackpressure",
            self.before_begin,
            "reports",
            len(replies),
            "releaseProof=False",
            flush=True,
        )


def main(path):
    img = image(path)
    blank = b"\xff" * 4096
    Probe(img, False, blank, 1).verify()
    first = Probe(img, True, blank, 1)
    first.verify()
    assert first.programs and first.ee[:2048] == blank[:2048]
    again = Probe(img, True, first.ee, 0)
    again.verify()
    assert again.ee == first.ee and not again.programs
    # Exercise nonempty unrelated banks and an incompatible settings area.
    # This deterministic pattern is not a dump of a particular legacy device.
    pattern = bytes((i * 13 + i // 32) & 255 for i in range(4096))
    used = Probe(img, True, pattern, 1, markers=True)
    used.verify()
    assert used.ee[:0x800] == pattern[:0x800] and used.ee[0xC00:] == pattern[0xC00:]
    assert used.programs and used.output == first.output
    print("COLD_MARKERS", used.writes, "releaseProof=False")
    print("COLD_BOOT 4 cases PASS releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply the #2989 or #2988 Arduino ZIP with assertions enabled")
    main(Path(sys.argv[1]))
