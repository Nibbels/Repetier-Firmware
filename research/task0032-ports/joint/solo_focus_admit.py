"""Measure admission on the four checked X44 #3000 histories. Use solo_focus_pair inputs.
Omit the reference directory to compare directly against the four pinned SHA-256 values."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_pair as pair


class Grid:
    def __init__(self):
        self.origin=None
        self.last=None
        self.hist={}
        self.maxima={}
        self.wide=[]

    def observe(self,t,pc,choice,n):
        if self.last is None:
            self.origin=t
        else:
            prev,oldpc,oldchoice,_=self.last
            width=t-prev
            assert 0<width<16384
            self.hist[width]=self.hist.get(width,0)+1
            if width>self.maxima.get(oldchoice,(0,))[0]:
                self.maxima[oldchoice]=(width,prev,t,oldpc,pc,oldchoice,choice,n)
            if width+32>=1280:
                self.wide.append((prev,t,oldpc,pc,oldchoice,choice,n))
        self.last=t,pc,choice,n


class Measure(pair.focus.Focused):
    def setup_focus(self,name):
        super().setup_focus(name)
        self.global_irq=Grid()
        self.rx_irq=Grid()
        self.rx_status=0

    def boundary(self,pc):
        t=self.cy
        admit=not self.skip and self.flag(7)
        act=super().boundary(pc)
        if admit:
            assert self.mem[0xc1]&0x90==0x90
            choice=self.pc//4 if act else 0
            assert choice in (0,17,21,22,23,25,26)
            self.global_irq.observe(t,pc,choice,len(self.reads))
            if choice in (0,25,26):
                self.rx_irq.observe(t,pc,choice,len(self.reads))
        return act

    def read(self,a):
        if a in (0xc0,0xc6):
            assert self.irq and self.irq[-1][0]==25 and not self.flag(7)
            assert self.pc==(0x29f80 if a==0xc0 else 0x29f84)
            if a==0xc0:
                self.rx_status+=1
        return super().read(a)

    def write(self,a,v):
        assert a!=0xc0 and (a!=0xc1 or v&0x90==0x90)
        return super().write(a,v)

    def record(self,bank):
        data=super().record(bank)
        report=dict(globalIrq=vars(self.global_irq),rxIrq=vars(self.rx_irq),status=self.rx_status)
        (pair.Branch.out/(self.profile+'.gaps')).write_text(json.dumps(report)+'\n')
        return data


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (8,9):
        raise SystemExit(__doc__)
    with patch.object(pair.focus,'Focused',Measure), patch.object(
            pair.Branch,'batches_to_run',[('steady','pause','aligned','fault')]):
        args=[Path(p).resolve() for p in sys.argv[1:]]
        if len(args)==7:
            args.insert(-1,None)
        pair.run(*args)
