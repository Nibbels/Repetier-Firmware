"""Log the two foreground supply decisions on the four credited Solo routes."""
from functools import partial
from unittest.mock import patch
from solo_wait_run import Wait,trial,group

SITES=(0x21018,0x21844,0x21030,0x2308e,0x23092,0x232b8,0x23108)


class Filter(Wait):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.decisions=[]

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and pc in SITES and self.sent:
            assert not self.irq
            slot=self.pair(2) if pc<0x2308e else 0xc63+self.pair(2)*65
            assert 0<=slot-0xc63<2600 and (slot-0xc63)%65==0
            self.decisions.append((len(self.commands)+7,self.cy,pc,self.mem[0x168f],self.get(0x4a9,4),
                slot,self.get(slot+60,4),self.get(slot+52,2),self.mem[slot],self.mem[slot+2],self.mem[slot+3],
                self.r[16],self.r[14],self.pair(22)+65536*self.pair(24),self.get(self.pair(28)+1,2),
                self.get(0x4c0,4),self.get(0x4c4,2),self.get(0x4c6,2),self.mem[0x4c8],self.mem[0x4c9]))
        return act

    def record(self,bank):
        d=super().record(bank)
        d.update(decisions=self.decisions)
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    assert group.identify(root)=='1a'
    with patch.object(trial,'pauses',(200,275,500),create=True):
        group.run(partial(Filter,ms=0,planner=0x20e7c),args,root,target)
