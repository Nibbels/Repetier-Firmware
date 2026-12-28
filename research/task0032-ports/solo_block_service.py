"""Supply-independent signed E balance for the F5880 mixed Solo job.

This calculation does not derive service from the measured event times.
It assumes the linked COMPA contract, the queued clock and the stated
geometry. Test the clock, geometry and handoff hypotheses separately.
"""
from bisect import bisect_left, bisect_right
from fractions import Fraction
from math import isqrt
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from solo_booking import AUTO, CAP, UNIT, V_MAX, timing
from solo_block_geometry import geometry
from solo_block_envelope import G
from solo_ramp_floor import lower

CLOCK = 16_000_000
Q = 65536
PROFILES, BASE = geometry()[1:]
N = PROFILES[-1][0]
SMALL = min(r[-1] for r in PROFILES)
LARGE = max(r[-1] for r in PROFILES)
assert (N, len(BASE), SMALL, LARGE, CAP) == (6392, 734, 147, 152, 34)
assert V_MAX == CLOCK // 1071 == 14939 and G == 457140


def ceil(x, y):
    return -(-x // y)


def spans(n, base, ends):
    # A publication at index i is between rise i and rise i+1. Of
    # the d+1 touched steps count only complete interior gaps. Skip
    # the first step of every G1, even on a continuous junction.
    interior = np.ones(n+1, dtype=np.int64)
    interior[0] = 0
    for pos in [0, *ends[:-1]]:
        interior[pos+1] = 0
    c = interior.cumsum()
    # a[k] counts bookings with index strictly below k.
    a = np.insert(np.bincount(base, minlength=n+1).cumsum(), 0, 0)
    assert a[-1] == len(base) and c[-1] == n-len(ends)
    for d in range(n+1):
        size = n+1-d
        plus = (a[1+d:]-a[:size]).max()
        minus = (a[d:-1]-a[1:size+1]).min() if d else 0
        count = (c[d:]-c[1:size+1]).min() if d else 0
        yield d, int(count), int(plus), int(minus)


def projection(h, slope, prefix):
    # h is the old lead for positive excursions, the new one for negative.
    # Prior lead >= floor(gain*root/Q), so h bounds its energy from above.
    # At zero the formula also covers an initial rest with no publication.
    maximum = ceil((h+1)*Q, SMALL)**2-1
    elapsed = 0
    times = [0]
    for distance in range(1, N+2):
        speed = min(V_MAX, isqrt(maximum+distance*slope)) if slope else V_MAX
        # Both roots at this gap are at most speed. A rest triangle
        # uses a denominator no larger than sqrt(acceleration).
        assert isqrt(G//2) <= 2*speed
        elapsed += ceil(CLOCK, speed)+prefix
        times.append(elapsed)
        # Lead hysteresis can round up but cannot increase the old cap.
        delta = min(CAP, ceil(speed*LARGE, Q))-h
        yield delta, times


def balance(shape, price, prefix, ratio, slope):
    # Start just before the last crossing into a run with oriented
    # balance >=2. Neither a pulse nor a direction change starts one.
    # The old lead cancels all intermediate lead updates by telescoping.
    first, block, drain = (price[k] for k in ('first','block','drain'))
    assert (first,block,drain) == (19585,6666,18530)
    assert 0 <= ratio <= UNIT
    peak = [1,1]
    duration = [0,0]
    for h in range(CAP+1 if slope else 1):
        for (d, m, plus, minus), (change, time) in zip(shape, projection(h,slope,prefix), strict=True):
            # The m smallest gaps are at the largest distances from
            # the anchoring endpoint. Do not assign time to a join.
            elapsed = time[d+1]-time[d+1-m]
            # Charge a pulse due at the right boundary only *after*
            # a simultaneous publication. E has no negative base here.
            paid = max(0, ceil(elapsed-first,block))
            for side, base in enumerate((plus+ceil(plus*ratio,UNIT), -minus)):
                increase = base+change
                bound = 1+increase-paid
                peak[side] = max(peak[side],bound)
                if bound >= 2:
                    # After this many pulses the balance is at most 1.
                    duration[side] = max(duration[side],first+(increase-1)*block)
    assert peak[0] <= 16382 and -peak[1]-CAP >= -32765
    return (-peak[1],peak[0]), tuple(duration)


def terminal(price, prefix, ratio, slope):
    # Specialize the same argument to the last lead publication.
    # Here j=N, E_j=0, L_j=0. Moving towards the past by one step
    # adds the gap from X[i+1] to X[i+2] unless a G1 ends at i+1.
    first,block,drain = (price[k] for k in ('first','block','drain'))
    ends = {item[0] for item in PROFILES}
    high = low = 1
    elapsed = 0
    for d in range(N+1):
        i = N-d
        if d>=2 and i+1 not in ends:
            v = min(V_MAX,isqrt((d-1)*slope)) if slope else V_MAX
            elapsed += ceil(CLOCK,v)+prefix
        plus = len(BASE)-bisect_left(BASE,i)
        minus = len(BASE)-bisect_right(BASE,i)
        v = min(V_MAX,isqrt((d+1)*slope)) if slope else V_MAX
        lead = min(CAP,ceil(v*LARGE,Q))
        paid = max(0,ceil(elapsed-first,block))
        high = max(high,1+plus+ceil(plus*ratio,UNIT)-paid)
        low = max(low,1+lead-minus-paid)
    return (-low,high), drain+(max(low,high)-1)*block


def transfer():
    # Bound a non-grid quantization between the ordinary X chords.
    # Common physical junction speed, normal binary32 projections.
    # Upper and exact distances must lie within the declared envelope
    # relative to n times the common X pitch.
    lo, hi = Fraction(999999,1000000), Fraction(1000368,1000000)
    err = Fraction(1,1<<23)
    # Full speed uses a division and a multiplication. Projection uses
    # reciprocal and two multiplications. Round each way independently.
    factor = hi/lo*((1+err)/(1-err))**5
    assert factor < Fraction(2501,2500)
    assert (1+err)**3*V_MAX < V_MAX+1
    assert all(min(a[1],b[1])<=31 for a,b in zip(PROFILES,PROFILES[1:]))
    short = isqrt(31*G)
    assert short == 3764
    # x is the nominal rate of the shorter side. The other raw rate
    # is below (x+1)*factor, and the same ratio applies in reverse.
    assert (short+1)*(factor-1) < 2
    # Both nominal rates differ by <= 2. At any reached root r<=old,
    # floor(new*r/old)-r = floor((new-old)*r/old) is in [-2,2].
    # Losing the old fractional energy costs less than one more root.
    high = short+2
    assert G + 3*2*(high+1) <= 480000
    return 480000


def run(root, archive):
    prefix = lower(root,archive)[17]
    with ZipFile(archive) as z:
        _, price = timing(z)
    assert prefix == 338
    jump = transfer()
    shape = list(spans(N,BASE,[r[0] for r in PROFILES]))
    assert sum(N+1-d for d, *_ in shape) == 20_438_421
    # Signed balance, maximum time continuously beyond one step in
    # the forward/backward directions, terminal balance, drain deadline.
    expected = {
        (None,0,0):       ((-35,39),(1039483,239563),(-35,3),245174),
        (None,0,AUTO):    ((-35,40),(1246129,239563),(-35,4),245174),
        (G,0,0):        ((-5,9),(386215,52915),(-4,1),38528),
        (G,0,AUTO):     ((-5,10),(466207,52915),(-4,1),38528),
        (G,prefix,0):   ((-5,7),(186235,46249),(-4,1),38528),
        (G,prefix,AUTO):((-5,8),(239563,46249),(-4,1),38528),
        (jump,prefix,0):   ((-5,7),(192901,52915),(-4,1),38528),
        (jump,prefix,AUTO):((-5,8),(252895,52915),(-4,1),38528),
    }
    for args, reference in expected.items():
        slope,credit,ratio = args
        result = balance(shape,price,credit,ratio,slope)+terminal(price,credit,ratio,slope)
        print(args,result,flush=True)
        assert result == reference
    print('20,438,421 index pairs, 8 conditional bounds, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Supply clean source at 1b16d032 and Arduino #2995 ZIP')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
