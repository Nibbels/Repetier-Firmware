"""X44 #2997/#1433 extra timer observations at nested TX and E rearming.

Use the same nine arguments as solo_build_print.py with a fresh folder.
Each execution preserves the nine existing trace outputs.
"""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import solo_build_print as pair
import solo_tx_arrivals as arrivals


class Timers(pair.Arrivals):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.writes_a = []
        self.tops = []
        self.states_tx = []

    def write(self,a,v):
        # The linked interpreter increments PC before the write.
        if self.t0 is not None and (a in (0x47,0x6e) or a == 0x35 and v == 2):
            self.writes_a.append((self.cy,self.pc,a,v,self.irq[-1][0] if self.irq else 0,
                                  self.mem[0x6e],self.t0.counter_at(self.cy-self.zero),
                                  self.t0.ocr[0],self.zero+self.t0.due(2),
                                  self.mem[0xa35:0xa46].hex()))
        if a == 0x88:
            self.tops.append((self.cy,self.pc,self.t1epoch,self.mem[0x89]*256+v))
        super().write(a,v)

    def boundary(self,pc):
        act = super().boundary(pc)
        if act:
            self.observe_tx()
        return act

    def observe_tx(self):
        if self.pc == 26*4 and len(self.irq) == 2:
            t = self.cy-5
            if self.states_tx and self.states_tx[-1][0] == t:
                return
            assert len(self.states_tx)+1 == len(self.nested)
            # counter_at and due are read-only. Do not advance the timers.
            self.states_tx.append((t,self.t0.counter_at(t-self.zero),self.t0.ocr[0],
                                   self.zero+self.t0.due(2),self.t1epoch,self.t,
                                   self.get(0x88,2),self.sticky,
                                   self.t3.counter_at(t-self.epochs[3]),self.epochs[3]+self.t3.due(1),
                                   self.get(0x46a,4),self.get(0x46e,4),self.mem[0x168f],
                                   self.get(0x4ff,4),self.mem[0xa35:0xa46].hex(),
                                   len(self.writes_a),len(self.tops)))

    def record(self,bank):
        trace = super().record(bank)
        assert len(self.states_tx) == len(self.nested)
        assert [r[0] for r in self.states_tx] == [r[0] for r in self.nested]
        data = dict(tx=self.states_tx,edits=self.writes_a,tops=self.tops,phase=self.phase,
                    flags=self.t0.events[2],clears=self.t0.clears,lease=self.t3.clears)
        with (self.folder/f'timers{self.ms}.json').open('x') as out:
            json.dump(data,out,separators=(',',':'))
            out.write('\n')
        return trace


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 10:
        raise SystemExit(__doc__)
    original = arrivals.snapshot
    def before_split(obj):
        # The split can be made from inside the TX selection itself.
        obj.observe_tx()
        return original(obj)
    with patch.object(pair,'Arrivals',Timers),patch.object(arrivals,'snapshot',before_split):
        pair.main(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
