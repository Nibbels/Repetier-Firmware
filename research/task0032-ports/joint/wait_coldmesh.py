"""RF2000-X44 #3000. Interrupt external marker revocation, before any Host byte."""
from pathlib import Path
from struct import pack
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from joint import wait_coldpair as pair
from cold_boot import Done, Probe


SLOTS = tuple(range(0x4000, 0x7c00, 0x600))


def fixture():
    # Version 10, flat and nine 2x2 sectors, separately protected selector.
    # Fixed nonuniform surrounding bytes expose any change to other fields.
    out = bytearray((i * 13 + i // 32) & 255 for i in range(32768))
    for slot, pos in enumerate(SLOTS):
        n = 2 if slot else 0
        data = pack('<8H', 0, 180, 0, 180, 0, 3, 5, 6) if slot else b''
        prefix = pack('<H4Bii', 10, slot, n, n, 0, slot * 100, -12)
        out[pos:pos+18] = prefix + pack('<I', zlib.crc32(data + prefix))
        out[pos+64:pos+64+len(data)] = data
    selector = pack('<HBB', 10, 9, 0)
    out[0x7c00:0x7c08] = selector + pack('<I', zlib.crc32(selector))
    return out


class Mesh(Probe):
    def __init__(self, img, bank, external):
        super().__init__(img, True, bank, 1)
        self.external[:] = external
        self.snapshots = []

    def transfer(self, v):
        # Extend only the write side of the old two-marker fixture.
        if v & 16 and len(self.frame) == 5 and self.frame[0] == 0xa0:
            addr = 256 * self.frame[1] + self.frame[2]
            assert not self.started and addr in SLOTS and self.frame[3:] == [0, 0]
            assert self.external[addr:addr+2] == b'\x0a\0'
            self.pointer = addr
            self.external[addr:addr+2] = bytes(2)
            self.writes.append(addr)
            self.snapshots.append((bytes(self.ee), bytes(self.external)))
            self.frames.append(self.frame)
            self.frame = []
            return 4
        return super().transfer(v)

    def write(self, a, v):
        if a == 0x7c3:
            assert v == 0  # outputsAdmitted
        super().write(a, v)

    def dialog(self):
        super().dialog()
        if self.started:
            assert self.tick == 391 and not self.pending and not self.partitions
            raise Done  # pre-host stop

    def play(self):
        observe = pair.observer(self.img)
        self.boundary = observe.__get__(self)
        try:
            self.run(0, 6000000)
        except Done:
            pass
        assert self.started and not self.edges and not self.before_begin
        assert not self.symget('UsbSerial::lossFlags_') and not self.symget('UsbSerial::blockingTxFailed_')
        assert b'EEPROM alert mask: 4194303\r\n' in self.output
        return self


def run(img):
    ext = fixture()
    first = Mesh(img, b'\xff' * 4096, ext).play()
    assert first.programs == 331 and tuple(first.writes) == SLOTS
    all_cuts = [(first.ee, ext)] + first.snapshots
    expected = ext.copy()
    for i, (bank, snapshot) in enumerate(all_cuts):
        if i:
            expected[SLOTS[i-1]:SLOTS[i-1]+2] = bytes(2)
        assert bank == first.ee and snapshot == expected
        again = Mesh(img, bank, snapshot).play()
        assert tuple(again.writes) == SLOTS[i:] and not again.programs
        assert again.ee == first.ee and again.external == first.external and again.output == first.output
        assert again.snapshots == first.snapshots[i:]
    assert expected == first.external
    print('WAIT_COLDMESH', len(SLOTS), 'slots', len(all_cuts), 'restarts',
          pair.digest(expected), 'releaseProof=False')


if __name__ == '__main__':
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit('wait_coldmesh.py ARDUINO_3000_ZIP')
    run(pair.image(Path(sys.argv[1]), '3000'))
