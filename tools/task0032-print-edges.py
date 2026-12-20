"""Trace host Timer1 service times, not AVR pin edges, in the delayed-supply outlier."""
from pathlib import Path
import tempfile
import runpy
import sys

if not __debug__ or len(sys.argv) != 2:
    raise SystemExit('Pass a repo root')
case = ('delayed', 150, 60, 10000, 3, 2000, 'straight', 20)
sweep = runpy.run_path(str(Path(__file__).with_name('task0032-print-sweep.py')))
assert case in set(sweep['cases']())
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'research/task0044-lookahead'))
import trace_replay as tr

with tempfile.TemporaryDirectory() as work:
    pattern = "assert(xyPulseRise[X_AXIS]==rises+1);"
    source = (tr.HERE/'trace_replay.inc').read_text()
    assert source.count(pattern) == 1
    tr.HERE = Path(work)
    (tr.HERE/'trace_replay.inc').write_text(source.replace(pattern, pattern + r"""
            printf("rise %u %llu %u %u %u\n", unsigned(rises+1),
                (unsigned long long)elapsedCpu, unsigned(StepExecutor::queuedRate),
                unsigned(count), unsigned(ring.count()));"""))
    result = tr.replay((), capacity=40, schedules=[sweep['stimulus'](case)])
edges = [list(map(int, row.split()[1:])) for row in result.splitlines() if row.startswith('rise ')]
assert len(edges) == 22857
assert all(a[0]+1 == b[0] and a[1] < b[1] for a, b in zip(edges, edges[1:]))
print('X cycle rate before after gap')
for a, b in zip(edges, edges[1:]):
    print(*b, b[1]-a[1])
