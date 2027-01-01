"""Linked near flash, far copy, recovery and conservative free SRAM on both X44 builds.

Pass #3000.zip and #1436.zip to a fresh Python process with assertions on.
Reuses the bound from solo_auto_stack.py. Does not infer stack use from a map.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import unpack_from
import sys
from zipfile import ZipFile

from native_heater import BOARD, ROOT, PINS, digest, reject


def layout(elf, link_map, symbols, stack):
    header = unpack_from('<16sHHIIIIIHHHHHH', elf)
    assert header[0][:6] == b'\x7fELF\x01\x01' and header[2] == 83 and header[9:11] == (32, 3)
    text, data, zero = [unpack_from('<8I', elf, header[5]+i*32) for i in range(3)]
    assert text == (1, 148, 0, 0, 247316, 247316, 5, 2)
    assert data == (1, 247464, 0x800200, 247316, 680, 680, 6, 1)
    assert zero == (1, 248144, 0x8004a8, 0x8004a8, 0, 4914, 6, 1)

    def addr(symbol):
        value, = re.findall(r'^([0-9a-f]{8}) (?:[0-9a-f]{8} )?\w '+symbol+'$', symbols, re.M)
        return int(value, 16)

    # Every linked PROGMEM input, including libm before the trampolines.
    areas = [(int(a, 16), int(n, 16)) for a, n in re.findall(
        r'^ \.progmem\S*\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)', link_map, re.M)]
    assert len(areas) == len(re.findall(r'^ \.progmem', link_map, re.M)) == 18
    assert areas[0] == (57*4, 30) and sum(areas[0]) == addr('__trampolines_start')
    assert areas[1][0] == addr('__trampolines_end')
    assert all(n > 0 and a+n <= 0x10000 for a, n in areas)
    assert all(a+n == b for (a, n), (b, _) in zip(areas[1:-1], areas[2:], strict=True))
    assert sum(areas[-1])+1 == addr('__ctors_start') == 0x5092
    assert addr('__rf_near_parser_start') < addr('__rf_near_parser_end') <= 0x20000

    code = elf[text[1]:text[1]+text[4]]
    # Z = 0xc614, RAMPZ = 3, ELPM to X = 0x0200 until X == 0x04a8.
    copy = addr('__do_copy_data')
    assert code[copy:copy+26] == bytes.fromhex('14e0a0e0b2e0e4e1f6ec03e00bbf02c007900d92a83ab107d9f7')
    assert data[3] == addr('__data_load_start') == 0x3c614
    assert data[3]+data[4] == addr('__data_load_end') == 0x3c8bc
    pad, guard = addr('__rf_watchdog_padding_start'), addr('__rf_watchdog_recovery_link_guard')
    tail = 0x3e000-addr('__data_load_end')
    assert guard == 0x20000 and min(guard-pad, tail) >= 256 and code[pad:guard] == bytes(guard-pad)
    end = zero[2]+zero[5]
    assert end == addr('_end') and end-data[2] == stack['staticBytes']
    assert stack['noHomingExclusions'] and (stack['foregroundBytes'], stack['interruptBytes']) == (1734, 144)
    low = addr('__stack')+1-stack['foregroundBytes']-stack['interruptBytes']
    assert low-(end-0x800000) == stack['remainingBytes'] == 720
    return areas, guard-pad, tail, low


def run(arduino, native):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    assert (digest(arduino), digest(native)) == PINS
    with ZipFile(arduino) as a, ZipFile(native) as n:
        bound = json.loads(a.read('a73-linked.json'))['boards'][BOARD]['conservativeStack']
        pairs = []
        for z in (a, n):
            elf = z.read(ROOT+'build/Repetier.ino.elf')
            raw = z.read(ROOT+'build/firmware.map')
            assert sha256(raw).hexdigest() == json.loads(z.read('summary.json'))['targets'][BOARD]['map_sha256']
            m, s = raw.decode(), z.read(ROOT+'symbols.txt').decode()
            pairs.append(layout(elf, m, s, bound))
            reject(lambda: layout(elf, m.replace(' .progmem.data', ' .other', 1), s, bound))
            reject(lambda: layout(elf, m, s.replace('0001ff00 A __rf_', '0001ff01 A __rf_'), bound))
            reject(lambda: layout(elf, m, s, dict(bound, foregroundBytes=1684, remainingBytes=770)))
            corrupt = bytearray(elf)
            corrupt[148+0x50de] ^= 1
            reject(lambda: layout(corrupt, m, s, bound))
        assert pairs[0] == pairs[1]
        areas, pad, tail, low = pairs[0]
        print('X44_LAYOUT', len(areas), sum(n for _, n in areas), hex(sum(areas[-1])),
              'margins', pad, tail, 'stackFloor', hex(low), 'controls 8 releaseProof=False')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*map(Path, sys.argv[1:]))
