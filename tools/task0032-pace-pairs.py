"""RF1000 paired G1 control and time-floor projections on one native image.

Pass ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT X_STEPS FLOOR_TICKS ANCHOR.
X_STEPS is 8, 16, 24, 25 or 38. FLOOR_TICKS 0 runs the unmodified image.
For 512, 1024, 1536 replace only the duration operand of the final division
by n in prepare, at depth 0 or 1. Check both the old and projected limits.
This preserves the original control path, with no charge for a new rule.
The linked division and downstream code do run with the substituted value.
Optional --slow uses the 38-step F600 control at 20 ms plus 150 ms every
eight offers. Its nominal move duration is already above the low-fill knee.
Only the zero-depth preparation can bind any of these projected floors.
For --slow, supplyRows records the later depth and clock reads during
recordSupply, then checks the window and rate on all 96 publications.
The depth and rate in rows are still the earlier prepare values.
Whole frames 4 ms apart plus 80 ms every two. Anchor at the preceding
offer or publication. No wire, real TX timing, heater, UI or DMS load.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys
from unittest.mock import patch


HZ = 16000000


def make_cpu(base, n, floor, slow, pl):
    class Calls(base.__init__.__globals__['Calls']):
        def append(self, item):
            super().append(item)
            c = self.cpu
            if (not c.collecting or c.prepare_depth is None or c.prepared_depth >= 2
                    or len(c.return_stack) != c.prepare_depth+1
                    or c.entries.get(c.pc) != '__divsf3'):
                return
            divisor, numerator = struct.unpack('<ff',bytes(c.r[18:26]))
            if divisor != n:
                return
            nominal = HZ*n/((10 if slow else 60)*c.primary_scale)
            expected = nominal+(250000-nominal)*3/(c.prepared_depth+1)
            if slow:
                assert nominal > 375000
                expected = nominal
            if abs(numerator-expected)>1:
                return
            assert not c.seen
            c.seen = True
            pc = c.return_stack[-1]
            assert getattr(c,'divide',pc)==pc
            c.divide = pc
            if floor and not (slow and c.prepared_depth):
                # The input in all these high-feed cases is below either floor.
                t = n*floor
                value = t+(250000-t)*3/(c.prepared_depth+1)
                assert nominal < value
                c.r[22:26] = struct.pack('<f', value)

    class CPU(base):
        low_fill_steps = (n,)

        def begin(self, throttle):
            super().begin(throttle)
            assert not self.calls
            self.calls = Calls(self)
            self.seen = False
            self.snapshot = []

        def read(self, addr):
            if (slow and self.collecting and self.estimate is not None
                    and 'pair' in self.windows and self.publication is None
                    and addr in (self.count_address, self.clock_ms) and len(self.snapshot)<2):
                pc = self.timer.instruction
                if not self.snapshot:
                    assert addr == self.count_address
                    size, op, args, _ = self.img.code[pc]
                    assert (size, op, int(args[1],0)) == (4, 'lds', addr)
                    assert pc+4 == self.pc and getattr(self,'depth_pc',pc)==pc
                    self.depth_pc = pc
                    self.snapshot.append(self.get(addr))
                else:
                    assert addr == self.clock_ms
                    self.snapshot.append(self.get(addr,4))
            return super().read(addr)

        def finish_prepare(self):
            assert self.seen == (self.prepared_depth < 2)
            if slow:
                # The normal observer assumes F3600 and a request below
                # 250000 cycles. Verify the F600 admission separately.
                slot = self.prepared_slot
                q = self.prepared_depth
                assert not self.legacy_reentry and self.throttle and not self.diagonal
                assert self.r[24]==1 and (slot-self.base)%pl.SLOT_SIZE==0
                assert self.get(slot+pl.REMAINING,4)==n==38 and 0<=q<40
                rate = self.get(self.supply+4,2)
                maximum = self.get(slot+pl.V_MAX,2)
                if self.sample_time is not None:
                    assert self.flag(7)
                ticks = HZ*n/(10*self.primary_scale)
                assert ticks > 375000
                if floor and q==0:
                    ticks = max(ticks, 750000-2*n*floor)
                cap = HZ//int(ticks/n)
                if rate and self.get(self.supply+9):
                    assert self.sample_time is not None
                    age = (self.sample_time-self.get(self.supply,4)) & 0xffffffff
                    if age <= 1000:
                        v = max(rate, n*8)
                        cap = min(cap, v-v//8 if q<14 else v+v//8 if q>=32 else v)
                assert maximum == cap, (q,rate,cap,maximum)
                self.estimate = dict(steps=n, depth=q, rate=rate, maximum=maximum)
                self.prepare_depth = None
                return
            prior = self.primary_scale
            if floor and self.seen:
                # Feed the independent observer the projected nominal time.
                # This Python scale is never written to emulated memory.
                self.primary_scale = HZ/(60*floor)
            try:
                super().finish_prepare()
            finally:
                self.primary_scale = prior
            q = self.prepared_depth
            row = self.estimate
            assert row['steps'] == n
            if q < 2:
                t = n*floor if floor else HZ*n/(60*prior)
                cap = HZ//int(((750000-2*t) if not q else (375000-t/2))/n)
                if row['applied']:
                    rate = max(n*8, row['rate'])
                    cap = min(cap,rate-rate//8)
                assert cap == row['maximum'], (n, q, cap, row)
    return CPU


def supply_state(c):
    tick, rate, steps, axis, count = struct.unpack_from('<IHHBB',c.mem,c.supply)
    assert axis==0 and 0<=steps<=192 and 0<=count<=8 and 0<=rate<=31250
    return tick,rate,steps,count


def observe_slow(c, previous):
    # Restricted to this constant 38-step path, single X axis, no deep
    # queue or age expiry. Record what the image actually published.
    tick,rate,steps,count = previous
    depth,now = c.snapshot
    assert depth < 32 and 0<=now-tick<=1000 and c.estimate['rate']==rate
    after = supply_state(c)
    age = now-tick
    total = steps+38
    measured = None
    if not count:
        expected = (now,0,0,1)
    else:
        assert age >= 4
        seed = not rate and (not depth or (depth==1 and count==1)) and age<=125*count
        if total<=192 and count<8 and not seed:
            expected = (tick,rate,total,count+1)
        else:
            assert count==8 or depth<14 or rate
            measured = total*1000//age
            assert 0<measured<=31250
            if count==1 and depth==1:
                assert not rate
                chosen = measured if measured-measured//8<c.estimate['maximum'] else 0
            elif not rate or (depth==1 and count==8 and measured<=rate
                              and rate-rate//8<=c.estimate['maximum']):
                chosen = measured
            elif measured>rate:
                chosen = rate+(measured-rate)//8
            else:
                chosen = rate-(rate-measured)//4
            expected = (now,chosen,0,1)
    assert after==expected, (previous,c.snapshot,after,expected)
    return dict(depth=depth,ms=now,measured=measured,start=after[0],
                rate=after[1],steps=after[2],count=after[3])


def run(args):
    tool = Path(__file__).parent
    loader = runpy.run_path(str(tool/'task0032-refill-trace.py'))
    ledger = runpy.run_path(str(tool/'task0032-e-distance.py'))
    timed,img,identity = loader['load'](args)
    assert timed['CPU_HZ']==HZ
    print(json.dumps(identity,sort_keys=True),flush=True)
    n = args.steps
    assert not args.slow or n==38
    cpu = make_cpu(timed['AdmissionCPU'], n, args.floor, args.slow, timed['pl'])
    c,x0 = timed['admission']['warm'](img,20,cpu)
    timer = ledger['observe'](timed['MotionTimer'])(c)
    g1 = timed['G1Input'](img)
    rows, moves, windows = [], [], []
    anchor = foreground = 0
    frames = sha256()
    def encode(line, fields):
        assert fields['f']==3600
        data = timed['encode_binary_v2_g1'](line,dict(fields,f=600 if args.slow else 3600))
        frames.update(data)
        return data

    for i in range(96):
        interval = 0 if not i else 16*(4000+(0 if i%2 else 80000))
        if args.slow and i:
            interval = 16*(20000+(150000 if i%8==0 else 0))
        due = anchor+interval
        if c.cy<due:
            timer.advance_to(due)
        offered = c.cy
        distance = (i+1)*n*.0065625
        x,e = x0+distance,distance/25
        if args.slow:
            previous = supply_state(c)
        with patch.dict(g1.decode.__globals__, encode_binary_v2_g1=encode):
            start,parsed,_ = g1.decode(c,i+1,x,e,True)
        assert timer.depth<40
        c.run(g1.execute,limit=1_000_000)
        g1.pop(c)
        c.recording = False
        costs,_ = c.costs(start,parsed,timer.foreground_cycle)
        foreground += sum(costs.values())
        assert due<=offered<c.publication<c.cy
        anchor = offered if args.anchor=='offer' else c.publication
        de = c.get(c.prepared_slot+timed['pl'].PRINT_LINE[1]['delta']+12,4)
        moves.append((n,de))
        assert abs(sum(v for _,v in moves)-e*256)<=.501
        if args.slow:
            windows.append(observe_slow(c,previous))
        rows.append([i+1,offered,c.publication,*[c.estimate[k] for k in ('depth','rate','maximum')]])
    admitted = c.cy
    while timer.depth>3:
        assert timer.next_due()<admitted+9*HZ
        timer.advance_to(max(c.cy,timer.next_due()))
    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert c.cy==foreground+timer.idle_cycles+timer.irq_cycles+timer.drain_cycles
    xs,es = timer.x_edges,timer.e_edges
    assert len(xs)==n*96 and timer.empty_at[-1]>admitted
    assert c.symget('Printer::cartesianPlanner',4)==1000+len(xs)
    for off in (0,8):
        assert c.symget('Printer::xyMotion',4,off,signed=True)==1000+len(xs)
    _, peak, _ = ledger['audit'](moves,timer.stores,xs,es)
    assert sum(sign for _,sign in es)==round(e*256)
    print(json.dumps(dict(steps=n,feed=600 if args.slow else 3600,frames=frames.hexdigest(),floor=args.floor,
        projected=bool(args.floor),anchor=args.anchor,call=hex(c.divide),
        end=c.cy,finalX=xs[-1],maxGap=max(b-a for a,b in zip(xs,xs[1:])),
        empty=len(timer.empty_at)-1,innerZeros=timer.x_completed_rates[len(xs)//10:9*len(xs)//10].count(0),
        reverse=sum(s<0 for _,s in es),peakPending=peak,eNet=round(e*256),
        rows=rows,releaseProof=False,
        **(dict(supplyRows=windows,depthPc=hex(c.depth_pc)) if args.slow else {})),sort_keys=True))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('archive',type=Path)
    p.add_argument('sha256')
    p.add_argument('commit')
    p.add_argument('steps',type=int,choices=(8,16,24,25,38))
    p.add_argument('floor',type=int,choices=(0,512,1024,1536))
    p.add_argument('anchor',choices=('offer','publication'))
    p.add_argument('--slow',action='store_true')
    run(p.parse_args())
