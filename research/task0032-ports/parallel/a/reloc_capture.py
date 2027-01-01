"""Like grant_open.py, with verified PC and SRAM observers for changed images."""
from contextlib import ExitStack
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import grant_open
import reloc_ram
import reloc_sites


def run(args):
    capture=grant_open.capture
    objdump,app=Path(args[3]).resolve(), Path(args[5]).resolve()
    img,_,_,_=capture.load_image(app,objdump)
    with ExitStack() as stack:
        stack.enter_context(reloc_ram.observe(img))
        for key,value in (
                ('preflight',partial(reloc_sites.preflight,pilot=app.is_dir())),
                ('layout',reloc_sites.layout),('sites',reloc_sites.sites),
                ('aliases',lambda ref,img:img)):
            stack.enter_context(patch.object(capture,key,value))
        stack.enter_context(patch.object(capture.route.base,'observers',reloc_sites.startup))
        del img
        grant_open.run(args)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<9:
        raise SystemExit(__doc__)
    run(sys.argv[1:])
