"""Timer1 return windows with joint register states, X44 #2995.
Same inputs and running class as solo_tx_fg_window.
"""
from collections import Counter
from functools import partial
from pathlib import Path
import sys

import solo_tx_fg_window as old
import solo_tx_timer_state as state

chain, dms = state.chain, state.dms


def verify(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
           costs,inside,gap,pending):
    if name != 'recent' or first != 1:
        return
    assert len(remaining) == {84:451,74:418}[tx]
    assert prices == (739,850,808,808) and chain.COMMON.bit_count() == 10196
    assert {pc for pc,p in remaining} <= set(old.window.joint.previous.limit.LIMITS) | {0x2ca4e}
    cut = 84-tx
    minimum = 1403-cut
    allow = partial(dms.pref.allowed,tx=tx,earliest=minimum)
    rest = {}
    for flag,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in remaining.items() if (k[0] in dms.NULL) == flag}
        curves = table | adjusted if flag else table
        for k,b in chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                               allowed=allow,prefixes=inside).items():
            if b & group[k]:
                rest[k] = b & group[k]

    diff = dict(zip(old.PCS,(2,2,5,2),strict=True))
    bounds = {(pc,p):n-cut-diff[pc] for p,r in old.ROWS.items()
              for pc,n in zip(old.PCS,r,strict=True) if n}
    assert bounds.keys() == rest.keys() and len(rest) == 26
    history = Counter()
    for (pc,p),h in bounds.items():
        assert costs[pc].keys() == {0} and pc in old.terminal.DIRECT
        row = adjusted[p] if pc in dms.NULL and p in adjusted else table[p]
        times = tuple(costs[pc][0]+x for x in row)
        assert tuple(sorted(times)) == times and h <= minimum < 1532
        for region,b in zip(chain.grid.geometry(),prices,strict=True):
            assert region & chain.COMMON & ~allow(times,b) == 0
        # If the old Timer1 returned early then RX is pending. Until a
        # first gap, only RX may be selected under these exclusions.
        for n in range(3):
            selected = tx+times[n]+82*n
            assert selected < h and selected+33 < (n+2)*640 and selected+82 < 2560
            if selected+82 < (n+1)*640:
                assert selected+1 == h
                history[n+1] += 1
                break
        else:
            raise AssertionError((pc,p))
    assert history == {2:16,3:10}
    assert max(bounds.values()) == minimum == bounds[0xec26,0xe438]
    # The smallest integer d with 64*d+1 >= minimum is still 22.
    assert 21*64+1 < minimum <= 22*64+1
    print('TIMER_WINDOW',tx,len(remaining),len(rest),dict(history),minimum,
          (2321-minimum,2577-minimum),sum(b.bit_count() for b in rest.values()),
          'releaseProof=False',flush=True)
    return bounds


def run(root,observer,archive):
    cases = []
    def check(*args):
        if verify(*args):
            cases.append(args[1])
    state.run(root,observer,archive,follow=check)
    assert cases == [84,74]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
