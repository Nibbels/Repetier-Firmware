"""Retain the actual SRAM at the last boundary of the #2994 motion trip."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import joint_dated
import joint_terminal
from joint_reach_capture import validate


def check(sram):
    # UsbSerial::Ring<256> stores head then tail after the data.
    assert len(sram) == 8192
    memory = bytes(512)+sram
    assert memory[0x629] == 8 and memory[0xaa2] == 3 and not memory[0x16ec]
    assert memory[0x168b:0x1690] == bytes([0, 0, 31, 31, 0])
    ring = memory[0x526:0x626]
    head, tail = memory[0x626:0x628]
    assert (head, tail) == (63, 228)
    unread = ring[tail:] + ring[:head]
    assert len(unread) == 91 and unread[88:] == bytes.fromhex("cd1100")
    for line in range(165, 169):
        at = (line - 165)*22
        body = unread[at:at+20]
        x = (line - 14)/5
        assert body == struct.pack('<HHHHfff', 0x11cd, 0, line, 1, x, x/16, 5880)
        assert unread[at+20:at+22] == bytes([sum(body)%255,
                                            sum((20-i)*b for i,b in enumerate(body))%255])
    print("RING N165..N168 complete, N169 prefix 3 bytes, unread", len(unread))


def controls(sram):
    check(sram)
    for addr in [0x626, 0x627, 0x526+228, 0x526+228+20, 0x526, 0x526+59,
                 0x526+62, 0x629, 0xaa2, 0x16ec, 0x168f]:
        broken = bytearray(sram)
        broken[addr-512] ^= 1
        try:
            check(bytes(broken))
        except AssertionError:
            continue
        raise AssertionError(hex(addr))
    print("RING 11 controls releaseProof=False")


def capture(args, archive, output):
    validate(Path(args[4]), archive)
    stopped = joint_terminal.stopped
    with TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / 'motion.bin'

        def retain(c):
            stopped(c)
            if c.flag(7):
                assert c.pc == 0x21c4c and not snapshot.exists()
                with snapshot.open('xb') as f:
                    f.write(bytes(c.mem[0x200:0x2200]))

        with patch.object(joint_terminal, 'stopped', retain):
            joint_dated.run('trip', args)
        sram = snapshot.read_bytes()
    assert len(sram) == 8192
    print('MOTION_RETURN', sha256(sram).hexdigest(), 'releaseProof=False')
    with output.open('xb') as f:
        f.write(sram)


if __name__ == '__main__':
    if __debug__ and len(sys.argv) == 2:
        controls(Path(sys.argv[1]).read_bytes())
        sys.exit(0)
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit('Supply FW OBS CI2992 SHA2992 prepared-Solo-dir CI2994 new-SRAM-file')
    capture(sys.argv[1:6], Path(sys.argv[6]), Path(sys.argv[7]))
