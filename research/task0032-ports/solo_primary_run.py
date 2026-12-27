"""Measure primary-axis normalization and feed on local images. No printer connection."""
from functools import partial
from pathlib import Path
from unittest.mock import patch
import sys
import solo_group_run as group
from solo_group_long import Long
import solo_group_prefix as cfg

IMAGES={
    'xygrowth': ('d79e739f07f04e3d1e2a88ba9a2d29246c9abdd5255be6faadf146362a1a3a7d', 247372, 'c423db8af23b6f5b52491c0632ef15c58aa06627625e7194272f49620fa82145'),
    'growth': ('c1ae3742aa436220cbc859ade4328fad98068113ca00b217cc3d0cee00ece83e', 247352, '1d1f202b4935780b9d24c4ddaf25d1c9a4eb1c1f878c1d0dfb14b42e999e4c10'),
    'lead': ('784c0e224ceb8007d647e5db3da7db3be7fc1ca0bda7e56073fdd2098c7fa5b4', 247322, '910a298e44516afbb13b6fff0a894dcaaaf32e73b3c3c596c7d0b26994cfdef9'),
    'both': ('8532e9ca6b224b625905f6c3938b741cc74766ffb5f59ba0161cd6647dc010aa', 247342, '43db939a1803e394ab68c34b61c44c6dbc7fcd0153b05f1a9ac562c4b62d6ccf'),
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
