"""Observe the unmodified Solo #2995 application from N14 through M114."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch
from solo_endpoint_pause import Pause, solo_route, PINS, validate


class Watch(Pause):
    def __init__(self, boot, bank, mode, *, ms):
        super().__init__(boot, bank, mode, ms=ms)
        assert self.img.addr('Printer::extrusionOutput') == 0xa35
        assert self.img.addr('Printer::extrusionCompensation') == 0x7da
        self.observed = []
        self.visits = []
        self.before_e = None

    def e_state(self):
        return [self.cy, self.mem[0xa35:0xa46].hex(), self.mem[0x7da:0x7e2].hex(),
                self.mem[0x6e], self.mem[0x47], self.mem[0x22]]

    def send(self):
        if self.idx==2:
            assert self.before_e is None
            self.before_e = self.e_state()
        super().send()

    def write(self, a, v):
        if (0xa35<=a<0xa46 or a in (0x47,0x6e) or
                (a==0x35 and v==2) or 0x7da<=a<0x7e2) and self.before_e is not None:
            self.observed.append((self.cy,self.pc,a,v,int(self.flag(7)),
                                  self.irq[-1][0] if self.irq else 0))
        super().write(a,v)

    def boundary(self, pc):
        act=super().boundary(pc)
        if not act and pc in (0x2eeb0,0x2ee78,0x2edac) and self.before_e is not None:
            self.visits.append((self.cy,pc,self.pair(24),int(self.flag(7)),
                                self.irq[-1][0] if self.irq else 0))
        return act

    def record(self, bank):
        trace = super().record(bank)
        trace['eLog'] = dict(begin=self.before_e,end=self.e_state(),
                             writes=self.observed,entries=self.visits)
        return trace


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=9 or sys.argv[1] not in ('0','200','275','500'):
        raise SystemExit('Supply 0|200|275|500 FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-trace.json')
    *args, root, archive, target = (Path(x).resolve() for x in sys.argv[2:])
    assert not target.exists()
    validate(root, archive)
    start = solo_route.start
    with patch.object(start, 'synthetic', partial(start.synthetic, with_bed_pid=True)):
        solo_route.simulate(*args, root, 'mesh', target, PINS, 0x3B2EC, partial(Watch,ms=int(sys.argv[1])))
