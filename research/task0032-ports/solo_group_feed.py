"""Transfer the 256-G1 Solo stream to the linked 1b control. Offline only."""
from functools import partial
from pathlib import Path
import sys
import solo_group_run as group
from solo_group_long import Long


class Branch:
    """Observe retired decisions on the exact 1b image, excluding interrupt entry."""
    def __init__(self,*args,**kwargs):
        self.decisions=[]
        super().__init__(*args,**kwargs)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and pc in (0x2dc5e,0x2dc62,0x2dc66,0x2dc7e,0x2dc94,0x2dc8a):
            assert self.irq[-1][0]==17
            self.decisions.append((self.cy,pc,self.pair(22)+(self.pair(24)<<16)))
        return act

    def record(self,bank):
        d=super().record(bank)
        d['decisions']=self.decisions
        return d


class Feed(Branch,group.Pause):
    def __init__(self,*args,ms,case):
        assert case=='wet'
        super().__init__(*args,ms=ms)


class Sustained(Branch,Long):
    pass


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8 or sys.argv[1] not in ('0','200','275','500','long'):
        raise SystemExit('Supply 0|200|275|500|long FW2992 ZIP2992 BOOT OBJDUMP 1b-build-dir new-dir')
    *args,root,target=(Path(s).resolve() for s in sys.argv[2:])
    assert group.identify(root)=='1b'
    trial=Sustained if sys.argv[1]=='long' else partial(Feed,ms=int(sys.argv[1]))
    group.run(trial,args,root,target)
