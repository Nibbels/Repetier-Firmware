"""Observe command publication, actual queue reads and recordSupply on #2995 Solo."""
from functools import partial
from unittest.mock import patch
import solo_rate_run as trial
from solo_rate_run import group

# Foreground PCs of #2995. SITES are sampled before the instruction.
# As in the original depth trace, write() records the PC after the store.
SITES=(0x344ae,0x22212,0x22216,0x2221e,0x22228,0x344b2,0x2308e,0x230dc,0x232b4,0x232b8,0x23108)


class Wait(trial.Trace):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.admissions=[]
        self.samples=[]

    def write(self,a,v):
        if a==0x16ec and self.sent:
            self.admissions.append((self.cy,self.pc,self.mem[a],v,self.mem[0x168f]))
        super().write(a,v)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and pc in SITES and self.sent:
            assert not self.irq
            self.samples.append((len(self.commands)+7,self.cy,pc,self.mem[0x168f],self.get(0x4a9,4),
                                 self.r[24],self.r[14],self.pair(22)+65536*self.pair(24),*self.supply()))
        return act

    def record(self,bank):
        d=super().record(bank)
        d.update(admissions=self.admissions,samples=self.samples)
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    assert group.identify(root)=='1a'
    with patch.object(trial,'pauses',(200,275,500),create=True):
        group.run(partial(Wait,ms=0,planner=0x20e7c),args,root,target)
