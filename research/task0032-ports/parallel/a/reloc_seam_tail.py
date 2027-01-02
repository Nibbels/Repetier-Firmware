"""Reexecute from reset through the two successors of each open N59.
Same seven inputs as reloc_fan_seam.py, new output directories.
"""
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import json
import sys
import reloc_seam_inputs as inputs
from reloc_fan_seam import Probe,Print,cc

STARTS=(145916206,146012206,146019566,146026206,146036205,146036206,146036207,146042606)

def selected(path):
    inputs.watch()
    yield from STARTS

class Extend(Probe):
    cut_count=0
    def write(self,a,v):
        if self.cut_count:
            base=cc.RAM[0xa35]
            if base<=a<base+17 or a in (0x22,0x47,0x6e):
                self.changes.append([self.cy,a,self.mem[a],v,self.pc,self.irq[-1][0] if self.irq else 0])
        super().write(a,v)

    def finish(self):
        # C stops at the instruction boundary immediately after retirement.
        # Save its exact result, then let that same boundary execute as usual.
        assert not self.cut_count
        try:
            super().finish()
        except cc.c.pair.Finished:
            assert self.retired[-1][6] in (-1,-2) and self.retired[-1][0]==self.cy
            for ext in ('','.clock','.pwm'):
                f=self.out/(self.profile+ext)
                f.rename(self.out/(self.profile+'.prefix'+ext))
            self.cut_count=len(self.retired)
            self.changes=[]
            self.start=0

    def boundary(self,pc):
        if self.cut_count and len(self.retired)>=self.cut_count+2 and not self.irq:
            assert len(self.retired)==self.cut_count+2
            self.start=int(self.profile)
            self.snapshot_port(self.cy,'end',pc)
            (self.out/(self.profile+'.io')).write_text(json.dumps([cc.RAM[0xa35],self.changes])+'\n')
            super().finish()
        return super().boundary(pc)

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Extend),patch.object(inputs,'starts',selected):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
