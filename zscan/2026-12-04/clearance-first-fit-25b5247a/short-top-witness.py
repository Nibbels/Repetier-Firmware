#!/usr/bin/env python3
"""Exercise the linked Timer1 handler with selected post-clearance CTC phases."""

import argparse
import json
from pathlib import Path

from importlib.machinery import SourceFileLoader

TIFR1 = 0x36
TCNT1 = 0x84
OCR1A = 0x88
TIMSK1 = 0x6f
COMPARE_A = 2


def run_cases(cpu_base, image, mask_state):
    class Timer1Cpu(cpu_base):
        """Virtual /1 CTC register accesses; IRQ arrival is a fixture input."""

        def __init__(self, elapsed, remainder):
            super().__init__(image)
            for name, offsets in mask_state.items():
                for offset in offsets:
                    self.symput(name, 0, offset=offset)
            self.symput('stepperWait', remainder, 4)
            self.put(0x6e, 5)  # COMPB + overflow; physical E disabled
            self.put(TIMSK1, COMPARE_A)
            self.top = 1000
            self.counter = 0
            self.now = 0
            self.cy = elapsed
            self.latch = 0
            self.equalities = []
            self.top_writes = []

        def sync(self):
            elapsed = self.cy - self.now
            assert elapsed >= 0
            while self.counter + elapsed > self.top:
                ticks = self.top + 1 - self.counter
                assert ticks > 0
                elapsed -= ticks
                self.now += ticks
                self.counter = 0
                self.equalities.append(self.now)
                self.mem[TIFR1] |= COMPARE_A
            self.counter += elapsed
            self.now = self.cy

        def read(self, address):
            if address in (TIFR1, TCNT1, TCNT1 + 1):
                self.sync()
            if address == TCNT1:
                self.latch = self.counter >> 8
                return self.counter & 255
            if address == TCNT1 + 1:
                return self.latch
            return super().read(address)

        def write(self, address, value):
            if address in (OCR1A, OCR1A + 1):
                self.sync()
            if address == OCR1A + 1:
                self.latch = value
            if address == OCR1A:
                self.top = self.latch * 256 + value
                assert self.top > self.counter
                self.top_writes.append([self.cy, self.top])
            super().write(address, value)

        def invoke(self):
            # The prior equality's flag has already been acknowledged on
            # vector admission. A new equality during the body remains sticky.
            self.sync()
            self.mem[TIFR1] &= ~COMPARE_A
            self.setflag(7, False)
            start = self.cy
            self.run(image.symbols['__vector_17'])
            self.sync()
            assert not self.edges
            assert self.mem[TIMSK1] & COMPARE_A
            return {'entry_cycles': start, 'exit_cycles': self.cy,
                    'compare_equalities_after_admission': self.equalities,
                    'top_writes': self.top_writes, 'exit_top': self.top,
                    'exit_remainder': self.symget('stepperWait', 4),
                    'exit_compare_pending': bool(self.mem[TIFR1] & COMPARE_A)}

    results = {}
    for remainder in (0, 1001):
        for elapsed in (15, 900):
            key = f'remainder_{remainder}_entry_{elapsed}'
            results[key] = Timer1Cpu(elapsed, remainder).invoke()
    assert results['remainder_0_entry_15']['exit_remainder'] == 0
    assert results['remainder_0_entry_900']['exit_remainder'] == 3001
    assert results['remainder_1001_entry_15']['exit_remainder'] == 0
    assert results['remainder_1001_entry_900']['exit_remainder'] == 1001
    assert results['remainder_1001_entry_900']['exit_top'] == 1000
    assert results['remainder_1001_entry_900']['exit_compare_pending']
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    carry = SourceFileLoader('carry', str(Path(__file__).with_name('carry-1875.py'))).load_module()
    linked = carry.import_path('linked_motion', args.repo / 'tools/avr-motion-diagnostics/linked_motion.py')
    boards = {
        board: run_cases(linked.CPU, linked.Image(args.archive, board), carry.MASK_STATE)
        for board in carry.BOARD_NAMES
    }
    args.out.write_text(json.dumps({
        'tested_commit': carry.INTEGRATION,
        'scope': 'Selected local entry phases and remainders, actual linked AVR vector. '
                 'External entry delay is injected. No nested ISR simulation '
                 'or end-to-end phase reachability claim.',
        'boards': boards,
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
