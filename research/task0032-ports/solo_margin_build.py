"""Measure a command-rate cap on the deep-queue allowance. Local AVR probes only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate
SCALES=(8,12,16)
OLD='        if (queued>=MoveQueue::capacity-8) limit+=limit/8;'


def edit(text,scale):
    assert scale in SCALES and text.count(OLD)==1
    # n=2..64, limit=1..31250. Both terms and their sum fit uint16_t.
    new=f"""        if (queued>=MoveQueue::capacity-8) {{
            const uint16_t extra=limit/8;
            const uint16_t cap=n*{scale}U;
            limit+=extra<cap ? extra : cap;
        }}"""
    return text.replace(OLD,new)


def generate(src,tree,group,scale):
    assert group==1
    original(src,tree,group,'plain')
    path=tree/'Repetier/MotionPlanner.cpp'
    path.write_text(edit(path.read_text(),scale))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir 8|12|16')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,int(sys.argv[4]))
