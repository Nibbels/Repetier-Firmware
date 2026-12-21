"""Measure the tradeoff of joining the second slot in the ideal host only.

Arguments are the 4e487094 fixture checkout, the f3eb2e0e firmware checkout,
policy (reference, second or lead256), optionally a low-fill group or mixed. Without
a group, emit the 2240 trials of task0032-rise-stops in the same order.
Temporary instrumentation for synchronized host admissions only. Never
install these policies. They do not prove reservation, concurrent access,
response times, physical speed or the safety of the protected queue prefix.
"""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory


def experiment(text, policy):
    if policy == 'reference':
        return text
    # Foreground work takes zero modeled time and cannot overlap a tick.
    # Require the same depth class at the initial and final snapshot.
    guard = '' if policy == 'second' else (
        ' && queue.active() && queue.active()->stepsRemaining>=256')
    changes = [
        ('    PrintLine* previous=nullptr;', '    bool second=false;\n    PrintLine* previous=nullptr;'),
        ('if (queue.count()>=3 && !newest', 'if (queue.count()>=2 && !newest'),
        ('if (tail.queueTaskId()==QueueTask::None', '''
            second=queue.count()==2 && !tail.flags && !newest.flags
                && !tail.stepProfile.vStart && !tail.stepProfile.vEnd
                && (tail.joinFlags & FLAG_JOIN_HOST) && !(tail.joinFlags & FLAG_JOIN_GRID)
                && tail.isXOrYMove() && newest.isXOrYMove()
                && !tail.isZMove() && !newest.isZMove()''' + guard + ''';
            if ((second || queue.count()>=3) && tail.queueTaskId()==QueueTask::None'''),
        ('if (queue.count()>=3) {', 'if (second ? queue.count()==2 : queue.count()>=3) {'),
    ]
    for old, new in changes:
        assert text.count(old) == 1
        text = text.replace(old, new)
    return text


def main():
    if not __debug__ or len(sys.argv) not in (4, 5):
        raise SystemExit('Pass fixture, production, policy, optionally low-fill group')
    base, production = map(lambda arg: Path(arg).resolve(), sys.argv[1:3])
    policy = sys.argv[3]
    assert policy in ('reference', 'second', 'lead256')
    compare(base, production, policy, experiment)


def compare(base, production, policy, overlay):
    old = base/'research/task0044-lookahead/trace_replay.inc'
    planner = production/'Repetier/MotionPlanner.cpp'
    assert sha256(old.read_bytes()).hexdigest() == '7d6cf822dba664b9c532cbcceb31db38f931c2bdfa4a224ccc9aae952eccd9c9'
    assert sha256(planner.read_bytes()).hexdigest() == 'a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024'
    tools = Path(__file__).parent
    with TemporaryDirectory() as work:
        root = Path(work)
        (root/'tests').symlink_to(production/'tests')
        mixed = sys.argv[4:] == ['mixed']
        (root/'research').symlink_to((production if mixed else base)/'research')
        (root/'Repetier').mkdir()
        for src in planner.parent.iterdir():
            dst = root/'Repetier'/src.name
            if src == planner:
                dst.write_text(overlay(planner.read_text(), policy))
            else:
                dst.symlink_to(src)
        if len(sys.argv) == 5:
            if mixed:
                from unittest.mock import patch
                # Use the standard limits and matching fixture from production.
                suite = production/'research/task0044-lookahead'
                sys.path.insert(0, str(suite))
                import trace_replay
                with patch.object(trace_replay, 'ROOT', root):
                    runpy.run_path(str(suite/'mixed_refill.py'), run_name='__main__')
                return
            low = runpy.run_path(str(tools/'task0032-low-fill.py'))
            assert sys.argv[4] in (low['SIZES'] | low['UNPRIMED'])
            low['run'](root, sys.argv[4], None)
            return
        sys.argv = sys.argv[:2]
        stop = runpy.run_path(str(tools/'task0032-rise-stops.py'))
        trials = list(stop['schedules']())
        assert len(trials) == 2240
        for trial, row in zip(trials, stop['run'](root, trials, [0], True), strict=True):
            print(*trial, *row)


if __name__ == '__main__':
    main()
