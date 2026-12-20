"""Linked RGB ownership on a PORTH shared with the heater.

Ordinary entries, valid SRAM/stack and peripheral mapping, no aliases.
The reset caller must own I=0. Other GPIO writers, hardware and the
release gate remain separate. Use TARGET_SHA and ZIP_SHA for each archive.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import sys
from zipfile import ZipFile

avr = runpy.run_path(str(Path(__file__).with_name('task0032-p0-rearm.py')))
cut = avr['cut']
word = avr['word']
NAMES = {
    '_ZN16AccessoryOutputs5applyENS_6OutputE': 'apply',
    '_ZN16AccessoryOutputs19initializeCaseLightEv': 'init',
    '_ZN8Lighting12_GLOBAL__N_16setRgbENS_5ColorE': 'set',
    '_ZN12_GLOBAL__N_125cutMachineOutputsForResetEv': 'reset',
}


def functions(elf):
    bounds = {}
    for symbol, address, size, info, section in cut['elf_symbols'](elf):
        key = NAMES.get(re.sub(r'\.lto_priv\.\d+$', '', symbol))
        if key is not None:
            assert info & 15 == 2 and section[2] & 4 and size > 0
            assert key not in bounds and section[3] <= address < address+size <= section[3]+section[5]
            bounds[key] = (address, size)
    return bounds


def linear(code, bounds, start, ops, tail=None):
    """Exclude entry after SREG capture and any path out before restoration."""
    exit_pc = sum(bounds) - (4 if tail else 2)
    if tail:
        assert avr['far'](code, exit_pc, 0x940c) == tail
    else:
        assert word(code, exit_pc) == 0x9508
    edges, calls = avr['graph'](code, bounds, word(code, exit_pc))
    assert {pc for pc in edges if not edges[pc]} == {exit_pc}
    assert avr['reachable'](edges, bounds[0]) == edges.keys()
    assert not calls and start in avr['reachable'](edges, bounds[0])
    pc = start
    for op in ops:
        if pc != start:
            assert [q for q, targets in edges.items() if pc in targets] == [pc-2]
        assert word(code, pc) == op and edges[pc] == {pc+2}
        pc += 2
    return edges


def set_rgb(code, bounds):
    # Check every path to the atomic operation. Forget the predicates so
    # even infeasible colour combinations must preserve all non-RGB bits.
    start, size = bounds
    edges, calls = avr['graph'](code, bounds, 0x9508)
    assert not calls and size == 122
    capture = start+30
    # IN r20,SREG / CLI / LDS r19,PORTH / ANDI r19,0xc7 /
    # OR r18,r19 / STS PORTH,r18 / OUT SREG,r20
    window = (0xb74f, 0x94f8, 0x9130, 0x102, 0x7c37, 0x2b23, 0x9320, 0x102, 0xbf4f)
    assert all(word(code, capture+2*i) == op for i, op in enumerate(window))
    pcs = [capture+i for i in (0, 2, 4, 8, 10, 12, 16, 18)]
    for p, q in zip(pcs, pcs[1:]):
        assert edges[p] == {q} and {k for k in edges if q in edges[k]} == {p}

    paths, masks, visited = [(start, None, set())], set(), set()
    while paths:
        pc, pins, trail = paths.pop()
        assert pc not in trail
        if pc == capture:
            assert pins is not None and not pins & 0xc7
            masks.add(pins)
            continue
        visited.add(pc)
        w = word(code, pc)
        if w & 0xf0f0 in (0xe020, 0x6020):  # LDI or ORI r18
            bits = ((w >> 4) & 0xf0) | (w & 15)
            pins = bits if w >> 12 == 14 else pins | bits
        else:
            # LDI/ORI r25, CPI, CPSE, AND on a colour, RJMP, BREQ/BRNE
            assert (w & 0xf0f0 in (0xe090, 0x6090) or w >> 12 in (3, 12)
                    or w in (0x1161, 0x2377, 0x2388) or w & 0xfc07 in (0xf001, 0xf401))
        assert edges[pc]
        paths += [(p, pins, trail | {pc}) for p in edges[pc]]
    assert masks == set(range(0, 64, 8))
    # The tail updates only OCR4A/B/C and TCCR4A, never the port.
    tail = avr['reachable'](edges, pcs[-1])
    assert not tail & (visited | set(pcs[:-1]))
    assert visited | set(pcs) | tail == edges.keys()
    writes = []
    for pc in sorted(tail):
        w = word(code, pc)
        if w & 0xfe0f == 0x9200:
            writes.append(word(code, pc+2))
        elif w & 0xfe0f == 0x9000:
            assert word(code, pc+2) == 0xa0
        else:
            assert w in (0xe520, 0x9f62, 0x01a0, 0x2411, 0x9f72, 0x9f82, 0x0190,
                         0x7587, 0x2b98, 0x9508)
    assert writes == [0xa9, 0xa8, 0xab, 0xaa, 0xad, 0xac, 0xa0]
    for old in range(256):
        for pins in masks:
            assert ((old & 0xc7) | pins) & 0xc7 == old & 0xc7
    return capture, visited


def verify(code, bounds, terminal):
    capture, seen = set_rgb(code, bounds['set'])
    # Init uses Y=0x102, then Y=0x101. Preserve PH6 and DDH6.
    init, size = bounds['init']
    save, = [p for p in range(init, init+size, 2) if word(code, p) == 0xb79f]
    linear(code, bounds['init'], save, (0xb79f, 0x94f8, 0xe0c2, 0xe0d1, 0x8188, 0x7c87,
                                       0x8388, 0xe0c1, 0xe0d1, 0x8188, 0x6388, 0x8388, 0xbf9f), bounds['apply'][0])
    # Same PORTH mask in the reset leaf under the terminal CLI.
    reset, size = bounds['reset']
    assert terminal['machineLeaf'] == reset
    head = terminal['requiredPrefix']
    assert word(code, head[0]) == 0x94f8 and head[8] == terminal['machineCutCall']
    assert avr['far'](code, head[8], 0x940e) == reset
    load, = [p for p in range(reset, reset+size, 2) if word(code, p) == 0xe0e2]
    linear(code, bounds['reset'], load, (0xe0e2, 0xe0f1, 0x8180, 0x7c87, 0x8380))
    colour = capture-2
    assert word(code, colour) == 0x6220
    # Genuine PC-relative branch to the port load that skips CLI.
    bypass = sum(bounds['set'])-6
    assert bypass in seen and word(code, bypass) == 0xf2a1
    return [(capture+2, 0), (capture+8, 0x7837), (capture+16, 0xbf5f), (colour, 0x6420),
            (bypass, word(code, bypass)+16), (save+2, 0), (save+10, 0x7887),
            (save+18, 0x6788), (load+6, 0x7887)]


def main(path):
    assert sha256(path.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(path) as z:
        a = json.loads(z.read('a73-linked.json'))
        assert a['merge'] == os.environ['TARGET_SHA'] and not a['archiveFailures']
        assert set(a['boards']) == set(cut['PINS'])
        for name, board in a['boards'].items():
            code = cut['flash'](z, name, board)
            bounds = functions(z.read(name+'/build/Repetier.ino.elf'))
            if name == 'RF1000':
                assert 'set' not in bounds
                print(name, 'no setRgb symbol')
                continue
            assert bounds.keys() == {'init', 'set', 'reset', 'apply'}
            terminal = board['foregroundMask']['terminalHeaterOffProof']
            mutations = verify(code, bounds, terminal)
            for pc, replacement in mutations:
                assert word(code, pc) != replacement
                altered = code.copy()
                altered[pc:pc+2] = replacement.to_bytes(2, 'little')
                try:
                    verify(altered, bounds, terminal)
                except AssertionError:
                    continue
                raise AssertionError(('accepted lighting mutation', name, hex(pc)))
            print(name, 'PORTH preserved, 2048 port/mask pairs, rejected', len(mutations),
                  'mutations, releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    main(Path(sys.argv[1]))
