"""Offline stock Mega2560 loader. Only synthetic EEPROM and simulated UART."""
from functools import reduce
from operator import xor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from joint import wait_coldpair as pair
from cold_boot import Done
import startup_serial as serial


def frame(sequence, data):
    raw = bytes([27, sequence & 255]) + len(data).to_bytes(2, 'big') + b'\x0e' + data
    return raw + bytes([reduce(xor, raw)])


class Readback(serial.Loader):
    """Report each EEAR on the read strobe. Never send or accept memory writes."""

    def __init__(self, img, requests):
        super().__init__(img)
        self.ee = bytes((17*i + i//128 + 42) & 255 for i in range(4096))
        self.raw = []
        self.pending = iter(requests)
        self.seq = 0
        self.tx = bytearray()
        self.txc = 0
        self.advance()

    def advance(self):
        cmd, expected = next(self.pending)
        assert cmd[0] in (6, 0x16)
        self.seq += 1
        self.rx = bytearray(frame(self.seq, cmd))
        self.want = frame(self.seq, expected(self.ee))

    def read(self, a):
        if a == serial.A:
            rx = 128 if self.rx and self.mem[serial.B] & serial.RXEN else 0
            return serial.UDRE | self.txc | rx | (self.mem[a] & 3)
        if a == serial.UDR:
            assert self.mem[serial.B] & serial.RXEN and self.rx
            return self.rx.pop(0)
        return super().read(a)

    def write(self, a, v):
        if a == serial.A and v & 64:
            self.txc = 0
        if a == serial.UDR:
            assert self.mem[serial.B] & serial.TXEN and not self.rx
            self.txc = 64
            self.tx.append(v)
            assert self.want.startswith(self.tx), (self.seq, self.tx, self.want)
            if self.tx == self.want:
                self.tx.clear()
                try:
                    self.advance()
                except StopIteration:
                    raise Done
        if a == 0x3f:
            assert self.pc == 0x3faec and v == 1
            addr = self.get(0x41, 2)
            self.raw.append(addr)
            self.mem[0x40] = self.ee[addr & 4095]
            return
        assert a not in (0x40, 0x57)
        super().write(a, v)


def requests(blocks):
    for address, start, size in blocks:
        if address is not None:
            yield b'\x06' + address.to_bytes(4, 'big'), lambda _: b'\x06\0'
        yield (bytes([0x16, size >> 8, size & 255, 0xa0]),
               lambda ee: b'\x16\0' + ee[start:start+size] + b'\0')


def run(archive, loader, objdump):
    img = pair.image(archive, '3000')
    serial.attach(img, loader, objdump)
    patterns = (
        ('eight', [(i, 2*i % 4096, 8) for i in range(0, 4096, 8)]),
        ('continuous', [(0 if i == 0 else None, i, 256) for i in range(0, 4096, 256)]),
        ('reverse', [(i//2, i, 128) for i in reversed(range(0, 4096, 128))]),
    )
    for mode, blocks in patterns:
        cpu = Readback(img, requests(blocks))
        try:
            cpu.run(serial.BASE, 5000000)
        except Done:
            pass
        assert cpu.seq == sum(1 + (a is not None) for a, _, _ in blocks)
        assert not cpu.rx and not cpu.tx and cpu.pc == 0x3fbe4
        expected = [n for _, i, length in blocks for n in range(i, i + length)]
        assert len(cpu.raw) == 4096 and [a & 4095 for a in cpu.raw] == expected
        if mode == 'eight':
            assert cpu.raw == [2 * (i & ~7) + i % 8 for i in range(4096)]
            assert len(set(expected)) == 2048 and expected[:2048] == expected[2048:]
        else:
            assert sorted(cpu.raw) == list(range(4096))
        print('COLD_BACKUP', mode, cpu.seq, 'requests', len(set(expected)),
              'distinct EEPROM addresses releaseProof=False', flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 4 or not __debug__:
        raise SystemExit('wait_coldbackup.py ARDUINO_3000_ZIP MEGA2560_HEX AVR_OBJDUMP')
    run(*map(Path, sys.argv[1:]))
