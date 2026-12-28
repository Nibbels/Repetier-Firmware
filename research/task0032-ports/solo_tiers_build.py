"""Generate temporary RF2000-X44 builds for a staged queue allowance."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

from solo_tiers_host import edit

original=base.generate


def generate(src,tree,group,policy):
    assert group==1 and policy in ('tiers','stable','cadence')
    original(src,tree,group,'plain')
    path=tree/'Repetier/MotionPlanner.cpp'
    text=path.read_text()
    path.write_text(edit(text,policy))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir tiers|stable|cadence')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
