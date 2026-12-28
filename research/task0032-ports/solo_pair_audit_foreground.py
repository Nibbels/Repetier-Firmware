"""Count actual foreground executions and Timer1 admission sites in four runs.

Pass origins JSON, then solo_build_print.py arguments. Run each build in
a fresh process. Nothing about the input paths is changed by the observer.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import solo_build_print as pair


class Foreground(pair.Arrivals):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.counts = Counter()
        assert self.tag not in SITES

    def boundary(self,pc):
        if pc not in SITES:
            return super().boundary(pc)
        # Match the service completion at the start of Trial.boundary.
        irq = len(self.irq)>1 or bool(self.irq) and len(self.return_stack)!=self.irq[-1][1]
        can = bool(not irq and not self.skip and self.flag(7) and self.mem[0x6f]&2)
        selected = can and (self.sticky or self.cy>=self.t)
        phase = 0 if len(self.commands)<8 else 1 if len(self.commands)<=264 else 2
        key = (pc,phase,irq,can,bool(self.mem[0x168f]),bool(self.mem[0xc1]&32))
        # Count before the split. A preempted instruction will be revisited
        # on RETI. Keep actual executions separate from such admissions.
        if can:
            self.counts[key+('open',)] += 1
        if selected:
            self.counts[key+('timer1',)] += 1
        act = super().boundary(pc)
        assert selected == bool(act and self.pc==17*4)
        if not act:
            self.counts[key+('execute',)] += 1
        return act

    def record(self,bank):
        data = super().record(bank)
        visits = Counter(pc for t,pc,*_ in self.entries if pc in SITES)
        checked = Counter()
        for (pc,phase,irq,can,queued,udrie,kind),n in self.counts.items():
            if kind == 'timer1':
                checked[pc] += n
                assert not irq and can
        assert visits == checked
        with (self.folder/f'foreground{self.ms}.json').open('x') as out:
            json.dump(sorted(self.counts.items()),out,separators=(',',':'))
            out.write('\n')
        print('FOREGROUND',self.ms,len(self.counts),sum(visits.values()),flush=True)
        return data


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 11:
        raise SystemExit(__doc__)
    data = Path(sys.argv[1]).read_bytes()
    assert sha256(data).hexdigest() == 'ed89571d3f9a2e01b458abd11086ac0844d30cf49a32e145675ffb8564a201b7'
    SITES = {p for _,p in json.loads(data)['pairs']['84']['initial']}
    assert len(SITES) == 133
    with patch.object(pair,'Arrivals',Foreground):
        pair.main(sys.argv[2],*(Path(x).resolve() for x in sys.argv[3:]))
