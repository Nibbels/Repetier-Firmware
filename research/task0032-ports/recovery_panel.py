"""RF2000 single, Arduino #2990. Test actual key scan, LCD, recovery and X44.

Three local inputs in order: Arduino ZIP, pinned Mega bootloader HEX and
the trusted avr-objdump executable. Requires adjacent startup_serial.py
(or its directory on PYTHONPATH). No device access or injected commands.

Use the same bootloader handoff for each power-up, cold inputs and synthetic
ADC counts. As in cold_boot.py, timing and peripherals are modeled. Run
Timer0 COMPB in groups, servicing the command loop between groups. Model the
Timer3 counter, not its overflow interrupt. No other timer ISR or watchdog
expiry. No claim about physical switches, LCD, USB, cooling or thermistors.
"""

import binascii
from collections import namedtuple
from pathlib import Path
import struct
import sys
import zlib

import cold_boot
import startup_serial as startup

# ATmega2560 PING5 (OK), PINL7 (previous), low while pressed.
KEYS = {"K": (0x32, 5), "U": (0x109, 7)}
# An early held OK, release, genuine acknowledgement, then menu navigation.
PRESSES = "KK-K-K-U-U-K-U-U-U-K-U-U-K-"
RENDER = (0, 0x40, 0x14, 0x54)
RECOVERY = (b"Information:", b"EEPROM recovery", b"Verify defaults", b"OK to confirm")
ALERTS = 0x3FFFFF
BED = 1 << 11
PORTS = 1 << 19
# Compare adjacent simulated samples on each side of the firmware threshold.
ADC = [(977, 977), (890, 977), (889, 977), (890, 977),
       (977, 890), (977, 889), (977, 890), (977, 977)]


def integrity(ee, alerts, mode):
    """Check all 21 records independently of the AVR implementation."""
    ident = ee[0x800:0x808]
    assert ident == bytes.fromhex("524658b70600100e")
    assert binascii.crc_hqx(ident, 65535) == int.from_bytes(ee[0x808:0x80A], "little")
    assert ee[0x816] == 0xA5 and ee[0x81F] == 0x5A
    assert ee[0x817:0x81F] == struct.pack("<II", alerts, alerts ^ 0xFFFFFFFF)
    assert ee[0x963] == 0  # no bed commissioning
    assert ee[0xAE3:0xAE8] == bytes([0, 0, mode, 2, 0])
    master = bytearray(ident)
    for record in range(1, 22):
        start = 0x800 + 32 * (23 if record == 19 else record)
        n = ee[start + 2]
        assert 0 < n <= 29
        block = ident + bytes([record, n]) + ee[start + 3 : start + 3 + n]
        crc = ee[start : start + 2]
        assert binascii.crc_hqx(block, 65535) == int.from_bytes(crc, "little")
        master += bytes([record]) + crc
    assert zlib.crc32(master) == int.from_bytes(ee[0x80A:0x80E], "little")


Frame = namedtuple("Frame", "level item page admit alerts mode bank rows temperatures")


class Panel(startup.Serial):
    # Never use the ordinary cold_boot rejection probes after acknowledgement.
    requests = ()

    def __init__(self, loader, keys, bank=None, samples=None):
        super().__init__(loader, bank=bank)
        self.keys = keys
        self.samples = samples or [(977, 977)] * len(keys)
        assert len(keys) == len(self.samples)
        self.stage = -1
        self.remaining = 0
        self.yield_loop = False
        self.ticks = 0
        self.actions = []
        self.ack = []
        self.save = []
        self.programmed = []
        self.fan = []
        self.lcd = bytearray(128)
        self.cursor = None
        self.frames_seen = {}
        self.ui = self.img.addr("uid")
        self.heaters = self.img.addr("tempController")
        assert self.img.find("lcdWriteByte(") == 0x3454A
        assert self.img.find("EEPROM::storePortMode(") == 0x3006C
        assert self.img.find("UIDisplay::acknowledgeRecoveryDialog(") == 0x9440
        assert self.img.find("UIDisplay::executeAction(int) [clone") == 0x12FA0

    def read(self, a):
        assert a != startup.UDR  # No host input.
        return super().read(a)

    def write(self, a, v):
        if a == 0x3F and v & 2 and self.started:
            # Like Probe.write but allow the two deliberate menu transactions.
            at = self.get(0x41, 2)
            assert self.keys == PRESSES and self.stage in (3, 25)
            assert 0x80A <= at <= 0x81F or at in (0xAE0, 0xAE1, 0xAE5)
            self.ee[at] = self.mem[0x40]
            self.programs += 1
            self.programmed.append((self.stage, at, bytes(self.ee)))
            v = 0
        if a == 0x28:  # PORTC, PC5 is X44. Keep PC4/X42 off.
            assert not v & 16
            if (self.mem[a] ^ v) & 32:
                assert self.mem[0x27] & 32  # DDRC drives the output
                self.fan.append((self.ticks, int(bool(v & 32))))
            if v & 32:
                cold_boot.linked.CPU.write(self, a, v)
                return
        super().write(a, v)
        if a == 0x7A and v & 0x40 and self.stage >= 0:
            # Feed ADCL/H for the selected multiplexer channel only.
            channel = (self.mem[0x7C] & 7) + (self.mem[0x7B] & 8)
            assert channel in (12, 13, 15)
            if channel in (13, 15):
                self.put(0x78, self.samples[self.stage][channel == 15], 2)

    def capture(self):
        menu = self.get(self.ui + 2)
        readings = []
        for i in range(2):
            addr = self.get(self.heaters + i * 2, 2)
            index, sensor, _, raw, value, target = struct.unpack_from("<BBHhff", self.mem, addr)
            assert index == i and sensor == 3 and target == 0
            if self.stage >= 0:
                assert raw == 4 * self.samples[self.stage][i]
            readings.append(value)
        assert not self.mem[self.img.addr("TemperatureController::bedLimit_")]
        assert self.mem[0x7FA:0x7FE] == bytes(4)
        assert self.mem[0x27] & 32
        self.frames_seen[self.stage] = Frame(
            menu, self.get(self.ui + 3 + menu), self.get(self.ui + 9 + 2 * menu, 2),
            self.get(0x7C3), self.get(0x225, 4), self.mem[0x7FE], bytes(self.ee),
            tuple(bytes(self.lcd[x : x + 20]).rstrip() for x in RENDER), readings,
        )

    def boundary(self, pc):
        if pc == 0x3454A and self.started:
            # Observe the real LCD driver call, before splitting into nibbles.
            c, rs = self.r[24], self.r[22]
            if not rs:
                self.cursor = c & 127 if c & 128 else None
            elif self.cursor is not None:
                self.lcd[self.cursor] = c
                self.cursor += 1
        elif pc == 0x12FA0:
            self.actions.append((self.stage, self.pair(24)))
        elif pc == 0x9440:
            self.ack.append(self.stage)
        elif pc == 0x3006C:
            self.save.append((self.stage, self.r[24], self.r[22]))
        if pc != self.loop:
            return super().boundary(pc)
        if not self.started:
            self.started = True
            self.tick = 391  # this class owns all COMPB scheduling
            self.time = 1100000
        if self.interrupted is not None and len(self.return_stack) == self.interrupted:
            self.interrupted = None
        assert self.interrupted is None and self.flag(7)
        if self.mem[startup.B] & 0x28 == 0x28:
            return super().boundary(pc)  # retire TX via the real ISR
        if self.yield_loop:
            self.yield_loop = False
            return False
        if not self.remaining:
            self.capture()
            self.stage += 1
            if self.stage == len(self.keys):
                raise cold_boot.Done
            key = self.keys[self.stage]
            for a, bit in KEYS.values():
                assert not self.mem[a + 1] & (1 << bit)
                self.mem[a] |= 1 << bit
            if key != "-":
                a, bit = KEYS[key]
                self.mem[a] &= ~(1 << bit)
            self.remaining = 391
        # 391 COMPB services, each key held for about one modeled 100 ms
        # interval. One foreground visit after three, then every four IRQs.
        self.interrupted = len(self.return_stack)
        self.time += 256
        self.ticks += 1
        self.put(0x94, self.ticks * 16, 2)
        self.setflag(7, False)
        self.pushreturn(pc)
        self.pc = 22 * 4
        self.remaining -= 1
        self.yield_loop = self.remaining % 4 == 0
        return True

    def play(self):
        try:
            self.run(0, 65000000)
        except cold_boot.Done:
            pass
        assert self.stage == len(self.keys) and self.ticks == 391 * len(self.keys)
        assert not self.edges and not self.writes and not self.pending
        assert self.ready and not self.before_begin and not self.udr_writes
        assert not self.symget("UsbSerial::lossFlags_")
        assert not self.symget("UsbSerial::blockingTxFailed_")
        errors = [line for line in self.output.splitlines() if line.startswith(b"Error:")]
        assert errors == ([b"Error:EEPROM recovery: verify defaults; acknowledge settings"]
                          if self.frames_seen[-1].admit == 0 else [])
        assert b"Bed max. Temp. unset" in self.output
        return self.frames_seen


def first_boot(loader):
    test = Panel(loader, PRESSES)
    f = test.play()
    assert test.programs == 331 + 6 + 15 and not test.fan
    # Pressing OK during the first redraw and continuing to hold it
    # never acknowledges the dialog. A new press after release does.
    assert test.actions == [
        (i, 1001 if key == "K" else 2)
        for i, key in enumerate(PRESSES) if key != "-" and i != 1
    ]
    assert test.ack == [3] and test.save == [(25, 2, 2)]
    assert [s for s, _, _ in test.programmed] == [3] * 6 + [25] * 15
    original = f[-1].bank
    accepted = f[3].bank
    saved = f[25].bank
    integrity(original, ALERTS, 0)
    integrity(accepted, BED, 0)
    integrity(saved, BED, 2)
    assert all(f[i].bank == original and f[i].rows == RECOVERY for i in range(3))
    assert all(f[i].bank == accepted for i in range(3, 25))
    assert f[26].bank == saved
    for i, frame in f.items():
        assert frame.admit == (i >= 3)
        assert frame.alerts == (ALERTS if i < 3 else BED)
        assert frame.mode == (0 if i < 25 else 2)
    assert f[4].rows[3] == b"Bed max unset"
    for i, level, item, page, label in (
        (10, 1, 10, 0x4E59, b"Configuration"),
        (18, 2, 7, 0x4C5C, b"Ports"),
        (24, 3, 4, 0x4A0E, b"X44 Off"),
        (26, 3, 4, 0x4A0E, b"X44 Auto"),
    ):
        assert f[i][:3] == (level, item, page)
        assert sum(row.startswith(b"\0" + label) for row in f[i].rows) == 1
    assert f[26].rows == (b" X19 Off", b" X42 Off", b"\0X44 Auto", b" X45 Auto")
    diff = {i for i in range(len(accepted)) if accepted[i] != saved[i]}
    assert diff == {0x80A, 0x80B, 0x80C, 0x80D, 0x810, 0x814, 0xAE0, 0xAE1, 0xAE5}
    print("PANEL_SAVE", test.ack, test.save, "writes", test.programs, "X44 Off -> Auto",
          "releaseProof=False", flush=True)
    # Use the actual EEPROM images immediately after specific byte writes,
    # never a guessed transaction boundary or a fabricated EEPROM fault.
    before_ack = test.programmed[4]
    after_mode = test.programmed[12]
    assert before_ack[:2] == (3, 0x81C)
    assert after_mode[:2] == (25, 0xAE5)
    assert after_mode[2][0xAE5] == 2 and after_mode[2][0x816] == 0x5A
    return saved, before_ack[2], after_mode[2]


def interrupted(loader, bank, expected, repairs):
    test = Panel(loader, "-", bank)
    f = test.play()
    assert test.programs == repairs and not test.fan
    assert not test.actions and not test.ack and not test.save
    assert f[0].rows == RECOVERY and f[0].alerts == expected
    assert f[0].mode == 0 and not f[0].admit
    integrity(f[0].bank, expected, 0)
    print("PANEL_INTERRUPTED", hex(expected), "repair writes", test.programs,
          "X44 Off releaseProof=False", flush=True)


def restored(loader, bank):
    test = Panel(loader, "-" * len(ADC), bank, ADC)
    f = test.play()
    assert not test.actions and not test.ack and not test.save
    assert not test.programs and test.ee == bank
    assert all(x.mode == 2 and x.admit and x.alerts == BED for x in f.values())
    assert b"EEPROM recovery" not in test.output
    assert test.fan == [(0, 1), (391, 0), (1173, 1), (1564, 0), (2346, 1), (2737, 0)]
    for i, counts in enumerate(ADC):
        for reading, count in zip(f[i].temperatures, counts, strict=True):
            low, high = {977: (22.95, 22.97), 890: (49.98, 49.99), 889: (50.21, 50.23)}[count]
            assert low < reading < high
    print("PANEL_RESTART writes", test.programs, "X44 Auto", test.fan,
          "releaseProof=False", flush=True)


def exercise(loader):
    loader.candidate = True
    saved, ack, mode = first_boot(loader)
    restored(loader, saved)
    interrupted(loader, ack, ALERTS, 5)
    interrupted(loader, mode, BED | PORTS | 1, 7)
    print("PANEL_RECOVERY 4 cases PASS releaseProof=False", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply Arduino ZIP, Mega2560 bootloader HEX and avr-objdump")
    archive, loader, objdump = map(Path, sys.argv[1:])
    img = startup.candidate_image(archive)
    startup.attach(img, loader, objdump)
    exercise(startup.timeout(img))
