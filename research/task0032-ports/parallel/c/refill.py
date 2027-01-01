"""X44 #3000/#1436, buffered V1 with a delayed M105 before the queue drains.

Run from research/task0032-ports with assertions on Linux. Arguments:
arduino|native source35798809 zip2992 boot.hex avr-objdump zip3000 zip1436
fresh-directory [N58-start-tick ...]. All times are absolute 16 MHz CPU ticks.
"""
import json
import os
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

from joint import solo_native_contours as native

pair = native.pair
route = pair.route
GUARDS = (0x170ee, 0x170f2, 0x175e4, 0x175e8, 0x175ec, 0x17600, 0x17604, 0x171f4)
ORIGIN = 124379000
EMPTY = 146025721
CUT = 140900000


def image(gates, archive, objdump, ref, constructor):
    with patch.object(pair.pair, 'BUILD', native.BUILD), \
            patch.multiple(pair.pair.reference, **native.IMAGES[0]):
        img = pair.pair.image(archive, objdump, ref, constructor, gates=gates, native=False)
    img.flash = pair.CheckedFlash(img.flash)
    return img


class Refill(pair.focus.Focused):
    def __init__(self, *args, out, starts):
        super().__init__(*args, profile='pause')
        self.out, self.starts = out, starts
        self.guards, self.depths, self.storage = [], [], []

    def write(self, a, v):
        if a in (0x168f, 0x626, 0x627, 0x16ec) and self.idx == 3:
            if a == 0x168f:
                self.depths.append((self.cy, v, self.pc, len(self.commands)+7))
            if a in (0x626, 0x627, 0x16ec):
                self.storage.append((self.cy, a, self.mem[a], v, self.pc, self.mem[0x168f]))
        super().write(a, v)

    def boundary(self, pc):
        if self.starts and self.cy >= CUT:
            self.split()
        action = super().boundary(pc)
        if not action and pc in GUARDS and self.idx == 3:
            self.guards.append((self.cy, len(self.commands)+7, pc, self.mem[0x168f],
                                self.r[24], self.pair(18), self.pair(30), int(self.flag(7))))
        return action

    def split(self):
        # The sender has already scheduled N58..62. Nothing in that burst
        # can affect the AVR before this fork. No AVR state is restored.
        assert self.hold == ORIGIN and self.sent[43][1] == ORIGIN + 32000000
        assert len(self.acked) == 43 and len(self.sent) == 48 and not self.fifo
        assert list(self.host) == [(s+640*i, b) for (n,s,_), frame in
                                   zip(self.sent[43:], self.packets[43:48], strict=True)
                                   for i,b in enumerate(frame, 1)]
        print('CUT', self.cy, self.depths[-1], flush=True)
        for start in self.starts:
            pid = os.fork()
            if not pid:
                self.starts = ()
                self.profile = str(start)
                sys.stderr = sys.stdout = (self.out / (self.profile+'.log')).open('x')
                self.retime(start)
                return
            status = os.waitpid(pid, 0)[1]
            assert status == 0, (start, status)
        raise pair.Finished

    def retime(self, start):
        assert self.cy < start <= EMPTY
        delta = start - self.sent[43][1]
        self.host[:] = [(t+delta, b) for t,b in self.host]
        self.sent[43:] = [(n,s+delta,t+delta) for n,s,t in self.sent[43:]]
        self.ready_next += delta

    def record(self, ee):
        assert self.img.flash.reads > 0
        data = super().record(ee)
        data.update(guards=self.guards, depths=self.depths, storage=self.storage)
        (self.out / self.profile).write_text(json.dumps(data, separators=(',', ':'))+'\n')
        raise pair.Finished


def run(kind, source, previous, loader, objdump, arduino, other, out, starts):
    assert kind in ('arduino', 'native') and starts
    assert len(set(starts)) == len(starts) and all(CUT + 10 < s <= EMPTY for s in starts)
    gates = native.verified_gates(loader, objdump, arduino, other)
    index = int(kind == 'native')
    out.mkdir()
    with patch.object(route.base, 'image', partial((image, native.image)[index], gates)), \
            patch.object(route.start, 'synthetic', partial(pair.bank.commissioned, archive=previous)):
        try:
            route.simulate(source, previous, loader, objdump, (arduino,other)[index],
                           'mesh', out/'unused', native.IMAGES[index]['PINS'], 0x3b2ec,
                           partial(Refill, out=out, starts=starts))
        except pair.Finished:
            print(kind, 'complete', starts, 'releaseProof=False')
        else:
            raise AssertionError('missing cut or trace')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 9:
        raise SystemExit(__doc__)
    run(sys.argv[1], *(Path(x).resolve() for x in sys.argv[2:9]),
        tuple(map(int, sys.argv[9:])) or (EMPTY-24000, 144000000))
