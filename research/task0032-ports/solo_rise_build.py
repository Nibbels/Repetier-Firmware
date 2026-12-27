"""Keep the last free slot from suppressing small positive supply updates."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate

ANCHOR='            uint16_t rise=(sample-rate)/8;'
CHANGE=ANCHOR+"""
            // At the last free slot the queue can pace the producer at
            // our own ceiling. Below 64 steps/s even the full 1/8 bonus
            // can be too small to register through the 1/8 filter.
            if (!rise && queued==MoveQueue::capacity-1) rise=1;"""


def edit(s,kind='rise'):
    assert kind in ('rise','low')
    assert s.count(ANCHOR)==1
    change=CHANGE if kind=='rise' else CHANGE.replace('!rise && queued','!rise && rate<64 && queued')
    return s.replace(ANCHOR,change)


def generate(src,tree,group,kind):
    assert group==1 and kind in ('rise','low')
    original(src,tree,group,'plain')
    path=tree/'Repetier/MotionPlanner.cpp'
    path.write_text(edit(path.read_text(),kind))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir [rise|low]')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4] if len(sys.argv)==5 else 'rise')
