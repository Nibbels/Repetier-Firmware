"""Combine cached lead with E admission and optional X scheduling. Local only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_due_build as due
from solo_advance_cache import transform
import solo_pair_build as pair


def generate(src,tree,group,kind):
    assert group==1 and kind in ('steady','sooner')
    if kind=='steady':
        due.generate(src,tree,1,'stack')
    else:
        pair.generate(src,tree,1,'early')
        p=tree/'Repetier/StepExecutor.cpp'
        p.write_text(due.edit(p.read_text()))
    transform(tree)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('steady','sooner'):
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir steady|sooner')
    with patch.object(due.phase.base,'generate',generate):
        due.phase.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
