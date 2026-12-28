"""X44 #2995, conditional admission of the next Timer1 after nested TX.
Same three inputs as solo_tx_dispatch_arm. Replays all earlier checks.
"""
from collections import Counter
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_dispatch_arm as joint

base = joint.dispatch
chain = base.tail.chain
TICKS = {0xe7f6:1196, 0xe802:1190, 0xec26:1408, 0x28454:1325}


def verify(heat,slots,tx,remaining,table,adjusted,short,fresh,rows,prices,
           costs,inside,gap,pending):
    # All origins here are covered by the 12-PC check in the caller.
    # No extra warm-up/dispatch/settled restrictions in this calculation.
    cut = 84-tx
    first = 1408-cut
    assert first < 1532 and first <= 22*64+1
    assert (2321-first,2577-first)==(913+cut,1169+cut)
    allow = partial(base.pref.allowed,tx=tx,earliest=first)
    rest = {}
    for flag,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in remaining.items() if (k[0] in base.dms.NULL)==flag}
        curves = table | adjusted if flag else table
        rest.update(chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                                allowed=allow,prefixes=inside))
    assert all(b & ~remaining[k]==0 for k,b in rest.items())
    assert Counter(pc for pc,p in rest)=={0xec26:14,0x28454:10,0xe7f6:4,0xe802:2}
    assert prices==(739,850,808,808) and chain.COMMON.bit_count()==10196

    # If old Timer1 reaches seven selections the original result suffices.
    # For each of these four PCs the ONLY earlier return is before the first
    # selection. Until the first foreground selection RX is already pending.
    peaks = {}
    history = Counter()
    latest = [0]*3
    for pc,p in sorted(rest):
        assert costs[pc].keys()=={0}
        elapsed = costs[pc][0]
        assert elapsed=={0xe7f6:507,0xe802:501,0xec26:635,0x28454:552}[pc]
        curves = table | adjusted if pc in base.dms.NULL else table
        times = tuple(elapsed+x for x in curves[p])
        assert len(times)==7 and tuple(sorted(times))==times
        # Independently reprice foreground-only openings, also checking
        # the 210 interrupt orders with the existing dual implementation.
        for region,b in zip(chain.grid.geometry(),prices,strict=True):
            assert region & chain.COMMON & ~allow(times,b)==0
        # Induction: until the first gap, only RX may be selected at each
        # of these times. No TX can displace RX. Each RX is non-preemptible.
        horizon = TICKS[pc]-cut
        assert horizon <= first
        for n in range(3):
            selected = tx+times[n]+n*82
            latest[n] = max(latest[n],selected)
            assert selected<horizon and selected+33<(n+2)*640
            assert selected+82<2560
            if selected+82 < (n+1)*640:
                history[n+1]+=1
                break
        else:
            raise AssertionError((pc,p))
        peaks[pc] = max(peaks.get(pc,0),selected)
    assert peaks=={pc:t-1-cut for pc,t in TICKS.items()}
    assert latest==[1239-cut,1323-cut,1407-cut]
    assert history=={2:18,3:12}
    print('RETURN_WINDOW',tx,len(remaining),len(rest),first,latest,dict(history),
          {hex(p):t+1 for p,t in peaks.items()},flush=True)

    # A sufficient CTC test for the above selection exclusion. At TX there
    # is no pending or delayed earlier match. The temporary and replacement
    # TOP both strictly exceed the largest reachable count through H.
    for pc,ticks in TICKS.items():
        h = ticks-cut
        assert 0 < h < 61000
        last = 61000-h-1
        assert last+h < 61000 <= last+1+h
        assert 3000-h-1 >= 1591 and 1000-h-1 < 0
        # The strict condition also works with a shorter replacement.
        # Check both sides of the counter cutoff for every possible TOP.
        for top in range(h+1,61001):
            counter = top-h-1
            assert counter <= last and counter+h < top <= counter+1+h
    print('RETURN_CTC',tx,[(hex(p),61000-t+cut-1) for p,t in TICKS.items()],
          'releaseProof=False',flush=True)


def run(root,observer,archive):
    original = base.qualify
    fees = []
    def check(*args):
        original(*args)
        verify(*args)
        fees.append(args[2])
    with patch.object(base,'qualify',check):
        joint.run(root,observer,archive)
    assert fees==[84,74]


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
