"""Finite RF2000-X44 application restart with retained N169 SRAM.

See solo_restart_tail.md. The pinned bootloader runs to its ordinary
timeout. Its receive protocol and a byte straddling a baud change are
not simulated. Run one of cuts, phases, edge, reports or follow at a time.
"""
from contextlib import contextmanager, ExitStack
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import solo_trip_restart as r
from solo_endpoint_packets import validate
from solo_endpoint_inputs import PINS
from solo_endpoint_binary import encoded, packets


@contextmanager
def prepare(source, archive, loader, objdump, root, official, path):
    validate(root, official)
    payload = path.read_bytes()
    assert sha256(payload).hexdigest() == r.M400.motion
    r.ring_check(payload)
    assert sha256(archive.read_bytes()).hexdigest() == '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
    model = Path(sys.modules['avr_peripherals'].__file__)
    assert sha256(model.read_bytes()).hexdigest() == '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636'
    ref = r.s.candidate_image(archive)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(r.joint_auto.PINS, PINS))
        img = r.base.image(root, objdump, ref, 0x3B2EC)
        r.base.observers(stack, ref, img, m400=True)
        r.s.attach(img, loader, objdump)
        clean = r.bootloader(img, bytes(8192))
        assert sha256(bytes(clean.r)+bytes(clean.mem)).hexdigest() == 'bf2c1550570be9e55b27aa872ffd2f1b6e71377c445f24932df21ab7f34298f0'
        saved, *_ = r.recovery_panel.first_boot(clean)
        bank = r.start.synthetic(saved, source)
        boot = r.bootloader(img, payload)
        assert sha256(bytes(boot.r)+bytes(boot.mem)).hexdigest() == r.M400.loader
        assert boot.mem[0x4a8:0x17da] == payload[0x2a8:0x15da]
        yield boot, bank


def old_window():
    blocks = packets()[150:155]
    for n, raw in enumerate(blocks, 165):
        body = struct.pack('<HHHHfff', 4557, 0, n, 1, (n-14)/5, (n-14)/80, 5880)
        assert raw[:-2] == body and raw[-2] == sum(body)%255
        assert raw[-1] == sum((20-i)*b for i, b in enumerate(body))%255
    return b''.join(blocks)


class Restart(r.Interrupted):
    def __init__(self, boot, bank, stale=False):
        super().__init__(boot, bank)
        self.backlog = 0
        self.enabled = None
        self.pivot = None
        self.stale = stale
        self.deadline = None
        self.published = []
        self.host = []
        self.disabled = []
        self.first_tail = None
        self.fault = None
        self.highest = 0
        if stale:
            # One indication present at application entry, as in startup_serial.
            # No assertion about communication before the loader handed over.
            assert self.mem[0xc0] == 32 and self.mem[0xc1] == 24
            self.mem[0xc0] |= 0x98
            self.mem[0xc6] = old_window()[-1]

    def read(self, a):
        if a == 0xc6:
            assert self.ready and self.enabled is not None
        return super().read(a)

    def write(self, a, v):
        if a == r.TERMINAL and v == 4:
            assert self.fault is None
            self.fault = self.cy
        if self.ready and a == r.QUEUE:
            assert v == 0
        if self.ready and a == r.RX+257 and v != self.mem[a] and self.first_tail is None:
            self.first_tail = self.cy
        super().write(a, v)
        if a == r.RX+256 and self.ready:
            self.backlog = max(self.backlog, (v-self.mem[r.RX+257])&255)
        if a == 0xc1 and self.enabled is None:
            if v == 0x98:
                assert self.ready and self.mem[0xc0] == 32
                assert self.disabled == [36238, 8752767] and self.cy == 8752796
                assert self.get(0xc4, 2) == 3 and self.drop == int(self.stale)
                self.enabled = self.cy
            else:
                assert not v and not self.mem[0xc0]&0x9c
                self.disabled.append(self.cy)

    def boundary(self, pc):
        if self.pivot is not None and self.cy >= self.pivot:
            self.pivot = None
            raise r.base.cold_boot.Done
        if pc == self.at_loop and not self.skip:
            self.loops.append(self.cy)
            if not self.started:
                self.check_thermal_stop()
                assert self.fault and not self.first_tail
                self.started = True
            elif self.cy >= self.loops[0]+self.deadline:
                raise r.base.cold_boot.Done
        act = r.start.Trial.boundary(self, pc)
        if pc == self.dispatch_pc and not act:
            self.commands.append(self.cy)
        self.highest = max(self.highest, len(self.fifo))
        return act

    def resume(self):
        try:
            self.run(self.pc, 35000000)
        except r.base.cold_boot.Done:
            return
        raise AssertionError('unfinished')

    def test(self, bank, first, data, deadline):
        q = deepcopy(self, {id(self.img): self.img})
        q.deadline = deadline
        assert q.cy < first and first >= 8752796+640 and not q.host
        wire = [(first+640*i, v) for i, v in enumerate(data)]
        q.host = wire.copy()
        q.resume()
        q.check_thermal_stop()
        assert q.cleared == [(2345, r.LOSS, 8, 0), (9215, r.TERMINAL, 3, 0), (q.fault, r.TERMINAL, 0, 4)]
        assert q.ee == bank and not q.programs and not q.udr_writes
        assert not q.symget('UsbSerial::blockingTxFailed_')
        assert not q.fifo and not q.host and not q.irq
        assert q.received == wire == [(a, v) for a, t, v in q.reads]
        assert q.mem[r.RX+256] == len(data) and q.backlog <= len(data) <= 127
        if q.first_tail:
            assert q.fault < q.loops[0] <= q.first_tail
        for (u, t, _), (a, s, end) in zip(q.reads, q.rows[25], strict=True):
            assert u == a and 33 <= t-u < 1280 and t == s+33 < end
        if not data:
            assert q.fault == r.M400.fault_at and q.loops[0] == r.M400.first_loop
        assert q.output.startswith(b'\r\nstart\r\n') and not q.commands
        return q

    def event(self):
        return [self.fault, self.loops[0], self.cy, self.first_tail, self.backlog, self.highest,
                len(self.reads), max((t-u for u, t, _ in self.reads), default=0),
                self.mem[r.RX+257], self.mem[r.FRAME], self.output.count(b'Resend:'),
                self.output.count(b'ok '), self.output.count(b'skip '), self.output.count(b'Error: THERMAL')]


TRANSCRIPTS = {
    'control': 'baa911bc9f91ee926968fb835229fa81ee921aea039f1b92e63df27ac43481f2',
    'crossing': 'b6bf7fe73c3a9b0e5bfa0d338546d089e374fae879e0c3278ad5916f94132f0a',
    'fragment': 'e1bfced62602f4830b29036d5ea7078a41f2fa5eb9c6cca01ec784a1f40e07a8',
    'fresh': 'e60a61997617c16c370d4c930550e1a4cc82c67e20ddadd60096056fd0f994cf',
    'follow': '65bd82fc80acbf5bc445f3ab9c3b13506634c5ca0d6499cccd01e40825ce06a0',
}


def transcript(label, output):
    stop = b'RequestStop:\r\n'
    cancel = b'// action:cancel\r\n'
    assert output.count(stop) == output.count(cancel) == 1
    assert output.index(stop) < output.index(cancel)
    between = output.split(stop, 1)[1].split(cancel, 1)[0]
    if label == 'follow':
        assert between == b''.join(b'Error: THERMAL EMERGENCY\r\nok %d\r\n'%n
                                  for n in range(47, 104))
        print('INTERVENING ok 47..103', len(between), 'bytes', flush=True)
    else:
        assert not between
    assert b'Thermal first SYSTEM HEATING INTERRUPTED\r\n' in output
    if label == 'crossing':
        assert output.count(b'Resend:1\r\nok\r\n') == 6
        assert all(output.count(b'skip %d\r\nok\r\n'%n) == 1 for n in range(166, 170))
        assert not output.count(b'ok ')
    if label == 'fragment':
        assert output.count(b'Error: THERMAL EMERGENCY\r\nok 0\r\n') == 1
    if label in ('fresh', 'follow'):
        n = 5 if label == 'fresh' else 257
        assert output.count(b'ok ') == n
        assert all(output.count(b'Error: THERMAL EMERGENCY\r\nok %d\r\n'%i) == 1
                   for i in range(1, n+1))
    assert sha256(output).hexdigest() == TRANSCRIPTS[label]


def summarize(mode, rows):
    """Digest every row in offset order, including unfinished parser state."""
    assert len(rows) == {'cuts': 111, 'phases': 640}[mode]
    assert all(len(row) == 14 for row in rows)
    payload = json.dumps(rows, separators=(',', ':')).encode()
    stamp = sha256(payload).hexdigest()
    fault, loop, stop, tail, ring, fifo, count, age, read, frame, resend, ack, skip, error = zip(*rows)
    assert all(f < l <= s and (first is None or l <= first < s)
               for f, l, s, first in zip(fault, loop, stop, tail))
    assert all(f == int(n > 0) and 0 <= b <= n and 0 <= a < 640
               for f, n, b, a in zip(fifo, count, ring, age))
    if mode == 'cuts':
        assert count == read == tuple(range(110, -1, -1))
        assert stamp == 'de6350fea1839d42bd4c29df4a0d639618e9108cae231cb046b67b036109aeef'
    else:
        assert set(count) == {110} and set(read) == {44}
        assert stamp == '2ac5e0860c88094d5199e098fa9d80cf6807a91a8dd88656bf15d84a9cf38ff9'
    print('SUMMARY', mode, 'rows', len(rows), 'bytes', sum(count), 'rx_max', max(age),
          'fifo', max(fifo), 'ring', max(ring), 'fault', min(fault), max(fault),
          'loop', min(loop), max(loop), 'partial', sum(bool(f) for f in frame),
          'ack_cases', sum(bool(a) for a in ack), 'numbered', sum(ack),
          'sha256', stamp, 'releaseProof=False', flush=True)


def fresh_window():
    moves = [encoded(struct.pack('<HHHHfff', 0x11cd, 0, n, 1, 1.0, 0.0625, 5880))
           for n in range(1, 5)]
    return b''.join(moves)+encoded(struct.pack('<HHHHi', 0x1483, 0, 5, 104, 160))


def reports(boot, bank):
    q = Restart(boot, bank, stale=True)
    q.pivot = 8752796
    q.resume()
    wire = old_window()
    cases = [('control', r.M400.first_loop+q.delay, q.pending),
           ('crossing', r.M400.fault_at-55*640, wire),
           ('fragment', q.enabled+641, wire[15:]),
           ('fresh', q.enabled+640, fresh_window())]
    for label, first, data in cases:
        y = q.test(bank, first, data, 19500000)
        print('REPORT', label, y.event(), y.tx_end, bytes(y.output), flush=True)
        assert y.mem[r.RX+257] == len(data)
        assert y.tx_end <= y.cy and r.VERSION not in y.output
        assert b'Thermal first SYSTEM HEATING INTERRUPTED\r\n' in y.output
        if label == 'control':
            y.confirm(bank, r.M400)
            assert sha256(y.mem[0x200:]).hexdigest() == r.M400.after_fault
        transcript(label, y.output)
        print('END', label, 'releaseProof=False', flush=True)


class Continued(Restart):
    """Finite pressure only. This sender ignores all errors and cancellation."""
    def __init__(self, boot, bank):
        super().__init__(boot, bank, stale=True)
        self.stream = [encoded(struct.pack('<HHHHfff', 0x11cd, 0, n, 1, n/5, n/80, 5880))
                     for n in range(1, 257)]
        self.stream.append(encoded(struct.pack('<HHHHi', 0x1483, 0, 257, 104, 160)))
        self.wire = []
        self.begins = []
        self.acks = []
        self.cancel = []
        self.deadline = 19500000

    def send_next(self, earliest):
        i = len(self.begins)
        if i == len(self.stream):
            return
        t = max(earliest, self.wire[-1][0]) if self.wire else earliest
        self.begins.append(t)
        words = [(t+(j+1)*640, b) for j, b in enumerate(self.stream[i])]
        self.wire.extend(words)
        self.host.extend(words)
        assert 1 <= len(self.begins)-len(self.acks) <= 5

    def write(self, a, v):
        super().write(a, v)
        if a == 0xc1 and self.enabled == self.cy:
            for _ in range(5):
                self.send_next(self.cy)
        if a == 0xc6 and v == 10:
            line = self.output.rsplit(b'\r\n', 2)[-2]
            if line == b'// action:cancel':
                self.cancel.append(self.tx_end)
            if line.startswith(b'ok '):
                n = len(self.acks)+1
                assert line == b'ok '+str(n).encode()
                assert self.output.endswith(b'Error: THERMAL EMERGENCY\r\n'+line+b'\r\n')
                self.acks.append(self.tx_end)
                self.send_next(self.tx_end+640)
                if n%64 == 0:
                    print('ACK', n, self.cy, 'cancel', self.cancel, flush=True)

    def verify(self, bank):
        self.resume()
        self.check_thermal_stop()
        print('FOLLOW', self.event(), 'cancel', self.cancel, 'acks', len(self.acks),
              'begins', len(self.begins), 'tx_end', self.tx_end, 'output', self.output[-250:],
              'tx_sha', sha256(self.output).hexdigest(), flush=True)
        assert self.ee == bank and not self.programs and not self.udr_writes
        assert not self.symget('UsbSerial::blockingTxFailed_')
        assert len(self.acks) == len(self.begins) == len(self.stream) == 257
        assert len(self.cancel) == 1 and self.acks[0] < self.cancel[0] < self.begins[-1]
        assert self.begins[:5] == [self.enabled+i*22*640 for i in range(5)]
        for start, end in zip(self.begins[5:], self.acks[:-5], strict=True):
            assert start >= end+640
        assert self.received == self.wire == [(u, v) for u, _, v in self.reads]
        assert len(self.wire) == 5646 and not self.host and not self.fifo and not self.irq
        assert self.mem[r.RX+256:r.RX+258] == bytes([5646%256]*2)
        assert self.backlog <= 110 and self.highest <= 2 and self.tx_end <= self.cy
        assert self.fault < self.loops[0] <= self.first_tail
        assert b'Thermal first SYSTEM HEATING INTERRUPTED\r\n' in self.output
        for (u, t, _), (a, s, end) in zip(self.reads, self.rows[25], strict=True):
            assert u == a and 33 <= t-u < 1280 and t == s+33 < end
        transcript('follow', self.output)
        print('END follow releaseProof=False', flush=True)


class UpperTurn(Restart):
    """Single extra model case. PWM has reached TOP, no further /64 tick before CTC."""
    reached = False

    def write(self, a, v):
        if a == 0x80 and not v and self.mem[0x81] == 3:
            assert self.mem[0x80] == 1 and not self.mem[0x6f] and not self.get(0x88, 2)
            assert self.t1init == 36168 and self.phase == 0 and self.pc == 0x36158  # after STS
            u = self.ticks(self.t1init, self.cy, 64)
            if u%510 == 255:
                assert not self.reached and not self.irq and len(self.reads) == 40
                assert not self.host and not self.fifo
                assert self.cy == 10334086 and u == 160905 and self.cy%64 == 6
                self.reached = True
                self.stop_phase = self.cy
                _, position = divmod(u, 510)
                self.counter = position
                # Trial.write covers 0<CNT<255. Only use Serial.write for this
                # one TCCR1A store. The following TCCR1B store uses Trial again.
                return r.s.Serial.write(self, a, v)
        if a == 0x81 and v == 9 and self.reached:
            assert self.pc == 0x36166 and not self.irq and self.cy == self.stop_phase+7
            assert self.ticks(self.stop_phase, self.cy, 64) == 0
        super().write(a, v)


def edge(boot, bank):
    q = UpperTurn(boot, bank, stale=True)
    q.pivot = 8752796
    q.resume()
    wire = old_window()
    for offset in (69, 70, 71):
        y = q.test(bank, q.enabled+641, wire[offset:], 800000)
        assert y.reached == (offset == 70)
        assert y.counter == {69: 254, 70: 255, 71: 253}[offset]
        assert y.trace['ctc'] == (y.stop_phase+7, y.counter)
        assert y.mem[r.RX+257] == len(wire)-offset
        print('TURN', offset, y.stop_phase, y.trace['ctc'], y.event(), 'releaseProof=False', flush=True)


def branches(boot, bank, mode):
    if mode == 'edge':
        return edge(boot, bank)
    if mode == 'follow':
        return Continued(boot, bank).verify(bank)
    if mode == 'reports':
        return reports(boot, bank)
    q = Restart(boot, bank, stale=True)
    q.pivot = 10334000 if mode == 'cuts' else 10245000
    q.resume()
    assert q.enabled == 8752796 and not q.started and q.fault is None
    wire = old_window()
    assert len(wire) == 110
    rows = []
    if mode == 'cuts':
        for offset in range(111):
            y = q.test(bank, 10335000, wire[offset:], 800000)
            assert 110-offset == y.mem[r.RX+257]
            assert not y.reads or y.reads[0][1] < y.fault
            rows.append(y.event())
            if offset%5 == 0:
                print('CUT', offset, rows[-1], flush=True)
    elif mode == 'phases':
        for shift in range(640):
            first = r.M400.fault_at-55*640+shift
            y = q.test(bank, first, wire, 52000)
            assert y.reads[0][1] < y.fault < y.loops[0] < y.reads[-1][0]
            rows.append(y.event())
            if shift%50 == 0:
                print('PHASE', shift, rows[-1], flush=True)
    else:
        raise AssertionError(mode)
    summarize(mode, rows)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 9:
        raise SystemExit('Supply mode FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 N169-SRAM')
    with prepare(*(Path(n).resolve() for n in sys.argv[2:])) as (boot, bank):
        branches(boot, bank, sys.argv[1])
