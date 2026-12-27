#!/usr/bin/env python3
"""Low-depth and DigitFlow controls on the RF2000-X44 source of #2995.

All policy changes live only inside temporary copies used by the host replay.
No on-device execution or firmware build. Python >= 3.11, C++11.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile

import pace_study as study

COMMIT = '1b16d0320fe91624862b47eaf07987b5c74c0f00'
ARCHIVE = 'c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61'
CASES = (
    (38, 600, 20000, 8, 150000),
    (16, 3600, 4000, 2, 80000),
    (16, 3600, 4000, 2, 64000),
    (30, 5880, 12000, 16, 64000),
)
MIXED = (
    (('alternating', 8000, 2500, 1), (6369, 732, 29, 0, 1, 108000, 26200000)),
    (('blocks', 4000, 2500, 31), (6392, 734, 28, 1, 4, 404000, 22000000)),
    (('short', 8000, 1300, 0), (3952, 454, 27, 2, 3, 1571000, 21000000)),
)


def verify(root, archive):
    assert hashlib.sha256(Path(study.__file__).read_bytes()).hexdigest() == (
        '3cfb2e334819c1db68cbd6b78b374e9642bfb17864d5cd5d7bf086193ac5db43')
    with archive.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == ARCHIVE
    with ZipFile(archive) as z:
        info = json.loads(z.read('summary.json'))
        assert info['sha'] == COMMIT and info['host_requested'] and not info['failures']
        for name in ('MotionPlanner.cpp', 'Motion.cpp', 'StepExecutor.cpp', 'DigitCompensation.h',
                     'PreparedQueuedProfile.h', 'FastRoot98.h', 'MotionNumericDomain.h', 'HAL.cpp',
                     'Printer.cpp', 'ExtrusionPlanner.h', 'Commands.cpp', 'UiSettings.cpp',
                     'PressureFeatures.cpp', 'Configuration.h', 'RFx000Defaults.h'):
            line, data = z.read('RF2000-X44/build/sketch/'+name).split(b'\n', 1)
            assert line.startswith(b'#line 1 "') and data == (root/'Repetier'/name).read_bytes()
    names = sorted([*root.glob('Repetier/*'), *root.glob('tests/*.inc'),
                    *root.glob('tests/pause-sense-offset.*'), *root.glob('tests/start-line-motion.py'),
                    *root.glob('research/task0044-lookahead/trace_*'),
                    *root.glob('research/task0044-lookahead/mixed_refill.py'),
                    root/'research/task0039/FastRoot98.h'])
    stamp = hashlib.sha256(b''.join(
        p.relative_to(root).as_posix().encode()+bytes(1)+hashlib.sha256(p.read_bytes()).digest()
        for p in names if p.is_file())).hexdigest()
    assert stamp == '5aa549eef21675320b2c32ef3aff3afea22a312a8cb7087145fb75d767f28a3f'


def e_total(text, calibration):
    """Absolute E targets in binary32 with one signed fractional remainder."""
    def f(x):
        return struct.unpack('<f', struct.pack('<f', x))[0]
    prev = rest = total = 0
    for target in text.split()[12::5]:
        position = f(float(target))
        demand = f(f(position-prev)*calibration)
        assert demand >= 0
        steps = int(demand+.5)
        rest = f(f(demand-steps)+rest)
        if rest >= .5:
            steps += 1
            rest -= 1
        elif rest < -.5:
            steps -= 1
            rest += 1
        assert -.5 <= rest < .5
        total += steps
        prev = position
    return total


def scenarios(root, policy, solo):
    import trace_replay as trace
    from mixed_refill import timed_path
    replace = study.replace
    inputs = []
    for case in CASES:
        inputs.append(study.stimulus(case))
    for case, _ in MIXED:
        command = timed_path(*case)
        assert command.startswith('1 ')
        # Keep the 17.5 steps per mm of X and the timing. A leading tag
        # distinguishes the staged mixed lead from the unstaged cases.
        words = command.split()
        if solo:
            for i in range(256):
                index = 12+5*i
                words[index] = str(float(words[index])*256/280)
        words[0] = '2'
        inputs.append(' '.join(words)+'\n')

    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp/'research').symlink_to(root/'research')
        for folder in ('tests', 'Repetier'):
            (tmp/folder).mkdir()
            for src in (root/folder).iterdir():
                dst = tmp/folder/src.name
                if src.name == 'MotionPlanner.cpp':
                    dst.write_text(study.variant(src.read_text(), policy))
                elif solo and src.name == 'start-line-motion.py':
                    dst.write_text(replace(src.read_text(), '-DNUM_EXTRUDER=2', '-DNUM_EXTRUDER=1'))
                elif solo and src.name == 'start-line-motion-case.inc':
                    # The unrelated two-tool pause tests cannot run on one tool.
                    text = src.read_text()
                    for function in ('static void pauseParkResume() {',
                                     'void primeMotionCase(bool skip, unsigned pauseMode) {'):
                        text = replace(text, function, function+' assert(false);')
                    dst.write_text(text.replace('extruder[1]', 'extruder[0]'))
                elif solo and src.name == 'pause-sense-offset.cpp':
                    text = replace(src.read_text(), 'maxXYJerk = 8.0f, maxZJerk = 0.5f',
                                   'maxXYJerk = 13.0f, maxZJerk = 0.3f')
                    dst.write_text(replace(text, '{ 200, 200, 9, 25 }', '{ 150, 150, 9, 25 }'))
                else:
                    dst.symlink_to(src)
        fixture = root/'research/task0044-lookahead/trace_replay.inc'
        code = replace(fixture.read_text(), '0.f,256.f', '0.f, (limit==1 || NUM_EXTRUDER==1) ? 280.f : 256.f')
        stage = 'for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);'
        code = replace(code, stage, 'if (limit==2) { '+stage+' } else { assert(!ring.count()); }')
        anchor = '        assert(calls==timer1Calls);'
        code = replace(code, anchor, anchor+"""
        if (!i) {
            assert(scale[0]==152.38f && MoveQueue::capacity==40);
            const auto idx=(ring.writeIndex()+MoveQueue::capacity-1)%MoveQueue::capacity;
            std::printf("first %u %u %u %u\\n",unsigned(ring.count()),
                        unsigned(ring.slot(idx).stepProfile.vMax),unsigned(scale[E_AXIS]),
                        unsigned(Printer::xyJerkLimit()));
        }""")
        (tmp/fixture.name).write_text(code)
        with patch.object(trace, 'ROOT', tmp), patch.object(trace, 'HERE', tmp):
            text = trace.replay((), schedules=inputs)

    def rows(prefix):
        return [tuple(map(int, row.split()[1:])) for row in text.splitlines() if row.startswith(prefix+' ')]
    results = []
    for i, (actual, first, _) in enumerate(zip(rows('timed'), rows('first'), inputs, strict=True)):
        assert len(actual) == 7 and min(actual) >= 0 and actual[-1] >= actual[-2] > 0
        count, initial, calibration, jerk = first
        assert jerk == (13 if solo else 8)
        if i < len(CASES):
            n = CASES[i][0]
            assert actual[0] == 96*n and abs(actual[1]-96*n/152.38*280/16) < .501
            assert calibration == 280 and count == 1
        else:
            assert count == 11 and calibration == (280 if solo else 256)
            assert actual[0] == MIXED[i-len(CASES)][1][0], actual
            if not solo:
                assert actual[1] == MIXED[i-len(CASES)][1][1]
        assert actual[1] == e_total(inputs[i], calibration), (i, actual)
        results.append((initial, *actual))
    return results


def arithmetic(root):
    source = root/'Repetier'
    planner = (source/'MotionPlanner.cpp').read_text()
    start = planner.index('static float paceShortMove(')
    stop = planner.index('\n}', start)+2
    defines = []
    for name in ('RFx000Defaults.h', 'Configuration.h'):
        for line in (source/name).read_text().splitlines():
            if line.startswith(('#define MOVE_CACHE_LOW ', '#define LOW_TICKS_PER_MOVE ',
                                '#define RF_MICRO_STEPS_XY ', '#define XYAXIS_STEPS_PER_MM ',
                                '#define EXTRUDE_MAXLENGTH ', '#define MAX_FEEDRATE_X ')):
                defines.append(line)
    assert len(defines) == 6
    probe = Path(__file__).with_suffix('.inc').read_text()
    code = '#include <stdint.h>\n'+'\n'.join(defines)+'\n'+planner[start:stop]+'\n'+probe
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp/'avr').mkdir()
        (tmp/'avr/pgmspace.h').write_text('#define PROGMEM\n#define pgm_read_word(p) (*(p))\n')
        (tmp/'pacing.cpp').write_text(code)
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-ffp-contract=off',
                        '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                        '-I', str(source), '-I', str(tmp), 'pacing.cpp', '-o', 'pacing'], cwd=tmp, check=True)
        return subprocess.check_output([tmp/'pacing'], text=True).splitlines()


def compare(table):
    # Keep the older pass/fail criteria on their original fixture. Equality
    # of motor balances between policies is required for both calibrations.
    labels = ('reverse', 'drains', 'innerStops', 'gap', 'ticks')
    for matrix in table.values():
        reference = matrix['reference']
        assert len(reference) == len(CASES)+len(MIXED)
        for policy in study.POLICIES:
            rows = matrix[policy]
            assert all(a[1:3] == b[1:3] for a, b in zip(rows, reference, strict=True))
            assert rows[3][4] == int(policy != 'reference')
    assert all(table['solo'][policy][:4] == table['control'][policy][:4] for policy in study.POLICIES)
    failures = {}
    for policy, rows in table['control'].items():
        failures[policy] = {}
        for (case, limits), row in zip(MIXED, rows[4:], strict=True):
            failed = [key for key, value, cap in zip(labels, row[3:], limits[2:], strict=True) if value > cap]
            if failed:
                failures[policy][case[0]] = failed
    assert not failures['reference'] and not failures['floor']
    for policy in ('pair', 'both'):
        assert failures[policy]['alternating'] == ['reverse', 'ticks']
        assert failures[policy]['blocks'] == ['reverse', 'gap']
    fixed = table['solo']
    assert [fixed[p][3][0] for p in study.POLICIES] == [700, 729, 700, 729]
    assert [fixed[p][3][6] for p in study.POLICIES] == [48338, 54338, 102338, 132338]
    assert fixed['floor'][0][3:6] == (86, 5, 36)
    assert fixed['reference'][0][3:6] == (23, 1, 9)
    assert fixed['floor'][1][-1] > fixed['reference'][1][-1]
    assert fixed['reference'][4][1:] == (6369, 731, 19, 0, 1, 107313, 26556990)
    assert fixed['reference'][5][1:] == (6392, 734, 30, 1, 5, 391527, 22015576)
    return failures


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--host', action='store_true', help='also run the 56 targeted replays')
    args = parser.parse_args()
    root = args.checkout.resolve()
    verify(root, args.archive)
    sys.path.insert(0, str(root/'research/task0044-lookahead'))
    lines = arithmetic(root)
    assert len(lines) == 47
    depth = [row for row in lines if row.startswith('depth ')]
    assert depth[0].startswith('depth 0 57105 52315 24271 542729 0 ')
    assert depth[1].startswith('depth 1 39630 52330 56177 510823 0 ')
    assert depth[9].endswith(' 5.655608841 0.058959610 64 8889')
    assert depth[10].endswith(' 32.392963527 0.142251804 17 8963')
    metric = [row for row in lines if row.startswith('metric ')]
    assert metric[0] == 'metric 0 0 24141 11246 3 0.019687622 2.380952381 8859 2 4336 42 43'
    assert metric[1] == 'metric 1 0 14043 11246 1 0.006562541 1.176470588 2189 2 2168 85 86'
    assert metric[10].startswith('metric 10 132531 0 132531 ')
    print(*lines, sep='\n', flush=True)
    if args.host:
        table = {}
        for label in ('solo', 'control'):
            table[label] = {}
            for policy in study.POLICIES:
                table[label][policy] = scenarios(root, policy, label == 'solo')
        print(json.dumps({'cases': CASES, 'mixed': MIXED, 'observed': table,
                          'control_failures': compare(table)}, indent=2))


if __name__ == '__main__':
    main()
