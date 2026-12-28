"""Isolate the dispatch change on the original #2995 Solo control."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_dispatch_build as dispatch
from solo_cruise_build import original

KINDS={'reuse':'branch','reuseinline':'directcheck'}


def generate(src,tree,group,kind):
    def plain(src,tree,group,source):
        assert group==1 and source=='ahead'
        original(src,tree,1,'plain')
    with patch.object(dispatch.z,'generate',plain):
        dispatch.generate(src,tree,group,KINDS[kind])
    files=tree/'Repetier'
    changed={p.name for p in files.iterdir() if p.is_file() and p.read_bytes()!=(src/'Repetier'/p.name).read_bytes()}
    assert changed==({'HAL.cpp'} if kind=='reuse' else {'HAL.cpp','PrintJob.h'})


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in KINDS:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli fresh-dir and trial name')
    with patch.object(dispatch.base,'generate',generate):
        dispatch.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
