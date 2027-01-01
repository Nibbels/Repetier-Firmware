"""X44. Two-timer replay of the seven G1. No UART, foreground load or PWM."""
from collections import Counter
import json
import sys

from . import planned, pressure
from .density import MIXED, AUTO, UNIT, materialize, bounds
from .images import hand, load

MOVES = [('X', 10.5, 1/16), ('Y', 10.5, 1/8), ('', 0, -1/8), ('X', 10.75, -1/8),
         ('', 0, 1/8), ('X', 11.25, 3/16), ('Y', 11, 1/4)]


class Clock:
    """Timer1 CTC at /1, no old TOP crossing. Timer0A normal at /64."""
    def __init__(self, c, phase, order):
        self.order, self.ties = order, []
        from avr_peripherals import NormalTimer
        self.c, self.t1, self.next1 = c, 0, 0
        self.t0 = NormalTimer(8, 64, phase, ocr=(c.mem[0x47], c.mem[0x48]))
        self.next0 = self.t0.due(2)
        self.nested = self.n21 = 0
        self.read_mem, self.write_mem = c.read, c.write
        c.read, c.write, c.boundary = self.read, self.write, self.boundary
        c.events, c.trace, c.cy, c.samples = [], [], 0, []
        self.edges = []
        self.bo, self.signals = [], []
        self.dir_change = -100000

    def advance(self):
        self.t0.advance(self.c.cy)
        self.next0 = self.t0.due(2)

    def read(self, a):
        if a == 0x84:
            self.latch = self.c.cy-self.t1
            assert 0 <= self.latch < 61001
            return self.latch & 255
        if a == 0x85:
            return self.latch >> 8
        if a == 0x46:
            return self.t0.counter_at(self.c.cy)
        if a == 0x35:
            self.advance()
            return self.t0.flags
        if a == 0x36:
            assert self.c.cy < self.next1
            return 0
        return self.read_mem(a)

    def write(self, a, value):
        c = self.c
        if a == 0x47:
            self.t0.write_ocr(0, value, c.cy)
            self.advance()
        if a == 0x35:
            assert value == 2
            self.advance()
            if self.t0.events[2] and self.t0.events[2][-1] == c.cy:
                assert c.pc==0x2ee12 and not c.flag(7) and not c.mem[0x6e]&2
                self.ties.append(c.cy)
                self.t0.clear(2,c.cy,'W1C',masked_start_order=self.order)
            else:
                self.t0.clear(2, c.cy, 'W1C')
            self.advance()
        if a == 0x88:
            assert c.cy < self.next1
            self.next1 = self.t1 + 1 + (c.get(0x89) << 8) + value
            assert c.cy < self.next1
        if a == 0x22:
            changes = value ^ c.mem[a]
            if changes & 64:
                assert not value & 16
                self.dir_change = c.cy
            if changes & 16:
                sign = 1 if value & 64 else -1
                assert sign == c.get(hand.E+13, 1, True)
                if value & 16:
                    assert c.cy-self.dir_change > 2560
                    assert not self.edges or c.cy-self.edges[-1][0] > 2304
                    self.edges.append((c.cy, sign))
                else:
                    assert (c.cy-31, sign) == self.edges[-1]
                self.signals.append(('E0', int(bool(value & 16)), c.cy))
        self.write_mem(a, value)
        if a == hand.E and c.pc == 0x2d454:
            self.bo.append(c.cy)


    def enter(self, vector, pc):
        c = self.c
        c.pushreturn(pc)
        c.setflag(7, False)
        c.cy += 5
        c.pc = 4*vector
        self.postpone = False
        if vector == 21:
            self.n21 += 1
            self.t0.clear(2, c.cy, 'vector-21')
            self.advance()

    def boundary(self, pc):
        c = self.c
        if pc == hand.RETURN:
            raise hand.Exit
        if c.cy >= self.next0 and c.mem[0x6e] & 2 and c.flag(7) and not self.postpone:
            assert self.vector == 17 and not c.mem[0x6f] & 2
            self.nested += 1
            self.enter(21, pc)
            return True
        _, op, args, _ = c.img.code[pc]
        self.postpone = op in ('sei','reti') or (op=='out' and args[0]=='0x3f')
        if pc == 0x2dcd4:
            self.retry = True

    def dispatch(self):
        c = self.c
        # The foreground idles on NOPs. One instruction resumes after RETI.
        c.cy += int(bool(c.cy))
        c.edges = []
        self.retry = False
        c.cy = max(c.cy, min(self.next0, self.next1) if c.mem[0x6e] & 2 else self.next1)
        self.vector = 17 if self.next1 <= c.cy else 21
        if self.vector == 17:
            assert c.mem[0x6f] & 2
            self.t1 = self.next1
            self.next1 = self.t1 + 1 + c.get(0x88, 2)
        self.enter(self.vector, hand.RETURN)
        try:
            c.run(c.pc, 12000)
        except hand.Exit:
            pass
        assert c.pc == hand.RETURN and c.sp == 0x21ff and not c.return_stack and c.flag(7)
        if self.vector == 17:
            assert self.next1 > c.cy and c.mem[0x6f] & 2
        return c.edges

    def close(self):
        self.c.read, self.c.write = self.read_mem, self.write_mem
        del self.c.boundary


def snapshot(c):
    p,h,_,w,d,_,mask = c.state()
    return p,h,d,int(bool(mask & 2)),w


def evaluate(img, advance, phase, carry, rho, order='clear-wins'):
    c = planned.start(img, (10, 10, .2), 0, 0, 70)
    if not advance:
        c.symput('extruder', 0, 4, 25)
        c.put(hand.E+15, 0)
    entries = [planned.command(c, i, *line) for i, line in enumerate(MOVES, 15)]
    for a,(n, count, speed, gain) in zip(entries,MIXED,strict=True):
        assert c.get(a+60,4)==n and c.get(a+16,4)==abs(count)
        assert c.get(a+52,2)==speed and c.get(a+58,2)==gain*advance
    c.symput('Printer::extrusionCompensation', rho, 4)
    c.symput('Printer::extrusionCompensation', carry, 4, 4)
    clk = Clock(c, phase, order)
    visits = Counter()
    seen, units, booked, motor, retries, waits = [0]*7, carry, 0, 0, 0, 0
    checkpoints = []
    timeline = []
    rows,_ = materialize(MIXED, True)
    limit = bounds(rows, 19585+7726, 6666, True)
    peaks = [0,0,0]
    while c.get(planned.COUNT) or c.get(0x6e)&2:
        assert sum(visits.values()) < 4000
        active, before = c.get(planned.ACTIVE, 2), snapshot(c)
        left = c.get(active+60,4) if active else 0
        old_errors = bytes(c.mem[0x688:0x698])
        old_booking = len(clk.bo)
        edges = clk.dispatch()
        visits[clk.vector] += 1
        assert [x for x in edges if x[0] == 'E0'] == clk.signals
        clk.signals.clear()
        if active:
            idx = entries.index(active)
            n, signed, speed, gain = MIXED[idx]
            if clk.retry:
                assert not advance and before[0] and bytes(c.mem[0x688:0x698])==old_errors
                assert not [a for a,_,_ in edges if a!='E0']
                retries += 1
            if left and c.get(active+60,4)==left-1:
                position = seen[idx]
                seen[idx] += 1
                axis = MOVES[idx][0]
                assert [(a,b) for a,b,_ in edges if a!='E0']==([(axis,1),(axis,0)] if axis else [])
                due = position in [j*n//abs(signed) for j in range(abs(signed))]
                assert len(clk.bo)-old_booking == int(due)
                if due:
                    s = 1 if signed>0 else -1
                    extra, units = divmod(units+s*rho, UNIT)
                    booked += s + extra
                if position == 0 or position == n-1:
                    checkpoints.append((idx, position, before, snapshot(c), booked, sum(v for _,v in clk.edges)))
                    timeline.append(c.cy)
            elif not left and clk.vector==17 and before[0]:
                assert not advance
                waits += 1
        assert c.symget('Printer::extrusionCompensation', 4, 4)==units
        p,h,d,enabled,w = snapshot(c)
        motor = sum(v for _,v in clk.edges)
        assert p-h == booked-motor and (advance or not h)
        if advance and len(clk.bo)>old_booking:
            low,high = limit[old_booking]
            assert min(low,-h)<=p-h<=max(0,high)
        peaks = [min(peaks[0],p), max(peaks[1],p), max(peaks[2],h)]
    assert seen == [n for n,_,_,_ in MIXED]
    assert len(clk.bo)==210 and motor == booked == 70+(carry+70*rho)//UNIT
    assert snapshot(c)[:2]==(0,0)
    assert len(checkpoints)==14
    assert checkpoints[8][2]==(0,0,-1,0,0)
    if advance:
        assert rho==AUTO and not retries
        assert checkpoints[8][3]==((2,0,1,1,0) if carry else (1,0,-1,0,0))
    if rho==UNIT:
        assert retries
    clk.close()
    pressure.wait(c)
    return dict(advance=advance, phase=phase, carry=carry, rho=rho, peaks=peaks,
                events=[clk.bo[104],clk.bo[105]], checkpoints=checkpoints,
                stamps=timeline, visits=dict(visits), comparisons=clk.n21, nested=clk.nested,
                retries=retries, waits=waits, motor=motor, pulses=len(clk.edges),ties=clk.ties)


if __name__ == '__main__':
    source,a,b=sys.argv[1:]
    runs=[]
    for number,path in ((3000,a),(1436,b)):
        img=planned.seed(load(path,number),source)
        rows=[]
        for args in ((False,0,0,UNIT), (True,39,0,AUTO), (True,0,0,AUTO),
                     (True,39,(35*AUTO-1)%UNIT,AUTO), (False,0,0,AUTO)):
            rows.append(evaluate(img,*args))
            if rows[-1]['ties']:
                assert evaluate(img,*args,'event-wins') == rows[-1]
            print(number, json.dumps(rows[-1],sort_keys=True),flush=True)
        runs.append(rows)
    assert runs[0]==runs[1]
