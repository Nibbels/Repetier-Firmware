"""Offline fresh-session witness after a terminal transport fault, RF2000-X44.

Supply only the official #2994 Arduino ZIP. Execute application address zero,
real controller code, command loop, serial vectors and grouped COMPB. Simulated
board ID, TWI, EEPROM, temperatures, keys and time. No physical UART clock,
bootloader, watchdog expiry, IRQ timing, live movement or reset stimulus.
This is a new idle fixture, not a continuation of the N169 motion trace.
"""

import json
import sys
from collections import Counter
from copy import deepcopy
from hashlib import file_digest, sha256
from pathlib import Path
from zipfile import ZipFile

import cold_boot
import recovery_panel as panel

BOARD = "RF2000-X44"
ZIP = "3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4"
SHA = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
ELF = "044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0"
FLASH = "3896e5ce44b12cecdc7e1ac22b267f2eeeb933acc81129c5a7f4f9281ce337dc"
LOOP, ADMITTED, RETURNED = 0x362D8, 0x363E0, 0x21C4C
TERMINAL, LOSS, QUEUE, RX = 0xAA2, 0x629, 0x16EC, 0x526
SLOTS, FRAME = 0x1690, 0x724
A, B, UDR = 0xC0, 0xC1, 0xC6
QUERY = b"M115\n"
REJECT = b"M105\nM115\nM110\nM112\nM999\n"


def linked(path):
    with path.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == ZIP
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        s = json.loads(z.read("summary.json"))
        assert s["sha"] == SHA and s["build_profile"] == "standard-recovery" and not s["failures"]
        assert (
            s["targets"][BOARD]["elf_sha256"]
            == sha256(z.read(BOARD + "/build/Repetier.ino.elf")).hexdigest()
            == ELF
        )
    img = cold_boot.linked.Image(path, BOARD)
    assert sha256(img.flash).hexdigest() == FLASH
    assert (
        img.addr("Printer::printJob") + 5 == TERMINAL and img.addr("UsbSerial::lossFlags_") == LOSS
    )
    assert img.addr("UsbSerial::rx_") == RX and img.sizes["UsbSerial::rx_"] == 258
    for tag, start, size in (
        ("commandQueueE.", SLOTS, QUEUE - SLOTS + 1),
        ("5frameE.", FRAME, 101),
    ):
        assert [(img.addr(k), img.sizes[k]) for k in img.symbols if tag in k] == [(start, size)]
    assert img.code[0x2F194][:3] == (4, "lds", ("r24", "0x00C0"))
    assert img.code[0x2F198][:3] == (4, "lds", ("r18", "0x00C6"))
    for pc, name in (
        (LOOP, "serviceTransportFailure()"),
        (ADMITTED - 4, "GCodeInput::readFromSerial()"),
        (ADMITTED, "GCodeInput::serviceEmergencyInput()"),
        (RETURNED - 4, "Printer::stopForForegroundFault("),
        (0x363BC, "GCodeInput::readFromSerial()"),
        (0x363C0, "GCodeInput::popCurrentCommand()"),
        (0x36496, "Commands::executeGCode("),
        (0x3649A, "GCodeInput::popCurrentCommand()"),
    ):
        assert img.code[pc][:2] == (4, "call") and name in img.code[pc][3]
    return img


class Pause(Exception):
    pass


class Session(cold_boot.Probe):
    def __init__(self, img, bank, previous=None):
        super().__init__(img, True, bank, 1)
        if previous is not None:
            self.mem[0x200:] = previous.mem[0x200:]
            self.external[:] = previous.external
        self.mem[A] = 0x20
        self.clocks = {
            img.symbols[k]: k for k in ("delayMicroseconds", "micros", "delay", "millis")
        }
        self.lcd_call = img.find("lcdWriteByte(")
        self.lcd = bytearray(128)
        self.cursor = None

        def executable(tag):
            (pc,) = [
                v for k, v in img.symbols.items() if tag in k and "__c" not in k and v in img.code
            ]
            return pc

        self.watch = {
            executable(tag): key
            for key, tag in (
                ("stop", "Printer::stopForForegroundFault("),
                ("dispatch", "Commands::executeGCode("),
                ("reset", "Commands::emergencyStop()"),
                ("serial_reset", "resetFromSerial()"),
                ("ack", "UIDisplay::acknowledgeRecoveryDialog("),
                ("read", "GCodeInput::readFromSerial()"),
                ("pop", "GCodeInput::popCurrentCommand()"),
                ("init", "UsbSerial::begin()"),
            )
        }
        self.visits = Counter()
        self.pending_rx = []
        self.received = []
        self.changes = []
        self.programmed = []
        self.pwm = 0
        self.cut = None
        self.leave = False

    def read(self, addr):
        if addr == UDR:
            # Probe sees the post-instruction PC. Status must still be held
            # in r24 from the preceding LDS when the real RX ISR reads UDR.
            assert self.interrupted is not None and self.pc == 0x2F19C
            assert self.r[24] == self.mem[A] and self.mem[A] & 0x80
            self.received.append((self.mem[UDR], self.mem[A] & 0x1C))
            self.mem[A] &= 0x63
        return super().read(addr)

    def write(self, addr, value):
        if addr == A:
            assert value == 0
            return
        if addr == 0x3F and value & 2 and self.started:
            at = self.get(0x41, 2)
            assert self.visits["ack"] == 1 and not self.mem[TERMINAL]
            self.programmed.append(at)
            self.ee[at] = self.mem[0x40]
            self.programs += 1
            value = 0
        if addr in (TERMINAL, LOSS, QUEUE) and value != self.mem[addr]:
            self.changes.append((addr, value))
        super().write(addr, value)

    def boundary(self, pc):
        if pc in self.clocks:
            name = self.clocks[pc]
            self.time += 1 if self.started else 60
            if name == "delayMicroseconds":
                self.time += self.pair(24)
            elif name == "delay":
                self.time += int.from_bytes(self.r[22:26], "little") * 1000
            else:
                value = self.time if name == "micros" else self.time // 1000
                self.r[22:26] = value.to_bytes(4, "little")
            self.pc = self.popreturn()
            return True
        if self.interrupted is not None and len(self.return_stack) == self.interrupted:
            self.interrupted = None
        if self.interrupted is None and self.flag(7):
            if self.mem[B] & 0x28 == 0x28:
                vector = 26
            elif self.pending_rx:
                vector = 25
                assert self.mem[B] & 0x90 == 0x90 and not self.mem[A] & 0x80
                byte, status = self.pending_rx.pop(0)
                self.mem[UDR] = byte
                self.mem[A] |= 0x80 | status
            elif self.pwm:
                assert self.mem[0x6E] & 4
                vector = 22
                self.tick += 1
                self.pwm -= 1
                self.time += 256
                self.put(0x94, self.tick * 16, 2)
            else:
                vector = None
            if vector:
                self.interrupted = len(self.return_stack)
                self.setflag(7, False)
                self.pushreturn(pc)
                self.pc = 4 * vector
                return True
        if self.interrupted is not None:
            return False
        if pc == self.cut and not self.leave:
            assert not self.pending_rx and not self.pwm and self.flag(7)
            raise Pause
        self.leave = False
        if pc in self.watch:
            self.visits[self.watch[pc]] += 1
        if pc == self.lcd_call and self.started:
            byte, rs = self.r[24], self.r[22]
            if not rs:
                self.cursor = byte & 127 if byte & 128 else None
            elif self.cursor is not None:
                self.lcd[self.cursor] = byte
                self.cursor += 1
        return False

    def advance(self, until=LOOP, *, rx=b"", status=0, ticks=0):
        self.cut = until
        self.leave = self.pc == until
        count = len(self.received)
        request = [(byte, status if i == 0 else 0) for i, byte in enumerate(rx)]
        self.pending_rx = list(request)
        self.pwm = ticks
        try:
            self.run(self.pc, 6000000)
        except Pause:
            pass
        assert self.pc == until and self.received[count:] == request
        assert (
            not self.edges and not self.writes and not self.symget("UsbSerial::blockingTxFailed_")
        )

    def boot(self):
        self.advance()
        self.started = True
        self.time = 1100000
        assert self.mem[B] == 0x98 and self.get(0xC4, 2) == 3 and self.visits["init"] == 1
        assert not self.mem[LOSS] and not self.mem[TERMINAL] and not self.mem[QUEUE]
        assert self.output.startswith(b"\r\nstart\r\n")
        # No stale command, incomplete frame or RX payload may survive the CRT.
        assert not self.received and not any(self.mem[RX : RX + 258])
        assert not any(self.mem[SLOTS : QUEUE + 1]) and not any(self.mem[FRAME : FRAME + 101])

    def key(self, key):
        addr, bit = panel.KEYS["K"]
        assert not self.mem[addr + 1] & (1 << bit)
        if key == "K":
            self.mem[addr] &= ~(1 << bit)
        else:
            assert key == "-"
            self.mem[addr] |= 1 << bit
        for n in [3] + [4] * 97:
            self.advance(ticks=n)

    def screen(self):
        return tuple(bytes(self.lcd[x : x + 20]).rstrip() for x in panel.RENDER)


ACK = b"ok 0\r\n"
VERSION = (
    b"FIRMWARE_NAME:Repetier_2.04.00 COMPILED:Dec 27 2026 "
    b"FIRMWARE_URL:https://github.com/Nibbels/Repetier-Firmware "
    b"PROTOCOL_VERSION:1.0 MACHINE_TYPE:RF2000 EXTRUDER_COUNT:1 REPETIER_PROTOCOL:3\r\n"
)
REPORT = (
    b"RequestStop:",
    b"// action:cancel",
    b"fatal: COMMUNICATION LOST",
    b"!! COMMUNICATION LOST",
    b"Error: COMMUNICATION LOST",
)
DISPLAY = (b"COMMUNICATION", b"PRINT STOPPED", b"CHECK SERIAL", b"RESTART PRINTER")


def admitted(img):
    c = Session(img, b"\xff" * 4096)
    c.boot()
    panel.integrity(c.ee, panel.ALERTS, 0)
    assert c.programs == 331
    for i, k in enumerate(panel.PRESSES[:5]):
        c.key(k)
        if i < 3:
            assert c.screen() == panel.RECOVERY and not c.programmed
    assert c.visits["ack"] == 1 and c.programmed == [
        0x817,
        0x818,
        0x819,
        0x81B,
        0x81C,
        0x81D,
    ]
    panel.integrity(c.ee, panel.BED, 0)
    # One accepted M115, another intact M115 still unread in the RX ring.
    start = len(c.output)
    c.advance(ADMITTED, rx=QUERY * 2)
    assert c.changes == [(QUEUE, 1)] and c.mem[QUEUE] == 1
    assert c.get(SLOTS + 6, 2) == 115 and c.mem[FRAME + 5 : FRAME + 9] == QUERY[:4]
    assert c.mem[RX : RX + 10] == QUERY * 2 and c.mem[RX + 256 : RX + 258] == bytes([10, 5])
    assert c.output[start:] == ACK and not c.visits["dispatch"]
    print("ADMITTED two M115, one acked, one unread, no dispatch", flush=True)
    return c


def control(c):
    # The same bytes with a clean status must execute both queries.
    cpu = deepcopy(c, {id(c.img): c.img})
    cpu.advance(rx=b"\n")
    assert cpu.output == c.output + VERSION and cpu.visits["dispatch"] == 1
    cpu.advance()
    assert cpu.output == c.output + VERSION + ACK + VERSION
    assert cpu.visits["dispatch"] == cpu.visits["pop"] == 2 and not cpu.visits["stop"]
    assert cpu.changes == [(QUEUE, 1), (QUEUE, 0)] * 2
    print("CONTROL two ACKs, two M115 responses", flush=True)


def terminal(cpu, reference, status, retired):
    assert cpu.mem[LOSS] == status and cpu.mem[TERMINAL] == 3
    assert cpu.mem[QUEUE] == 1 - retired and bool(cpu.visits["pop"]) == retired
    assert cpu.changes == [(QUEUE, 1), (LOSS, status), (TERMINAL, 3)] + (
        [(QUEUE, 0)] if retired else []
    )
    assert cpu.mem[RX : RX + 258] == reference.mem[RX : RX + 258]
    assert cpu.visits["init"] == cpu.visits["ack"] == cpu.visits["stop"] == 1
    assert not any(cpu.visits[k] for k in ("dispatch", "reset", "serial_reset"))
    assert cpu.ee == reference.ee and cpu.programs == reference.programs
    assert (
        not cpu.get(0x7EC, 2)
        and not cpu.mem[0x71]
        and not cpu.mem[0x168F]
        and not cpu.get(0xA35, 4)
    )
    for pin, mask in cold_boot.NEVER_HIGH.items():
        assert not cpu.mem[pin] & mask


def restart(cpu):
    queued = cpu.mem[QUEUE]
    # New application run with authentic old SRAM (including stale RX and
    # optional occupied command queue). MCU peripheral inputs are fresh.
    assert cpu.get(SLOTS + 6, 2) == 115 and cpu.mem[FRAME + 5 : FRAME + 9] == QUERY[:4]
    assert cpu.mem[RX + 5 : RX + 10] == QUERY
    fresh = Session(cpu.img, bytes(cpu.ee), cpu)
    assert fresh.pc == 0 and fresh.mem[0x200:] == cpu.mem[0x200:]
    assert fresh.mem[LOSS] == 8 and fresh.mem[TERMINAL] == 3
    fresh.boot()
    cleared = [(LOSS, 0), (TERMINAL, 0)] + ([(QUEUE, 0)] if queued else [])
    assert fresh.changes == cleared
    assert not fresh.programs and fresh.ee == cpu.ee and fresh.external == cpu.external
    panel.integrity(fresh.ee, panel.BED, 0)
    assert b"EEPROM recovery" not in fresh.output and b"Bed max. Temp. unset" in fresh.output
    assert ACK not in fresh.output and VERSION not in fresh.output
    before = bytes(fresh.output)
    for _ in range(3):
        fresh.advance()
    # The synthetic 1.1 s clock produces one normal idle "wait" line.
    before += b"wait\r\n"
    assert fresh.output == before and not fresh.received and fresh.visits["read"] == 3
    assert not fresh.visits["dispatch"]
    fresh.advance(ADMITTED, rx=QUERY)
    assert (
        fresh.output == before + ACK
        and fresh.mem[QUEUE] == 1
        and fresh.get(SLOTS + 6, 2) == 115
        and not fresh.visits["dispatch"]
    )
    fresh.advance()
    assert (
        fresh.output == before + ACK + VERSION
        and fresh.visits["dispatch"] == fresh.visits["pop"] == 1
    )
    assert not any(fresh.visits[k] for k in ("stop", "reset", "serial_reset", "ack"))
    assert fresh.mem[RX + 256 : RX + 258] == bytes([5, 5])
    assert fresh.changes == cleared + [(QUEUE, 1), (QUEUE, 0)]
    assert not fresh.mem[QUEUE]
    assert not fresh.mem[LOSS] and not fresh.mem[TERMINAL] and not fresh.programs
    print(
        "FRESH oldQueue",
        queued,
        "unread 5 staleDispatch 0 first M115 ACK+version once",
        flush=True,
    )


def run(path):
    img = linked(path)
    c = admitted(img)
    control(c)
    for name, status in [("FE", 16), ("UPE", 4), ("DOR", 8)]:
        cpu = deepcopy(c, {id(img): img})
        cpu.advance(RETURNED, rx=b"\n", status=status)
        terminal(cpu, c, status, False)
        if name == "DOR":
            restart(cpu)
        cpu.advance()
        terminal(cpu, c, status, True)
        assert cpu.output == c.output and cpu.visits["pop"] == 1
        cpu.advance(rx=REJECT)
        terminal(cpu, c, status, True)
        assert cpu.output == c.output and cpu.visits["pop"] == 2
        assert cpu.visits["read"] == c.visits["read"] + 1
        print(
            "TERMINAL",
            name,
            "retired 1 dispatch 0 rejectBytes",
            len(REJECT),
            flush=True,
        )
    expected = bytes(c.output)
    for k, line in zip("-K---", REPORT, strict=True):
        cpu.key(k)
        terminal(cpu, c, 8, True)
        assert cpu.screen() == DISPLAY
        expected += line + b"\r\n"
        assert cpu.output == expected
    cpu.advance(rx=REJECT)
    terminal(cpu, c, 8, True)
    assert cpu.output == expected
    print(
        "REPORT five lines, four LCD rows, OK key and second RX batch still terminal",
        flush=True,
    )
    restart(cpu)
    print("SOLO_RESUME", BOARD, SHA, "idle functional witness only releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply official Arduino #2994 ZIP with assertions enabled")
    run(Path(sys.argv[1]))
