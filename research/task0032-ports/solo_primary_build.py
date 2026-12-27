"""Isolated test of the queued XY primary-axis invariant on #2995 only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate


def generate(src,tree,group,advance):
    assert group==1
    original(src,tree,group,advance)
    p=tree/'Repetier/StepExecutor.cpp'
    s=p.read_text()
    for axis in ('X_AXIS','Y_AXIS'):
        call=f'errors.advanceQueued({axis}, move->delta[{axis}], queuedPrimarySteps)'
        assert s.count(call)==1
        # The primary axis always has delta == denominator. Its normalized
        # error is unchanged even on a nominal pulse suppressed by a limit.
        s=s.replace(call,f'(move->primaryAxis=={axis} || {call})')
    p.write_text(s)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('plain','prefix'):
        raise SystemExit('Supply clean #2995 source, arduino-cli, new-dir and plain|prefix')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
