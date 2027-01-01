"""N58 after a voluntary hold. Bound byte completions strictly after R.

Run with assertions, optionally with Arduino #3006 and Native #1442 ZIPs
to recheck the linked ACK path. The default checks the inequalities only.
"""
import json
from pathlib import Path
import sys

from .credit_reg import F, ack, limits, profile

BASE = 82 + 19 + 1070 + 729  # E58 through TX head, includes the final RX of N58
RX, WRITE = 82, 42
TAIL = 95


def required(g, k, wait=0):
    """Minimum extra CPU clocks before selection, given TX idle after UDR."""
    if not (type(g) is int and 65 <= g <= 70 and type(k) is int and 16 <= k <= 18
            and type(wait) is int and wait >= 0):
        raise ValueError('Expected g in 65..70, k in 16..18, nonnegative TX idle')
    last = (TAIL - k - ack(58) - g) * F - WRITE - wait - 1
    if last < 1:
        return 0
    # Maximum of t - RX*floor((t-1)/F) before the strict cutoff.
    # A completion exactly at t is conservatively left uncharged.
    q = (last - 1) // F
    peak = last - RX * q
    if q:
        peak = max(peak, q * F - RX * (q - 1))
    return max(0, peak + 1 - BASE)


def earliest(extra):
    """First t consistent with the previously charged RX services."""
    t = BASE + extra
    while True:
        bound = BASE + extra + RX * ((t - 1) // F)
        if t >= bound:
            return t
        t = bound


def count(g, extra, wait=0):
    # No later credit delay. A binding credit is checked independently.
    elapsed = earliest(extra) + WRITE + (ack(58) + g) * F + wait
    return max(0, TAIL - elapsed // F)


def full_window(k):
    """Alternative work certificate for 76 TX, paid B and RX through R."""
    stop = (TAIL - k) * F
    peak, where = max((t - RX * ((t - 1) // F) - 232 * ((t - 1) // 4096) - 76 * 74, t)
                      for t in range(1, stop))
    return peak + 1, where


def check():
    data = profile()
    assert F == 640 and ack(58) == len(data[58]) == 7
    assert sum(len(data[i]) for i in range(59, 64)) == TAIL
    assert earliest(0) == 2146 and (len(data[58]) + ack(58)) * F + 2146 + WRITE == 11148
    result = {}
    for g in range(65, 71):
        assert limits(data, 58, g)['credit'] <= 3
        assert count(g, 0) == 85 - g
        row = {}
        for k in (16, 17, 18):
            row[k] = required(g, k)
            assert row[k] == max(0, 558 * (88 - g - k) - 1860)
            for wait in range(0, 8 * F + 1):
                d = required(g, k, wait)
                assert count(g, d, wait) <= k
                if d:
                    assert count(g, d - 1, wait) == k + 1
        result[g] = row
    assert result[67] == {16: 930, 17: 372, 18: 0}
    assert [count(67, d) for d in (0, 371, 372, 929, 930)] == [18, 18, 17, 17, 16]
    assert count(67, 0, 1011) == 17 and count(67, 0, 1012) == 16
    whole = {k: full_window(k) for k in result[67]}
    assert whole == {16: (35756, 50559), 17: (35198, 49919), 18: (34745, 49152)}
    return dict(preTX=result, throughR=whole, conditional=True)


def archives(paths):
    from . import current_floor
    a, b = (current_floor.check(Path(path), pin)
            for path, pin in zip(paths, current_floor.PINS, strict=True))
    assert a == b and current_floor.base.RX_CYCLES == RX
    wire, _, _, pub, first, lf = a[1][58]
    assert (wire, pub - wire, first - pub, lf - first) == (7 * F, BASE, WRITE, 7 * F)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (1, 3):
        raise SystemExit(__doc__)
    if len(sys.argv) == 3:
        archives(sys.argv[1:])
    print(json.dumps(check(), sort_keys=True))
