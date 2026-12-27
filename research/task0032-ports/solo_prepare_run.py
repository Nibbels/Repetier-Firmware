"""One common boot and four complete credited streams on the isolated foreground build."""
from functools import partial
from pathlib import Path
import re
from unittest.mock import patch
import solo_rate_run as trial
from solo_e_watch import Watch
from solo_rate_run import group

IMAGES={'pgd':'7a9d02696a55f50abfe040d712b0446b4497cd450dc7d81c16e3a25cc7baccfd'}
GUARDS=(0x170ee,0x170f2,0x175e4,0x175e8,0x175ec,0x17600,0x17604,0x171f4)

class Prepared(trial.Trace,Watch):
    def __init__(self,*args,**kw):
        self.guards=[]
        super().__init__(*args,**kw)
        assert self.img.addr('PrintLine::queue')==0xc63
        assert self.img.addr('StepExecutor::stepClocks')==0x698
        for pc in (0x170ee,0x175e4):
            assert self.img.code[pc][:3]==(4,'lds',('r24','0x168F')),self.img.code[pc]
            assert self.img.code[pc+4][:3]==(2,'cpi',('r24','0x03'))
    def boundary(self,pc):
        result=super().boundary(pc)
        if not result and pc in GUARDS and self.sent:
            i=self.mem[0x168e]
            a=0xc63+65*i
            self.guards.append((self.cy,len(self.commands)+7,pc,self.mem[0x168f],self.r[24],self.pair(18),
                                self.pair(30),int(self.flag(7)),i,self.mem[a:a+65].hex()))
        return result
    def record(self,bank):
        d=super().record(bank)
        d['guards']=self.guards
        return d

if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,IMAGES):
        assert group.identify(root) in IMAGES
        symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
        assert 'queuedPhase' not in symbols
        with patch.object(trial,'pauses',(200,275,500),create=True),patch.object(Watch,'boundary',group.Pause.boundary):
            group.run(partial(Prepared,ms=0,planner=int(pc,16)),args,root,target)
