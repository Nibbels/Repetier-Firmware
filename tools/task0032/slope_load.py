"""Heated Binary V2 X/E G1 stream across a measured non-flat bed.
This is a finite warm first-layer replay. No boot, feedback, fade or ECMP claim.
"""
import json
from pathlib import Path
import struct
import sys
from g1_stream_linked import CASES, load_inputs, trial, f32
from mesh_profile_seed import ProfileSeed, off_seed
from peripheral_fixture import ram_symbol
from usart_tx import replay_store_orders


class Slope:
    def __init__(self, depth, grants):
        self.grants = grants
        self.depth = depth
        self.pending = {}
        self.reads = {}
        self.targets = []
        self.pulses = []
        self.balance = 0

    def prepare(self, c, initial, expected):
        self.c = c
        assert all(r['deltaSigned'][1:3] == [0, 0] for r in expected)
        assert any(r['leadGain'] for r in expected)
        scales = initial['stepsPerMm']
        p = ProfileSeed(slot=2, xs=(8, 10, 12), ys=(6, 8),
                        depths=(0, 0, self.depth, self.depth, 0, 0), reference=16000, manual=10)
        mesh = ram_symbol(c.img, 'workingMesh')
        m = c.img.addr(mesh)
        n = c.img.sizes[mesh]
        assert c.mem[m:m+n] == off_seed().mesh_bytes(c.img.board, scales)
        c.mem[m:m+n] = p.mesh_bytes(c.img.board, scales)
        self.x = c.img.addr('Printer::xyMotion')
        self.z = c.img.addr('Printer::zMotion')
        for s, size in [('Printer::zMotion', 43), ('Printer::layers', 16), ('Printer::zOffset', 14)]:
            assert c.img.sizes[s] == size
        offset = c.img.addr('Printer::zOffset')
        assert not any(c.mem[offset:offset+14])
        c.mem[offset:offset+14] = p.offset_bytes(scales[2])
        self.origin = c.get(offset+10, 4, True)
        self.knots = [int(f32(mm*scales[0])) for mm in p.xs]
        self.end_x = expected[-1]['endpointXYZ'][0]
        self.nominal = c.get(self.z+4, 4, True)
        assert self.nominal == 1000 and self.nominal < scales[2]
        assert c.get(self.x, 4, True) < self.knots[0] < self.knots[1] < self.end_x
        assert c.get(self.z+41) == 1 and c.get(self.z+42) == 0
        layers = c.img.addr('Printer::layers')
        c.put(layers+4, self.nominal, 4)
        c.put(layers+8, 0, 4)
        c.put(layers+12, self.nominal, 4)
        c.put(self.z, self.nominal+self.origin, 4)
        c.put(self.z+12, self.origin, 4)
        c.put(self.z+16, self.origin, 4)
        c.put(self.z+42, 1)
        func = 'recalculateZCompensation()'
        start = c.img.symbols[func]
        self.pc = range(start, start+c.img.sizes[func])
        self.goal = self.origin
        c.img.foreground_initial = dict(c.img.foreground_initial,
            calibration='declared verified measured slot 2, active CMP, first confirmed layer, settled initial Z')

    def at(self, x):
        a,b,d = self.knots
        if x <= a or x >= d:
            return self.origin
        if x < b:
            return self.origin - (self.depth*(x-a)//(b-a))
        return self.origin - self.depth + self.depth*(x-b)//(d-b)

    def attach(self, fg):
        self.fg = fg
        self.clock = fg.clock
        fg.peripherals.power.expected_grants = self.grants
        read = self.c.read

        def watch(addr):
            value = read(addr)
            if (self.x <= addr < self.x+4 and self.clock.vector is None
                    and self.clock.instruction_pc in self.pc):
                assert not self.c.flag(7) and addr not in self.reads
                self.reads[addr] = value
                if len(self.reads) == 4:
                    self.sample = int.from_bytes(bytes(self.reads[self.x+i] for i in range(4)), 'little')
                    assert self.sample == self.c.get(self.x, 4, True)
                    self.reads.clear()
            return value
        self.c.read = watch

    def store(self, addr, value):
        self.fg.peripherals.power.store(addr, value, self.clock)
        if self.z+12 <= addr < self.z+16:
            assert self.clock.vector is None and self.clock.instruction_pc in self.pc
            assert not self.c.flag(7) and addr not in self.pending
            self.pending[addr] = value
            if len(self.pending) == 4:
                self.goal = self.c.get(self.z+12, 4, True)
                assert self.goal == self.at(self.sample), (self.goal, self.sample, self.at(self.sample))
                self.targets.append(dict(cycle=self.clock.now(), x=self.sample, target=self.goal))
                self.pending.clear()

    def before(self):
        assert not self.pending and not self.reads
        assert self.c.get(self.z+12, 4, True) == self.goal
        assert self.c.get(self.z+16, 4, True) == self.origin + self.balance
        assert self.c.get(self.z+4, 4, True) == self.nominal
        assert self.c.get(self.z, 4, True) == self.nominal + self.origin + self.balance
        assert self.c.get(self.z+42) == 1

    def observe(self, edges):
        if edges:
            up, down = edges
            rise, fall = up['cycle'], down['cycle']
            assert up['sign'] == down['sign'] and fall-rise >= 31
            assert (self.goal-self.origin-self.balance)*up['sign'] > 0
            assert rise > self.targets[-1]['cycle']
            if self.pulses:
                assert rise-self.pulses[-1]['rise'] >= 6002
                assert rise-self.pulses[-1]['fall'] >= 31
            self.balance += up['sign']
            self.pulses.append(dict(rise=rise, fall=fall, sign=up['sign'], generation=up['generation']))
        self.before()

    def report(self, result):
        self.before()
        assert self.c.get(self.x, 4, True) == self.end_x
        assert self.goal == self.origin+self.balance == self.at(self.end_x)
        if not self.depth:
            assert self.targets and not self.pulses and all(t['target'] == self.origin for t in self.targets)
            return dict(targets=self.targets, pulses=[], knots=self.knots, depth=0,
                        finalTarget=self.goal, initialTarget=self.origin, scope='active, flat control')
        assert {p['sign'] for p in self.pulses} == {-1,1}
        assert any((p['generation'] or 0) > 0 for p in self.pulses)
        heat, = result['actualPeripherals']['actualPoweredLease']['actualOutputEdges']
        e = result['extrusion']['pulses']
        assert any(heat['cycle'] < p['rise'] < e[-1]['cycle'] and e[0]['cycle'] < p['rise']
                   for p in self.pulses)
        return dict(targets=self.targets, pulses=self.pulses, knots=self.knots,
                    finalTarget=self.goal, initialTarget=self.origin, depth=self.depth,
                    scope=__doc__)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, archive, board, case, output = sys.argv[1:]
    mod, img, _, irq, transport, provenance = load_inputs(Path(source), Path(archive), board)
    assert case in ('slope','flat','slope64','flat64')
    n = 64 if case.endswith('64') else 32
    depth = 9 if case.startswith('slope') else 0
    grants = 7 if n == 64 else 5
    CASES[case] = dict(count=n, xQuantum=256/n, eQuantum=112/n, prefixSlots=144,
                       start=85*16000, finishMs=100*grants+50, scopeMs=100*grants+90, thermalPasses=grants)
    rows = replay_store_orders(lambda tx: trial(mod, img, irq, transport, case, tx,
                                               slope=Slope(depth, grants)))
    Path(output).write_text(json.dumps(rows))
    print(board, case, len(rows), flush=True)
