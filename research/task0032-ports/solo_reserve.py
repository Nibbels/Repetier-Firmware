#!/usr/bin/env python3
"""Task 0032. Replay monotone startup reserves and a slower seed at depth 2.

Run next to solo_pacing.py. Temporary host changes only. The regression test
passes when the rejected candidates still reproduce the counterexamples.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import solo_pacing as solo

study = solo.study
POLICIES = ('reference', 'threshold', 'full', 'full_seed', 'relaxed_seed')
LABELS = ('reverse', 'drains', 'innerStops', 'gap', 'ticks')
GRID = tuple(case for case in study.cases() if case[4] or case[3] == 2)
FAST = (16, 5880, 4000, 2, 80000)
SLOW = (16, 600, 20000, 4, 150000)
ANCHORS = (*solo.CASES, FAST, SLOW)
# Only change the delay between publications 1 and 2. Subsequent timings
# retain their nominal values. Include the 16-ms seed boundary separately.
PHASES = tuple((*case, center+offset)
               for case in ANCHORS for center in (case[2], 16000)
               for offset in range(-1000, 1001, 125))
assert len(set(GRID)) == len(GRID) == 936
assert len(set(PHASES)) == len(PHASES) == 204

HELPER = """
static float startupReserve(float t, uint8_t q, unsigned long budget) {
    if (q >= 2) return paceShortMove(t, q);
    if (budget == LOW_TICKS_PER_MOVE) return paceShortMove(t, 2);
    const float minimum = float(q ? budget/2 : budget);
    return t < minimum ? minimum : t;
}
"""
FULL = '3UL * LOW_TICKS_PER_MOVE'
RELAXED = '(' + FULL + ' * 15UL / 16UL)'


def variant(text, policy):
    assert policy in POLICIES
    replace = study.replace
    # Fresh process per replay. Observe the estimator before publication,
    # including windows restarted with a zero rate. No simulated clock cost.
    record = 'void MotionPlanner::recordSupply(const PrintLine& move) {'
    text = replace(text, record, record+"""
    static unsigned calls;
    ++calls;
    if (calls==3) std::printf("third %u\\n",unsigned(PrintLine::queue.count()));""")
    learn = 'supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);'
    text = replace(text, learn, learn+"""
        if (supply.rate) std::printf("learn %u %u %u %u %u %u\\n",
            calls,unsigned(queued),unsigned(intervals),unsigned(elapsed),
            unsigned(steps),unsigned(supply.rate));""")
    if policy == 'reference':
        return text
    start = text.index('static float paceShortMove(')
    stop = text.index('\n}', start)+2
    text = text[:stop] + '\n' + HELPER + text[stop:]
    budget = {'threshold': 'LOW_TICKS_PER_MOVE', 'relaxed_seed': RELAXED}.get(policy, FULL)
    call = 'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);'
    text = replace(text, call, """(ordinaryHost && queuedEntries < 2 && move.primaryAxis <= Y_AXIS &&
         !move.isZMove() && ShortRun::accepts(primarySteps)) ?
            startupReserve(float(F_CPU)*lookahead.distance/feedrate, queuedEntries, """+budget+""") :
            """+call)
    if policy.endswith('_seed'):
        text = replace(text, '(queued==1 && intervals==1)',
                       '''((queued==1 || (queued==2 && elapsed > LOW_TICKS_PER_MOVE/(F_CPU/1000UL)))
                    && intervals==1)''')
        text = replace(text, 'if (queued==1) {',
                       'if (queued==1 || (queued==2 && count==1 && !rate)) {')
    return text


def run(root, policy, is_solo, full):
    import trace_replay as trace
    replay = trace.replay
    windows = []

    def observe(*args, **kwargs):
        third = first = None
        text = replay(*args, **kwargs)
        for line in text.splitlines():
            if line.startswith('third '):
                third = int(line.split()[1])
            if line.startswith('learn ') and first is None:
                first = tuple(map(int, line.split()[1:]))
            if line.startswith('timed '):
                windows.append((third, first))
                third = first = None
        return text

    ordinary = GRID+PHASES if full and is_solo else ANCHORS
    original = study.stimulus

    def stimulus(case):
        data = original(case[:5])
        if len(case) == 5:
            return data
        words = data.split()
        assert len(words) == 489 and int(words[14]) == case[2]
        words[14] = str(case[5])
        return ' '.join(words)+'\n'

    with patch.object(study, 'variant', variant), patch.object(study, 'stimulus', stimulus), \
            patch.object(solo, 'CASES', ordinary), patch.object(trace, 'replay', observe):
        rows = solo.scenarios(root, policy, is_solo)
    mixed = tuple(case for case, _ in solo.MIXED)
    result = dict(zip((*ordinary, *mixed), rows, strict=True))
    observed = dict(zip(result, windows, strict=True))
    for k in ANCHORS:
        print('window', policy, 'solo' if is_solo else 'control', *k, *observed[k])
    if policy == 'reference':
        assert observed[FAST] == (0, (3, 0, 1, 84, 16, 190))
    elif policy == 'relaxed_seed':
        assert observed[FAST] == (4, (10, 4, 8, 352, 128, 363))
    elif policy == 'full':
        assert observed[solo.CASES[0]][1] == (8, 4, 6, 120, 228, 1900)
    elif policy == 'full_seed':
        assert observed[solo.CASES[0]][1] == (10, 1, 6, 270, 228, 844)
        assert observed[SLOW][1] == (3, 2, 1, 20, 16, 800)
    if full and is_solo:
        for case in ANCHORS:
            assert result[case] == result[(*case, case[2])]
    return result


def compare(rows, is_solo, full):
    ref = rows['reference']
    for policy, trial in rows.items():
        assert trial.keys() == ref.keys()
        assert all(trial[k][1:3] == ref[k][1:3] for k in ref)
        print(policy, 'solo' if is_solo else 'control')
        for k in ANCHORS:
            print('anchor', *k, *trial[k])
        failed = {}
        for case, caps in solo.MIXED:
            print('mixed', case[0], *trial[case])
            if not is_solo:
                failed[case[0]] = [name for name, value, cap in
                                   zip(LABELS, trial[case][3:], caps[2:], strict=True) if value > cap]
        if not is_solo:
            print('control limits', failed)
            if policy == 'reference':
                assert not any(failed.values())
            elif policy == 'threshold':
                assert failed['blocks'] == ['reverse', 'gap']
            else:
                assert {'reverse', 'innerStops'} <= set(failed['blocks'])
        if full and is_solo and policy != 'reference':
            for title, cases in (('grid', GRID), ('phase', PHASES)):
                for j, name in enumerate(LABELS, 3):
                    delta = {k: trial[k][j]-ref[k][j] for k in cases}
                    worst = max(cases, key=delta.get)
                    print(title, name, sum(v > 0 for v in delta.values()),
                          sum(v < 0 for v in delta.values()), sum(delta.values()),
                          'worst', *worst, ref[worst][j], trial[worst][j])
                slowest = max(cases, key=lambda k: trial[k][-1]/ref[k][-1])
                print(title, 'ratio', *slowest, ref[slowest][-1], trial[slowest][-1])
                if title == 'phase':
                    for c in ANCHORS:
                        print('phase drains', *c, sum(v[4] > ref[k][4] for k, v in trial.items()
                                                      if len(k) == 6 and k[:5] == c))
    first, second, _, fourth = solo.CASES
    assert ref[first][3:6] == (23, 1, 9)
    assert rows['full'][first][3:6] == (75, 5, 34)
    assert rows['full_seed'][first][3:6] == (17, 1, 7)
    assert rows['full_seed'][second][-1] > 1.29 * ref[second][-1]
    assert rows['full_seed'][SLOW][4:6] == (14, 72) and ref[SLOW][4:6] == (3, 21)
    assert all(rows[p][fourth][4] == int(p == 'threshold') for p in rows)
    assert rows['threshold'][solo.CASES[2]][3:6] == (16, 5, 12)
    assert rows['threshold'][fourth][3:7] == (43, 1, 9, 165338)
    assert all(rows['relaxed_seed'][c][3:6] == ref[c][3:6] for c in solo.CASES)
    assert rows['relaxed_seed'][FAST][3:6] == (12, 5, 13) and ref[FAST][3:6] == (0, 1, 5)


def arithmetic(root):
    source = root/'Repetier'
    planner = (source/'MotionPlanner.cpp').read_text()
    start = planner.index('static float paceShortMove(')
    stop = planner.index('\n}', start)+2
    defaults = [line for name in ('RFx000Defaults.h', 'Configuration.h')
                for line in (source/name).read_text().splitlines() if
                line.startswith(('#define MOVE_CACHE_LOW ', '#define LOW_TICKS_PER_MOVE ',
                                 '#define RF_MICRO_STEPS_XY ', '#define XYAXIS_STEPS_PER_MM ',
                                 '#define EXTRUDE_MAXLENGTH ', '#define MAX_FEEDRATE_X '))]
    assert len(defaults) == 6
    probe = Path(solo.__file__).with_suffix('.inc').read_text()
    probe = probe[:probe.index('static void pacing() {')]
    code = '\n'.join(['#include <stdint.h>', *defaults, planner[start:stop], HELPER, probe,
                      f'constexpr unsigned long full={FULL}, relaxed={RELAXED};',
                      Path(__file__).with_suffix('.inc').read_text()])
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp/'avr').mkdir()
        (tmp/'avr/pgmspace.h').write_text('#define PROGMEM\n#define pgm_read_word(p) (*(p))\n')
        (tmp/'reserve.cpp').write_text(code)
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-ffp-contract=off',
                        '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                        '-I', str(source), '-I', str(tmp), 'reserve.cpp', '-o', 'reserve'],
                       cwd=tmp, check=True)
        subprocess.run([tmp/'reserve'], check=True)


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--host', action='store_true', help='include six anchors and three mixed profiles')
    parser.add_argument('--full', action='store_true', help='also cover the 936 profiles and 204 start phases')
    args = parser.parse_args()
    root = args.checkout.resolve()
    solo.verify(root, args.archive)
    sys.path.insert(0, str(root/'research/task0044-lookahead'))
    arithmetic(root)
    if args.host or args.full:
        for is_solo in (True, False):
            rows = {policy: run(root, policy, is_solo, args.full) for policy in POLICIES}
            compare(rows, is_solo, args.full)


if __name__ == '__main__':
    main()
