"""Log the unmodified #2995 Solo Advance arguments at the linked call sites."""
from functools import partial
from pathlib import Path
import re
from unittest.mock import patch
from solo_e_watch import Watch
import solo_rate_run as trial
from solo_rate_run import group


class Gain(trial.Trace,Watch):
    def __init__(self,*args,**kw):
        self.arguments=[]
        super().__init__(*args,**kw)
        assert self.img.addr('PrintLine::queue')==0xc63
        assert self.img.addr('StepExecutor::stepClocks')==0x698

    def boundary(self,pc):
        result=super().boundary(pc)
        if not result and self.before_e is not None:
            if pc==0x312a8:
                a=self.pair(24)
                self.arguments.append((self.cy,pc,self.pair(22),a,self.get(a+58,2),
                                       self.mem[0x698:0x6ae].hex(),self.mem[a+48:a+65].hex(),
                                       self.irq[-1][0] if self.irq else 0))
            elif pc in (0x312e6,0x31314,0x2ee78):
                self.arguments.append((self.cy,pc,self.pair(24),self.pair(22),
                                       self.get(0xa37,2),self.get(0xa35,2),
                                       int(self.flag(7)),self.irq[-1][0] if self.irq else 0))
        return result

    def record(self,bank):
        d=super().record(bank)
        d['arguments']=self.arguments
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    assert group.identify(root)=='1a'
    symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
    pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
    with patch.object(trial,'pauses',(200,275,500),create=True),patch.object(Watch,'boundary',group.Pause.boundary):
        group.run(partial(Gain,ms=0,planner=int(pc,16)),args,root,target)
