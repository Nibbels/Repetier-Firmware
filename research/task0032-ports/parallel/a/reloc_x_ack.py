"""X44 V1 ack prefix, vary only the request time for N138."""
import sys
from pathlib import Path
from unittest.mock import patch
from parallel.c import current_capture as cc
from joint import solo_window as window

R=172094637
LF=172096174
PORT=cc.Probe.snapshot_port

class Ack(window.Trial):
    def __init__(self,*args,out):
        super().__init__(*args,name='ack')
        self.out=out
        self.stage=None
        self.marks=[]

    def queue(self,earliest):
        if self.stage is not None and 14+len(self.acked)==133:
            assert earliest==LF+640 and not self.host
            earliest=LF+self.stage
        super().queue(earliest)

    def port(self,pc):
        PORT(self,self.cy,'point',pc)
        return self.marks.pop()

    def boundary(self,pc):
        if self.cy<R:
            return super().boundary(pc)
        if self.stage is None:
            from reloc_x_body import sweep
            sweep(self,pc)
            raise cc.c.pair.Finished
        act=super().boundary(pc)
        if not act:
            self.track(self,pc)
        return act

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    with patch.object(cc,'Probe',Ack):
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
