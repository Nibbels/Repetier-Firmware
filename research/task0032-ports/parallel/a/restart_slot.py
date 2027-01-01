"""Shared prefix for the heater collision at 0xec26, X44 Solo.

From research/task0032-ports with Python 3.12 and assertions. Arguments
are the original Arduino #3000 and Native #1436 ZIPs. See restart_slot.md
for the external service and motion hypotheses. No imported partner code.
"""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack, unpack_from
import sys
from zipfile import ZipFile

from joint import solo_window as window
from parallel.a.native_heater import PINS, ROOT, digest

FRAME = 640
RATES = {'X': 1482, 'Y': 1485}  # conditional edge floors, C 2b64cfe1
# First admitted move, last packet considered, signed steps, ordinary tail.
CASES = {'pause': (59, 63, 79, 76), 'ack': (56, 59, -63, 53), 'gap': (48, 48, 62, 0)}


def gate(elf):
    section = unpack_from('<8I', elf, unpack_from('<I', elf, 28)[0])
    assert section[:6] == (1, 148, 0, 0, 247316, 247316)
    code = elf[section[1]:section[1]+section[4]]
    # LDS low/high of active_, OR and BREQ to the idle openings.
    assert code[0xebe0:0xebec] == bytes.fromhex('80918b16 90918c16 892b 89f0')
    # Through the slowed Z call up to and including the last CLI.
    assert code[0xec0e:0xec28] == bytes.fromhex('7894 0000 0000 f894 0f944f88 7894'
                                              ' 0000 0000 0000 0000 0000 f894')


def check_images(paths):
    for i, (path, pin) in enumerate(zip(paths, PINS, strict=True)):
        assert digest(path) == pin
        with ZipFile(path) as z:
            elf = z.read(ROOT+'build/Repetier.ino.elf')
            gate(elf)
            for pc in (0xebe0, 0xebea, 0xec26):
                bad = bytearray(elf)
                bad[148+pc] ^= 1
                try:
                    gate(bad)
                except AssertionError:
                    continue
                raise AssertionError(('accepted bad gate', i, pc))


def round_steps(value):
    def f(x):
        return unpack('<f', pack('<f', x))[0]
    return int(f(f(value / 100) * f(152.38)) + 0.5)


def moves(frames):
    xy = {'X': round_steps(940), 'Y': 0}
    i = 0
    for n in range(16, 229):
        raw = frames[n]
        if raw == window.frames.encoded(pack('<HHB', 0x83, n, 105)):
            continue
        assert window.frames.host.verify_move(raw, n, i) == 1
        axis, coordinate, e = window.frames.host.MOVES[i]
        i += 1
        if axis in xy:
            dest = round_steps(coordinate)
            if e is not None:
                yield n, axis, dest-xy[axis]
            xy[axis] = dest
    assert i == 209


def slack(edges, floor, count, extra=0):
    """Last edge minus last byte end. Charge no time before the first edge."""
    assert min(edges, floor) > 0 and min(count, extra) >= 0
    return (edges-1)*floor - count*FRAME - extra


def check():
    # Keep a rolling stream separate from *any one* of these packet prefixes.
    rows = {}
    for case, (first, last, signed, expected) in CASES.items():
        packets = window.frames.make('buffer')[1] if case == 'pause' else window.commands(case)
        frames = dict(enumerate(packets, 15))
        candidates = list(moves(frames))
        assert len(candidates) == 192
        n, axis, distance = next(t for t in candidates if t[0] == first)
        assert distance == signed and len(frames[n]) == 19
        count = sum(len(frames[j]) for j in range(first+1, last+1))
        assert count == expected
        left = slack(abs(distance), RATES[axis], count)
        assert slack(abs(distance), RATES[axis], count, left) == 0
        assert slack(abs(distance), RATES[axis], count, left-1) == 1
        # Reserve even the strict two-frame deadline after the last byte.
        rows[case] = [first, last, signed, count, left, left-2*FRAME-1]
        assert min(abs(d) for _, _, d in candidates) == 62
        assert max(len(frames[k]) for k in range(16, 229)) == 19
    assert slack(62, 1072, 5*19) == 4592
    assert slack(62, 1072, 6*19) < 0
    assert slack(62, 1072, 5*19, 3311) > 2*FRAME
    assert slack(62, 1072, 5*19, 3312) == 2*FRAME
    return rows


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    check_images([Path(p) for p in sys.argv[1:]])
    print(check(), 'conditional=True releaseProof=False')
