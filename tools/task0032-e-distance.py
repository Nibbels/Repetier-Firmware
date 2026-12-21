#!/usr/bin/env python3
"""Measure the X distance travelled with a single outstanding E step.

Run with ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT. Use the same input binding,
warm RF1000 fixture and Binary V2 parser as task0032-refill-trace.py. Consecutive
G1s run with Timer1 and Timer0 A/overflow, including nested interrupts. Every
frame is offered immediately after the previous pop. No artificial gap, queue
preload, pressure/bed correction, wire timing or physical deposition model.
The explicit final drain is reported separately from motion.
"""
import argparse
from bisect import bisect_left
import json
from pathlib import Path
import runpy
import struct
import sys

OUTPUT = 'Printer::extrusionOutput'
XY, E = 152.38, 256
T1, COMPA = 17, 21


def observe(clock):
    class Accounting(clock):
        """Observe SRAM stores, without changing program memory or timer state."""
        def __init__(self, cpu):
            self.output = cpu.img.addr(OUTPUT)
            self.high = None
            self.stores = []
            self.compare = []
            self.direction = []
            super().__init__(cpu)
            assert not cpu.get(self.output, 4) and not cpu.get(self.output + 13)

        def write(self, address, value):
            offset = address - self.output
            if address == 0x6E:
                self.compare.append((self.cpu.cy, bool(value & 2)))
            if offset == 13:
                self.direction.append((self.cpu.cy, (value ^ 128) - 128))
            if 0 <= offset < 4:
                c = self.cpu
                assert self.in_irq and not c.flag(7)
                owner = self.irq_stack[-1]['vector']
                assert owner in (T1, COMPA)
                # The linked writers store the high byte first with I clear.
                if offset & 1:
                    assert self.high is None
                    self.high = (offset, value, owner)
                else:
                    upper = c.get(address + 1)
                    assert self.high == (offset + 1, upper, owner)
                    self.high = None
                    signed = ((upper << 8 | value) ^ 32768) - 32768
                    kind = 'lead' if offset else ('debit' if owner == COMPA else 'pending')
                    assert not offset or owner == T1
                    self.stores.append((c.cy, kind, signed))
            return super().write(address, value)
    return Accounting


def audit(moves, stores, xs, es):
    # Independent X-primary, zero E phase distribution. The j-th cumulative
    # E target in each move is signed ceil(j*|dE|/dX). The base publication
    # belongs before the corresponding X rise, even if COMPA nests there.
    expected = []
    total = 0
    for dx, de in moves:
        assert dx > abs(de)
        sign = 1 if de >= 0 else -1
        expected.extend(total + sign * ((j * abs(de) + dx - 1) // dx)
                        for j in range(1, dx + 1))
        total += de
    assert len(xs) == len(expected)
    events = sorted(stores + [(t, 'E', sign) for t, sign in es] +
                    [(t, 'X', j) for j, t in enumerate(xs)])
    base = lead = net = pending = x = peak = previous = 0
    staged = edge = opened = None
    windows, ledger = [], []
    for t, kind, value in events:
        assert t > previous
        previous = t
        # The owner debits SRAM four clocks after the E rising edge.
        # Treat that pair as one pulse, and a lead + pending pair as
        # one publication. No other owner may interleave either pair.
        if kind == 'debit':
            assert edge is not None and t == edge + 4 and value == pending
            edge = None
            continue
        assert edge is None
        if kind == 'lead':
            assert staged is None and 0 <= value <= 16383 and value != lead
            staged = value
            continue
        old = pending
        if kind == 'pending':
            delta = value - pending
            if staged is None:
                assert abs(delta) == 1 and x < len(expected)
                base += delta
                assert base == expected[x]
                kind = 'base'
            else:
                assert delta == staged - lead
                lead, staged = staged, None
                kind = 'lead'
            pending = value
        else:
            assert staged is None
            if kind == 'X':
                assert value == x and base == expected[x]
                x += 1
                continue
            assert kind == 'E' and abs(value) == 1 and old * value > 0
            net += value
            pending -= value
            edge = t
        assert base == net + pending - lead
        ledger.append(dict(cycle=t, kind=kind, x=x, base=base, lead=lead, net=net, pending=pending))
        peak = max(peak, abs(pending))
        if old != pending and abs(old) == 1:
            start, first_x, sign, source = opened
            assert sign == old
            windows.append(dict(fromCycle=start, toCycle=t, cycles=t-start,
                                fromX=first_x, xSteps=x-first_x, sign=sign,
                                source=source, closedBy=kind, nextPending=pending))
            opened = None
        if old != pending and abs(pending) == 1:
            assert opened is None
            opened = (t, x, pending, kind)
    assert staged is edge is opened is None
    assert x == len(expected) and not pending and not lead and base == net == total
    return max(windows, key=lambda w: w['cycles']), peak, ledger


def run(timed, img, name, moves, advance):
    c, x0 = timed['admission']['warm'](img, advance, timed['AdmissionCPU'])
    c.low_fill_steps = (16, 32)
    timer = observe(timed['MotionTimer'])(c)
    g1 = timed['G1Input'](img)
    x = e = 0
    frames = []
    assert c.symget(OUTPUT, 4, 5) == 40
    assert not c.symget('Printer::extrusionPlanner', 4)
    for line, (dx, de) in enumerate(moves, 1):
        x += dx
        e += de
        target = struct.unpack('<f', struct.pack('<f', x0+x/XY))[0]
        start, parsed, _ = g1.decode(c, line, target, e/E, True)
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording = False
        assert c.publication is not None and c.estimate['steps'] == dx
        c.costs(start, parsed, timer.foreground_cycle)
        frames.append(dict(n=line, X=target, E=e/E, F=3600, queue=c.estimate['depth'],
                           rate=c.estimate['maximum'], publication=c.publication,
                           gain=c.get(c.prepared_slot+timed['pl'].ADVANCE, 2)))
    # Let ordinary motion finish without requesting a direction change.
    while not timer.motion_stopped() or c.get(0x6e) & 2:
        assert timer.next_due() < timed['CPU_HZ']
        timer.advance_to(max(c.cy, timer.next_due()))
    assert len(timer.empty_at) == 1 and timer.empty_at[0] > c.publication
    assert c.publication < timer.x_edges[moves[0][0]-1] and len(timer.x_edges) == x
    assert not c.grid.open and not c.grid.expected and not c.symget(OUTPUT, 2, 2)
    assert c.symget('Printer::cartesianPlanner', 4) == 1000+x
    for off in (0, 8):
        assert c.symget('Printer::xyMotion', 4, off, signed=True) == 1000+x
    debt = c.symget(OUTPUT, 2, signed=True)
    before = len(timer.e_edges)
    assert e == sum(sign for _, sign in timer.e_edges) + debt
    timer.finish()
    assert timer.high is None and timer.stopped() and timer.held_e == debt
    assert [s for _, s in timer.e_edges[before:]] == ([debt] if debt else [])
    window, peak, ledger = audit(moves, timer.stores, timer.x_edges, timer.e_edges)
    pins = [(bisect_left(timer.x_edges, t), s) for t, s in timer.e_edges]
    if advance:
        left, right = window['fromCycle'], window['toCycle']
        assert c.publication < left
        # The compare is off throughout the interval. This is retention
        # by the direction policy, not a pending interrupt waiting to run.
        assert not any(left <= t < right and enabled for t, enabled in timer.compare)
        assert not any(left <= t < right for t, _ in timer.direction)
        assert not next((on for t, on in reversed(timer.compare) if t < left), False)
        previous = next((d for t, d in reversed(timer.direction) if t < left), 0)
        assert previous == (0 if name == 'initial' else -window['sign'])
        window['heldAgainstDirection'] = previous
        window['compareOff'] = True
    if name.startswith('reverseFirst') and advance:
        assert window['source'] == 'base' and window['sign'] == 1
        assert window['fromX'] == 32 and window['xSteps'] == 16 + moves[2][0]
        assert window['closedBy'] == 'base' and window['nextPending'] == 1 + moves[-1][1]
        assert not any(32 <= k < 48 + moves[2][0] for k, _ in pins)
        if moves[-1][1] == -1:
            assert [s for _, s in pins] == [-1, -1]
        else:
            assert [s for _, s in pins[2:4]] == [1, 1] and debt == -1
    if name == 'initial':
        assert window['source'] == 'base' and window['sign'] == 1
        assert window['fromX'] == 0 and window['xSteps'] == 321
        assert window['closedBy'] == 'base' and window['nextPending'] == 0
        assert not pins and not debt
    if name == 'release':
        assert window['source'] == 'lead' and window['sign'] == -1
        assert window['fromX'] == 76 and window['xSteps'] == 305
        assert window['closedBy'] == 'base' and window['nextPending'] == -2
        assert [s for _, s in pins] == [1, 1, 1, 1, -1, -1]
    if not advance:
        assert [s for _, s in pins] == [-1, -1, 1, -1] and not debt
        assert 32 <= pins[2][0] < 48
        # A net-only end check accepts the removal of one opposite pair.
        damaged = timer.e_edges[:2]
        assert sum(s for _, s in damaged) == e
        try:
            audit(moves, timer.stores, timer.x_edges, damaged)
        except AssertionError:
            pass
        else:
            raise AssertionError('missing pair of opposite E edges accepted')
    print(json.dumps(dict(case=name, advance=advance, increments=moves,
                          x0=x0, frames=frames, ledger=ledger,
                          xSteps=x, eNet=e, eRisesAtX=pins, debtBeforeDrain=debt,
                          drainPulses=len(pins)-before, peakAbsPending=peak,
                          longestSingle=window, singleMm=window['xSteps']/XY,
                          singleMs=window['cycles']*1000/timed['CPU_HZ'],
                          compareInterval=c.symget(OUTPUT, 4, 5),
                          lastPublishCycle=c.publication, firstXCycle=timer.x_edges[0],
                          queueEmptyCycle=timer.empty_at[0]),sort_keys=True), flush=True)


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('commit')
    args = parser.parse_args()
    loader = runpy.run_path(str(Path(__file__).with_name('task0032-refill-trace.py')))
    timed, img, identity = loader['load'](args)
    assert timed['CPU_HZ'] == 16_000_000
    print(json.dumps(identity, sort_keys=True), flush=True)
    for name, length, sign, advance in [
        ('reverseFirstOff', 305, -1, 0), ('reverseFirstCancel', 305, -1, 20),
        ('reverseFirstPay', 305, 1, 20), ('reverseFirstLong', 1524, -1, 20),
    ]:
        run(timed, img, name, [(32, -2), (16, 1), (length, 0), (16, sign)], advance)
    run(timed, img, 'initial', [(16, 1), (305, 0), (16, -1)], 20)
    run(timed, img, 'release', [(76, 3), (305, 0), (16, -1)], 20)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
