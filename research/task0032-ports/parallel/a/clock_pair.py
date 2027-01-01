"""Linked X44 clock reads around Timer0, micros and millis rollovers.

Usage: python3 -B clock_pair.py 3000.zip 1436.zip
CPU cycles start at function entry. Assumes no interrupt during this visit,
a running Timer0 /64 and at most one overflow awaiting service at sampling.
"""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from solo_pair_audit_scan import image, linked, raw
from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE, BUILD, IMAGES

MASK, PERIOD = (1 << 32)-1, 16384
MS, FRACTION, COUNTER, FLAGS = 0x4a9, 0x4a8, 0x46, 0x35


class Probe(linked.CPU):
    def __init__(self, img, wraps, phase, saved):
        super().__init__(img)
        self.sreg, self.phase, self.io = saved, phase, []
        ms, us = divmod(wraps*1024, 1000)
        self.put(MS, ms, 4)
        self.put(FRACTION, us//8)

    def read(self, address):
        if address in (COUNTER, FLAGS):
            self.io.append((address, self.cy))
            clocks = self.phase+self.cy
            if address == COUNTER:
                return clocks//64 % 256
            return 6 | int(clocks >= PERIOD)  # unrelated OCF0A/B set
        if address != 0x5f:
            assert FRACTION <= address <= MS+3
        assert address == 0x5f or not self.flag(7)
        return super().read(address)


def sample(img, wraps, phase, saved=128, lost=False):
    c = Probe(img, wraps, phase, saved)
    result = c.run(img.symbols['micros'])
    pending = phase+14 >= PERIOD
    when = phase+(20 if pending else 13)
    assert c.io == [(COUNTER,13),(FLAGS,14)]+[(COUNTER,20)]*pending
    assert (c.cy, c.maxirq) == (101 if pending else 96, (21 if pending else 17) if saved else 0)
    assert c.flag(7)*128 == saved and c.r[1] == 0
    assert (when >= 2*PERIOD) == lost
    assert result == (wraps*1024 + 4*(when//64) - 1024*lost) & MASK
    return result


def overflow(img, wraps):
    c = Probe(img, wraps, 0, 0x5a)
    c.r[:] = range(32)  # even a transient nonzero r1 must survive
    previous = bytes(c.r)
    old = c.get(FRACTION)
    c.run(img.symbols['__vector_23'])
    ms, us = divmod((wraps+1)*1024, 1000)
    assert (c.get(MS,4), c.get(FRACTION)) == (ms & MASK, us//8)
    assert c.cy == 72+5*(old >= 122) and c.r == previous and c.sreg == 0xda
    for saved in (0,128):
        m = Probe(img, wraps+1, 0, saved)
        assert m.run(img.symbols['millis']) == ms & MASK
        assert m.sreg == saved and (m.cy,m.maxirq) == (16,9 if saved else 0)


def controls(img):
    for pc, replacement, fn, args in (
            (0xa6cc,'0x7C',overflow,(82,)),  # 82 * 3 mod 125 = 121
            (0xa704,'0x01',overflow,(124,)),
            (0x8b64,'0x04A9',overflow,(0,)),
            (0x8abc,'0x15',sample,(0,PERIOD-14)),
            (0x8ab8,'0x03',sample,(0,PERIOD-14)),
            (0x8adc,'0xE7',sample,(1,0))):
        fn(img,*args)
        size, op, operands, note = img.code[pc]
        bad = (size,op,operands[:-1]+(replacement,),note)
        with patch.dict(img.code,{pc:bad}):
            try:
                fn(img,*args)
            except AssertionError:
                continue
        raise AssertionError(('accepted changed operand',hex(pc)))


def sweep(img):
    controls(img)
    # Each window traverses all 125 residues. Include both 32-bit rollovers.
    for begin in (0, (1<<22)-63, 4194304000-63):
        for wraps in range(begin, begin+125):
            overflow(img,wraps)
            for phase in (0,PERIOD-14,2*PERIOD-64):
                sample(img,wraps,phase,0)
    # Sweep every phase at entry until a second wrap would become visible
    # at or before the re-read. This tests arithmetic, not reachability.
    for phase in range(2*PERIOD-20):
        sample(img, phase%125, phase)
    # If two wraps coalesce before the second TCNT read, one is lost.
    assert sample(img,0,2*PERIOD-17,lost=True) == 1024
    print('CLOCK', 2*PERIOD-20, 'phases, 375 OVF, 750 millis, 1125 masked micros, 6 mutations')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    with patch.object(raw, 'REV', BUILD):
        for path, digest, member in zip(sys.argv[1:], (ARDUINO,NATIVE), IMAGES, strict=True):
            sweep(image(Path(path), (digest,member['ELF'],member['PINS']['build/Repetier.ino.hex'])))
    print('X44 #3000/#1436 clock pair passed, responseProof=False releaseProof=False')
