#!/usr/bin/env python3
"""Task 0032 H1/F. Separate first-interval tolerance and downward limiting.

Run beside solo_slow.py. All C++ changes are confined to a temporary host copy.
"""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

import solo_slow as slow

previous = slow.variant
replace = slow.replace
POLICIES = ('reference', 'tolerant', 'limited')


def variant(text, policy):
    assert policy in POLICIES
    if policy == 'reference':
        return previous(text, policy)
    text = previous(text, 'urgent')
    # At depth one an initial sample just over the immediate maximum
    # can still be useful on subsequent moves. Compare without rounding.
    text = replace(text, 'if (count==1) return reserved>=maximum ? 0 : sample;',
                   '''if (count==1) return reserved>=maximum &&
                13UL*sample>=16UL*maximum ? 0 : sample;''')
    if policy == 'tolerant':
        return text
    # A single pause can dominate an entire measurement. Limit the
    # downward step on slow windows even when only one interval elapsed.
    at = '        if (slowWindow && queued<ShortRun::reserveDepth && sample && sample<supply.rate)'
    return replace(text, at, '''        if (slowWindow && sample && sample<supply.rate)
            sample=RMath::max(sample,uint16_t(supply.rate/2));
''' + at)


def compare(ref, trial, is_solo, policy):
    slow.compare(ref, trial, is_solo)
    if not is_solo:
        return
    # Guard the counterexamples. A passing replay still rejects both policies.
    grid, phases = slow.reserve.GRID, slow.reserve.PHASES
    total = sum(ref[k][-1] for k in grid)
    added = sum(trial[k][-1] for k in grid) - total
    print('grid total', total, added, f'{100*added/total:.3f}%')
    extra = {k for k in grid if trial[k][4] > ref[k][4]}
    assert extra == {(8, 600, 1100, 16, 150000), (8, 3600, 1100, 4, 80000)}
    assert all(trial[k][4] == ref[k][4]+1 for k in extra)
    assert all(trial[k][j] <= ref[k][j] for k in phases for j in (4, 5))
    assert sum(trial[k][3] > ref[k][3] for k in phases) == 9
    for case in [(31, 3600, 12000, 16, 150000), (38, 3600, 12000, 16, 150000),
                 (8, 600, 20000, 8, 64000), (8, 600, 20000, 16, 80000)]:
        print('witness', *case, ref[case], trial[case])
    worst = max(grid, key=lambda k: trial[k][-1]/ref[k][-1])
    expected = {'tolerant': (31, 33364171, 60667773), 'limited': (38, 33392569, 45151304)}
    assert (worst[0], ref[worst][-1], trial[worst][-1]) == expected[policy]


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    root = args.checkout.resolve()
    slow.reserve.solo.verify(root, args.archive)
    sys.path.insert(0, str(root/'research/task0044-lookahead'))
    with patch.object(slow, 'variant', variant):
        for is_solo in (False, True):
            ref = slow.replay(root, 'reference', is_solo)
            for policy in POLICIES[1:]:
                print('trial', policy, is_solo, flush=True)
                compare(ref, slow.replay(root, policy, is_solo), is_solo, policy)


if __name__ == '__main__':
    main()
