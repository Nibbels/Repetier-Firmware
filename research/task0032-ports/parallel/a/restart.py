"""X44 #3000 / #1436. First continuous RX backlog on three variable V1 prefixes.

Run as parallel.a.restart from research/task0032-ports, Linux with assertions.
Inputs: arduino|native, 35798809 checkout, #2992, boot HEX, avr-objdump,
#3000, #1436, fresh output directory. Generated observations stay outside Git.
"""
from functools import partial
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from joint import solo_native_contours as ref

pair = ref.pair
route = ref.route
FRAME = 640
READ = 33
NAMES = ('pause', 'ack', 'gap')


def eligible(cpu, t):
    """Must agree with the unmodified priority selector on every observed boundary."""
    mask = cpu.mem[0x6e]
    return not (cpu.mem[0x6f] & 2 and (cpu.sticky or t >= cpu.t)
                or mask & 2 and t >= cpu.next_a
                or mask & 4 and t >= cpu.b
                or mask & 1 and t >= cpu.o)


def interval(previous, current, lo, hi):
    first, last = max(previous + 1, lo), min(current, hi)
    assert first <= last and current + READ - first < 2 * FRAME
    return first, last, min(last, current + READ - FRAME)


class Observe:
    def setup_focus(self, name):
        super().setup_focus(name)
        self.lo = self.hi = self.last = self.child = None
        self.covered = self.intervals = self.peak = 0
        self.trains = []

    def queue(self, earliest):
        super().queue(earliest)
        if self.profile == 'pause' and self.lo is None and self.hold is not None:
            self.lo = self.hold + FRAME
            self.hi = self.lo + 32000000
            assert len(self.packets[43]) == 7 and self.packets[43][4] == 105

    def write(self, a, v):
        super().write(a, v)
        if a == 0xc6 and v == 10 and self.profile in ('ack', 'gap') and self.waits:
            self.lo = self.waits[0] + FRAME
            if len(self.waits) == 2:
                self.hi = self.waits[1] + 2 * FRAME

    def fork_train(self, pc, start, stop):
        # Only long gaps can have another byte ready by the first read.
        # Keep the real PC/stack/timers and follow the same interpreter loop.
        assert not self.fifo and not self.mem[0xc0] & 128
        assert not self.host or self.host[0][0] >= start
        r, w = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(r)
            packet = self.packets[43 if self.profile == 'pause' else 39]
            assert len(packet) == 7 and packet[4] == 105
            self.host = [(start + i * FRAME, b) for i, b in enumerate(packet)]
            self.child = w, len(self.reads), self.cy, start
            return
        os.close(w)
        raw = os.read(r, 1024)
        os.close(r)
        assert os.waitpid(pid, 0)[1] == 0 and raw, (pc, self.cy, start)
        times = json.loads(raw)
        assert times[0] == self.cy + READ and len(times) >= 2
        self.trains.append((start, stop, self.cy, pc, self.mem[0x168f],
                            self.mem[0x6e], self.get(0x46a, 4), self.get(0x46e, 4), times))

    def read(self, a):
        if self.last is not None and a in (0xc0, 0xc6):
            assert self.irq and self.irq[-1][0] == 25 and not self.flag(7)
        result = super().read(a)
        if self.child is not None and a == 0xc6:
            pipe, pos, q, first = self.child
            entries = self.reads[pos:]
            assert len(entries) < 7 and entries[-1][0] == first + (len(entries) - 1) * FRAME
            assert entries[0][1] == q + READ and not self.mem[0x629]
            if entries[-1][1] < first + len(entries) * FRAME:
                assert not self.fifo
                os.write(pipe, json.dumps([t for _, t, _ in entries]).encode())
                os._exit(0)
        return result

    def boundary(self, pc):
        if self.child is not None:
            return super().boundary(pc)
        t = self.cy
        watch = self.lo is not None and (self.hi is None or self.last is None or self.last < self.hi)
        if not watch or self.skip or not self.flag(7):
            return super().boundary(pc)
        assert self.mem[0xc1] & 0x90 == 0x90
        available = eligible(self, t)
        if available:
            if self.last is None:
                assert t < self.lo
            elif t >= self.lo:
                first, last, stop = interval(self.last, t, self.lo, self.hi or t)
                assert self.reads[-1][1] < self.lo
                self.covered += last - first + 1
                self.intervals += 1
                self.peak = max(self.peak, t + READ - first)
                if first <= stop:
                    self.fork_train(pc, first, stop)
            self.last = t
        act = super().boundary(pc)
        assert available == (not act or self.pc // 4 in (25, 26))
        if self.child is not None:
            assert act and self.pc == 25 * 4
        return act

    def record(self, bank):
        if self.profile not in NAMES:
            return super().record(bank)
        assert self.covered == self.hi - self.lo + 1
        assert min(e for e, _, _ in self.reads if e >= self.lo) == self.hi
        data = dict(name=self.profile, lo=self.lo, hi=self.hi, peak=self.peak,
                    intervals=self.intervals, trains=self.trains)
        (pair.Branch.out / (self.profile + '.trains')).write_text(json.dumps(data) + '\n')
        return super().record(bank)


class Pause(Observe, ref.admit.Measure):
    pass


class Window(Observe, ref.Window):
    pass


def run(kind, source, previous, loader, objdump, arduino, native, out):
    assert kind in ('arduino', 'native') and __debug__
    validated = ref.batches

    def sequential(names):
        groups = validated(names)
        return tuple((name,) for group in groups for name in group)

    with patch.object(ref.admit, 'Measure', Pause), patch.object(ref, 'Window', Window), \
            patch.object(ref, 'batches', sequential):
        if kind == 'native':
            ref.run(source, previous, loader, objdump, arduino, native, out, NAMES)
            return
        gates = ref.verified_gates(loader, objdump, arduino, native)
        out.mkdir()
        with patch.multiple(pair.Branch, out=out, reference=None,
                            batches_to_run=ref.batches(NAMES), create=True), \
                patch.object(pair, 'PINS', ref.pins), \
                patch.object(route.base, 'image', partial(application, gates)), \
                patch.object(route.start, 'synthetic', partial(pair.bank.commissioned, archive=previous)):
            try:
                route.simulate(source, previous, loader, objdump, arduino, 'mesh', out/'unexpected',
                               ref.IMAGES[0]['PINS'], 0x3b2ec, ref.Native)
            except pair.Finished:
                print('Arduino matched', NAMES, 'releaseProof=False')
            else:
                raise AssertionError('missing profile fork')


def application(gates, archive, objdump, old, constructor):
    with patch.object(pair.pair, 'BUILD', ref.BUILD), patch.multiple(pair.pair.reference, **ref.IMAGES[0]):
        img = pair.pair.image(archive, objdump, old, constructor, gates=gates, native=False)
    img.flash = pair.CheckedFlash(img.flash)
    return img


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 9:
        raise SystemExit(__doc__)
    run(sys.argv[1], *(Path(p).resolve() for p in sys.argv[2:]))
