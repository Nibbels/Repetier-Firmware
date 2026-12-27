"""Isolate the rate bonus at 32 or more occupied slots in the reference image."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate
replacements={'half':'        if (queued>=MoveQueue::capacity-8) limit+=limit/16;', 'flat':'', 'hold':''}


def generate(src,tree,group,kind):
    assert group==1
    original(src,tree,group,'plain')
    path=tree/'Repetier/MotionPlanner.cpp'
    s=path.read_text()
    old='        if (queued>=MoveQueue::capacity-8) limit+=limit/8;'
    assert s.count(old)==1
    s=s.replace(old,replacements[kind])
    if kind=='hold':
        # The cap equals the estimate at depth >=32. Keep an existing
        # measurement on equality, otherwise flat clears its own window.
        anchor='supply.rate>=move.stepProfile.vMax'
        assert s.count(anchor)==1
        s=s.replace(anchor,'supply.rate>move.stepProfile.vMax')
    path.write_text(s)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in replacements:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir half|flat|hold')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
