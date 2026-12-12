"""Two-grid research oracle. Scalar bounds only. No AVR implementation."""
from fractions import Fraction as F
from math import sqrt

Q = 4096  # units per (mm/s)^2, experimental
MAX = 31250**2


def grid(x, y):
    """Squared primary steps/mm for ideal XY with both axes at 160 steps/mm."""
    return F(160**2 * max(x, y)**2, x*x + y*y)


def project(value, old, new):
    """Round down once, using full rational squared scales."""
    return value * new.numerator * old.denominator // (new.denominator * old.numerator)


def check_transfers():
    axis, diagonal = grid(1, 0), grid(1, 1)
    original = 6400**2
    assert original / axis == 40**2 and original / diagonal == 2*40**2
    assert project(original, axis, diagonal) == 20480000
    # Flooring the two planned energies independently can speed up a join.
    v2 = F(401, 25600)
    assert int(v2*axis) / axis > int(v2*diagonal) / diagonal
    assert project(int(v2*diagonal), diagonal, axis) == 400
    assert project(1, axis, diagonal) == 0  # one-sided rest needs a barrier policy
    # Enumerate admissible destination energies independently of project().
    scales = [axis, diagonal, grid(3, 2), grid(4, 3), grid(16, 15)]
    cases = 0
    for old in scales:
        for new in scales:
            for e in range(129):
                got = project(e, old, new)
                best = max(j for j in range(2*e+1) if F(j)/new <= F(e)/old)
                assert got == best
                cases += 1
    print(f"PASS {cases} transfers, X to diagonal: copied 40 -> "
          f"{sqrt(original/diagonal):.5f} mm/s, projected 40 -> 40")


def solve(scales, gains, caps):
    # All caps in physical squared velocity. The initial and final caps
    # are zero. Local mechanical junction limits are inputs to this test.
    n = len(gains)
    assert len(scales) == n and len(caps) == n+1 and caps[0] == caps[-1] == 0
    cost = [project(g, s, F(Q)) for g, s in zip(gains, scales)]
    u = [int(c*Q) for c in caps]
    assert all(0 <= x < 2**32 for x in cost+u)
    for i in reversed(range(n)):
        u[i] = min(u[i], u[i+1]+cost[i])
    for i in range(n):
        u[i+1] = min(u[i+1], u[i]+cost[i])
    # Independent exact all-pairs envelope in physical units. Along a
    # simple path quantization loses less than one unit per edge and cap.
    pos = [F(0)]
    for g, s in zip(gains, scales):
        pos.append(pos[-1]+g/s)
    for i in range(n+1):
        exact = min(c + abs(pos[i]-pos[k]) for k, c in enumerate(caps))
        assert 0 <= exact*Q-u[i] < n+1
    return u


def path(label, scales):
    drops = [2*int(1000*sqrt(s)) for s in scales]
    n = len(scales)
    caps = [0] + [20**2 if j%13 == 0 else 100**2 for j in range(1,n)] + [0]
    return check_path(label, scales, [16]*n, drops, [int(s*100**2) for s in scales], caps)


def prepared_path(label, rows, witness=None):
    """Use actual XY step distances, independent of rounded planner length.
    Pointwise maximum and acceleration are from prepareCheckedMove. There
    is no mechanical corner law in this isolated conversion test.
    """
    import struct

    def binary32(bits):
        return F(struct.unpack("<f",struct.pack("<I",bits))[0])

    assert len(rows) == 48
    scales, steps, drops, ceilings, distances = [], [], [], [], []
    for n, x, y, acceleration, peak in rows:
        squared_distance = binary32(x)**2 + binary32(y)**2
        assert squared_distance > 0 and n > 0 and 0 < peak <= 31250 and acceleration > 0
        scales.append(n**2 / squared_distance)
        distances.append(squared_distance)
        steps.append(n)
        drops.append(2*acceleration)
        ceilings.append(peak**2)
    limits = [v/s for v,s in zip(ceilings, scales)]
    caps = [0] + [min(a,b) for a,b in zip(limits, limits[1:])] + [0]
    assert len(set(scales)) > 1 and len(set(steps)) > 1
    def record(i,e,result):
        if witness is None:
            return
        # Clear only the powers of two from the binary32 distances.
        # The C++ replay must also work without a general GCD routine.
        a = distances[i]*steps[i+1]**2
        b = distances[i+1]*steps[i]**2
        common = max(a.denominator,b.denominator)
        n,d = int(a*common),int(b*common)
        assert F(n,d) == scales[i+1]/scales[i]
        assert 0 < d < 2**63 and d <= 2*n and n <= 2*d
        witness.append((n,d,e,result))

    return check_path(label, scales, steps, drops, ceilings, caps, record)


def check_path(label, scales, steps, drops, ceilings, caps, record=None):
    n = len(scales)
    ratios = [b/a for a,b in zip(scales,scales[1:])]
    changed = [r for r in ratios if r != 1]
    compact = sum(max(r.numerator,r.denominator) <= 65535 for r in changed)
    # Form coefficients with arbitrary precision here. This measures
    # eligibility only, not the AVR cost of obtaining the coefficient.
    unit = 1<<31
    coeff = [int(r*unit) for r in ratios]
    attempts, ambiguous = [0,0], [0,0]

    def transfer(e,j,phase):
        exact = project(e,scales[j],scales[j+1])
        r = ratios[j]
        if r != 1:
            if record:
                record(j,e,exact)
            attempts[phase] += 1
            k = coeff[j]
            low, high = e*k//unit, (e*k+max(0,e-1))//unit
            if not (F(1,2) <= r <= 2) or (r != 2 and low != high):
                ambiguous[phase] += 1
            else:
                assert low == exact
        return exact

    gains = [d*length for d,length in zip(drops, steps)]
    u = solve(scales, gains, caps)
    e = 0
    trace, owner = [], []
    independent_rises = 0
    maxloss = 0
    for i, s in enumerate(scales):
        planned_in = project(u[i], F(Q), s)
        planned_out = project(u[i+1], F(Q), s)
        # When a predecessor arrived slightly low, keep the same physical
        # upper bound and clamp forward reachability from the actual entry.
        assert 0 <= e <= planned_in <= MAX
        out = min(planned_out, e+gains[i])
        assert abs(e-out) <= gains[i] and out <= MAX
        assert e/s <= caps[i] and planned_out <= MAX
        d = drops[i]
        assert max(out, e) <= ceilings[i]
        for left in reversed(range(steps[i])):
            trace.append(e)
            owner.append(i)
            after = min(e+d, out+d*left, ceilings[i])
            assert abs(e-after) <= d
            e = after
        assert e == out and e/s <= caps[i+1]
        if i+1 < n:
            dest = scales[i+1]
            independent_rises += project(u[i+1], F(Q), dest)/dest > planned_out/s
            incoming = transfer(e,i,0)
            assert bool(e) == bool(incoming)  # nominal test paths have no one-sided rest
            assert incoming/dest <= e/s < (incoming+1)/dest
            maxloss = max(maxloss, sqrt(e/s)-sqrt(incoming/dest))
            e = incoming
    assert e == 0
    trace.append(0)
    # Once braking is requested, keep the true remaining energy even at
    # a scale change. Check each resulting pulse against the nominal path.
    for cut, start in enumerate(trace):
        e = start
        for k in range(cut, len(owner)):
            if not e:
                break
            j = owner[k]
            e = max(0, e-drops[j])
            if k+1 < len(owner) and owner[k+1] != j:
                transferred = transfer(e,j,1)
                assert bool(e) == bool(transferred)
                e = transferred
            assert e <= trace[k+1]
        assert not e
    print(f"Ratios {label}: {compact}/{len(changed)} changed fit u16, "
          f"{len(set(changed))} distinct, Q31 fallback nominal {ambiguous[0]}/{attempts[0]} "
          f"braking {ambiguous[1]}/{attempts[1]}")
    print(f"PASS {label}: {len(trace)} stops, independently rounded rises "
          f"{independent_rises}, max downward join error {maxloss:.8f} mm/s")
    return independent_rises


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    check_transfers()
    assert not path("same", [grid(1,0)]*48)
    path("alternating", [grid(1,0),grid(1,1)]*24)
    assert path("changing", [grid(16,i%17) for i in range(48)])
