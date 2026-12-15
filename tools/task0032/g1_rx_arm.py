"""Measure isolated RF2000 armQueuedEnergy work, including exact boundary checks.

Pass one or more local build ZIPs. This is a fixed 512-step segment per
entry/exit pair, not a whole vector, a worst-case bound or a release test.
The previous completed root trails the armed root by one slot, as on target.
"""
from hashlib import sha256
from math import isqrt
from pathlib import Path
from statistics import mean
from zipfile import ZipFile
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'avr-motion-diagnostics'))
from linked_motion import Image, CPU
import printline_layout as pl
from g1_energy_witness import timer_commit_layout

BOARD = 'RF2000'
RATE = 11428
ACCEL = 228570
SLOTS = 512


def profile(img, entry, exit_rate):
    c = CPU(img)
    arm = img.find('StepExecutor::armQueuedEnergy(')
    move = img.addr('PrintLine::queue')
    clock = img.addr('StepExecutor::stepClocks') + 11
    c.put(move + pl.ACCELERATION, ACCEL, 4)
    c.put(move + pl.V_MAX, RATE, 2)
    ceiling, delta = RATE**2, 2 * ACCEL
    before = entry**2
    c.put(clock, before, 4)
    c.put(clock + 4, (ceiling + delta - 1) // delta, 4)
    c.put(clock + 8, entry, 2)
    c.symput('StepExecutor::queuedCadenceScale', 65535, 2)
    c.symput('StepExecutor::queuedExitEnergy', exit_rate**2, 4)
    c.symput('StepExecutor::queuedRate', entry, 2)
    groups = {}
    for left in range(SLOTS, 0, -1):
        end = min(ceiling, before + delta, exit_rate**2 + delta * (left - 1))
        assert end >= before - delta
        denom = isqrt(before) + isqrt(end)
        delay = (32000000 + denom - 1) // denom
        c.put(move + pl.REMAINING, left, 4)
        c.setpair(24, move)
        c.sreg = 128
        c.cy = 0
        c.minsp = c.sp
        c.calls.clear()
        c.run(arm)
        assert c.sp == 0x21ff and c.flag(7) and not c.edges
        assert (c.get(clock, 4), c.get(clock + 8, 2)) == (end, isqrt(end))
        assert int.from_bytes(c.r[22:26], 'little') == delay
        assert c.symget('StepExecutor::queuedCadenceScale', 2) == 0
        assert c.symget('StepExecutor::queuedCadencePeriod', 2) == RATE
        path = 'up' if end > before else 'down' if end < before else 'flat'
        groups.setdefault(path, []).append(c.cy)
        c.symput('StepExecutor::queuedRate', isqrt(before), 2)
        before = end
    assert before == exit_rate**2
    return {k: dict(n=len(v), low=min(v), average=round(mean(v), 1), high=max(v))
            for k, v in groups.items()}


def measure(archive):
    with ZipFile(archive) as z:
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures']
        board = meta['targets'][BOARD]
        for ext, digest in [('elf', board['elf_sha256']), ('hex', board['image_sha256']['Repetier.ino.hex'])]:
            assert sha256(z.read(f'{BOARD}/build/Repetier.ino.{ext}')).hexdigest() == digest
    image = Image(str(archive), BOARD)
    timer_commit_layout(image)
    profiles = {f'{a}-{b}': profile(image, a, b) for a, b in ((0, 0), (0, RATE), (RATE, RATE), (RATE, 0))}
    return dict(sha=meta['sha'], archive=sha256(archive.read_bytes()).hexdigest(),
                elf=board['elf_sha256'], profiles=profiles, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('archives', type=Path, nargs='+')
    for archive in arg.parse_args().archives:
        print(json.dumps(measure(archive)), flush=True)
