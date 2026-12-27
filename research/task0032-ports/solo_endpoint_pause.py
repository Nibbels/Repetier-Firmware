"""One fixed pause before V2 packet N238 during the continuous boot-to-XYZ/E run."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch
from solo_endpoint_binary import Stream, solo_route, PINS, validate


class Pause(Stream):
    def __init__(self, boot, bank, mode, *, ms):
        super().__init__(boot, bank, mode)
        assert self.img.addr('PrintLine::queue')+0xa2c == 0x168f
        self.ms = ms
        self.depths = []
        self.pause_origin = None

    def queue(self, earliest):
        if len(self.sent) == 238-15:
            assert self.pause_origin is None
            self.pause_origin = max(self.ready_next, earliest)
            earliest = self.pause_origin + 16000*self.ms
            print('PAUSE', self.pause_origin, self.ms, flush=True)
        super().queue(earliest)

    def write(self, a, v):
        if a==0x168f and self.sent and self.mem[a]!=v:
            self.depths.append((self.cy,self.mem[a],v,self.pc))
        super().write(a,v)

    def record(self, bank):
        trace = super().record(bank)
        trace.update(depths=self.depths,before=self.pause_origin,ms=self.ms)
        return trace


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=9 or sys.argv[1] not in ('0','200','275','500'):
        raise SystemExit('Supply 0|200|275|500 FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-trace.json')
    *args, root, archive, target = (Path(x).resolve() for x in sys.argv[2:])
    assert not target.exists()
    validate(root, archive)
    start = solo_route.start
    with patch.object(start, 'synthetic', partial(start.synthetic, with_bed_pid=True)):
        solo_route.simulate(*args, root, 'mesh', target, PINS, 0x3B2EC, partial(Pause,ms=int(sys.argv[1])))
