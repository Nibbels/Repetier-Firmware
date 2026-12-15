#!/usr/bin/env python3
"""Run from the repository root with the original #2909 artifact 16912227920.

python3 -B tools/task0032/g1_rx_z_idle.py /path/to/ci2909.zip

Isolated calls to the linked Z service with fixed edge age and TCNT1.
No vector schedule or physical timing is inferred from these state probes.
"""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path('research/task0032-step-output').resolve()))
import linked_timer1 as lt

SHA = 'b9137506e93b537b9f9953c8eebf504b9a688bee'
ZIP = '518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c'
Z = 'Printer::zMotion'
RAMP = 'ZMotion::correctionCadence_'
CLOCK = 'ZMotion::physicalClock_'
VISITS = ('admitted', 'none', 'fault', 'scan', 'asleep', 'asleep-unhomed')
AGES = (48015, 48016, 51016, 51017)


def gates(c, visit):
    c.symput('Printer::printJob', int(visit == 'fault'), 1, 5)
    c.symput(Z, int(visit == 'scan'), 1, 40)
    c.symput(Z, int(visit != 'asleep-unhomed'), 1, 41)
    for offset in (4, 5):  # asserted and ready masks
        c.symput('motorWake', 27 if visit.startswith('asleep') else 31, 1, offset)


def service(c, pc, target, age):
    c.edges.clear()
    c.timeline.clear()
    c.cy = c.sreg = 0
    c.symput(Z, target, 4, 12)
    c.symput(CLOCK, age, 4)
    c.put(0x84, 0, 2)  # TCNT1, timer_live stays false
    c.put(0x36, 0)     # no pending compare
    c.run(pc)
    assert c.sp == 0x21ff and not c.return_stack
    applied = c.symget(Z, 4, 16, signed=True)
    assert c.symget(Z, 4, 0, signed=True) == 1000 + applied
    assert c.symget(Z, 4, 4, signed=True) == 1000
    return applied, [state for pin, state, _ in c.edges if pin == 'Z']


def check(mod, img, pc, sign, visit, age):
    c, *_ = mod.setup(img, owner=1, delta=(100, 0, 0, 0), rate=10000, n=1,
                      phase='cruise', advance=False, ratio=0, zcor=0, remaining=100)
    gates(c, 'admitted')
    assert c.symget(RAMP) == 15 and c.symget(CLOCK, 4) == 0xffffff
    first = service(c, pc, sign, 0xffffff)
    previous = 14 if sign > 0 else 142
    assert first == (sign, [1, 0]) and c.symget(RAMP) == previous

    if visit != 'none':
        gates(c, visit)
        c.symput(CLOCK, 3001, 4)
        before = c.mem[0x200:img.addr('__bss_end')]
        idle = service(c, pc, sign, 3001)
        assert idle == (sign, [])
        if visit == 'admitted':
            assert c.cy == 79
            before[img.addr(RAMP) - 0x200] = 15
        assert before == c.mem[0x200:img.addr('__bss_end')]
        gates(c, 'admitted')

    # Two more steps in the same direction. Only an admitted idle visit
    # resets the ramp from level 14 to 15 (16 or 17 times 3001 ticks).
    second = service(c, pc, 3 * sign, age)
    expected = (2 * sign, [1, 0]) if age >= (51017 if visit == 'admitted' else 48016) else (sign, [])
    assert second == expected, (img.board, sign, visit, age, second)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    archive = parser.parse_args().archive
    if not __debug__:
        parser.error('assertions required')
    assert sha256(archive.read_bytes()).hexdigest() == ZIP
    with ZipFile(archive) as z:
        assert json.loads(z.read('summary.json'))['sha'] == SHA
    mod = lt.load_interpreter()
    count = 0
    for board in lt.BOARDS:
        img = mod.Image(archive, board)
        assert (img.sizes[Z], img.sizes[RAMP], img.sizes[CLOCK]) == (43, 1, 5)
        pc = img.find('StepExecutor::stepSlowedZCompensation()')
        for args in product((-1, 1), VISITS, AGES):
            check(mod, img, pc, *args)
            count += 1
        print(board, '48 passed')
    assert count == 192
    print('#2909 Z idle cases passed', count)


if __name__ == '__main__':
    main()
