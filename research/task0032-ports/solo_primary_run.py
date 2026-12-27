"""Measure primary-axis normalization on two local images. No printer connection."""
from functools import partial
from pathlib import Path
from unittest.mock import patch
import sys
import solo_group_run as group
from solo_group_long import Long
import solo_group_prefix as cfg

IMAGES={
    'plain': ('5be4fd0f44a7dfb56e2cbce5d65ea1b1df6fed086b837ce1e7eb9a7c24f80e1d', 247336, '1ed08d8f0a6b1b65e25dfd2f1cfa179b8652642f69feeccfc9b54793beb2d68a'),
    'prefix': ('5936591a86cb49f212414f5df84e475f4b5a769d832625adfe965707dcaffb01', 247400, 'cb0db698f11b061321e966ae8df6a80f45bee95bb6ae708c9a651c9c8a5979e4'),
}


class Stream(group.Pause):
    def __init__(self,*args,ms,case):
        assert case=='wet'
        super().__init__(*args,ms=ms)
        assert self.img.addr('Printer::movementUnlocked_')==0x6cc
        assert self.img.addr('UsbSerial::lossFlags_')==0x629


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8 or sys.argv[1] not in ('graph','ramp','long','0','200','275','500'):
        raise SystemExit('Supply graph|ramp|long|0|200|275|500 FW2992 ZIP2992 BOOT OBJDUMP build-dir new-dir')
    *args,root,target=(Path(s).resolve() for s in sys.argv[2:])
    with patch.dict(group.HEX,{name:t[0] for name,t in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        if sys.argv[1]=='graph':
            with patch.dict(cfg.TEXT,{1:IMAGES[name][1:]}):
                graph=cfg.inspect(cfg.read(args[-1],root,1),1)
            print(name,graph,'releaseProof=False',flush=True)
            assert name!='prefix' or min(graph['outer'].values())>=320
            cfg.inventory(root)
        elif sys.argv[1].isdigit():
            group.run(partial(Stream,ms=int(sys.argv[1])),args,root,target)
        else:
            group.run(Long if sys.argv[1]=='long' else group.Group,args,root,target)
