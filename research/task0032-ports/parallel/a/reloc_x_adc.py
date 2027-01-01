"""X44 V1 steady. Keep credit history through ok 192, delay N197."""
from pathlib import Path
import sys
from unittest.mock import patch
from parallel.c import current_capture as cc
from joint import solo_window as window

PORT=cc.Probe.snapshot_port

class Trial(window.focus.Focused):
    def __init__(self,*args,out):
        super().__init__(*args,profile='steady')
        self.out=out
        self.stage=None
        self.marks=[]
    def port(self,pc):
        PORT(self,self.cy,'point',pc)
        return self.marks.pop()
    def queue(self,earliest):
        if len(self.sent)==182:
            print('credit',self.cy,earliest,self.acked[-1],len(self.host),flush=True)
            assert self.acked[-1]==(192,182876485) and earliest==182877125 and not self.host
            earliest=183450000
        super().queue(earliest)
    def boundary(self,pc):
        if self.cy<183000000:
            return super().boundary(pc)
        if self.stage is None:
            if pc!=0x3516a:
                return super().boundary(pc)
            from reloc_x_adc_body import sweep
            sweep(self,pc)
            raise cc.c.pair.Finished
        act=super().boundary(pc)
        if not act:
            self.track(self,pc)
        return act

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    with patch.object(cc,'Probe',Trial):
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
