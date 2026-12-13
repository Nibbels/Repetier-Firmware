"""Isolated prefilled XY cut replay, using Main queue and executor fixtures."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MAIN = '95cdf22582dabb920b0287691569f8ac838e3f93'
EDGE = '421da234adf7309d1fa6f96f936e33a706dd740f'


def source(ref, path):
    return subprocess.check_output(['git', 'show', ref+':'+path], text=True, cwd=HERE.parents[1])


def edit(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def replay(root):
    fw = root/'Repetier'
    tests = root/'tests'
    archive = subprocess.check_output(['git', 'archive', MAIN, 'Repetier',
                                       'tests/task0044-grid.cpp', 'tests/task0044-grid.py'], cwd=HERE.parents[1])
    subprocess.run(['tar', '-xf', '-'], cwd=root, input=archive, check=True)
    # Keep Main's sameGrid and reverse pass as one control. Reuse just the
    # per-edge reverse ceiling from the rejected 421da234 host trial.
    header = fw/'MoveQueue.h'
    h = header.read_text()
    h = edit(h, '    static bool sameGrid(', '''    static uint16_t gridLimit(const PrintLine&, const PrintLine&);
    void extendMetric();
    static bool sameGrid(''')
    header.write_text(h)
    queue = fw/'MoveQueue.cpp'
    m = edit(queue.read_text(), 'void MoveQueue::extendLookahead() {',
             'void MoveQueue::extendLookahead() {\n    if (metric) return extendMetric();')
    trial = source(EDGE, 'Repetier/MoveQueue.cpp')
    reverse = trial[trial.index('void MoveQueue::extendLookahead() {'):]
    impl = (HERE/'xy_braking.inc').read_text()
    support, limit, cases = impl.split('// -- section --')
    queue.write_text(m + limit + edit(reverse, '::extendLookahead()', '::extendMetric()'))

    executor = fw/'StepExecutor.cpp'
    e = executor.read_text()
    e = edit(e, 'const uint32_t delay=queuedEnergyPeriod(denom);',
             'const uint32_t delay=studyPeriod(move,denom);')
    e = edit(e, 'denom?queuedEnergyPeriod(denom):', 'denom?studyPeriod(move,denom):')
    e = edit(e, '    return delay<floor?floor:delay;', '''    const uint32_t projected=metric ?
        uint32_t((uint64_t(floor)*pitch(move)+511)/512) : floor;
    return delay<projected?projected:delay;''')
    executor.write_text(e)
    fixture = tests/'task0044-grid.cpp'
    s = fixture.read_text().split('constexpr unsigned length=')[0]
    s = edit(s, 'return 10;', 'return 8;')
    s = edit(s, 'ePitch=1.f/160', 'ePitch=1.f/256')
    s = edit(s, 'ePitch : 1.f/160', 'ePitch : 1.f/152.38f')
    arithmetic = (HERE/'xy_metric.cpp').read_text()
    block = arithmetic[arithmetic.index('PROBE uint8_t xyExcess'):arithmetic.index('#ifdef NORMALIZED_XY')]
    block = block.replace('PROBE ', '')
    block += (HERE/'xy_normalized.inc').read_text().replace('PROBE ', '')
    fixture.write_text(edit(s, '#include "motion.inc"', block+support+'\n#include "motion.inc"')+cases)
    subprocess.run([sys.executable, '-B', tests/'task0044-grid.py'], cwd=root, check=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    with tempfile.TemporaryDirectory(prefix='xy-brake-') as name:
        replay(Path(name))
