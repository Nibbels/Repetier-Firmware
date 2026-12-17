"""Timer0 compare B at the HAL mask clear and after timely rearm.

Clock origin is the W1C, *not* reset. Count all counter/prescaler
states without assuming which ones setup reaches. Bound a same-edge
clear externally without changing NormalTimer's rejection of the tie.
No interrupt response, first output or silicon guarantee is implied.
"""
from collections import Counter
from itertools import product

from avr_peripherals import NormalTimer


def startup():
    strict, outcomes = Counter(), Counter()
    for count, phase in product(range(256), range(64)):
        options = []
        for seed in (64, 95):
            timer = NormalTimer(8, 64, phase, count, (0, seed))
            delay = timer.next_flag(4)
            assert delay == ((seed-count) % 256 + 1)*64 - phase
            assert timer.next_flag(1) == (256-count)*64 - phase
            tie = phase == 0 and count == seed+1
            assert tie == (delay == 16384)
            options.append((0, delay) if tie else (delay,))
        strict[options[1][-1] - options[0][-1]] += 1
        outcomes.update(b-a for a,b in product(*options))
    assert strict == {1984: 14400, -14400: 1984}
    assert outcomes == {1984: 14401, -14400: 1985}
    print('W1C first flag delta 95 vs 64', dict(strict), 'including ties', dict(outcomes))


def rearm():
    # Time zero is the flag edge, already one tick past equality.
    for seed, nearest in ((64,64), (95,2048)):
        targets = [(seed+64*i) % 256 for i in range(4)]
        assert min(min((v+1)*64,(255-v)*64) for v in targets) == nearest
        for old in targets:
            for age in range(1,4033):
                timer = NormalTimer(8,64,counter=(old+1)%256,ocr=(0,old))
                try:
                    timer.write_ocr(1,(old+64)%256,age)
                except AssertionError as err:
                    assert age == 4032 and 'equality-plateau' in str(err)
                else:
                    assert age < 4032 and timer.next_flag(4) == 4096
    print('REARM 8 targets x 4031 delays, 8 rejected boundaries, releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    startup()
    rearm()
