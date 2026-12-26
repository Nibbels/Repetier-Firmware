"""Linux x86_64 CLI/AVRDUDE host replay on a private PTY.

No serial device option. The peer models only the observed STK500v2 requests.
It does not execute bootloader code, drive reset lines or run the application.
"""

import argparse
from io import BytesIO
from functools import reduce
from hashlib import sha256
import json
from operator import xor
import os
from pathlib import Path
import pty
import runpy
import select
import signal
import subprocess
from tempfile import TemporaryDirectory
import time
import tty
from zipfile import ZipFile

FLASH, BOOT, RECOVERY = 0x40000, 0x3E000, 0x20000
PLATFORM = Path("packages/arduino/hardware/avr/1.8.6")
AVR = Path("packages/arduino/tools/avrdude/6.3.0-arduino17")
LOADER = PLATFORM / "bootloaders/stk500v2/stk500boot_v2_mega2560.hex"
PINS = {
    PLATFORM / "boards.txt": "8d9bfed2385fefb4cfc1999ccf9f70ad097f8fd32f8e4b299a49ea3d1f1de8de",
    PLATFORM / "platform.txt": "513b2ee073e686a9e823a6a512e64a5a0ee33af3e1d7108e0fc869a11485a7aa",
    LOADER: "081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b",
    AVR / "bin/avrdude": "43c38887249bd064b6b03f2f5b9ffbfbf73cb24e2a9ad25e1e778ec8ddb35e07",
    AVR / "etc/avrdude.conf": "e88c1c63fb5a7aa71a82edbaef9d065f50bd4f7a432c463fdcc5234f21f18c35",
}
CLI = "f0865b67206992e10022c3ea59f7fb85bf39624143f30b94f7e1cc406474e7df"
ARCHIVE = "13c0ada2dd10c40e06dda2abf6f4d2d51837a0c64ee345e71faa74fa8f5b39e2"
HEX = "019d8209c40f0d118cc66a8f6a85e8781f331b3efb776eb8a3e89dbe84df7205"
RAW = "f0efb2f497c0a19fbc03a83c1652ea6a1df6825e977bc1665eda3df942ae5a30"
CURRENT_HEX = "da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1"
CURRENT_RAW = "4f42eab16852aa80f4cb0fc8f67b6acaafd055145fa8da884ef47997fecf288c"


def prepare(root, args):
    """Use only the pinned tool files. Ignore user recipes and disable discovery."""
    data = root / "data"
    for src, dst, digest in [(args.cli, root / "cli", CLI)] + [
        (args.data / path, data / path, value) for path, value in PINS.items()
    ]:
        assert src.is_file(), src
        blob = src.read_bytes()
        assert sha256(blob).hexdigest() == digest, src
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(blob)
        if dst.name in ("cli", "avrdude"):
            dst.chmod(0o700)
    for name in ("serial-discovery", "mdns-discovery"):
        stub = data / "packages/builtin/tools" / name / "1.0.0" / name
        stub.parent.mkdir(parents=True)
        stub.symlink_to("/bin/false")
    (data / "package_index.json").write_text('{"packages":[]}')
    (data / "library_index.json").write_text('{"libraries":[]}')
    settings = dict(data=str(data), downloads=str(root / "downloads"), user=str(root / "user"))
    (root / "cli.yaml").write_text(
        json.dumps(dict(directories=settings, updater=dict(enable_notification=False)))
    )

    # The candidate is pinned by its application file and all decoded
    # bytes. Never copy or execute anything else from the input ZIP.
    name = "RF2000-X44/build/Repetier.ino.hex"
    archive = args.archive.read_bytes()
    with ZipFile(BytesIO(archive)) as z:
        assert z.namelist().count(name) == 1
        image = z.read(name)
    if args.candidate:
        size, expected, raw_hash = 247948, CURRENT_HEX, CURRENT_RAW
    else:
        assert sha256(archive).hexdigest() == ARCHIVE
        size, expected, raw_hash = 247972, HEX, RAW
    assert sha256(image).hexdigest() == expected
    (root / "Repetier.hex").write_bytes(image)
    tools = Path(__file__).resolve().parents[2] / "tools"
    decode = runpy.run_path(str(tools / "task0034/recovery-link.py"))["decode_hex"]
    app, boot = decode(root / "Repetier.hex"), decode(data / LOADER)
    assert sorted(app) == list(range(size)) and sorted(boot) == list(range(BOOT, 0x3FD1E))
    raw = bytes(app[i] for i in range(len(app)))
    assert sha256(raw).hexdigest() == raw_hash
    return raw, bytes(boot.get(i, 255) for i in range(BOOT, FLASH))


class Peer:
    def __init__(self, case, boot):
        self.case = case
        self.signature = bytes.fromhex("1e9802" if case == "signature" else "1e9801")
        self.flash = bytearray(b"Z" * BOOT + boot)
        self.seed = bytes((17 * i + i // 128 + 42) % 256 for i in range(4096))
        self.pos = None
        self.writes, self.verified, self.ee, self.signs = [], set(), [], set()

    def reply(self, body):
        cmd = body[0]
        ok = bytes([cmd, 0])
        if cmd == 1:
            return ok + b"\x08AVRISP_2"
        if cmd == 3:
            return ok + bytes([{0x90: 2, 0x91: 2, 0x92: 10, 0x94: 50}.get(body[1], 0)])
        if cmd in (0x10, 0x11, 2):
            return ok
        if cmd in (0x1B, 0x1D):
            index = body[4] if cmd == 0x1B else body[6]
            self.signs.add(index)
            if cmd == 0x1D:
                assert body[4] == 0x30
                ok += b"\x00\x30\x00"
            return ok + bytes([self.signature[index], 0])
        if cmd == 6:
            # Stock Mega2560 LOAD_ADDRESS doubles the address even for EEPROM.
            self.pos = (int.from_bytes(body[1:5], "big") << 1) & 0xFFFFFFFF
            return ok
        assert cmd in (0x13, 0x14, 0x16) and self.pos is not None, body[:12]
        start, size = self.pos, int.from_bytes(body[1:3], "big")
        assert 0 < size <= 256
        self.pos += size
        if cmd == 0x16:
            assert self.case == "backup" and size == 8
            addresses = [i & 4095 for i in range(start, self.pos)]
            self.ee.extend(addresses)
            return ok + bytes(self.seed[i] for i in addresses) + b"\x00"
        assert self.pos <= FLASH
        if cmd == 0x13:
            assert self.case in ("normal", "corrupt")
            assert self.pos <= BOOT and start % 256 == 0 and size == 256
            assert len(body) == 10 + size
            self.flash[start : self.pos] = body[10:]
            self.writes.append(start)
            self.verified.difference_update(range(start, self.pos))
            return ok
        page = self.flash[start : self.pos]
        self.verified.update(range(start, self.pos))
        if self.case == "corrupt" and start <= RECOVERY < self.pos:
            page[RECOVERY - start] ^= 1
        return ok + page + b"\x00"

    def check(self, root, rc, log, app, boot):
        assert self.signs == {0, 1, 2} and self.flash[BOOT:] == boot, log[-900:]
        assert "Version 6.3-20190619" in log
        if self.case == "signature":
            assert rc and not self.writes and not self.verified
            assert "0x1e9802" in log and "Expected signature" in log
        elif self.case == "backup":
            # 6.3 drops trailing FF from flash. Two matching EEPROM halves
            # demonstrate the lost pages, even with all 4096 bytes present.
            assert not rc and not self.writes and len(self.verified) == FLASH
            assert (root / "before.bin").read_bytes() == self.flash[:0x3FD1E]
            read = (root / "ep.bin").read_bytes()
            assert self.ee == [(2 * (i & ~7) + i % 8) & 4095 for i in range(4096)]
            assert len(set(self.ee)) == 2048 and read == bytes(self.seed[i] for i in self.ee)
            assert read[:2048] == read[2048:] and read != self.seed
        else:
            assert self.flash[: len(app)] == app
            assert self.writes == list(range(0, len(app), 256))
            # AVRDUDE compares the application length, reading whole pages.
            end = (len(app) + 255) & ~255
            assert self.verified == set(range(end))
            assert self.flash[end:BOOT] == b"Z" * (BOOT - end)
            if self.case == "corrupt":
                assert rc and "verification error, first mismatch at byte 0x20000" in log
            else:
                assert not rc and f"{len(app)} bytes of flash verified" in log
        print(
            "PTY",
            self.case,
            "exit",
            rc,
            "pages",
            len(self.writes),
            "read",
            len(self.verified),
            "uniqueEEPROM",
            len(set(self.ee)),
            "PASS",
        )


def serve(proc, master, peer):
    buf = b""
    until = time.monotonic() + 40
    while proc.poll() is None:
        if time.monotonic() > until:
            raise TimeoutError("STK500v2 replay timeout")
        if not select.select([master], [], [], 0.05)[0]:
            continue
        buf += os.read(master, 4096)
        while len(buf) >= 6:
            size = int.from_bytes(buf[2:4], "big") + 6
            if len(buf) < size:
                break
            frame, buf = buf[:size], buf[size:]
            assert frame[0] == 27 and frame[4] == 14 and not reduce(xor, frame)
            reply = peer.reply(frame[5:-1])
            raw = frame[:2] + len(reply).to_bytes(2, "big") + b"\x0e" + reply
            sent = os.write(master, raw + bytes([reduce(xor, raw)]))
            assert sent == len(raw) + 1
    assert not buf


def run(root, app, boot, case):
    peer = Peer(case, boot)
    master, slave = pty.openpty()
    try:
        tty.setraw(slave)
        port = os.ttyname(slave)
        assert port.startswith("/dev/pts/") and os.path.samestat(os.fstat(slave), os.stat(port))
        if case == "backup":
            tool = root / "data" / AVR
            cmd = [
                tool / "bin/avrdude",
                "-C" + str(tool / "etc/avrdude.conf"),
                "-patmega2560",
                "-cwiring",
                "-P" + port,
                "-b115200",
                "-n",
                "-v",
                "-Uflash:r:before.bin:r",
                "-Ueeprom:r:ep.bin:r",
            ]
        else:
            cmd = [
                root / "cli",
                "--config-file",
                root / "cli.yaml",
                "upload",
                "--fqbn",
                "arduino:avr:mega:cpu=atmega2560",
                "--port",
                port,
                "--input-file",
                root / "Repetier.hex",
                "--verify",
                "-v",
            ]
        env = dict(HOME=str(root), PATH="/usr/bin:/bin", LC_ALL="C")
        with (root / "host.log").open("w+b") as output:
            proc = subprocess.Popen(
                cmd,
                cwd=root,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                serve(proc, master, peer)
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            output.seek(0)
            log = output.read().decode(errors="replace")
        peer.check(root, proc.returncode, log, app, boot)
    finally:
        os.close(slave)
        os.close(master)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Canonical Arduino ZIP")
    parser.add_argument("cli", type=Path, help="Arduino CLI 1.2.2 Linux x86_64 executable")
    parser.add_argument("data", type=Path, help="Arduino data directory containing packages/")
    parser.add_argument("--candidate", action="store_true", help="Require the corrected startup image")
    args = parser.parse_args()
    with TemporaryDirectory() as work:
        root = Path(work).resolve()
        app, boot = prepare(root, args)
        for test in ("normal", "corrupt", "signature", "backup"):
            run(root, app, boot, test)
