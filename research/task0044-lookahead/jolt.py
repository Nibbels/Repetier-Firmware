#!/usr/bin/env python3
"""Continuous one-axis reference. No timer, discretization or AVR cost estimate."""
from math import sqrt, isclose

A, V = 1000., 100.    # mm/s², mm/s
L = 192 / 152.38       # mm


def ramp(v, w, j):
    """Minimum distance and time for a speed change with a=0 at both ends."""
    dv = abs(w - v)
    seconds = (2 * sqrt(dv / j) if dv <= A*A/j else dv/A + A/j)
    return (v+w)*seconds/2, seconds


def greatest(low, high, fits):
    assert fits(low)
    if fits(high):
        return high
    for _ in range(60):
        mid = (low+high)/2
        if fits(mid):
            low = mid
        else:
            high = mid
    return low


def block(v, w, d, j):
    """Peak satisfying acceleration + optional cruise + braking distance."""
    def distance(p):
        return ramp(v, p, j)[0] + ramp(p, w, j)[0]
    peak = greatest(max(v, w), V, lambda x: distance(x) <= d + 1e-13)
    assert peak > 0
    return ramp(v, peak, j)[1] + ramp(peak, w, j)[1] + max(0., d-distance(peak))/peak


def zero_accel_at_joins(n, j):
    d = L/n
    # Symmetric straight only. Build the largest reachable boundary rates
    # from rest subject to zero acceleration at each end of each block.
    rates = [0.]
    for _ in range(n):
        v = rates[-1]
        rates.append(greatest(v, V, lambda w: ramp(v, w, j)[0] <= d))
    join = [min(rates[i], rates[n-i]) for i in range(n+1)]
    return sum(block(v, w, d, j) for v, w in zip(join, join[1:]))


def continuous(d, j):
    """Independent closed form and integration of the seven constant-j phases."""
    # Threshold at which both ramps reach full acceleration.
    if d < 2*A**3/j**2:
        peak = (d*sqrt(j)/2)**(2/3)
    else:
        peak = (sqrt((A*A/j)**2+4*A*d)-A*A/j)/2
    peak = min(peak, V)
    t = min(A/j, sqrt(peak/j))
    h = max(0., peak/(j*t)-t)
    c = max(0., d/peak-2*t-h)
    s = v = a = 0.
    for q, dt in ((j,t), (0,h), (-j,t), (0,c), (-j,t), (0,h), (j,t)):
        s += v*dt + a*dt**2/2 + q*dt**3/6
        v += a*dt + q*dt**2/2
        a += q*dt
        assert abs(a)<=A+1e-8 and -1e-8<=v<=V+1e-8
    assert isclose(s,d,rel_tol=1e-9) and abs(v)<1e-8 and abs(a)<1e-8
    return 4*t + 2*h + c


if __name__ == '__main__':
    for j in (50000., 250000., 800000.):
        for d in (.001,.01,.1,L,5.,20.,100.):
            assert isclose(continuous(d,j),block(0.,0.,d,j),rel_tol=1e-8)
        row = [zero_accel_at_joins(n, j) for n in (1, 2, 4, 8, 12, 24)]
        ideal = continuous(L,j)
        assert all(t>=ideal-1e-10 for t in row)
        print(f'{j/1000:g} m/s³: shared {1000*ideal:.3f} ms; '
              'a=0 at joins for 1/2/4/8/12/24 pieces [ms]',
              ' '.join(f'{1000*t:.3f}' for t in row))
