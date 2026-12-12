#!/usr/bin/env python3
"""Attribute linked RF1000 E edges to signed requests in the mixed G1 replay."""

import argparse
from collections import Counter, deque
import json
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
timed = runpy.run_path(str(Path(__file__).with_name("task0044-timed-admission.py")))
admission = timed["admission"]
import printline_layout as pl
from task0044_admission_timer import EXTRUSION, TIMER1

OUTPUT = "Printer::extrusionOutput"
WARMUP, REPEAT, REPEAT_DONE = 1, 32, 64


class Calls(timed["Calls"]):
    def append(self, item):
        super().append(item)
        c = self.cpu
        if c.pc == c.activate_pc and c.vector == TIMER1:
            c.activate(c.pair(24))
        if c.pc == c.advance_pc and c.vector == TIMER1:
            slot, rate = c.pair(24), c.pair(22)
            assert c.active_slot == slot
            c.advance_before = c.advance_target
            c.advance_target = (rate, c.get(slot + pl.ADVANCE, 2))


class Observe(timed["AdmissionCPU"]):
    def __init__(self, img, *, skip_cap, carry, legacy_reentry):
        super().__init__(img)
        self.legacy_reentry = legacy_reentry
        self.skip_cap = skip_cap
        self.carry = carry
        self.activate_pc = img.find("StepExecutor::initializeQueuedPath(")
        self.advance_pc = img.find("StepExecutor::updateAdvanceSteps(")
        self.output = img.addr(OUTPUT)
        assert img.sizes[OUTPUT] == 17 and img.sizes["Printer::extrusionPlanner"] == 12
        self.active_ptr = self.base + pl.QUEUE_METADATA
        self.line = 0
        self.published = []
        self.moves = []
        self.slots = {}
        self.requests = deque()
        self.events = []
        self.pulses = []
        self.shadow_debt = self.shadow_lead = 0
        self.partial = {}
        self.lead_delta = 0
        self.pulse_delta = 0
        self.advance_before = None
        self.advance_target = None
        self.active_slot = None

    @property
    def vector(self):
        if self.timer and self.timer.irq_stack:
            return self.timer.irq_stack[-1]["vector"]
        return None

    def begin(self, throttle):
        if self.line == 0:
            addr = self.img.addr("Printer::extrusionPlanner") + 8
            assert not self.get(addr, 4)
            # Change only the carried fraction, not the requested E increments.
            struct.pack_into("<f", self.mem, addr, self.carry)
        self.line += 1
        super().begin(throttle and self.line not in self.skip_cap)
        self.calls = Calls(self)

    def running(self):
        slot = self.get(self.active_ptr, 2)
        if not slot:
            return 0
        flags = self.get(slot + 1)
        if flags & WARMUP:
            return 0
        group = self.slots[slot]
        return group[int(bool(flags & REPEAT_DONE))]

    def activate(self, slot):
        assert self.get(self.active_ptr, 2) == slot
        line = self.running()
        assert line == len(self.moves) + 1
        row = self.published[line - 1]
        assert row["x"] == self.get(slot + pl.REMAINING, 4)
        assert row["gain"] == self.get(slot + pl.ADVANCE, 2)
        assert row["base"] == self.get(slot + 16, 4)
        self.active_slot = slot
        self.moves.append(dict(line=line, tick=self.cy, slot=slot, copy=len(self.slots[slot]) == 2
                               and bool(self.get(slot + 1) & REPEAT_DONE),
                               x=0, rate=None, base=0, leadUp=0, leadDown=0,
                               eForward=0, eReverse=0, runForward=0, runReverse=0, deferred=0))

    def observe_publication(self, addr):
        slot = self.base + ((self.get(self.write_index) - 1) % pl.QUEUE_CAPACITY) * pl.SLOT_SIZE
        repeat = addr == slot + 1
        assert repeat or (addr == self.count_address and slot == self.prepared_slot)
        if repeat:
            assert self.get(slot + 1) & REPEAT
            group = self.slots[slot]
            assert group == [self.line - 1] and group[0] > len(self.moves)
            group.append(self.line)
        else:
            assert slot != self.get(self.active_ptr, 2)
            assert all(line <= len(self.moves) for line in self.slots.get(slot, ()))
            self.slots[slot] = [self.line]
        prepared = self.prepared_slot
        assert len(self.published) + 1 == self.line
        self.published.append(dict(line=self.line, tick=self.publication, slot=slot, repeat=repeat,
                                   x=self.get(prepared + 4, 4), base=self.get(prepared + 16, 4),
                                   gain=self.get(prepared + pl.ADVANCE, 2), **self.estimate))

    def write(self, addr, value):
        relevant = self.timer is not None and (addr in (0x22, 0x31)
                                               or self.output <= addr < self.output + 4)
        old_publication = self.publication if self.collecting else None
        old_pin = self.get(addr) if relevant and addr in (0x22, 0x31) else 0
        super().write(addr, value)
        if self.collecting and old_publication is None and self.publication is not None:
            self.observe_publication(addr)
        if not relevant:
            return
        if addr == 0x22 and not old_pin & 16 and value & 16:
            self.pulse(1 if value & 64 else -1)
        elif addr == 0x31 and not old_pin & 1 and value & 1:
            line = self.running()
            assert line == len(self.moves) and line and self.vector == TIMER1
            row = self.moves[line - 1]
            row["x"] += 1
            row["rate"] = self.timer.x_completed_rates[-1]
        elif self.output <= addr < self.output + 4:
            self.output_store(addr)

    def output_store(self, address):
        assert not self.flag(7)
        word = (address - self.output) // 2
        if not self.partial:
            self.partial = {address: word}
            return
        other = self.output + ((address - self.output) ^ 1)
        assert self.partial == {other: word}, (hex(address), self.partial)
        self.partial.clear()
        if word:
            assert not self.lead_delta and self.vector in (TIMER1, None)
            old, self.shadow_lead = self.shadow_lead, self.get(self.output + 2, 2, signed=True)
            self.lead_delta = self.shadow_lead - old
            assert self.lead_delta
            return
        old, self.shadow_debt = self.shadow_debt, self.get(self.output, 2, signed=True)
        delta = self.shadow_debt - old
        if self.vector == EXTRUSION:
            assert self.pulse_delta == delta and not self.lead_delta
            self.pulse_delta = 0
        else:
            line = self.running()
            assert line == len(self.moves) and line and self.vector == TIMER1 and not self.pulse_delta
            row = self.moves[line - 1]
            if self.lead_delta:
                assert delta == self.lead_delta and self.advance_target is not None
                rate, gain = self.advance_target
                assert gain == self.published[line - 1]["gain"]
                # Independently project the old lead onto the allowed
                # integer interval. A pending forward step consumes any
                # fraction on release. The historical B2 target was floor.
                product = rate * gain
                low = product // 65536
                high = low if self.legacy_reentry or old > 0 else (product + 65535) // 65536
                previous = self.shadow_lead - delta
                assert self.shadow_lead == min(high, max(previous, low))
                kind = "lead"
                row["leadUp" if delta > 0 else "leadDown"] += abs(delta)
                self.lead_delta = 0
            else:
                assert delta == 1
                rate, gain, kind = None, None, "base"
                row["base"] += 1
            event = dict(kind=kind, tick=self.cy, line=line, x=row["x"], delta=delta,
                         lead=self.shadow_lead, before=old, after=self.shadow_debt,
                         rate=rate, gain=gain, producer=len(self.published),
                         previousTarget=self.advance_before if kind == "lead" else None)
            self.events.append(event)
            for _ in range(abs(delta)):
                sign = 1 if delta > 0 else -1
                if self.requests and self.requests[-1][0] != sign:
                    self.requests.pop()
                else:
                    self.requests.append((sign, event))
        assert not self.pulse_delta and not self.lead_delta
        assert self.shadow_debt == len(self.requests) * (self.requests[0][0] if self.requests else 0)

    def pulse(self, sign):
        assert self.vector == EXTRUSION and not self.pulse_delta and not self.partial and not self.lead_delta
        assert self.shadow_debt == self.get(self.output, 2, signed=True)
        request_sign, source = self.requests.popleft()
        assert request_sign == sign and self.cy >= source["tick"]
        self.pulse_delta = -sign
        line = source["line"]
        slot_line = self.running()
        # A nested IRQ can see a newly reserved slot before the initializer
        # makes that G1 the current logical movement.
        run = len(self.moves) if slot_line else 0
        row = self.moves[line - 1]
        row["eForward" if sign > 0 else "eReverse"] += 1
        row["deferred"] += run != line
        if run:
            self.moves[run - 1]["runForward" if sign > 0 else "runReverse"] += 1
        event = dict(kind="pulse", tick=self.cy, line=line, running=run, delta=sign,
                     lead=self.shadow_lead, before=self.shadow_debt, request=source["tick"],
                     drain=bool(self.timer.held_e), producer=len(self.published), slotLine=slot_line)
        self.pulses.append(event)
        self.events.append(event)

    def finish(self, args):
        assert not (self.requests or self.partial or self.shadow_debt or self.shadow_lead
                    or self.pulse_delta or self.lead_delta)
        assert len(self.moves) == len(self.published) == args.moves
        previous_e = 0
        for prepared, run in zip(self.published, self.moves):
            assert prepared["line"] == run["line"] and prepared["tick"] < run["tick"]
            assert prepared["x"] == run["x"] and prepared["base"] == run["base"]
            assert run["rate"] is not None
            # Independent nearest-step oracle for absolute mixed E, with
            # any declared initial remainder included as a fraction of a step.
            count = run["line"]
            hundredths = 5 * count + 20 * (count // 13)
            target_e = (hundredths * 512 + int(8 * self.carry) * 625 + 2500) // 5000
            assert run["base"] == target_e - previous_e, (count, run["base"], target_e, previous_e)
            previous_e = target_e
        assert [(p["tick"], p["delta"]) for p in self.pulses] == self.timer.e_edges
        assert not self.timer.depth and self.timer.stopped()
        assert not self.timer.held_e or (sum(p["drain"] for p in self.pulses) == 1)
        if args.moves == 1000:
            assert sum(r["x"] for r in self.moves) == 9935
            assert sum(r["base"] for r in self.moves) == sum(p["delta"] for p in self.pulses) == 668
        if args.advance == 0:
            assert all(p["delta"] == 1 for p in self.pulses)
        fields = ("x", "base", "leadUp", "leadDown", "eForward", "eReverse", "runForward",
                  "runReverse", "deferred")
        phases = [Counter() for _ in range(13)]
        for prepared, run in zip(self.published, self.moves):
            phase = phases[(run["line"] - 1) % 13]
            phase.update({key: run[key] for key in fields})
            phase.update(g1=1, capped=prepared["applied"], rate=run["rate"], copies=run["copy"])
        return dict(phases=phases, pulseLagMax=max(p["tick"] - p["request"] for p in self.pulses),
                    noActivePulses=sum(not p["running"] for p in self.pulses),
                    drain=sum(p["drain"] for p in self.pulses), carry=self.carry,
                    skipped=sorted(self.skip_cap))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--advance", type=int, choices=(0, 20), default=20)
    parser.add_argument("--mode", choices=("normal", "uncapped"), default="normal")
    parser.add_argument("--skip-cap", type=int, nargs="+", default=[])
    parser.add_argument("--carry", type=float, choices=(0., .375), default=0.)
    parser.add_argument("--moves", type=int, default=1000)
    parser.add_argument("--expect-reverse", type=int)
    parser.add_argument("--check-reentry", action="store_true",
                        help="Check G1 23 and the early E pair on the original 35-G1 B2 fixture")
    parser.add_argument("--events", type=Path)
    args = parser.parse_args()
    if not __debug__ or not 20 < args.moves <= 1000:
        parser.error("Assertions on and 21..1000 moves required")
    if args.carry and args.moves != 1000:
        parser.error("The shifted carry control uses the 1000-move endpoint")
    if any(not 1 <= line <= args.moves for line in args.skip_cap) or (args.skip_cap and args.mode != "normal"):
        parser.error("Specify admitted G1 numbers for a targeted cap bypass in normal mode")
    if args.check_reentry and (args.moves != 35 or args.advance != 20 or args.skip_cap not in ([], [23])):
        parser.error("Re-entry witness needs the original 35 G1 at L20 and at most a G1 23 bypass")
    linked = admission["linked"]
    img = admission["prepare_image"](admission["avr"], linked["image"](args.artifacts, "RF1000"))
    cfg = SimpleNamespace(case="mixed", prefill=20, gap_after=0, expect_single_scale=True, **vars(args))
    c = timed["trial"](img, cfg, cpu_type=lambda img: Observe(
        img, skip_cap=set(args.skip_cap), carry=args.carry, legacy_reentry=args.check_reentry))
    summary = c.finish(args)
    if args.expect_reverse is not None:
        assert sum(p["delta"] < 0 for p in c.pulses) == args.expect_reverse
    if args.check_reentry:
        # A total alone misses pulses displaced later in the same path.
        # Check the published ceilings, independently of the observer's
        # eligibility prediction, and separate request from execution.
        caps = [r["maximum"] for r in c.published[20:25]]
        normal = args.mode == "normal"
        early = normal and not args.skip_cap
        assert caps == [9142, 9142, 2772 if early else 9142] + [2772 if normal else 9142] * 2, caps
        assert c.published[22]["rate"] == 2772
        reverse = [(p["line"], p["running"]) for p in c.pulses if p["delta"] < 0]
        assert reverse == ([(21, 22), (22, 22)] if early else []) + [(34, 35), (35, 35), (35, 35)], reverse
    print(json.dumps(summary, sort_keys=True))
    if args.events:
        args.events.write_text(json.dumps(dict(published=c.published, moves=c.moves, events=c.events)))


if __name__ == "__main__":
    main()
