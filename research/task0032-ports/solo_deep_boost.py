#!/usr/bin/env python3
"""0032. Compare the deep queue speed margin using the #2995 host fixture.

Use beside solo_reserve.py or add that folder to PYTHONPATH. No source edits.
The no-boost variant deliberately keeps recordSupply's >= comparison intact.
"""
import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch

import solo_reserve as reserve

solo = reserve.solo
standard = reserve.variant
POLICIES = ('reference', 'half', 'flat', 'hold')


EXPECTED = {
    'hold': [(19,0,1,107313,26766896), (30,0,5,93754,21715202), (24,2,3,1495338,20834519)],
    'reference': [(19,0,1,107313,26556990), (30,1,5,391527,22015576), (27,2,3,1567338,20876431)],
    'half': [(19,0,1,107313,26644340), (31,1,5,289527,22013205), (26,2,3,1534338,20789631)],
    'flat': [(19,0,1,107313,25568814), (24,2,3,1864338,25606451), (44,3,4,1840338,19965178)],
}


def variant(text, policy):
    assert policy in POLICIES
    text = standard(text, 'reference')  # reference timing instrumentation only
    if policy == 'reference':
        return text
    original = '        if (queued>=MoveQueue::capacity-8) limit+=limit/8;'
    changed = original.replace('/8;', '/16;') if policy == 'half' else ''
    if policy == 'hold':
        text = solo.study.replace(text, 'supply.rate>=move.stepProfile.vMax', 'supply.rate>move.stepProfile.vMax')
    return solo.study.replace(text, original, changed)


def compare(ref, trial, cases, kind):
    for i, label in enumerate(reserve.LABELS, 3):
        diff = [trial[k][i]-ref[k][i] for k in cases]
        print(kind, label, 'more', sum(d>0 for d in diff), 'less', sum(d<0 for d in diff),
              'total', sum(diff))
    worst = max(cases, key=lambda k: trial[k][-1]/ref[k][-1])
    print(kind, 'worst elapsed', worst, ref[worst][-1], trial[worst][-1],
          'change %.4f%%' % (100*(trial[worst][-1]/ref[worst][-1]-1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--full', action='store_true', help='include the 936+204 Solo cases')
    parser.add_argument('--control', action='store_true', help='also run the two-tool controls')
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit('Enable assertions')
    root = args.checkout.resolve()
    solo.verify(root, args.archive)
    sys.path.insert(0, str(root/'research/task0044-lookahead'))
    for is_solo in ([True, False] if args.control else [True]):
        for policy in POLICIES:
            with patch.object(reserve, 'variant', variant), redirect_stdout(StringIO()):
                result = reserve.run(root, policy, is_solo, args.full)
            if policy == 'reference':
                ref = result
            assert list(result) == list(ref)
            assert all(result[k][:3] == ref[k][:3] for k in result)
            print('Solo' if is_solo else 'Two-tool control', policy, len(result), flush=True)
            print('profile X E reverse drains innerStops gap ticks')
            for k, caps in solo.MIXED:
                print(k[0], *result[k][1:])
                if not is_solo:
                    failed = [label for label, value, cap in
                              zip(reserve.LABELS, result[k][3:], caps[2:], strict=True)
                              if value>cap]
                    print('exceeds', failed)
                    if policy == 'reference':
                        assert not failed
            if is_solo:
                assert [result[k][3:] for k,_ in solo.MIXED] == EXPECTED[policy]
            if is_solo and args.full and policy != 'reference':
                assert all(ref[k]==result[k] for k in reserve.PHASES)
                assert all(ref[k][4:7]==result[k][4:7] for k in reserve.GRID)
                compare(ref, result, reserve.GRID, 'grid')
                compare(ref, result, reserve.PHASES, 'phases')
            sys.stdout.flush()


if __name__ == '__main__':
    main()
