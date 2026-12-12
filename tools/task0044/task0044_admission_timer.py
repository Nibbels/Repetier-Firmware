"""Conditional linked RF1000 motion clock for the Task0044 admission probe.

Run the linked Timer1 compare and Timer0 A/overflow vectors on the same CPU
and RAM as the foreground, including interrupt blocking and nested E. The
CTC model rejects a second compare before the ISR commits its next TOP.
Timer0 uses the existing normal-timer model with a declared event order.
Other peripherals, boot, wire, LCD, ADC/heater/PWM and watchdog are outside
this fixture. GPIO pulses are observations, not a physical-machine test.
"""

from collections import Counter
from pathlib import Path
import sys

from avr_peripherals import NormalTimer
from peripheral_fixture import e_compare_sites, ram_symbol
import printline_layout as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'research/task0032-step-output'))
from linked_timer1 import load_interpreter

# The maintained extension adds instruction-boundary handling to the same
# cycle interpreter used by the unmodified rolling admission reference.
# Use its underlying opcode CPU without the isolated per-vector I/O shim.
InstructionCPU = load_interpreter().CPU.__mro__[1]
RETURN = 0x3fffe
TIMER1, EXTRUSION, MILLIS = 17, 21, 23
OUTPUT = 'Printer::extrusionOutput'


class TimedCPU(InstructionCPU):
    timer = None

    def boundary(self, pc):
        if self.timer is not None:
            self.timer.boundary(pc)

    def watchdog_reset(self):
        raise AssertionError('watchdog instructions outside this fixture')

    def read(self, address):
        if self.timer is not None:
            result = self.timer.read(address)
            if result is not None:
                return result
        return super().read(address)

    def write(self, address, value):
        if self.timer is None or not self.timer.write(address, value & 255):
            super().write(address, value)


class IdleBoundary(Exception):
    """The CPU has no awake foreground call to resume."""


class MotionTimer:
    def __init__(self, cpu, *, run_clock=True, hold_motion=False,
                 e_order='cancel-old-match'):
        assert cpu.img.board == 'RF1000' and cpu.timer is None
        self.cpu = cpu
        self.run_clock = run_clock
        self.motion_held = hold_motion
        self.t0 = NormalTimer(8, 64, old_equality=e_order)
        self.ocr1 = 3000
        self.t1_epoch = cpu.cy
        self.t1_due = self.t1_epoch + self.ocr1 + 1
        self.t1_high = self.t1_latched_high = None
        self.masked_clear = e_compare_sites(cpu.img)[1]
        self.ms = ram_symbol(cpu.img, 'elapsedMs')
        self.frac = ram_symbol(cpu.img, '::remainder')
        assert cpu.img.sizes[self.ms] == 4 and cpu.img.sizes[self.frac] == 1
        self.ms_address = cpu.img.addr(self.ms)
        assert not cpu.symget(self.ms, 4) and not cpu.symget(self.frac)
        self.queue = cpu.img.addr('PrintLine::queue') + pl.QUEUE_METADATA
        self.count_address = self.queue + pl.MOVE_QUEUE[1]['count_'] - pl.QUEUE_METADATA
        assert cpu.img.sizes['PrintLine::queue'] == pl.QUEUE_SIZE
        assert not cpu.get(self.queue, 2) and not cpu.get(self.count_address)
        assert cpu.img.sizes[OUTPUT] == 17
        self.queue_events = []
        self.empty_at = []
        self.x_edges = []
        self.x_completed_rates = []
        self.e_edges = []
        assert cpu.img.sizes['StepExecutor::stepClocks'] == 2 * 11
        self.queued_peak = cpu.img.addr('StepExecutor::stepClocks') + 11 + 8
        self.pins_high = set()
        self.irq_stack = []
        self.isr_cycles = Counter()
        self.vectors = Counter()
        self.max_entry_delay = Counter()
        self.idle_cycles = self.irq_cycles = 0
        self.sleeping = False
        self.instruction = self.prior_instruction = None
        self.next_e = self.next_millis = float('inf')
        self.e_w1c_ties = 0
        self.held_e = 0
        self.drain_cycles = 0
        for address, direction in ((0x21, 0x50), (0x30, 0xcb), (0x10a, 0x0a)):
            cpu.put(address, direction)
        # Declared referenced, enabled, already settled motors. No queue
        # descriptors or pulse debt are injected.
        assert cpu.img.sizes['motorWake'] == 6
        cpu.symput('motorWake', 31, 1, 4)
        cpu.symput('motorWake', 31, 1, 5)
        cpu.symput('StepExecutor::directionOwner', 0)
        cpu.symput('stepperWait', 0, 4)
        cpu.put(0x44, 0)
        cpu.put(0x45, 3)  # Timer0 normal /64
        cpu.put(0x6e, 1 if run_clock else 0)
        cpu.put(0x6f, 0 if hold_motion else 2)
        cpu.put(0x88, self.ocr1, 2)
        self.update_timer0_due()
        cpu.timer = self

    @property
    def in_irq(self):
        return bool(self.irq_stack)

    @property
    def foreground_cycle(self):
        active = self.cpu.cy - self.irq_stack[0]['start'] if self.in_irq else 0
        return self.cpu.cy - self.irq_cycles - self.idle_cycles - active

    @property
    def depth(self):
        return self.cpu.get(self.count_address)

    def start_motion(self):
        """Release a declared warm planner preload from a fresh CTC epoch."""
        assert self.motion_held and not self.cpu.get(0x6f) and not self.in_irq
        self.motion_held = False
        self.t1_epoch = self.cpu.cy
        self.t1_due = self.t1_epoch + self.ocr1 + 1
        self.cpu.put(0x6f, 2)

    def update_timer0_due(self):
        mask = self.cpu.get(0x6e)
        self.next_e = self.t0.due(2) if mask & 2 else float('inf')
        self.next_millis = self.t0.due(1) if mask & 1 else float('inf')

    def next_due(self):
        t1 = self.t1_due if self.cpu.get(0x6f) & 2 else float('inf')
        return min(t1, self.next_e, self.next_millis)

    def boundary(self, pc):
        c = self.cpu
        returned = False
        if self.in_irq:
            frame = self.irq_stack[-1]
            if pc == frame['pc'] and len(c.return_stack) == frame['depth']:
                self.complete(frame)
                returned = True
        # Both SEI and RETI defer further interrupt admission by one
        # resumed instruction. GCC's SPH/SREG/SPL sequence is also atomic.
        instruction = c.img.code.get(self.instruction, ())
        previous = instruction[1] if instruction else None
        if previous in ('sei', 'reti') or instruction[1:3] == ('bset', ('7',)):
            deferred = True
        else:
            deferred = (instruction[1:3] == ('out', ('0x3f', 'r0'))
                        and c.img.code.get(self.prior_instruction, ())[1:3] == ('out', ('0x3e', 'r29'))
                        and c.img.code.get(pc, ())[1:3] == ('out', ('0x3d', 'r28')))
        if not (returned or deferred) and c.flag(7) and c.cy >= self.next_due():
            if c.get(0x6f) & 2 and c.cy >= self.t1_due:
                vector = TIMER1
            elif c.cy >= self.next_e:
                vector = EXTRUSION
            else:
                vector = MILLIS
            self.begin(vector, pc)
        elif self.sleeping and pc == RETURN and not c.return_stack:
            # A sleeping foreground has no resumed instruction; the next
            # time jump is a new idle boundary rather than a nested IRQ.
            raise IdleBoundary
        self.prior_instruction, self.instruction = self.instruction, c.pc

    def begin(self, vector, pc):
        c = self.cpu
        assert not self.in_irq or self.irq_stack[-1]['vector'] == TIMER1
        if vector == TIMER1:
            assert not self.in_irq and c.cy - self.t1_due <= self.ocr1
            due = self.t1_due
            self.t1_epoch = due
            self.t1_due = due + self.ocr1 + 1
        else:
            bit = 2 if vector == EXTRUSION else 1
            self.t0.advance(c.cy)
            due = self.t0.pending[bit]
            assert c.cy - due < 16384
            # The dispatcher samples the sticky old flag at this instruction
            # boundary and the acknowledged vector begins five cycles later.
            # Passing a clock-edge tie to NormalTimer.clear would reject it as
            # an MMIO W1C. A vector acknowledges the sampled set flag itself.
            self.t0.flags &= ~bit
            self.t0.pending.pop(bit)
            self.update_timer0_due()
        self.max_entry_delay[vector] = max(self.max_entry_delay[vector], c.cy - due)
        self.vectors[vector] += 1
        self.irq_stack.append(dict(vector=vector, pc=pc, start=c.cy, depth=len(c.return_stack),
                                   sp=c.sp, registers=bytes(c.r), sreg=c.sreg,
                                   far=bytes(c.mem[0x5b:0x5d]), children=0,
                                   pins=self.pins_high.copy()))
        c.pushreturn(pc)
        c.setflag(7, 0)
        c.cy += 5
        c.pc = vector * 4

    def check_timer1_mask(self):
        assert self.cpu.get(0x6f) & 2

    def complete(self, frame):
        c = self.cpu
        assert c.sp == frame['sp'] and bytes(c.r) == frame['registers']
        assert c.sreg == frame['sreg'] and bytes(c.mem[0x5b:0x5d]) == frame['far']
        vector = frame['vector']
        if vector == TIMER1:
            self.check_timer1_mask()
            assert c.cy < self.t1_due
        elif vector == MILLIS:
            elapsed_us = self.vectors[MILLIS] * 1024
            assert c.symget(self.ms, 4) == elapsed_us // 1000
            assert c.symget(self.frac) == elapsed_us % 1000 // 8
        assert self.pins_high == frame['pins'], (vector, c.cy, self.pins_high, c.edges[-8:])
        charged = c.cy - frame['start']
        self.isr_cycles[vector] += charged - frame['children']
        self.irq_stack.pop()
        if self.in_irq:
            self.irq_stack[-1]['children'] += charged
        else:
            self.irq_cycles += charged

    def read(self, address):
        c = self.cpu
        if address == 0x46:
            return self.t0.counter_at(c.cy)
        if address == 0x35:
            self.t0.advance(c.cy)
            self.update_timer0_due()
            return self.t0.flags
        if address == 0x36:
            return 2 if c.cy >= self.t1_due else 0
        if address == 0x84:
            sample = c.cy - self.t1_epoch
            assert self.in_irq and c.cy < self.t1_due and 0 <= sample < 65536
            self.t1_latched_high = sample >> 8
            return sample & 255
        if address == 0x85:
            high = self.t1_latched_high
            assert high is not None
            self.t1_latched_high = None
            return high
        return None

    def write(self, address, value):
        c = self.cpu
        if address == 0x89:
            assert self.in_irq and c.cy < self.t1_due and self.t1_high is None
            self.t1_high = value
            return True
        if address == 0x88:
            assert self.t1_high is not None and c.cy < self.t1_due
            self.ocr1 = value + (self.t1_high << 8)
            self.t1_high = None
            self.t1_due = self.t1_epoch + self.ocr1 + 1
            assert self.t1_due > c.cy
            c.put(address, self.ocr1, 2)
            return True
        if address == 0x35:
            assert value == 2 and not c.flag(7)
            self.t0.advance(c.cy)
            order = 'reject'
            if self.t0.events[2] and self.t0.events[2][-1] == c.cy:
                assert self.instruction == self.masked_clear and not c.get(0x6e) & 2
                # The first masked-start clear may coincide with the old
                # match; use one named order and expose the observed count.
                self.e_w1c_ties += 1
                order = 'clear-wins'
            self.t0.clear(2, c.cy, 'W1C', masked_start_order=order)
            self.update_timer0_due()
            return True
        if address == 0x47:
            self.t0.write_ocr(0, value, c.cy)
            self.update_timer0_due()
        elif address == 0x6e:
            assert not value & ~3 and bool(value & 1) == self.run_clock
            self.t0.advance(c.cy)
            c.put(address, value)
            self.update_timer0_due()
            return True
        elif address == self.count_address:
            old = c.get(address)
            assert abs(value - old) <= 1
            if old != value:
                self.queue_events.append((c.cy, old, value))
                if value == 0:
                    assert self.in_irq and self.irq_stack[-1]['vector'] == TIMER1
                    self.empty_at.append(c.cy)
        elif address in (0x22, 0x31):
            bit = 0x10 if address == 0x22 else 1
            if (value ^ c.get(address)) & bit:
                assert self.in_irq, ('STEP in foreground', hex(address), c.cy)
                if value & bit:
                    assert address not in self.pins_high
                    self.pins_high.add(address)
                    if address == 0x22:
                        assert self.irq_stack[-1]['vector'] == EXTRUSION
                        self.e_edges.append((c.cy, 1 if value & 0x40 else -1))
                    else:
                        assert self.irq_stack[-1]['vector'] == TIMER1 and not value & 2
                        self.x_edges.append(c.cy)
                        # The queued profile publishes its armed endpoint
                        # root before this pulse, then computes the next.
                        self.x_completed_rates.append(c.get(self.queued_peak, 2))
                else:
                    self.pins_high.remove(address)
        return False

    def advance_to(self, deadline):
        """Advance outside a foreground call, dispatching every modeled IRQ."""
        c = self.cpu
        assert c.flag(7) and not c.return_stack and not self.in_irq
        assert deadline >= c.cy
        while self.next_due() <= deadline:
            event = max(c.cy, self.next_due())
            self.idle_cycles += event - c.cy
            c.cy = event
            self.instruction = self.prior_instruction = None
            self.sleeping = True
            try:
                c.run(RETURN, resume=True)
            except IdleBoundary:
                pass
            finally:
                self.sleeping = False
            assert not c.return_stack and not self.in_irq
        if c.cy < deadline:
            self.idle_cycles += deadline - c.cy
            c.cy = deadline

    def motion_stopped(self):
        c = self.cpu
        return (not self.depth and not c.get(self.queue, 2)
                and not c.symget('StepExecutor::queuedRate', 2))

    def stopped(self):
        c = self.cpu
        return self.motion_stopped() and not c.symget(OUTPUT, 4) and not c.get(0x6e) & 2

    def drain_call(self, settled):
        c = self.cpu
        assert c.flag(7) and self.motion_stopped() and not c.get(0x6e) & 2
        start = self.foreground_cycle
        # Commands::waitForMotion(AllOutputs) calls drain with the SREG
        # lock held. Execute that linked method directly to isolate the
        # final E pulse from unrelated periodic services and command I/O.
        pc = c.img.find('ExtrusionOutput::drain()')
        sreg = c.sreg
        c.setflag(7, 0)
        c.setpair(24, c.img.addr(OUTPUT))
        c.run(pc)
        assert not c.flag(7) and c.r[24] == settled
        c.sreg = sreg
        self.drain_cycles += self.foreground_cycle - start

    def finish(self):
        """Drain the linked queue and signed E debt after the final frame."""
        c = self.cpu
        deadline = c.cy + 16_000_000
        assert not self.motion_held
        while not self.stopped():
            if self.motion_stopped() and not c.get(0x6e) & 2:
                debt = c.symget(OUTPUT, 2, signed=True)
                direction = c.symget(OUTPUT, 1, 13, signed=True)
                assert (c.symget(OUTPUT, 1, 15) and not c.symget(OUTPUT, 2, 2)
                        and abs(debt) == 1 and direction == -debt and not self.held_e), (debt, direction)
                self.held_e = debt
                self.drain_call(settled=False)
                assert c.get(0x6e) & 2
            assert self.next_due() < deadline, ('queue or E debt did not settle', self.depth,
                                               c.symget(OUTPUT, 2, signed=True))
            self.advance_to(max(c.cy, self.next_due()))
        if self.held_e:
            self.drain_call(settled=True)
            assert not c.symget(OUTPUT, 1, 14)
        assert not self.in_irq and not self.pins_high
        assert sum(self.isr_cycles.values()) == self.irq_cycles
        return c.cy
