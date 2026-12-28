"""X44 #2997 or #1433, delay each binary byte as far as the RX selections allow.

Same arguments as solo_build_print.py followed by the corresponding original
trace directory. The output directory must be new. All timings in CPU clocks.
"""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import solo_build_print as build

GUARDS = (0x170ee,0x170f2,0x175e4,0x175e8,0x175ec,0x17600,0x17604,0x171f4)
MS = (0,200,275,500)


def latest(d):
    suffix = []
    for t,s,e in reversed(d['rows']['25'][68:]):
        to = min(s,suffix[-1]-640) if suffix else s
        assert t <= to <= s and e == s+82
        suffix.append(to)
    assert len(suffix) == 5666
    return tuple(reversed(suffix))


class Delayed(build.Arrivals):
    def __init__(self, *args, schedules, **kwargs):
        super().__init__(*args,**kwargs)
        self.schedules = schedules
        self.guards = []
        self.wire = []

    def boundary(self, pc):
        act = super().boundary(pc)
        if not act and pc in GUARDS and 237 <= len(self.commands)+7 <= 240:
            self.guards.append((self.cy,len(self.commands)+7,pc,self.mem[0x168f],
                                self.r[24],self.pair(18),self.pair(30),int(self.flag(7))))
        return act

    def queue(self, earliest):
        # Keep the scheduler's nominal releases to anchor N238, then
        # delay physical byte completions. Never send earlier than an ACK
        # allows, never overlap frames, and never increase the credit.
        super().queue(earliest)
        data = self.packets[len(self.sent)-1]
        k = len(self.wire)
        for j in range(len(data)):
            i = j-len(data)
            t,b = self.host[i]
            late = self.schedules[self.ms][k+j]
            assert t <= late and (not self.wire or late >= self.wire[-1]+640)
            self.wire.append(late)
            self.host[i] = (late,b)

    def record(self, bank):
        assert tuple(self.wire) == self.schedules[self.ms]
        assert [x for x,b in self.received[68:]] == self.wire
        with (self.folder/f'delay{self.ms}.json').open('x') as out:
            json.dump(dict(guards=self.guards,wire=self.wire),out)
        return super().record(bank)


def run(name, *args):
    *paths, reference = args
    schedules = {ms:latest(json.loads((reference/f'stop{ms}.json').read_bytes())) for ms in MS}
    assert len({row[:223*22] for row in schedules.values()}) == 1
    with patch.object(build, 'Arrivals', partial(Delayed,schedules=schedules)):
        build.main(name,*paths)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 11:
        raise SystemExit(__doc__)
    run(sys.argv[1], *(Path(x).resolve() for x in sys.argv[2:]))
