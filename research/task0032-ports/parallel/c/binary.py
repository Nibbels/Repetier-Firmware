"""X44. Check V1 byte transitions and minimum work to FIFO admission.

Use module parallel.c.binary with the original zips #3000, #1436.
Only the supplied binary records, healthy phase and an available slot.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from joint import wait_activeparse as parser
from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE
from .windows import profile, geometry


def fields(packet):
    """Expected binary fields in a GCode AVR slot, including zero extension."""
    flags = int.from_bytes(packet[:2],'little')
    assert flags & 0x81 == 0x81 and not flags & 0x1000 and flags & 6 in (2,4)
    parts = [(0,packet[:2]+b'\0\0'+packet[2:4]),
             (6 if flags&2 else 8,packet[4:5]+b'\0')]
    offset = 5
    for bit, dest in zip((8,16,32,64,256,1024),range(10,34,4),strict=True):
        if flags & bit:
            parts.append((dest,packet[offset:offset+4]))
            offset += 4
    assert offset+2 == len(packet)
    return {start+i:b for start,s in parts for i,b in enumerate(s)}


class Capture(parser.Byte):
    fifo = ack = None

    def write(self, a, v):
        if a == parser.COUNT:
            assert self.fifo is None and self.pc == 0x102a0
            self.fifo = self.cy
        if a == parser.d.ACK:
            assert self.ack is None and self.pc == 0x36e68 and v == 1
            self.ack = self.cy
        super().write(a, v)


def check(img, packets, phases=range(6)):
    rows = []
    with patch.object(parser,'fields',fields):
        for n,data in packets.items():
            for i in range(len(data)-1):
                cpu = Capture(img)
                cpu.step(n,data,i)
                assert cpu.fifo is None and cpu.ack is None
                rows.append([n,i,cpu.cy])
            for slot in (0,1):
                for count in (0,1):
                    for phase in phases:
                        cpu = Capture(img)
                        cpu.step(n,data,len(data)-1,slot,count,phase)
                        assert cpu.fifo < cpu.ack < cpu.cy
                        rows.append([n,slot,count,phase,cpu.fifo,cpu.ack,cpu.cy])
    return rows


def summarize(rows, packets):
    result = defaultdict(list)
    for r in rows:
        if len(r) == 7:
            n,slot,count,phase,t,u,v = r
            raw = packets[n]
            op = ('M' if raw[0] & 2 else 'G')+str(raw[4])
            result[op+'/'+str(len(raw))].append((t,u,v))
    groups = {k:[len(v),list(map(min,zip(*v))),list(map(max,zip(*v)))]
              for k,v in result.items()}
    last = sum(len(v) for v in result.values())
    return dict(final=last,other=len(rows)-last,groups=groups,
                digest=sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())


def run(archives):
    packets = profile()
    geometry(packets)
    del packets[229]  # The PTY's M400 is ASCII.
    assert sum(map(len,packets.values())) == 3967
    both = []
    for path,pin in zip(archives,(ARDUINO,NATIVE),strict=True):
        assert sha256(path.read_bytes()).hexdigest() == pin
        img = parser.gap.boot.linked.Image(path,'RF2000-X44')
        rows = check(img,packets)
        report = summarize(rows,packets)
        print(path.name,json.dumps(report,sort_keys=True),flush=True)
        assert report['final'] == 217*24 and report['other'] == 3750
        both.append(rows)
    assert both[0] == both[1]
    print('V1 byte transitions PASS conditional=True releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run([Path(x) for x in sys.argv[1:]])
