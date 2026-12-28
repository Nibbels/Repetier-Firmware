"""X44 #2995, per-pair Timer1 exclusions after foreground state checks.
Use the three inputs of solo_tx_fg_terminal, after solo_tx_return_window.
"""
from collections import Counter
from functools import partial
from pathlib import Path
import sys

import solo_tx_fg_terminal as terminal
import solo_tx_return_window as window

# Sufficient first new Timer1 selection at TX <= 84. Subtract ten for
# TX <= 74 with free marker. Blank entries need no extra exclusion.
ROWS = {
    0xe436:  (1195,1189,1407,1324),
    0xe438:  (1196,1190,1408,1325),
    0xf08a:  (1122,None,1333,1167),
    0xf08c:  (None,None,1321,1155),
    0x1f412: (None,None,1129,None),
    0x1f414: (None,None,1129,None),
    0x242ee: (None,None,1302,1135),
    0x242f0: (None,None,1302,1136),
    0x2b4f6: (1122,None,1333,1167),
    0x2b4f8: (None,None,1321,1155),
    0x32624: (None,None,1129,None),
    0x32626: (None,None,1129,None)}
PCS = (0xe7f6,0xe802,0xec26,0x28454)


def verify(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
           costs,inside,gap,pending):
    if name!='recent' or first!=1:
        return
    assert len(remaining)=={84:474,74:424}[tx]
    assert {pc for pc,p in remaining} <= set(window.joint.previous.limit.LIMITS)|{0x2ca4e}
    cut = 84-tx
    earliest = 1408-cut
    allow = partial(terminal.dms.pref.allowed,tx=tx,earliest=earliest)
    rest = {}
    for flag,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in remaining.items() if (k[0] in terminal.dms.NULL)==flag}
        curves = table | adjusted if flag else table
        rest.update(window.chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                                       allowed=allow,prefixes=inside))
    assert all(b & ~remaining[k]==0 for k,b in rest.items())
    bounds = {(pc,p):n-cut for p,r in ROWS.items() for pc,n in zip(PCS,r,strict=True) if n}
    assert bounds.keys()==rest.keys() and len(rest)==26
    assert prices==(739,850,808,808) and window.chain.COMMON.bit_count()==10196
    # In a history with no preceding RX gap, RX is pending before
    # each required selection. Recheck each uninterrupted RX prefix.
    history = Counter()
    for (pc,p),h in bounds.items():
        assert costs[pc].keys()=={0} and pc in terminal.DIRECT
        row = adjusted[p] if pc in terminal.dms.NULL and p in adjusted else table[p]
        times = tuple(costs[pc][0]+x for x in row)
        assert tuple(sorted(times))==times and h<=earliest<1532
        for region,b in zip(window.chain.grid.geometry(),prices,strict=True):
            assert region & window.chain.COMMON & ~allow(times,b)==0
        for n in range(3):
            selected = tx+times[n]+82*n
            assert selected<h and selected+33<(n+2)*640 and selected+82<2560
            if selected+82<(n+1)*640:
                assert selected+1==h
                history[n+1]+=1
                break
        else:
            raise AssertionError((pc,p))
    assert history=={2:16,3:10}
    assert {k for k,h in bounds.items() if h==window.TICKS[k[0]]-cut}=={(pc,0xe438) for pc in PCS}
    assert all(h<=window.TICKS[pc]-cut for (pc,p),h in bounds.items())
    print('FG_WINDOW',tx,len(remaining),len(rest),dict(history),sum(b.bit_count() for b in rest.values()),
          'releaseProof=False',flush=True)
    return bounds


def run(root,observer,archive):
    cases = []
    def check(*args):
        if verify(*args):
            cases.append(args[1])
    terminal.run(root,observer,archive,follow=check)
    assert cases==[84,74]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
