"""X44 #3001/#1437. Deposition-only ECMP with T1 and COMPA running concurrently."""
import json
import sys
from collections import Counter

from . import planned, pressure, revised
from .density import MIXED, AUTO, UNIT, FIRST, SLOT, materialize, bounds
from .density_mix import Clock, MOVES, snapshot
from .images import hand

# PCs at entry to the retry return and AFTER the low-byte base-step store.
RETRY = 0x2dc6e
AFTER_BASE = 0x2d454
AFTER_CLEAR = 0x2edac
ALMOST = (-35 * AUTO - 1) % UNIT
FORMER = (35 * AUTO - 1) % UNIT
ECMP = 'Printer::extrusionCompensation'
FIRST_WORK = 216 + 3*(42*64 + 4 + 216)
DENSE = MIXED[:5] + ((76, 70, 7339, 1207), (76, 70, 7540, 1207))
DENSE_MOVES = MOVES[:5] + [('X', 11.25, 3/8), ('Y', 11, 5/8)]


def windows(anchored=True, ticks=36, slot=None, dense=False):
    """Reuse the geometric bounds. Only positive XY lines now contribute a ratio."""
    rows, ends = materialize(DENSE if dense else MIXED, anchored)
    assert ends == [17, 34, 104, 174] + ([244, 314] if dense else [192, 209])
    first = FIRST + 7726 if anchored else FIRST_WORK + slot
    period = (ticks + 2)*64 + (4234 if anchored else 220)
    for i, row in enumerate(rows):
        if not anchored:
            assert row.gap % SLOT == 0
            row = row._replace(gap=row.gap//SLOT * slot)
        if i in range(35, 175) or not row.step:
            row = row._replace(rho=0)
        rows[i] = row
    return rows, ends, bounds(rows, first, period, repeat=not dense)


class Controller(Clock):
    """Use the original peripheral model. Rebind the three linked code sites."""
    def __init__(self, c, phase, order):
        super().__init__(c, phase, order)
        self.base = []
        self.pending_clear = False

    def read(self, address):
        assert not self.pending_clear or address != 0x35
        return super().read(address)

    def write(self, a, value):
        c = self.c
        if a == 0x35:
            assert value == 2
            self.advance()
            if self.t0.events[2] and self.t0.events[2][-1] == c.cy:
                assert c.pc == AFTER_CLEAR and not c.flag(7) and not c.mem[0x6e] & 2
                assert not self.pending_clear
                self.ties.append(c.cy)
                self.t0.clear(2, c.cy, 'W1C', masked_start_order=self.order)
                self.pending_clear = True
            else:
                self.t0.clear(2, c.cy, 'W1C')
                self.pending_clear = False
            self.advance()
            self.write_mem(a, value)
            return
        super().write(a, value)
        if a == hand.E and c.pc == AFTER_BASE:
            self.base.append(c.cy)

    def boundary(self, pc):
        if self.pending_clear:
            assert not self.c.flag(7) and not self.c.mem[0x6e] & 2
        old = self.retry
        taken = super().boundary(pc)
        self.retry = old or (not taken and pc == RETRY)
        return taken


def prepare(img, advance, carry, rho, dense):
    c = planned.start(img, (10, 10, .2), 0, 0, 70)
    if not advance:
        c.symput('extruder', 0, 4, 25)
        c.put(hand.E + 15, 0)
    moves = DENSE_MOVES if dense else MOVES
    entries = [planned.command(c, i, *line) for i, line in enumerate(moves, 15)]
    profile = DENSE if dense else MIXED
    for i, (a, (n, signed, speed, gain)) in enumerate(zip(entries, profile, strict=True)):
        e = c.get(a + 16, 4)
        assert c.get(a + 60, 4) == n and (e if c.get(a+3) & 8 else -e) == signed
        assert c.get(a + 52, 2) == speed and c.get(a + 58, 2) == gain*advance
        assert c.get(a + 48, 4) == (228570 if MOVES[i][0] else 1680000)
        assert c.get(a + 54, 2) == 987*(i == 6) and c.get(a + 56, 2) == 987*(i == 5)
    c.symput(ECMP, rho, 4)
    c.symput(ECMP, carry, 4, 4)
    return c, entries, profile


def evaluate(img, advance, phase, carry, rho, order='clear-wins', dense=False):
    c, entries, profile = prepare(img, advance, carry, rho, dense)
    clk = Controller(c, phase, order)
    visits, retries = Counter(), Counter()
    seen, units, booked, motor, waits = [0]*7, carry, 0, 0, 0
    checkpoints = []
    _, _, limit = windows(dense=dense)
    peaks = [0, 0, 0]
    errors = img.addr('StepExecutor::stepErrors') + 16
    assert errors == 0x688 and img.sizes['StepExecutor::stepErrors'] == 32
    while c.get(planned.COUNT) or c.get(0x6e) & 2:
        assert sum(visits.values()) < 4000
        active, before = c.get(planned.ACTIVE, 2), snapshot(c)
        left = c.get(active + 60, 4) if active else 0
        old_errors = bytes(c.mem[errors:errors+16])
        initial = len(clk.base)
        edges = clk.dispatch()
        visits[clk.vector] += 1
        assert [x for x in edges if x[0] == 'E0'] == clk.signals
        clk.signals.clear()
        if active:
            idx = entries.index(active)
            n, signed, _, _ = profile[idx]
            if clk.retry:
                assert not advance and before[0] and bytes(c.mem[errors:errors+16]) == old_errors
                assert not [a for a, _, _ in edges if a != 'E0']
                assert left == c.get(active+60, 4) and initial == len(clk.base)
                retries[idx+1] += 1
            if left and c.get(active+60, 4) == left-1:
                position = seen[idx]
                seen[idx] += 1
                axis = MOVES[idx][0]
                assert [(a,b) for a,b,_ in edges if a != 'E0'] == ([(axis,1),(axis,0)] if axis else [])
                due = position in [j*n//abs(signed) for j in range(abs(signed))]
                assert len(clk.base) - initial == int(due)
                if due:
                    s = 1 if signed > 0 else -1
                    extra, units = divmod(units + (rho if axis and s > 0 else 0), UNIT)
                    booked += s + extra
                if position in (0, n-1):
                    checkpoints.append((idx+1, position, before, snapshot(c), units, booked,
                                        sum(v for _, v in clk.edges), c.cy))
            elif not left and clk.vector == 17 and before[0]:
                assert not advance
                waits += 1
        assert c.symget(ECMP, 4, 4) == units
        p, h, _, _, _ = snapshot(c)
        motor = sum(v for _, v in clk.edges)
        assert p-h == booked-motor and (advance or not h)
        if advance and len(clk.base) > initial:
            low, high = limit[initial]
            assert min(low,-h) <= p-h <= max(0,high)
        peaks = [min(peaks[0], p), max(peaks[1], p), max(peaks[2], h)]
    assert seen == [n for n, _, _, _ in profile]
    amount = 175 if dense else 70
    assert len(clk.base) == 140+amount and motor == booked == amount + (carry+amount*rho)//UNIT
    assert not clk.pending_clear and snapshot(c)[:2] == (0, 0)
    assert len(checkpoints) == 14 and checkpoints[8][2] == (0, 0, -1, 0, 0)
    assert {k[4] for k in checkpoints[3:10]} == {(carry+35*rho)%UNIT}
    assert checkpoints[8][3] == ((1,0,-1,0,0) if advance else (1,0,1,1,0))
    assert checkpoints[8][6] == checkpoints[7][6]
    if carry == ALMOST:
        assert checkpoints[9][4] == UNIT-1 and checkpoints[10][4] == rho-1
        assert checkpoints[10][5] == checkpoints[9][5]+2
    if advance:
        assert rho == AUTO and not retries and clk.base[105] - clk.base[104] >= 430162
    clk.close()
    pressure.wait(c)
    return dict(advance=advance, phase=phase, carry=carry, rho=rho, peaks=peaks,
                events=clk.base[104:106], checkpoints=checkpoints, visits=dict(visits),
                comparisons=clk.n21, nested=clk.nested, retries=dict(retries), waits=waits,
                motor=motor, pulses=len(clk.edges), ties=clk.ties)


def suite(source, path, number, dense=False, loader=revised.load):
    image = planned.seed(loader(path, number), source)
    rows = []
    cases = ((True,39,ALMOST,AUTO), (False,39,ALMOST,AUTO), (False,0,0,UNIT)) if dense else (
        (True,39,ALMOST,AUTO), (True,39,FORMER,AUTO), (True,39,0,AUTO),
        (True,0,0,AUTO), (False,39,ALMOST,AUTO), (False,0,0,UNIT))
    for args in cases:
        rows.append(evaluate(image, *args, dense=dense))
        if rows[-1]['ties']:
            assert evaluate(image, *args, 'event-wins', dense=dense) == rows[-1]
        print(number, json.dumps(rows[-1], sort_keys=True), flush=True)
    return rows


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[4:] not in ([], ['dense']) or not __debug__:
        raise SystemExit('Use -m parallel.b.revised_mix SOURCE 3001.zip 1437.zip [dense] with assertions')
    source, a, b = sys.argv[1:4]
    dense = len(sys.argv) > 4
    assert suite(source, a, 3001, dense) == suite(source, b, 1437, dense)
