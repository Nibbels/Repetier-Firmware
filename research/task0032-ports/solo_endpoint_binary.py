"""Simulated #2995 startup through 256 credited binary moves and a final M400."""
from functools import partial
from pathlib import Path
import struct
import sys
from unittest.mock import patch

from solo_endpoint_print import Print, solo_route, PINS, validate


def encoded(body):
    a = b = 0
    for value in body:
        a = (a+value) % 255
        b = (b+a) % 255
    return body + bytes([a,b])


def packets():
    moves = [encoded(struct.pack('<HHHHfff', 0x11cd, 0, i+14, 1, i/5, i/80, 5880))
             for i in range(1,257)]
    moves.extend([encoded(struct.pack('<HHHH',0x1083,0,n,m)) for n,m in [(271,400),(272,114)]])
    moves.append(encoded(struct.pack('<HHHHi',0x1483,0,273,104,0)))
    return moves


class Stream(Print):
    def __init__(self, boot, bank, mode):
        super().__init__(boot, bank, mode)
        reset = b"N14 M110"
        crc = 0
        for b in reset:
            crc ^= b
        self.batches[1] = (b"M104 S210\nM105\nG1 Z0.2 F300\nG1 X9.4 F5880\nM400\nM114\n"
                           + reset + b'*' + str(crc).encode() + b'\n')
        self.packets = packets()
        self.next_disp[-1] = 7+len(self.packets)
        self.sent, self.acked, self.nested = [], [], []
        self.ready_next = 0
        self.depth_max = 0

    def queue(self, earliest):
        i = len(self.sent)
        begin = max(self.ready_next, earliest)
        data = self.packets[i]
        self.host.extend((begin+(i+1)*640, b) for i,b in enumerate(data))
        self.ready_next = begin+len(data)*640
        self.sent.append((i+15,begin,self.ready_next))
        assert 1 <= len(self.sent)-len(self.acked) <= 5

    def send(self):
        if self.idx < 2:
            return super().send()
        assert self.idx == 2 and not self.host and not self.fifo
        self.snapshot()
        self.idx += 1
        for _ in range(5):
            self.queue(self.cy+10000)

    def write(self, a, v):
        super().write(a, v)
        if a == 0xc6 and v == 10 and self.sent:
            line = self.output.split(b'\n')[-2].strip(b'\r')
            if line.startswith(b'ok '):
                n = len(self.acked)+15
                assert line == b'ok '+str(n).encode(), line
                self.acked.append((n,self.tx_end))
                if len(self.sent) < len(self.packets):
                    self.queue(self.tx_end+640)
            elif line.startswith((b'Resend', b'Error:', b'Skip')):
                raise AssertionError(line)
        if a == 0x168f:
            # The sampled queue depth is not a service bound.
            self.depth_max = max(self.depth_max, self.mem[0x168f])

    def boundary(self, pc):
        act = super().boundary(pc)
        if act and self.pc == 26*4 and len(self.irq) == 2:
            assert self.irq[0][0] == 17 and self.irq[1][0] == 26
            self.nested.append((self.cy-5,pc,self.o,self.b,
                                self.next_a if self.mem[0x6e]&2 else None))
        return act

    def record(self, bank):
        assert len(self.acked) == len(self.sent) == 259 and len(self.commands)==266
        trace = super().record(bank)
        trace.update(mode='binary', packets=self.sent, acknowledgements=self.acked,
                     nested=self.nested, sampledDepth=self.depth_max)
        return trace


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-trace.json')
    *args, root, archive, target = (Path(x).resolve() for x in sys.argv[1:])
    assert not target.exists()
    validate(root, archive)
    start = solo_route.start
    with patch.object(start, 'synthetic', partial(start.synthetic, with_bed_pid=True)):
        solo_route.simulate(*args, root, 'mesh', target, PINS, 0x3B2EC, Stream)
