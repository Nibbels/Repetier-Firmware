"""Offline Mega2560 bootloader and RF2000-X44 serial startup diagnostic.

Arguments: pinned Arduino ZIP (#2988 or #2989), stock bootloader HEX and
the trusted avr-objdump executable. Append --candidate for the pinned
single-profile Arduino build directory or ZIP in place of the old ZIP.
No hardware access or serial device.
Use the same application model and restrictions as cold_boot.py. Only
the bootloader's no-input timeout is exercised. A synthetic stale RX
completion and an early ASCII identification probe are separate inputs.
Require the historical pre-enable UDR write and blocking timeout,
and require their absence for the candidate.
No statement about visibility of the buffered byte on the physical wire,
the actual board bootloader, elapsed time or a live server connection.
"""

import hashlib
from io import BytesIO
import inspect
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import textwrap
from zipfile import ZipFile

import cold_boot

LOADER = "081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b"
BASE = 0x3E000
A, B, C, BAUD, UDR = 0xC0, 0xC1, 0xC2, 0xC4, 0xC6
UDRE, RXEN, TXEN = 0x20, 0x10, 0x08


CANDIDATE = "da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1"
MACHINE = "2f8d6e61914e2086c8c62936f0b640e8c5478baabb81503b072451a60fd30dc6"
LISTING = "e0767716879ae5d85af4d173c5699e21232552e41d0f2e8f20671f15638549c3"


def candidate_image(path):
    # Pin every input used by linked.Image. Ignore build paths in the
    # objdump header, unrelated boards, CI metadata and source comments.
    # This is intentionally a single program check, never a CI verdict.
    board = cold_boot.BOARD
    if path.is_dir():
        root = path / board if (path / board).is_dir() else path
        path = BytesIO()
        with ZipFile(path, "w") as z:
            for name in ("build/Repetier.ino.hex", "disassembly.txt", "symbols.txt"):
                z.write(root / name, board + "/" + name)
    with ZipFile(path) as z:
        data = z.read(board + "/build/Repetier.ino.hex")
        assert hashlib.sha256(data).hexdigest() == CANDIDATE
        rows = z.read(board + "/disassembly.txt").decode().splitlines()
        instruction = re.compile(r"^\s*[0-9a-f]+:\s+(?:[0-9a-f]{2}\s+)+\s*[a-z]+")
        machine = "\n".join(line for line in rows if instruction.match(line))
        assert hashlib.sha256(machine.encode()).hexdigest() == MACHINE
    img = cold_boot.linked.Image(path, board)
    used = json.dumps(
        [img.code, img.labels, img.symbols, img.sizes], sort_keys=True, separators=(",", ":")
    )
    assert hashlib.sha256(used.encode()).hexdigest() == LISTING
    assert [img.addr(s) for s in img.symbols if "outputsAdmitted" in s] == [0x7C3]
    assert img.code[0x62BE][1:3] == ("sts", ("0x00C1", "r1"))
    assert img.code[0x6334][1:3] == ("rjmp", (".-2",))
    assert "UsbSerial::begin()" in img.code[0x664A][3]
    assert "serviceTransportFailure()" in img.code[0x6B20][3]
    print("SERIAL_CANDIDATE", board, CANDIDATE, flush=True)
    return img


def candidate_boundary(img):
    # Relocate the seven Python observer sites only. No target opcodes,
    # return addresses, cycle counts or interrupt logic are substituted.
    locations = {
        0x84A6: img.symbols["delayMicroseconds"],
        0x84B4: img.symbols["micros"],
        0x8516: img.symbols["delay"],
        0x857C: img.symbols["millis"],
        0x3530C: 0x6334,  # wrong board halt
        0x35620: 0x664A,  # call to begin
        0x35AF6: 0x6B20,  # first command loop
    }
    source = textwrap.dedent(inspect.getsource(cold_boot.Probe.boundary))
    for old, new in locations.items():
        name = f"0x{old:X}"
        assert name in source
        source = source.replace(name, f"0x{new:X}")
    scope = {"Done": cold_boot.Done}
    exec(source, scope)
    return scope["boundary"]


def attach(img, loader, objdump):
    assert hashlib.sha256(loader.read_bytes()).hexdigest() == LOADER
    decode = Path(cold_boot.__file__).resolve().parents[2] / "tools/task0034/recovery-link.py"
    boot = runpy.run_path(str(decode))["decode_hex"](loader)
    assert min(boot) == BASE and len(boot) == 7454 and max(boot) == BASE + len(boot) - 1
    for at, val in boot.items():
        img.flash[at] = val
    dis = subprocess.check_output(
        [objdump, "-D", "-z", "-b", "ihex", "-m", "avr6", loader], text=True
    )
    for line in dis.splitlines():
        m = re.match(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*([a-z]+)\s*(.*)$", line)
        if m:
            at, raw, op, tail = m.groups()
            at, raw = int(at, 16), bytes.fromhex(raw)
            assert BASE <= at and at not in img.code
            assert img.flash[at : at + len(raw)] == raw
            args, _, comment = tail.partition(";")
            operands = tuple(x.strip() for x in args.split(",")) if args.strip() else ()
            img.code[at] = len(raw), op, operands, comment.strip()


class Loader(cold_boot.boot_cpu()):
    def __init__(self, img):
        super().__init__(img)
        self.mem[:] = bytes(len(self.mem))
        self.mem[0x54] = 1
        self.mem[A], self.mem[C] = UDRE, 6
        self.writes = []

    def boundary(self, pc):
        if not pc:
            raise cold_boot.Done
        if pc == 0x3FC4C:
            assert self.img.code[pc][1] == "spm" and self.mem[0x57] == 0x11
            self.mem[0x57] = 0  # Assume successful RWW enable. No timing model.
            self.pc += 2
            return True
        return False

    def write(self, a, v):
        if A <= a <= UDR:
            self.writes.append((a, v))
        super().write(a, v)


def timeout(img):
    cpu = Loader(img)
    try:
        cpu.run(BASE, 16000000)
    except cold_boot.Done:
        pass
    assert cpu.hit["ijmp"] == 1 and cpu.hit["sbrc"] == 20002
    assert cpu.sp == 0x21FF and cpu.mem[0x5C] == 1 and cpu.sreg == 0x82
    assert cpu.pc == 0 and cpu.flag(7) and not cpu.mem[0x54]
    assert cpu.writes == [(A, UDRE | 2), (BAUD, 16), (B, RXEN | TXEN), (A, UDRE)]
    assert cpu.mem[A:UDR] == bytes([UDRE, RXEN | TXEN, 6, 0, 16, 0])
    print("SERIAL_HANDOFF MCUSR 0 UCSR0ABC 20 18 06 UBRR0 16 releaseProof=False", flush=True)
    return cpu


class Serial(cold_boot.Probe):
    """Branch at application entry. Keep the loader's registers and SRAM."""

    def __init__(self, loader, *, present=True, early=False, legacy=False, bank=None, markers=False):
        if bank is None:
            bank = bytes([255]) * 4096
        assert len(bank) == 4096
        super().__init__(loader.img, present, bank, 0, markers=markers)
        self.r[:] = loader.r
        self.sp, self.sreg = loader.sp, loader.sreg
        self.mem[:] = loader.mem
        for pin in cold_boot.PINS:
            self.mem[pin] = 255
        # Legacy means the old test model gated UDRE on TXEN. All cases
        # run the exact same historical application.
        self.candidate = loader.candidate
        self.disconnect = 0x62C2 if self.candidate else 0x3529A
        self.begin = 0x664A if self.candidate else 0x35620
        self.loop = 0x6B20 if self.candidate else 0x35AF6
        self.dispatch = candidate_boundary(self.img) if self.candidate else cold_boot.Probe.boundary
        self.legacy = legacy
        self.early = early
        self.pending_initial = bytearray()
        self.setup_rx = bytearray()
        self.udr_writes = bytearray()
        self.before = []
        self.ready = False
        self.drop = 0
        self.tx = self.img.addr("UsbSerial::tx_")
        self.rx = self.img.addr("UsbSerial::rx_")
        if early:
            # One stale completion with framing and overrun indications.
            # Injected at handoff only, not a byte seen by the loader itself.
            self.mem[A] |= 0x98
            self.mem[UDR] = 10

    def read(self, a):
        if a == UDR:
            assert self.ready and self.mem[B] & RXEN
            if not self.started:
                self.setup_rx.append(self.mem[UDR])
        return super().read(a)

    def write(self, a, v):
        if not self.ready and A <= a <= UDR:
            if not self.before:
                assert a == B and v == 0 and self.pc == self.disconnect and not self.flag(7)
            self.before.append((a, v))
            if a == B and not v & RXEN:
                self.drop += int(bool(self.mem[A] & 0x80))
                self.mem[A] &= 0x63  # RXEN cleared, flush FIFO and RX flags.
            if a == A:
                assert v == 0
                return  # UDRE is read-only. TXC remains clear.
            if a == UDR:
                assert self.pc == 0x1A6E2 and self.mem[B] == 0x20
                assert self.mem[A] == UDRE and not self.udr_writes
                self.mem[A] &= ~UDRE
                self.udr_writes.append(v)
                return  # Hold one UDR write while TX is disabled.
            if a == B and v == 0x98:
                assert self.mem[A] == (0 if self.udr_writes else UDRE)
                assert self.mem[C] == 6 and self.get(BAUD, 2) == 3
                assert not self.get(self.rx + 256, 2) and not self.get(self.tx + 64, 2)
                assert not self.symget("UsbSerial::txPublished_", 2)
                assert not self.symget("UsbSerial::lossFlags_")
                assert not self.symget("UsbSerial::blockingTxFailed_")
                # Resume the same ideal enabled TX as cold_boot.py. The fate
                # of the held byte at TXEN is outside this on-chip test.
                self.mem[A] |= UDRE
                self.ready = True
                if self.early:
                    self.pending_initial.extend(self.requests[0] + b"\n")
                    self.arrival = self.cy + 640
        super().write(a, v)

    def boundary(self, pc):
        if pc == self.begin and self.candidate:
            assert not self.mem[B] and not self.output and not self.udr_writes
            assert not self.symget("UsbSerial::txPublished_", 2)
            assert not self.get(self.tx + 64, 2)
        elif pc == self.begin:
            assert self.mem[B] == 0x20 and not self.output
            count = 63 + len(self.udr_writes)
            assert self.symget("UsbSerial::txPublished_", 2) == count
            assert self.mem[self.tx + 64 : self.tx + 66] == bytes([count % 64, count - 63])
            positions = b"X:0.00 Y:0.00 Z:0.00 E:0.00\r\n" * 3
            assert self.mem[self.tx : self.tx + count] == positions[:count]
        if self.pending_initial and self.cy >= self.arrival:
            assert not self.started and not self.pending
            self.pending.append(self.pending_initial.pop(0))
            self.arrival += 640
        if self.early and pc == self.loop and not self.started:
            assert self.setup_rx == self.requests[0] + b"\n"
            assert not self.pending and not self.pending_initial
            # The first command is already queued. Keep its response in
            # the ordinary first partition, with no second injection.
            self.partitions.append(len(self.output))
            self.rest = 5
        if self.dispatch(self, pc):
            return True
        # ATmega2560 2549Q sections 22.6 and 22.10. UDRE + UDRIE + I, without
        # assuming TXEN as an additional interrupt gate. Replay the real ISR.
        if (
            not self.ready
            and not self.legacy
            and self.interrupted is None
            and self.flag(7)
            and self.mem[A] & self.mem[B] & UDRE
        ):
            self.interrupted = len(self.return_stack)
            self.setflag(7, False)
            self.pushreturn(pc)
            self.pc = 26 * 4
            return True
        return False

    def check(self):
        super().verify()
        bad_setup = self.present and not self.candidate
        arm = [(B, 0x20)] if bad_setup else []
        prewrite = [(UDR, 0x58)] if bad_setup and not self.legacy else []
        begin = [(B, 0), (A, 0), (BAUD + 1, 0), (BAUD, 3), (C, 6), (B, 0x98)]
        assert self.before == [(B, 0)] + arm + prewrite + begin
        assert self.ready and self.drop == int(self.early)
        assert self.before_begin == bad_setup
        assert self.setup_rx == (b"M115\n" if self.early else b"")
        assert self.udr_writes == (b"X" if prewrite else b"")
        print(
            "SERIAL_START board", self.present, "legacy", self.legacy, "stale", self.drop,
            "setupRx", self.setup_rx.hex(), "preEnableWrite", self.udr_writes.hex(),
            "releaseProof=False", flush=True,
        )


def exercise(boot, candidate=False):
    boot.candidate = candidate
    baseline = Serial(boot, legacy=True)
    baseline.check()
    for early in (False, True):
        normal = Serial(boot, early=early)
        normal.check()
        assert normal.output == baseline.output
    Serial(boot, present=False).check()
    if candidate:
        # A reboot after writing defaults must still require confirmation.
        # Probe.verify checks the dialog, denied requests, output GPIO and
        # exact settings at the command loop, including the default ports.
        assert baseline.programs == 331
        again = Serial(boot, bank=baseline.ee)
        again.check()
        assert not again.programs and again.ee == baseline.ee
        assert again.output == baseline.output

        # Incompatible synthetic bank and marker probes from cold_boot.py.
        # A recovery prompt is too late to preserve these two mesh headers.
        pattern = bytes((i * 13 + i // 32) & 255 for i in range(4096))
        used = Serial(boot, bank=pattern, markers=True)
        used.check()
        assert used.ee[:0x800] == pattern[:0x800] and used.ee[0xC00:] == pattern[0xC00:]
        assert used.programs == 342 and used.output == baseline.output
        assert used.writes == [0x4000, 0x7600]
        print("SERIAL_RECOVERY 2 cases PASS releaseProof=False")
    print("SERIAL_START 4 cases PASS releaseProof=False")


if __name__ == "__main__":
    candidate = sys.argv[-1] == "--candidate"
    if candidate:
        sys.argv.pop()
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply build, bootloader HEX, avr-objdump and optional --candidate")
    archive, loader, objdump = map(Path, sys.argv[1:])
    img = candidate_image(archive) if candidate else cold_boot.image(archive)
    attach(img, loader, objdump)
    exercise(timeout(img), candidate)
