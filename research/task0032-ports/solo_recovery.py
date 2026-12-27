#!/usr/bin/env python3
"""Task 0032. Separate depth-two restarts, warmup admissions and rate recovery.

Run beside solo_reserve.py. Every policy is applied to a disposable host copy.
The reference and all qualification limits remain unchanged.
"""
import argparse
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import solo_reserve as reserve

solo = reserve.solo
replace = reserve.study.replace
baseline = reserve.variant
POLICIES = ('reference', 'budget', 'restart', 'warm', 'recover')
SIG = 'recordSupply(const PrintLine& move)'
WARM_SIG = 'recordSupply(const PrintLine& move, bool restarted)'


def variant(text, policy):
    assert policy in POLICIES
    if policy == 'reference':
        return baseline(text, policy)
    # Subtract four 512-clock periods per step from the common budget.
    text = replace(baseline(text, 'full'), reserve.FULL,
                   '3UL * LOW_TICKS_PER_MOVE - 2048UL * primarySteps')
    if policy == 'budget':
        return text
    # At depth two only *discard* an uninformative fast single interval.
    # No new positive one-interval estimate here. A lower sample continues
    # into the ordinary longer measurement. 64*1000 fits uint16_t.
    text = replace(text, 'if (!seed) {', '''if (!supply.rate && queued==2 && intervals==1 &&
                elapsed>LOW_TICKS_PER_MOVE/(F_CPU/1000UL) && elapsed<=125 &&
                ShortRun::withReserve(uint16_t(steps*1000U/elapsed))>=move.stepProfile.vMax) {
                supply.windowStart=now;
                return;
            }
            if (!seed) {''')
    if policy == 'restart':
        return text
    text = replace(text, SIG, WARM_SIG)
    text = replace(text, '(!queued || (queued==1 && intervals==1))',
                   '(restarted || !queued || (queued==1 && intervals==1))')
    if policy == 'warm':
        return text
    text = replace(text, 'uint8_t queued, uint16_t maximum) const',
                   'uint8_t queued, uint16_t maximum, uint16_t elapsed) const')
    text = replace(text, 'supply.nextRate(sample,queued,move.stepProfile.vMax)',
                   'supply.nextRate(sample,queued,move.stepProfile.vMax,elapsed)')
    return replace(text, 'uint16_t rise=(sample-rate)/8;', '''if (count==8 && queued>=4 && queued<reserveDepth &&
                elapsed>=8UL*LOW_TICKS_PER_MOVE/(F_CPU/1000UL))
                return rate+(sample-rate)/2;
            uint16_t rise=(sample-rate)/8;''')


def replay(root, policy, is_solo, full):
    with patch.object(reserve, 'variant', variant), tempfile.TemporaryDirectory() as work:
        if policy not in ('warm', 'recover'):
            return reserve.run(root, policy, is_solo, full)
        # Pass the producer's actual restart decision. Sampling slot flags
        # after warmup publication would race retirement on the device.
        tmp = Path(work)
        for folder in ('research', 'tests'):
            (tmp/folder).symlink_to(root/folder)
        (tmp/'Repetier').mkdir()
        for src in (root/'Repetier').iterdir():
            dst = tmp/'Repetier'/src.name
            if src.name == 'MotionPlanner.h':
                dst.write_text(replace(src.read_text(), SIG, WARM_SIG))
            elif src.name == 'Motion.cpp':
                dst.write_text(replace(src.read_text(), 'MotionPlanner::recordSupply(*p);',
                                       'MotionPlanner::recordSupply(*p,warmup);'))
            else:
                dst.symlink_to(src)
        return reserve.run(tmp, policy, is_solo, full)


def compare(rows, is_solo, full):
    ref = rows['reference']
    for policy, trial in rows.items():
        assert trial.keys() == ref.keys()
        assert all(trial[k][1:3] == ref[k][1:3] for k in ref)
        print(policy, 'solo' if is_solo else 'control')
        for k in reserve.ANCHORS:
            print('anchor', *k, *trial[k])
        for case, caps in solo.MIXED:
            print('mixed', case[0], *trial[case])
            if not is_solo:
                assert all(x <= y for x, y in zip(trial[case][3:], caps[2:], strict=True))
        if is_solo and full and policy != 'reference':
            for title, cases in (('grid', reserve.GRID), ('phase', reserve.PHASES)):
                for j, name in enumerate(reserve.LABELS, 3):
                    delta = {k: trial[k][j]-ref[k][j] for k in cases}
                    worst = max(cases, key=delta.get)
                    print(title, name, sum(v > 0 for v in delta.values()),
                          sum(v < 0 for v in delta.values()), sum(delta.values()),
                          'worst', *worst, ref[worst][j], trial[worst][j])
                slowest = max(cases, key=lambda k: trial[k][-1]/ref[k][-1])
                print(title, 'ratio', *slowest, ref[slowest][-1], trial[slowest][-1])

    if not is_solo:
        return
    budget, restart, warm, recover = (rows[p] for p in POLICIES[1:])
    first, pause80, pause64, speed = solo.CASES
    assert [r[first][3:6] for r in (ref, budget, restart, warm)] == [
        (23, 1, 9), (78, 5, 32), (25, 1, 9), (19, 1, 7)]
    assert all(warm[k][j] <= ref[k][j] for k in reserve.ANCHORS for j in (3, 4, 5))
    assert warm[pause80][-1] > 1.29*ref[pause80][-1] > recover[pause80][-1]
    assert warm[pause64][3] == 0 and recover[pause64][3] == 1
    if full:
        long_move = (64, 600, 20000, 4, 150000)
        shifted = (*speed, 15000)
        for k in (long_move, shifted, (30, 600, 20000, 2, 64000)):
            for policy, trial in rows.items():
                print('witness', policy, *k, *trial[k])
        assert ref[long_move] == budget[long_move]
        assert budget[long_move][3:6] == (36, 1, 13) and restart[long_move][3:6] == (37, 2, 13)
        assert ref[shifted][3:6] == (13, 1, 4) and warm[shifted][3:6] == (17, 1, 5)
        for trial in (warm, recover):
            assert all(trial[k][4] <= ref[k][4] for k in reserve.PHASES)
            assert sum(trial[k][4] > ref[k][4] for k in reserve.GRID) == 15
            assert sum(trial[k][4] < ref[k][4] for k in reserve.GRID) == 236


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--full', action='store_true', help='also cover the 936 profiles and 204 start phases')
    args = parser.parse_args()
    root = args.checkout.resolve()
    solo.verify(root, args.archive)
    sys.path.insert(0, str(root/'research/task0044-lookahead'))
    for is_solo in (True, False):
        rows = {policy: replay(root, policy, is_solo, args.full) for policy in POLICIES}
        compare(rows, is_solo, args.full)


if __name__ == '__main__':
    main()
