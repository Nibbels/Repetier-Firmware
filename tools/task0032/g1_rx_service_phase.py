"""Warm RF2000 probe with changed 100 ms divider phase, unchanged linked clocks.

The feature and temperature ticks use the same divider. Shift both, retaining
the original 39-tick scan phase, all IRQ costs, the PWM step and G1 start.
Use fresh bound meters produced by g1_rx_ring. No cold-start inference.
"""
from pathlib import Path
import shutil
import sys
import tempfile

from g1_rx_ring import edit, run
from g1_rx_cadence import settle


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    variant, profile, seed, feed, offset = sys.argv[1:]
    seed, feed, offset = map(int, (seed, feed, offset))
    assert seed in (64, 128)
    assert (variant, profile, feed, offset) in (
        ('wide', 'fixed', 75, 0), ('ref', 'ramp', 60, 320))
    base = Path(f'{variant}-{profile}-64')
    build = Path('build-' + variant)
    kind = f'{variant}-seed{seed}-{profile}'
    target = Path(f'{kind}-64')
    assert not target.exists()
    with tempfile.TemporaryDirectory() as tmp:
        meter = Path(tmp) / 'meter'
        shutil.copytree(base, meter, ignore=shutil.ignore_patterns('.git', '__pycache__'))
        src = meter / 'tools/task0032'
        settle(src)
        edit(src / 'peripheral_fixture.py', [
            ('self.initial = dict(sharedTimerPrescalerPhase=timer_phase,',
             "assert c.symget('__vector_22::counter100Periodical', 2) == 0\n"
             f"        c.symput('__vector_22::counter100Periodical', {seed}, 2)\n"
             f"        self.initial = dict(serviceSeed={seed}, sharedTimerPrescalerPhase=timer_phase,"),
            ("'__vector_22::counter100Periodical', 2) == pwm % 391",
             f"'__vector_22::counter100Periodical', 2) == ({seed}+pwm) % 391")])
        target.symlink_to(meter, target_is_directory=True)
        try:
            run(kind, 64, 'on', feed, offset, build.with_suffix('.zip'), build)
        finally:
            target.unlink()


if __name__ == '__main__':
    main()
