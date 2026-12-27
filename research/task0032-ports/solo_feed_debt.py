"""Observe paired E writes on one continuous 256-line short-move run."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch
from solo_e_watch import Watch
from solo_primary_run import IMAGES, group


class Stores(Watch):
    # No absolute code probes from the old reference.
    boundary=group.Pause.boundary

    def __init__(self,*args,ms,case):
        assert case=='wet'
        super().__init__(*args,ms=ms)
        assert self.img.addr('Printer::movementUnlocked_')==0x6cc
        assert self.img.addr('UsbSerial::lossFlags_')==0x629


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8 or sys.argv[1] not in ('0','275'):
        raise SystemExit('Supply 0|275 FW2992 ZIP2992 BOOT OBJDUMP build-dir new-dir')
    *args,root,target=(Path(s).resolve() for s in sys.argv[2:])
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        assert group.identify(root) in ('1a','plain','lead','both','growth','xygrowth')
        group.run(partial(Stores,ms=int(sys.argv[1])),args,root,target)
