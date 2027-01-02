"""Continue seven credited bursts from reset through N61 and a second heater pass.
Use the seven arguments of reloc_thermal_fan with a fresh output directory.
"""
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import json
import sys
import reloc_seam_inputs as inputs
from reloc_fan_seam import Probe,Print,cc
from reloc_thermal_body import sample
from reloc_thermal_fan import START

STARTS=(146362240,146400000,146449093,146449280,146449453,146449454,146472320)

def selected(path):
    inputs.watch()
    yield from STARTS

class Continue(Probe):
    passed=False
    def __init__(self,*args,out):
        super().__init__(*args,out=out)
        self.samples32=[]
        self.more=[]
    def finish(self):
        assert self.done and not self.passed
        try:
            super().finish()
        except cc.c.pair.Finished:
            assert len(self.retired)==50 and self.retired[-1][0]==self.cy
            for ext in ('','.clock','.pwm'):
                f=self.out/(self.profile+ext)
                f.rename(self.out/(self.profile+'.prefix'+ext))
            self.passed=True
            self.start=0

    def boundary(self,pc):
        if self.passed and len(self.retired)>=52 and len(self.more)>=6 and not self.irq and not self.fifo:
            assert len(self.more)==6 and len(self.samples32)==16
            self.start=int(self.profile)
            self.snapshot_port(self.cy,'end',pc)
            (self.out/(self.profile+'.details')).write_text(json.dumps([self.samples32,self.more])+'\n')
            super().finish()
        action=super().boundary(pc)
        if self.cy>=START and not action and not self.irq:
            if pc in (0x1db26,0x1dbb4,0x2bd14,0x2bd3a):sample(self,pc)
            if pc in (0x2c846,0x2c876,0x35440):
                self.snapshot_port(self.cy,'renew',pc)
                self.more.append(self.marks.pop())
        return action

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Continue),patch.object(inputs,'starts',selected):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
