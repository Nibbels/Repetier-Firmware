"""Log the exact growing-window branch on two pinned X44 images."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch
from solo_primary_run import IMAGES, Stream, group

CAP={'growth':0x235d0, 'xygrowth':0x106ec}


class Probe(Stream):
    def __init__(self,*args,cap,**kwargs):
        self.cap=cap
        self.windows=[]
        super().__init__(*args,**kwargs)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and pc==self.cap:
            initial=self.mem[0x4c7]
            queued,count=self.r[14],self.r[15]
            rate,limit,fall=self.pair(16),self.pair(18),self.pair(24)
            assert not self.irq and count==self.mem[0x4c9] and queued==initial+count
            assert 14<=queued<32 and rate==int.from_bytes(self.mem[0x4c4:0x4c6],'little')
            assert fall>limit==rate//8
            hit=(self.cy,len(self.commands)+7,initial,count,queued,rate,fall,limit)
            self.windows.append(hit)
            print('CAP',hit,flush=True)
        return act

    def record(self,bank):
        d=super().record(bank)
        d['windows']=self.windows
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8 or sys.argv[1] not in ('0','275'):
        raise SystemExit('Supply 0|275 FW2992 ZIP2992 BOOT OBJDUMP build-dir new-dir')
    *args,root,target=(Path(s).resolve() for s in sys.argv[2:])
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        group.run(partial(Probe,cap=CAP[name],ms=int(sys.argv[1])),args,root,target)
