"""X44 #2995. Account for TX enable, publications and writes at heater grants."""
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_heated as warm,solo_retry

# Extra hold before the first M105 of the buffered contour. CPU clocks at 16 MHz.
HOLDS={'steady':0, 'pause':32000000, 'fault':0, 'aligned':156068019-124379000-31000}


class Focused(warm.Heated):
    def __init__(self,*args,profile):
        super().__init__(*args)
        self.setup_focus(profile)

    def setup_focus(self,profile):
        self.profile=profile
        self.late_retry=[]
        self.txevents=[]
        self.hold=None

    def send(self):
        if self.idx==2:
            assert self.mem[0x66a]==self.mem[0x66b] and not self.mem[0xc1]&32
            assert self.tx_end<self.cy
        super().send()

    def queue(self,earliest):
        if len(self.sent)==58-15:
            assert self.hold is None and self.packets[43][4]==105
            self.hold=max(earliest,self.ready_next)
            earliest=self.hold+HOLDS[self.profile]
        before=len(self.sent)
        super().queue(earliest)
        if self.profile=='fault' and before==91-15:
            n,_,end=self.sent[-1]
            assert n==91 and self.host[-1][0]==end
            self.host[-1]=(end,self.host[-1][1]^1)

    def observe(self,tag,v):
        self.txevents.append([self.cy,self.pc,tag,v,self.mem[0x66a],self.mem[0x66b],
                              self.mem[0xc1],self.mem[0x168f],self.mem[0x6e],len(self.commands)])

    def write(self,a,v):
        if a in (0x66a,0x66b,0xc1,0xc6) and self.idx==3:
            self.observe(a,v)
        if self.idx==3 and self.profile=='fault':
            info=solo_retry.response(self,a,v,91)
            if info is not None:
                assert not self.late_retry
                self.late_retry=info
                return
        super().write(a,v)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and pc in (0xe438,0x2b740) and self.idx==3:
            self.observe(pc,0)
        return act

    def record(self,ee):
        trace=super().record(ee)
        trace.update(focus=self.profile,hold=self.hold,txevents=self.txevents)
        assert bool(self.late_retry)==(self.profile=='fault')
        if self.late_retry:
            trace['retry']=self.late_retry
        return trace


if __name__=='__main__':
    profile=sys.argv[1]
    if profile not in HOLDS:
        raise ValueError('Unknown profile')
    warm.heat.bank.launch(*(Path(a).resolve() for a in sys.argv[2:]),partial(Focused,profile=profile))
