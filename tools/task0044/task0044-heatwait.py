#!/usr/bin/env python3
"""Linked RF1000 HeatWait during ordinary and shared-slot execution.

Enter at the outer foreground fault owner after the wait has failed. The
heater, host wire and DMS sampling are outside this motion fixture. Inject
observation authority, never motion descriptors, rates or E debt.
"""
import argparse
from pathlib import Path
import runpy
import sys

sys.dont_write_bytecode = True
timed = runpy.run_path(str(Path(__file__).with_name('task0044-timed-admission.py')))
admission = timed['admission']
from task0044_admission_timer import MotionTimer, TimedCPU, OUTPUT, TIMER1
import printline_layout as pl

SENSE = 'Printer::senseOffsetControl'
JOB = 'Printer::printJob'
REPEAT, DONE = 32, 64


class FaultTimer(MotionTimer):
    cutting = False
    discarded = False

    def __init__(self, cpu):
        super().__init__(cpu, hold_motion=True)
        self.output = cpu.img.addr(OUTPUT)

    def check_timer1_mask(self):
        # The first Timer1 emergency entry masks its own vector and exits.
        if self.discarded:
            assert not self.cpu.get(0x6f) & 2
        else:
            super().check_timer1_mask()

    def write(self, address, value):
        c = self.cpu
        if address == self.count_address and self.cutting:
            assert not self.discarded and not value and self.depth >= 2
            assert not self.in_irq and not c.flag(7) and c.symget('Printer::blockAll')
            self.discarded = True
            return False
        if self.discarded:
            # Even a transient new queue owner, E request or armed timer
            # that later gets cancelled would violate the terminal fence.
            if self.output <= address < self.output + 4 or self.queue <= address < self.queue + 2:
                assert not value
            if address in (0x6e, 0x6f):
                assert not value & 2
            if address == self.count_address:
                assert not value
        return super().write(address, value)


def trial(img, phase):
    c, x0 = admission['warm'](img, 20, TimedCPU)
    t = FaultTimer(c)
    g1 = timed['G1Input'](img)
    for line in range(1, 21):
        g1.decode(c, line, x0 + line * 16 / 152.38, line * 2 / 256)
        c.run(g1.execute)
        g1.pop(c)
    base = img.addr('PrintLine::queue')
    q = t.queue
    assert 2 < t.depth < 20  # real identical G1s shared at least one slot
    # Decode one extra movement, leave it parked in the command FIFO.
    g1.decode(c, 21, x0 + 21 * 16 / 152.38, 42 / 256)
    parked = c.pair(24)
    t.start_motion()
    for _ in range(2000):
        t.advance_to(max(c.cy, t.next_due()))
        slot = c.get(q, 2)
        if not slot or not c.symget('StepExecutor::queuedExitEnergy', 4) or not c.symget('StepExecutor::queuedRate', 2):
            continue
        if c.get(slot + 1) & (REPEAT | DONE) != phase or t.depth < 2:
            continue
        if not c.symget(OUTPUT, 2, 2) or not 0 < c.get(slot + pl.REMAINING, 4) < 16:
            continue
        # The ordinary case also requires outstanding E work and an armed Compare A.
        if not phase and not (c.symget(OUTPUT, 2) and c.get(0x6e) & 2):
            continue
        break
    else:
        raise AssertionError(('missing reservation', phase))
    assert not t.in_irq and c.flag(7) and not c.return_stack
    assert slot == base + c.get(q + 2) * pl.SLOT_SIZE
    if phase != REPEAT:
        # Positive exit outside the first half requires a real successor,
        # not just the internal continuation of a compressed pair.
        following = base + (c.get(q + 2) + 1) % pl.QUEUE_CAPACITY * pl.SLOT_SIZE
        assert c.get(following) & 1 and c.get(following + pl.V_START, 2)
        assert c.get(slot + pl.V_END, 2) and c.get(following + pl.REMAINING, 4)
    assert img.sizes[SENSE] == 26 and img.sizes[JOB] == 6
    assert not c.symget(JOB, 1, 5) and not c.symget('Printer::blockAll')
    assert not c.symget(OUTPUT, 1, 16) and c.get(0x6f) & 2
    # Adversarial stale transaction: Prepared, Submitted + Confirmed,
    # learning active, and Fresh Z settlement. Check all revocation effects.
    c.symput(SENSE, 2, 1, 6)
    c.symput(SENSE, 8 | 16, 1, 7)
    c.symput(SENSE, 1, 1, 9)
    c.symput(SENSE, 3, 1, 10)
    edges = len(t.x_edges), len(t.e_edges)
    assert all(edges) and not t.pins_high
    depth, irq = t.depth, t.vectors[TIMER1]
    t.cutting = True
    c.r[24] = 2  # Printer::ForegroundFault::HeatWait
    c.run(img.find('Printer::stopForForegroundFault('))
    t.cutting = False

    def stopped():
        assert t.discarded and not t.depth and not c.get(q, 2)
        assert c.get(q + 2) == c.get(q + 3) and not c.symget('stepperWait', 4)
        assert c.flag(7) and c.symget('Printer::blockAll') and c.symget(JOB, 1, 5) == 6
        assert not c.symget(OUTPUT, 4) and not c.symget(OUTPUT, 1, 14)
        assert c.symget(OUTPUT, 1, 16) & 2 and not c.get(0x6e) & 2
        assert c.symget(SENSE, 1, 6) == 3 and c.symget(SENSE, 1, 7) == 3
        assert not c.symget(SENSE, 1, 9) and c.symget(SENSE, 1, 10) == 2
        assert (len(t.x_edges), len(t.e_edges)) == edges and not t.pins_high

    stopped()
    # Even a direct dispatch of an already decoded G1 must not restart
    # motion. The normal outer loop can simply skip this dispatch.
    c.setpair(24, parked)
    c.run(g1.execute)
    g1.pop(c)
    stopped()
    t.advance_to(c.cy + timed['CPU_HZ'] // 100)
    stopped()
    assert t.vectors[TIMER1] == irq + 1 and not c.get(0x6f) & 2
    print(f'HeatWait phase={phase} depth={depth} X/E edges={edges}, terminal fence passed')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts', type=Path, required=True)
    a = p.parse_args()
    image = admission['prepare_image'](admission['avr'], admission['linked']['image'](a.artifacts, 'RF1000'))
    for repeated in (0, REPEAT, REPEAT | DONE):
        trial(image, repeated)
