"""Isolate queue decision reuse on level without advancing the compare."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_dispatch_build as dispatch
from solo_settled_z_build import generate as baseline

KINDS={'levelreuse':'branch','levelinline':'directcheck'}


def generate(src,tree,group,kind):
    def level(src,tree,group,source):
        assert group==1 and source=='ahead'
        baseline(src,tree,group,'level')
    with patch.object(dispatch.z,'generate',level):
        dispatch.generate(src,tree,group,KINDS[kind])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in KINDS:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli fresh-dir and trial name')
    with patch.object(dispatch.base,'generate',generate):
        dispatch.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
