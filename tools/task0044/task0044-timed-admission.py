#!/usr/bin/env python3
"""RF1000 Binary V2 G1 feedback replay with linked foreground and motion.

The producer supplies a complete checked frame at each foreground opportunity.
Wire, RX IRQ, TX service, DMS, heaters and unrelated main-loop work are
outside this test. ACK publication runs in the image; a fixture sink retires
the acknowledged bytes. Rates are observations for this warm fixture.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import runpy
import struct
import sys

sys.dont_write_bytecode = True
admission = runpy.run_path(str(Path(__file__).with_name("task0044-admission.py")))
from task0044_admission_timer import MotionTimer, TimedCPU
from command_foreground import GCODE_SLOT_BYTES, QUEUE_COUNT_OFFSET, frame_marker
from g1_manifest import encode_binary_v2_g1
from peripheral_fixture import ram_symbol
import printline_layout as pl

CPU_HZ = 16_000_000
PHASES = ("rx", "parser", "prepare", "pair", "reverse", "rest")
CALLS = {
    **admission["CALLS"],
    "queue": "PrintLine::prepareQueueMove(",
    "cartesian": "Printer::prepareDestinationSteps(",
    "extrusion": "ExtrusionPlanner::prepareSteps(",
    "geometry": "PrintLine::setSegmentGeometry(",
}
FLOAT = ("__divsf3", "__mulsf3", "__addsf3", "__subsf3", "sqrt", "sqrtf")


from grid_publication import GridWrites


class Calls(list):
    def __init__(self, cpu):
        super().__init__()
        self.cpu = cpu

    def append(self, item):
        super().append(item)
        c = self.cpu
        if not c.collecting:
            return
        name = c.entries.get(c.pc)
        if name is None:
            return
        depth = len(c.return_stack)
        c.pending[depth] = name, c.timer.foreground_cycle, c.return_stack[-1]
        if name == "suffix":
            c.grid.begin()
        if name == "prepare":
            c.begin_prepare()
        if name == "__divsf3" and c.prepare_depth is not None and depth == c.prepare_depth + 1:
            if bytes(c.r[18:26]) == c.ticks_operands:
                resume = c.return_stack[-1]
                for size, op in ((4, "call"), (2, "rcall")):
                    if c.img.code.get(resume - size, ())[:2] == (size, op):
                        c.ticks_callers[resume] = resume - size
                        break
                else:
                    raise AssertionError(("unknown scale call", resume))


class AdmissionCPU(TimedCPU):
    legacy_reentry = False
    diagonal = False
    low_fill_steps = (7, 8, 38, 39)
    primary_scale = 152.38
    timer = None
    recording = False

    def __init__(self, img):
        super().__init__(img)
        self.y_edges = [0, 0]
        self.grid = GridWrites()
        self.supply = img.addr(ram_symbol(img, "::supply"))
        self.clock_ms = img.addr(ram_symbol(img, "::elapsedMs"))
        self.marker, self.enter_frame, self.leave_frame = frame_marker(img)
        self.base = img.addr(admission["QUEUE"])
        assert img.sizes[admission["QUEUE"]] == pl.QUEUE_SIZE
        self.count_address = self.base + pl.QUEUE_COUNT
        self.write_index = self.base + pl.MOVE_QUEUE[1]["writeIndex_"]
        for part, size in (("::supply", 11 if self.legacy_reentry else 10), ("::elapsedMs", 4)):
            assert img.sizes[ram_symbol(img, part)] == size
        self.entries = {img.find(name): key for key, name in CALLS.items()}
        for name in FLOAT:
            pc = img.symbols.get(name)
            if pc is not None:
                self.entries.setdefault(pc, name)

    @property
    def collecting(self):
        return self.recording and not self.timer.in_irq

    def begin(self, throttle):
        self.recording = True
        self.throttle = throttle
        self.calls = Calls(self)
        self.pending = {}
        self.windows = {}
        self.parser_start = self.parser_end = None
        self.prepare_depth = None
        self.estimate = None
        self.publication = None
        self.ticks_callers = {}
        self.ticks_costs = []

    def begin_prepare(self):
        assert self.prepare_depth is None
        self.prepare_depth = len(self.return_stack)
        self.prepared_slot = self.pair(24)
        self.prepared_depth = self.r[16]  # fourth argument, queuedEntries
        assert self.r[14] == 1
        self.sample_time = None
        self.masked_rate_reads = 0
        self.ticks_operands = struct.pack("<ff", self.get(self.prepared_slot + pl.REMAINING, 4), CPU_HZ)

    def read(self, addr):
        if self.collecting and self.prepare_depth is not None:
            if addr == self.clock_ms and self.sample_time is None:
                self.sample_time = self.get(addr, 4)
            if self.supply + 4 <= addr < self.supply + 6 and not self.throttle:
                self.masked_rate_reads += 1
                return 0
        return super().read(addr)

    def popreturn(self):
        active = self.pending.pop(len(self.return_stack), None) if self.collecting else None
        pc = super().popreturn()
        if active:
            name, start, caller = active
            end = self.timer.foreground_cycle
            assert caller == pc and start < end
            self.windows.setdefault(name, []).append((start, end))
            if name == "__divsf3" and caller in self.ticks_callers:
                self.ticks_costs.append((self.ticks_callers[caller], end - start))
            if name == "suffix":
                self.grid.finish()
            if name == "prepare":
                self.finish_prepare()
        return pc

    def finish_prepare(self):
        slot = self.prepared_slot
        assert self.r[24] == 1 and (slot - self.base) % pl.SLOT_SIZE == 0
        n = self.get(slot + pl.REMAINING, 4)
        rate = self.get(self.supply + 4, 2)
        age = (self.get(self.clock_ms, 4) - self.get(self.supply, 4)) & 0xFFFFFFFF
        if self.sample_time is not None:
            assert self.flag(7)  # return from linked prepare restored the caller's SREG
            age = (self.sample_time - self.get(self.supply, 4)) & 0xFFFFFFFF
        depth = self.prepared_depth
        short = 2 <= n <= (32 if self.legacy_reentry else 64)
        end = 32 if self.legacy_reentry else pl.QUEUE_CAPACITY
        # Current timestamp anchors a whole window. The historical one
        # records the most recent admission.
        fresh = age <= (8 if self.legacy_reentry else 1000)
        eligible = bool(rate and self.get(self.supply + 9) and short and fresh
                        and int(self.legacy_reentry) <= depth < end)
        # A current 2..64-step window can span an empty queue. Bound the
        # effect of an old chord by one admission per 125 ms before reserve.
        local = rate if self.legacy_reentry else max(rate, n * 1000 // 125)
        reserve = local // (32 if self.legacy_reentry else 8)
        cap = local - reserve if depth < 14 else local
        if self.legacy_reentry and depth > 26:
            cap += rate // 32
        if depth >= 32 and not self.legacy_reentry:
            cap = local + reserve
        maximum = self.get(slot + pl.V_MAX, 2)
        # Both profiles use 60 mm/s and the test's axis ceilings permit it.
        applied = self.throttle and eligible
        if applied:
            assert self.sample_time is not None
            if depth < 10 and not self.legacy_reentry:
                # The XY path length dominates E on these profiles.
                # Independently derive the existing low-fill interval
                # before taking the smaller of the two integer ceilings.
                assert n in ((5, 6) if self.diagonal else self.low_fill_steps)
                requested = CPU_HZ * n / (self.primary_scale * 60)
                paced = requested + (250000 - requested) * 3 / (depth + 1)
                cap = min(cap, CPU_HZ // int(paced / n))
            # Feed wins when a deep queue has enough supply.
            cap = min(cap, CPU_HZ // int(CPU_HZ / (self.primary_scale * 60)))
            assert maximum == cap, (depth, rate, age, cap, maximum)
        if not self.throttle:
            assert self.masked_rate_reads
        self.estimate = dict(applied=applied, eligible=eligible if self.throttle else False,
                             rate=rate, age=age, depth=depth, steps=n, maximum=maximum,
                             sampleTime=self.sample_time)
        self.prepare_depth = None

    def write(self, addr, value):
        # RF1000 Y STEP is PF6. Count both edges independently of X (PF0).
        if self.diagonal and addr == 0x31 and (value ^ self.get(addr)) & 0x40:
            self.y_edges[int(bool(value & 0x40))] += 1
        if self.collecting:
            value &= 255
            if self.grid.open and self.base <= addr <= self.count_address:
                self.grid.store(self, addr, value)
            if addr == self.marker:
                if value == self.enter_frame:
                    assert self.parser_start is None and self.parser_end is None
                    self.parser_start = self.timer.foreground_cycle
                elif self.parser_start is not None and self.parser_end is None:
                    assert value == self.leave_frame
                    self.parser_end = self.timer.foreground_cycle
            if self.estimate is not None and self.publication is None:
                previous = self.base + ((self.get(self.write_index) - 1) % pl.QUEUE_CAPACITY) * pl.SLOT_SIZE
                # The last written slot identifies the measured move even
                # when several warmup descriptors were published first.
                appended = addr == self.count_address and previous == self.prepared_slot
                repeated = addr == previous + 1 and value & admission["linked"]["REPEAT"]
                if appended or repeated:
                    assert not self.flag(7)
                    self.publication = self.cy
        super().write(addr, value)

    def costs(self, start, parsed, finish):
        assert self.parser_start is not None and self.parser_end is not None
        assert start < self.parser_start < self.parser_end < parsed
        assert not self.pending
        durations = {}
        for name in ("queue", "prepare", "pair", "suffix"):
            (begin, end), = self.windows[name]
            durations[name] = end - begin
        queue_start, queue_end = self.windows["queue"][0]
        prep, pair, suffix = (self.windows[k][0] for k in ("prepare", "pair", "suffix"))
        assert parsed < queue_start < prep[0] < prep[1] < pair[0] < pair[1] < suffix[0] < suffix[1] <= queue_end < finish
        parser = self.parser_end - self.parser_start
        output = dict(rx=parsed - start - parser, parser=parser,
                      prepare=durations["queue"] - durations["pair"] - durations["suffix"],
                      pair=durations["pair"], reverse=durations["suffix"],
                      rest=finish - parsed - durations["queue"])
        assert all(output[k] > 0 for k in PHASES) and sum(output.values()) == finish - start
        # The following child costs explain the preparation bucket. Keep
        # them separate from the additive phase partition above.
        preparation = {name: sum(end - begin for begin, end in self.windows.get(name, ()))
                       for name in ("prepare", "cartesian", "extrusion", "geometry")}
        for name in FLOAT:
            preparation[name] = sum(b - a for a, b in self.windows.get(name, ())
                                    if prep[0] <= a < b <= prep[1])
        return output, preparation


def stimulus(case, count):
    # Integer hundredths of mm keep absolute coordinates independent of
    # repeated floating-point addition. At 152.38 steps/mm, 0.25 mm is
    # inside the extended estimator domain.
    total = 0
    for line in range(1, count + 1):
        total += 25 if case == "mixed" and line % 13 == 0 else 5
        yield line, total / 100, total / 2500


def turning_points(values, falling):
    previous_direction = 0
    valleys = 0
    for a, b in zip(values, values[1:]):
        trend = (b > a) - (b < a)
        if trend:
            valleys += previous_direction == falling and trend == -falling
            previous_direction = trend
    return valleys


def motion_metrics(timer, distance, scale):
    lo = round(distance * 0.1 * scale)
    hi = round(distance * 0.9 * scale)
    intervals = [b - a for a, b in zip(timer.x_edges[lo:hi - 1], timer.x_edges[lo + 1:hi])]
    rates = timer.x_completed_rates[lo:hi]
    assert intervals and min(intervals) > 0 and len(rates) == len(intervals) + 1
    # Keep excursion size distinct from the count of turning points.
    ranked = sorted(rates)
    variation = sum(abs(a - b) for a, b in zip(rates, rates[1:]))
    # A speed valley is a period maximum, including flat stretches.
    return dict(innerMin=CPU_HZ / (max(intervals) * scale),
                innerMax=CPU_HZ / (min(intervals) * scale), valleys=turning_points(intervals, 1),
                nominalMin=min(rates) / scale, nominalMax=max(rates) / scale,
                nominalVariation=variation / scale,
                nominalP05=ranked[len(rates) // 20] / scale,
                nominalP95=ranked[19 * len(rates) // 20] / scale,
                nominalValleys=turning_points(rates, -1), nominalZeroPulses=rates.count(0))


class G1Input:
    """Feed a verified frame to the linked parser and dispatch queue."""
    def __init__(self, img):
        assert img.sizes["UsbSerial::tx_"] == 66
        self.tx = img.addr("UsbSerial::tx_")
        self.fifo = img.addr(ram_symbol(img, "commandQueue"))
        self.read, self.peek, self.pop_pc = (
            img.find(f"GCodeInput::{name}(")
            for name in ("readFromSerial", "peekCurrentCommand", "popCurrentCommand"))
        self.execute = img.symbols["Commands::executeGCode(GCode*)"]

    def decode(self, c, line, x, e, throttle=None, *, diagonal=False):
        tx, fifo = self.tx, self.fifo
        # One ready frame is fed from RX; no other arrivals are imposed
        # when this consumer is occupied. No ring slot is released here.
        fields = dict(x=x, e=e, f=3600)
        if diagonal:
            fields["y"] = x
        frame = encode_binary_v2_g1(line, fields)
        assert len(frame) == (26 if diagonal else 22)
        tail_addr, head = admission["seed_frame"](c, frame)
        depth_before = c.timer.depth
        if throttle is not None:
            c.begin(throttle)
        start = c.timer.foreground_cycle
        c.run(self.read)
        parsed = c.timer.foreground_cycle
        assert c.get(tail_addr) == head and c.get(fifo + QUEUE_COUNT_OFFSET) == 1
        tail = c.get(tx + 65)
        assert bytes(c.get(tx + (tail + i) % 64) for i in range((c.get(tx + 64) - tail) % 64)) == f"ok {line}\r\n".encode()
        c.put(tx + 65, c.get(tx + 64))
        c.run(self.peek)
        ptr = c.pair(24)
        assert ptr in (fifo, fifo + GCODE_SLOT_BYTES) and c.get(ptr + 4, 2) == line and c.get(ptr + 8, 2) == 1
        axes = 8 if diagonal else 4
        assert c.mem[ptr + 10:ptr + 10 + axes] == frame[8:8 + axes]
        assert c.mem[ptr + 22:ptr + 30] == frame[-10:-2]
        return start, parsed, depth_before

    def pop(self, c):
        c.run(self.pop_pc)
        assert c.flag(7) and not c.get(self.fifo + QUEUE_COUNT_OFFSET)


def check_binding_scale(img):
    # The normal 60 mm/s X/E fixtures can skip F_CPU / primarySteps.
    # Prove that the live call finder still identifies exactly one scale
    # division on a separate first G1 where the X ceiling must bind.
    c, x0 = admission["warm"](img, 20, AdmissionCPU)
    c.timer = MotionTimer(c, run_clock=True, hold_motion=True)
    limits = img.addr("Printer::maxFeedrate_")
    c.mem[limits:limits+4] = struct.pack("<f", 1.0)
    g1 = G1Input(img)
    g1.decode(c, 1, x0 + 0.05, 0.002, True)
    c.run(g1.execute, limit=1_000_000)
    g1.pop(c)
    assert c.publication is not None and c.estimate["steps"] == 8
    assert c.estimate["maximum"] == 152 and not c.estimate["applied"], c.estimate
    assert len(c.ticks_costs) == 1 and c.ticks_costs[0][1] > 0, c.ticks_costs


def check_refill_transition(img):
    # Two short admissions learn a slow rate. Drain the actual queue
    # before the jump, without touching the planner state or elapsed clock.
    c, x0 = admission["warm"](img, 20, AdmissionCPU)
    timer = c.timer = MotionTimer(c, run_clock=True, hold_motion=True)
    c.low_fill_steps = (2, 64)
    g1 = G1Input(img)
    total = 0
    for line, steps in enumerate((2, 2, 64, 64, 64, 64), 1):
        if line == 2:
            timer.advance_to(c.cy + 110 * CPU_HZ // 1000)
        if line == 3:
            timer.start_motion()
            timer.finish()
            assert timer.depth == 0 and len(timer.x_edges) == 4
        total += steps
        distance = total / c.primary_scale
        g1.decode(c, line, x0 + distance, distance / 25, True)
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording = False
        row = c.estimate
        assert c.publication is not None and row["steps"] == steps
        if line == 2:
            window_start = c.get(c.supply, 4)
            seed = c.get(c.supply + 4, 2)
            assert 16 <= seed <= 20, seed
        if line == 3:
            assert row["depth"] == 0, row
        if line >= 3:
            assert row["rate"] == seed and row["applied"] and row["maximum"] == 448, row
    # The fourth 64-step admission must publish a new estimate, not just
    # restart the counters. The elapsed time includes the actual drain.
    assert c.get(c.supply + 9) == 1 and c.get(c.supply + 6, 2) == 0
    elapsed = (c.get(c.supply, 4) - window_start) & 0xFFFFFFFF
    assert 4 <= elapsed <= 1000, elapsed
    sample = min(31250, 256000 // elapsed)
    expected = seed + (sample - seed) // 8
    assert expected > seed and c.get(c.supply + 4, 2) == expected, (seed, elapsed, expected)
    timer.finish()
    assert len(timer.x_edges) == 260 and sum(s for _, s in timer.e_edges) == 17
    assert timer.stopped()
    print("Refill after drain: 2 to 64 steps, 448 steps/s, 260 X and 17 net E PASS")


def check_refill_burst(img, group, interval_ms, extra_ms):
    # No staged G1. The first interval in each group is much faster than
    # the complete sequence. Observe actual X edges through the long gaps.
    c, x0 = admission["warm"](img, 20, AdmissionCPU)
    timer = c.timer = MotionTimer(c, run_clock=True, hold_motion=False)
    g1 = G1Input(img)
    for i in range(96):
        due = (i * interval_ms + i // group * extra_ms) * CPU_HZ // 1000
        if due > c.cy:
            timer.advance_to(due)
        assert timer.depth < pl.QUEUE_CAPACITY
        distance = (i + 1) / 20
        g1.decode(c, i + 1, x0 + distance, distance / 25, True)
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording = False
        assert c.publication is not None
        if group == 4 and i == 2:
            assert c.estimate["depth"] == 2 and not c.estimate["applied"], c.estimate
    last = c.publication
    if group == 2:
        # Even the reference can have over a second of motion queued.
        # Run the backlog before timing the final three entries and E.
        while timer.depth > 3:
            assert timer.next_due() < last + 2 * CPU_HZ
            timer.advance_to(max(c.cy, timer.next_due()))
    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert len(timer.x_edges) == 731 and sum(s for _, s in timer.e_edges) == 49
    assert all(s == 1 for _, s in timer.e_edges)
    empty = sum(t < last for t in timer.empty_at)
    inner = motion_metrics(timer, distance, c.primary_scale)
    if group == 4:
        assert empty <= 2 and inner["nominalZeroPulses"] <= 6, (empty, inner)
    else:
        assert group == 2 and empty <= 5 and inner["nominalZeroPulses"] <= 6, (empty, inner)
        # Compare actual X gaps, including the worst restart separately.
        gaps = [b - a for a, b in zip(timer.x_edges, timer.x_edges[1:])]
        middle = sorted(gaps[round(.1 * 731):round(.9 * 731) - 1])
        p99 = middle[math.ceil(.99 * len(middle)) - 1]
        assert p99 <= 32 * CPU_HZ // 1000 and max(gaps) <= 187 * CPU_HZ // 1000, (p99, max(gaps))
    print("Refill groups of", group, "96 G1, 731 X, 49 E, drains", empty,
          "inner zeros", inner["nominalZeroPulses"], "PASS")


def trial(img, args, *, cpu_type=AdmissionCPU):
    if args.expect_single_scale:
        check_binding_scale(img)
    c, x0 = admission["warm"](img, args.advance, cpu_type)
    timer = c.timer = MotionTimer(c, run_clock=args.mode != "frozen", hold_motion=bool(args.prefill))
    c.diagonal = args.case == "diagonal"
    projection = math.sqrt(2) if c.diagonal else 1
    c.primary_scale = 152.38 / projection
    g1 = G1Input(img)
    rows = []
    phases = Counter()
    subcalls = Counter()
    ticks_sites = Counter()
    duplicate_ticks = 0
    duplicate_commands = 0
    waiting = 0
    before_motion = None
    for line, distance, e in stimulus(args.case, args.moves):
        if line == args.prefill + 1:
            before_motion = c.cy
            if args.prefill:
                timer.start_motion()
        if args.gap_after and line == args.gap_after + 1:
            timer.advance_to(c.cy + args.gap_ms * CPU_HZ // 1000)
        start, parsed, depth_before = g1.decode(c, line, x0 + distance / projection, e,
                                               args.mode != "uncapped", diagonal=c.diagonal)
        # An already decoded command may wait while a real motion IRQ
        # retires a slot. Exclude this wait from the foreground partition.
        while c.get(c.count_address) == pl.QUEUE_CAPACITY:
            assert line > args.prefill
            previous_cycle = c.cy
            timer.advance_to(previous_cycle + 512)
            waiting += c.cy - previous_cycle
        # A fast, deep carry-in can sustain a dense sequence of motion
        # interrupts during one foreground call. Bound interpreter work
        # while allowing those real cycles to debit the very same CPU.
        try:
            c.run(g1.execute, limit=1_000_000)
        except RuntimeError as error:
            raise RuntimeError(f"G1 {line}, cycle {c.cy}, queue depth {timer.depth}") from error
        g1.pop(c)
        assert c.estimate is not None and c.publication is not None
        finish = timer.foreground_cycle
        c.recording = False
        costs, children = c.costs(start, parsed, finish)
        phases.update(costs)
        subcalls.update(children)
        if args.expect_single_scale:
            # For this fixture all axis bounds are provably inactive.
            assert not c.ticks_costs, (line, c.ticks_costs)
        for pc, ticks in c.ticks_costs:
            ticks_sites[hex(pc)] += ticks
        if len(c.ticks_costs) > 1:
            duplicate_commands += 1
            duplicate_ticks += sum(ticks for _, ticks in c.ticks_costs[1:])
        rows.append(dict(line=line, tick=c.publication, depthBefore=depth_before,
                         depthAfter=c.get(c.count_address), cost=finish - start, **c.estimate))

    assert before_motion is not None
    last_admission = c.cy
    timer.finish()
    expected_x, expected_e = round(distance * c.primary_scale), round(e * 256)
    if args.case == "straight" and args.moves == 1000:
        assert (expected_x, expected_e) == (7619, 512)
    fwd = sum(sign == 1 for _, sign in timer.e_edges)
    rev = sum(sign == -1 for _, sign in timer.e_edges)
    assert len(timer.x_edges) == expected_x == c.symget("Printer::xyMotion", 4, signed=True) - 1000
    assert c.symget("Printer::xyMotion", 4, 8, signed=True) == 1000 + expected_x
    if c.diagonal:
        if args.moves == 1000:
            assert (expected_x, expected_e) == (5387, 512)
        assert c.y_edges == [expected_x, expected_x]
        for offset in (4, 12):
            assert c.symget("Printer::xyMotion", 4, offset, signed=True) == 1000 + expected_x
        assert c.symget("Printer::cartesianPlanner", 4, 4) == 1000 + expected_x
    assert fwd - rev == expected_e
    if not args.advance:
        assert not rev
    assert c.symget("Printer::cartesianPlanner", 4) == 1000 + expected_x
    assert c.get(c.count_address) == c.symget(admission["QUEUE"], 2, pl.QUEUE_METADATA) == 0
    assert c.symget("Printer::extrusionOutput", 4) == 0
    assert c.symget("StepExecutor::queuedRate", 2) == 0
    assert sum(phases.values()) == sum(r["cost"] for r in rows)
    assert c.cy == sum(phases.values()) + timer.irq_cycles + timer.idle_cycles + timer.drain_cycles

    active = [r for r in rows if r["applied"]]
    if args.mode == "frozen":
        assert not active and not any(r["rate"] for r in rows)
    gap_row = None
    if args.gap_after:
        prior, gap_row = rows[args.gap_after - 1:args.gap_after + 1]
        if args.mode == "normal":
            assert prior["applied"], prior
            assert gap_row["depth"] > 0 and gap_row["rate"] and gap_row["age"] > 8, gap_row
            # Check the published ceiling on both sides of expiry. The
            # long gap is injected with motion held to isolate freshness.
            assert gap_row["depth"] < 32
            ceiling = gap_row["rate"]
            if args.gap_ms == 10:
                assert gap_row["age"] <= 1000 and gap_row["applied"], gap_row
                assert gap_row["maximum"] <= ceiling, gap_row
            else:
                assert gap_row["age"] > 1000 and not gap_row["applied"], gap_row
                assert gap_row["maximum"] > ceiling + ceiling // 32, gap_row
            assert any(r["applied"] for r in rows[args.gap_after + 1:]), rows[args.gap_after:]
    interior_empty = [t for t in timer.empty_at if t < rows[-1]["tick"]]
    enqueues = [t for t, old, new in timer.queue_events if old == 0 and new == 1]
    idle = sum(next(t for t in enqueues if t > empty) - empty for empty in interior_empty)
    assert not c.grid.open and not c.grid.expected
    if args.moves == 1000 and args.prefill == 20 and args.case == "straight" and args.mode == "normal":
        assert c.grid.longest >= 2 and c.grid.tight and c.grid.wrapped
    result = dict(gridCommits=c.grid.commits, longestGridPass=c.grid.longest,
                  tightGridCommits=c.grid.tight, wrappedGridCommits=c.grid.wrapped,
                  case=args.case, mode=args.mode, advance=args.advance, moves=args.moves, prefill=args.prefill,
                  foreground=sum(phases.values()), phases=dict(phases), preparation=dict(subcalls),
                  ticksDivisionByCallSite=dict(ticks_sites), duplicateTicksDivisionCycles=duplicate_ticks,
                  duplicateTicksDivisionCommands=duplicate_commands,
                  maxCommand=max(r["cost"] for r in rows), waitingPollCycles=waiting,
                  admissionCycles=last_admission, carryInCycles=before_motion, endCycle=c.cy,
                  commandsPerSecond=CPU_HZ * args.moves / last_admission,
                  averageMotionSpeed=distance * CPU_HZ / (c.cy - before_motion),
                  peakDepth=max(new for _, _, new in timer.queue_events),
                  averageDepth=sum(r["depthBefore"] for r in rows) / len(rows),
                  regulated=len(active), firstRegulated=active[0] if active else None,
                  lastRegulated=active[-1] if active else None, gap=gap_row,
                  interruptedEmpty=len(interior_empty), idleCycles=idle,
                  x=expected_x, eForward=fwd, eReverse=rev, eNet=fwd - rev, stopped=True,
                  irqCycles=dict(timer.isr_cycles), irqInvocations=dict(timer.vectors),
                  irqEntryMaxDelay=dict(timer.max_entry_delay), timerIdleCycles=timer.idle_cycles,
                  eFlagWriteTies=timer.e_w1c_ties, eHeldBeforeDrain=timer.held_e,
                  drainForegroundCycles=timer.drain_cycles,
                  **motion_metrics(timer, distance, c.primary_scale))
    if c.diagonal:
        result["y"] = c.y_edges[1]
    print(json.dumps(result, sort_keys=True), flush=True)
    return c


def main():
    if not __debug__:
        sys.exit("Assertions required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--case", choices=("straight", "mixed", "diagonal"), default="straight")
    p.add_argument("--advance", type=int, choices=(0, 20, *range(24, 33), 40), default=20)
    p.add_argument("--mode", choices=("normal", "uncapped", "frozen"), default="normal")
    p.add_argument("--expect-single-scale", action="store_true",
                   help="Require one linked scale on binding X and none on the nominal X/E fixture")
    p.add_argument("--max-reverse", type=int, help="Fixture-specific regression ceiling on reverse E pulses")
    p.add_argument("--moves", type=int, default=1000)
    p.add_argument("--prefill", type=int, default=0, help="Admit this many G1 with Timer1 held at startup")
    p.add_argument("--gap-after", type=int, default=0, help="Pause the supply after this G1")
    p.add_argument("--gap-ms", type=int, default=10, choices=(10, 1010))
    args = p.parse_args()
    if not 4 <= args.moves <= 1000 or not 0 <= args.prefill < min(32, args.moves):
        p.error("Expected 4..1000 G1 and a carry-in below 32 G1")
    if not 0 <= args.gap_after < args.moves:
        p.error("The gap must precede the final G1")
    linked = admission["linked"]
    image = admission["prepare_image"](admission["avr"], linked["image"](args.artifacts, "RF1000"))
    if args.expect_single_scale and not args.gap_after and args.mode == "normal":
        check_refill_transition(image)
        check_refill_burst(image, 4, 15, 80)
        check_refill_burst(image, 2, 25, 150)
    cpu = trial(image, args)
    if args.max_reverse is not None:
        reverse = sum(sign < 0 for _, sign in cpu.timer.e_edges)
        assert reverse <= args.max_reverse, (reverse, args.max_reverse)


if __name__ == "__main__":
    main()
