"""Continue the seven recorded R0 phases with pending RX at WDR.
Same seven arguments as reloc_reg_phase.py. Prefix files are
identical to the original sweep; .tail files record continued CPU
execution to the first complete RX return without pending RX.
"""
from pathlib import Path
import json
import sys
from unittest.mock import patch
import reloc_reg_phase as phase

PHASES=tuple(range(404,411))

class Tail(phase.Sweep):
    def __init__(self,*args,out):
        super().__init__(*args,out=out)
        self.after=None

    def finish(self):
        try:super().finish()
        except phase.cc.c.pair.Finished:
            p=json.loads((self.out/self.profile).read_text())
            assert self.start-phase.R0 in PHASES and len(p['pending'])==1
            self.after=p
            self.last_rx=len(self.rows[25])
            self.last_read=len(self.reads)
            self.last_received=len(self.received)
            self.watch=self.cy
            self.watch_i=bool(self.flag(7));self.watch_skip=bool(self.skip)

    def boundary(self,pc):
        if self.after is None:
            return super().boundary(pc)
        a,b=self.after['pending'][0]
        assert self.cy<a+1280,(self.start,self.cy,a,pc)
        # Base boundary accounts RETI before the next CPU instruction.
        act=phase.cc.c.Refill.boundary(self,pc)
        if not act and len(self.rows[25])>self.last_rx and not self.fifo and not self.irq:
            rows=self.rows[25][self.last_rx:]
            reads=self.reads[self.last_read:]
            incoming=self.received[self.last_received:]
            assert [[x,z] for x,y,z in reads]==[[a,b]]+list(map(list,incoming))
            assert 1<=len(rows)==len(reads)<=2
            assert rows[0][0]==a and rows[-1][-1]==self.cy
            for (f,u,v),(x,y,z) in zip(rows,reads,strict=True):
                assert f==x and u+33==y and v-u==82 and y-x<1280
            s=self.snap('tail',pc)
            assert not s['loss'] and not s['fifo']
            data=dict(start=self.start,watch=self.watch,watchI=self.watch_i,watchSkip=self.watch_skip,stop=s,rows=rows,
                      reads=reads,incoming=incoming,releaseProof=False)
            (self.out/(self.profile+'.tail')).write_text(json.dumps(data,separators=(',',':'))+'\n')
            raise phase.cc.c.pair.Finished
        return act

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    phase.PHASES=PHASES
    with patch.object(phase.cc,'Probe',Tail):
        phase.cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
