"""Hold out additional feeds from the low-depth pacing comparison.

Pass the 4e487094 fixture checkout, f3eb2e0e production sources and a
task0032-pace-floor policy. Use the same command times and counters as
the low-fill burst experiment. The third case field is F in mm/min.
No staged moves, Advance 20, 96 X commands, E=X/25. Ideal service only.
"""
from hashlib import sha256
from itertools import product
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch


def cases(group):
    assert group == 'burst'
    for n,feed,delay,count,gap in product(
            (8,16,24,32,38,64), (240,600,1200,2400,6000,9000),
            (1100,4000,12000,20000), (2,4,8,16), (0,32000,64000,80000,150000)):
        yield 'unprimed',n,feed,delay,count,gap,'straight',20


def main(base,root,policy,overlay=None):
    tools = Path(__file__).parent
    if overlay is None:
        overlay = runpy.run_path(str(tools/'task0032-pace-floor.py'))['experiment']
    low = runpy.run_path(str(tools/'task0032-low-fill.py'))

    def stimulus(case):
        original = low['stimulus'](case).split()
        assert len(original) == 11+96*4
        assert original[14::4] == ['3600']*96
        original[14::4] = [str(case[2])]*96
        return ' '.join(original)+'\n'

    fixture = base/'research/task0044-lookahead/trace_replay.inc'
    planner = root/'Repetier/MotionPlanner.cpp'
    assert sha256(fixture.read_bytes()).hexdigest()=='7d6cf822dba664b9c532cbcceb31db38f931c2bdfa4a224ccc9aae952eccd9c9'
    assert sha256(planner.read_bytes()).hexdigest()=='a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024'
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        (tmp/'tests').symlink_to(root/'tests')
        (tmp/'research').symlink_to(base/'research')
        (tmp/'Repetier').mkdir()
        for src in planner.parent.iterdir():
            dst=tmp/'Repetier'/src.name
            if src==planner:
                dst.write_text(overlay(src.read_text(),policy))
            else:
                dst.symlink_to(src)
        with patch.dict(low['run'].__globals__, cases=cases,stimulus=stimulus,UNPRIMED={'burst':2880}):
            low['run'](tmp,'burst',None)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])
