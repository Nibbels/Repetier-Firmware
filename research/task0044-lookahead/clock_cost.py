"""Measure existing AvrClock accessors on the supplied linked AVR images.

The simulator starts at the function entry. Includes RET and nested calls,
excludes the caller, asynchronous interrupts and any new estimator code.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools/avr-motion-diagnostics'))
from linked_motion import CPU, Image


def measure(image, name, pending):
    costs = set()
    for ms, remainder, ticks in ((0, 0, 0), (42, 3, 125), (0xffffffff, 124, 255)):
        cpu = CPU(image)
        cpu.sreg = 128
        cpu.symput('(anonymous namespace)::elapsedMs', ms, 4)
        cpu.symput('(anonymous namespace)::remainder', remainder)
        cpu.put(0x46, ticks)  # TCNT0
        cpu.put(0x35, pending)  # TIFR0.TOV0
        result = cpu.run(image.symbols[name])
        micros = ms*1000 + remainder*8 + ticks*4 + pending*1024
        assert result == (ms if name == 'millis' else micros & 0xffffffff)
        assert cpu.flag(7) and not cpu.edges and cpu.r[1] == 0
        costs.add((cpu.cy, cpu.maxirq))
    assert len(costs) == 1
    return costs.pop()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', help='canonical firmware ZIP')
    args = parser.parse_args()
    print('board,accessor,pending,cycles,masked_after_cli_through_restore')
    for board in ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44'):
        image = Image(args.archive, board)
        for name, pending in (('millis', 0), ('micros', 0), ('micros', 1)):
            print(board, name, pending, *measure(image, name, pending), sep=',')
