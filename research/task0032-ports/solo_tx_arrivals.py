"""Observe Timer1 and nested TX at the four Solo N238 input delays.

Same inputs as solo_endpoint_pause.py without the delay. Last argument
is a fresh output directory. Simulation only. Use with assertions.
"""
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

from joint_rx import snapshot
from solo_endpoint_pause import Pause, solo_route, PINS, validate


class Arrivals(Pause):
    split = False

    def __init__(self, *args, folder, **kwargs):
        super().__init__(*args, **kwargs)
        self.folder = folder
        self.entries = []
        self.visits = []
        self.programmed = []
        self.syncs = []

    def boundary(self, pc):
        act = super().boundary(pc)
        if act:
            if self.pc == 17*4:
                assert len(self.irq) == 1
                self.entries.append((self.cy-5, pc, self.get(0x4ff, 4), self.mem[0x168f],
                                     self.get(0x168b, 2), self.mem[0x629], len(self.reads)))
            elif self.pc == 26*4 and len(self.irq) == 2:
                self.visits.append((self.cy-5, len(self.entries)-1, len(self.reads),
                                    self.mem[0x629], self.mem[0x6e], self.mem[0x6f]))
            if not self.split and len(self.sent) == 222:
                # The prefix is unchanged up to this same dispatch. All
                # observer lists above are append-only and have immutable rows.
                self.split = True
                for ms in (200, 275, 500):
                    other = snapshot(self)
                    other.ms = ms
                    assert other.pause_origin is None
                    try:
                        other.run(other.pc, 30000000)
                    except solo_route.cold_boot.Done:
                        other.record(other.ee)
                    else:
                        raise AssertionError("unfinished suffix")
        elif pc in (0xe83c, 0xe8fa):
            assert self.irq[-1][0] == 17
            self.programmed.append((len(self.entries)-1, self.cy, pc, self.cy-self.t1epoch,
                                    int.from_bytes(self.r[12:16], "little"),
                                    int.from_bytes(self.r[18:20], "little"),
                                    self.get(0x46a, 4), self.get(0x46e, 4)))
        elif pc == 0xd13e:
            self.syncs.append((self.cy, self.irq[-1][0] if self.irq else 0))
        return act

    def record(self, bank):
        trace = super().record(bank)
        assert len(self.entries) == len(self.rows[17]) and len(self.visits) == len(self.nested)
        folder = self.folder
        def put(name, data):
            with (folder / (name+str(self.ms)+".json")).open("x") as f:
                json.dump(data, f, separators=(",", ":"))
                f.write("\n")
        put("stop", trace)
        put("arrivals", dict(entries=self.entries, visits=self.visits,
                             programmed=self.programmed, syncs=self.syncs))
        print("TX_ARRIVALS", self.ms, len(self.entries), len(self.visits), len(self.programmed),
              len(self.syncs), flush=True)
        return trace


def run(source, reference, loader, objdump, root, archive, folder):
    validate(root, archive)
    folder.mkdir()
    start = solo_route.start
    with patch.object(start, "synthetic", partial(start.synthetic, with_bed_pid=True)):
        solo_route.simulate(source, reference, loader, objdump, root, "mesh", folder/"replay.json",
                            PINS, 0x3B2EC, partial(Arrivals, ms=0, folder=folder))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
