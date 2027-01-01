"""Outstanding wire completions at controller entry, healthy buffered V1.

Only the five-command sender, a single M105 and its five successors.
The checks synthesize legal wire times, not firmware execution histories.
"""
from bisect import bisect_right
import json

from .windows import FRAME as F, credit_edges, geometry, profile


def ack(i):
    return len(b'ok %d\r\n' % i)


def terms(data, m):
    """Unroll the sender's max recurrence back to the predecessor of m."""
    result = {}
    for j in range(-1, 6):
        remaining = sum(len(data[i]) for i in range(m + j, m + 6))
        intervening = sum(ack(i) for i in range(m + j - 4, m + 1))
        result[j] = 1 + remaining - intervening
    return result


def limits(data, m, g):
    """Upper counts if R >= LF(m) + g frames. No extra pauses."""
    if type(g) is not int or g < 0:
        raise ValueError('Need a nonnegative lower bound in whole frames')
    c = terms(data, m)
    tail = sum(len(data[i]) for i in range(m + 1, m + 6))
    run = tail - ack(m)
    return dict(credit=max(0, max(c[j] for j in range(6)) - g),
                predecessor=max(0, max(c.values()) - g),
                anyStart=max(0, run - g, max(c[j] for j in range(1, 6)) - g))


def send(data, m, lf, hold=None):
    """Forward schedule independent of terms. All times in CPU clocks."""
    hold = hold or {}
    end = -900 * F  # prior wire idle, through m-2
    ends = []
    for i in range(m - 5, m + 1):
        assert lf[i] - lf[i - 1] >= ack(i) * F
    for i in range(m - 1, m + 6):
        start = max(end, lf[i - 5] + F) + hold.get(i, 0)
        end = start + len(data[i]) * F
        if i <= m:
            assert end + ack(i) * F <= lf[i]
        else:
            ends.extend(range(start + F, end + 1, F))
    return ends


def remaining(ends, r):
    # A completion exactly at R is old. Its reception still needs checking.
    n = len(ends) - bisect_right(ends, r)
    return n, ends[-1] - r - (n - 1) * F if n else 0


def grants(m, j):
    """Leave a large gap before LF(m+j-5), then transmit ACKs back to back."""
    k = m + j - 5
    lf = {i: (i - k) * 100 * F for i in range(m - 6, k + 1)}
    for i in range(k + 1, m + 1):
        lf[i] = lf[i - 1] + ack(i) * F
    return lf


def check():
    data = profile()
    geometry(data)
    assert F == 640 and max(credit_edges(data, 5).values()) == 95
    result = {}
    for m in (58, 109, 160, 211):
        c = terms(data, m)
        for j in c:
            lf = grants(m, j)
            ends = send(data, m, lf)
            assert ends[-1] - lf[m] == max(c[h] for h in range(j, 6)) * F
            # R sweeps all phases after all credits are already available.
            for g in (1, 49, 67):
                top = limits(data, m, g)
                for phase in range(F):
                    n, z = remaining(ends, lf[m] + g * F + phase)
                    assert n <= top['predecessor' if j == -1 else 'credit']
                    assert z <= F
        # A long voluntary hold *before* M105, then an uninterrupted stream.
        lf = grants(m, 5)
        for lag in (0, 5 * F - 1, 5 * F):
            lf[m] = (len(data[m]) + ack(m)) * F + lag
            ends = send(data, m, lf, {m: -lf[m - 5] - F})  # S = 0
            n, z = remaining(ends, lf[m] + 67 * F)
            assert n == (21 if m == 58 else 16) - lag // F and z <= F
        after_tx = (ack(m + 1) + 1) * F
        assert after_tx > 4084
        result[m] = dict(terms=list(c.values()), nextStartMin=after_tx,
                         **{str(g): limits(data, m, g) for g in (1, 49, 67)})
    lf = grants(58, 0)
    for d, wanted in ((9600, 16), (9601, 17)):
        assert remaining(send(data, 58, lf, {58: d}), lf[58] + 67 * F)[0] == wanted
    lf = grants(211, 5)
    assert remaining(send(data, 211, lf, {216: 1}), lf[211] + F) == (15, 641)
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    print(json.dumps(check(), sort_keys=True))
