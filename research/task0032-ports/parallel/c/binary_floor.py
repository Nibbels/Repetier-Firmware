"""Linked healthy response floors conditional on the V1 entry states in binary.py.

Arguments: #3000.zip #1436.zip. Optionally add the refill traces.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import binary
from .windows import FRAME, profile

RX_BUFFER, HEAD, TAIL = 0x526, 0x626, 0x627
RX_CYCLES = 82


class Healthy(binary.parser.gap.boot.linked.CPU):
    def read(self, addr):
        if addr == 0xc6:
            # linked_motion calls read() one tick before LDS ends.
            assert self.pc == 0x29f84 and self.cy+1 == 33
        return super().read(addr)

    def write(self, addr, value):
        if addr == HEAD:
            assert self.pc == 0x29fd0 and self.cy == 55
        return super().write(addr,value)


def receiver(img):
    for head in range(256):
        for used in (0,254,255):
            rx = Healthy(img)
            rx.put(0xc0,0x80)
            rx.put(0xc6,head^0x55)
            rx.put(HEAD,head)
            rx.put(TAIL,head-used)
            rx.cy = 5
            rx.run(25*4)
            assert rx.flag(7) and rx.get(TAIL) == (head-used)%256
            if used == 255:
                assert rx.get(HEAD) == head and rx.get(0x629) == 1
            else:
                assert rx.cy == RX_CYCLES and rx.get(0x629) == 0
                assert rx.get(HEAD) == (head+1)%256 and rx.get(RX_BUFFER+head) == head^0x55


def minimums(rows,packets):
    result = {}
    wire = 0
    for n,p in packets.items():
        wire += len(p)*FRAME
        times = [r[4:] for r in rows if r[0] == n and len(r) == 7]
        assert len(times) == 24
        fifo = wire + RX_CYCLES + min(x[0] for x in times)
        stage = wire + RX_CYCLES + min(x[1] for x in times)
        lf = stage + len(f'ok {n}\r\n')*FRAME
        result[n] = (wire,fifo,stage,lf)
    expected = {58:(4480,5474,5536,10016),59:(16640,17791,17853,22333)}
    assert result == expected
    return result


def compare(d, bounds):
    from . import transport
    first = transport.warm.common(d)
    lines,_,_ = transport.output(d,first)
    published = {int(title[3:]):pub for title,pub,*_ in lines if title.startswith('ok ')}
    start = d['packets'][43][1]
    assert d['focus']==str(start)
    fifo = [t for t,addr,old,new,*_ in d['storage'] if addr==0x16ec and new > old]
    assert len(fifo)==218
    for n,(wire,admit,stage,lf) in bounds.items():
        i = n-15
        assert d['packets'][i][2] == start+wire
        assert fifo[i] >= start+admit
        # The intent itself isn't probed. Check both later events independently.
        assert start+stage <= published[n] < d['commands'][7+i]
        assert d['acks'][i][1] >= start+lf
    for (end,at,_), (due,service,reti) in zip(d['reads'],d['rows']['25'],strict=True):
        assert end == due <= service == at-33 and reti == service+RX_CYCLES


def run(archives,traces):
    packets = {n:p for n,p in profile().items() if n in (58,59)}
    results = []
    for path,pin in zip(archives,(binary.ARDUINO,binary.NATIVE),strict=True):
        assert sha256(path.read_bytes()).hexdigest() == pin
        img = binary.parser.gap.boot.linked.Image(path,'RF2000-X44')
        receiver(img)
        results.append(minimums(binary.check(img,packets),packets))
    assert results[0] == results[1]
    for path in traces:
        compare(json.loads(path.read_bytes()),results[0])
    print('V1 healthy floors',results[0],'traces',len(traces),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit(__doc__)
    run([Path(x) for x in sys.argv[1:3]],[Path(x) for x in sys.argv[3:]])
