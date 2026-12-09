#!/usr/bin/env python3
"""Independent physical-Y target oracle; not production code or a motion replay."""
import math
import random
import struct


def f32(v):
    return struct.unpack('<f', struct.pack('<f', v))[0]


def bits(v):
    return struct.unpack('<I', struct.pack('<f', v))[0]


def from_bits(v):
    return struct.unpack('<f', struct.pack('<I', v))[0]


def reference_reserve(steps):
    # Exact rational value of the stored binary32 calibration.
    numerator, denominator = steps.as_integer_ratio()
    return (20 * numerator + denominator - 1) // denominator


def split_reserve(steps):
    # Candidate arithmetic in binary32; for steps >= 4 the fraction is a
    # multiple of 2^-21, and 5 * that numerator is < 2^24, so fraction*20
    # is exactly representable. Integer part uses uint32 in AVR production.
    whole = int(steps)
    fraction_steps = f32(f32(steps - f32(whole)) * 20)
    lower = int(fraction_steps)
    return 20 * whole + lower + int(fraction_steps > lower)


def target(max_steps, steps):
    # This oracle intentionally denies an impossible clearance. No motion
    # or alternative target on invalid limits.
    if not math.isfinite(steps) or not 4 <= steps < 655360 or max_steps <= 0:
        return None
    reserve = reference_reserve(steps)
    return max_steps - reserve if max_steps >= reserve else None


def main():
    # 70.05 stored as binary32 exposes under-reservation by naive ceilf.
    s = f32(70.05)
    assert math.ceil(f32(20*s)) == 1401
    assert reference_reserve(s) == split_reserve(s) == 1402
    rng = random.Random(51)
    values = [f32(4), f32(5), f32(80), f32(100), f32(4.761875 * 32), f32(655355)]
    # Wider than the current admitted XY domain; include binary32 neighbors
    # of rational whole/20 boundaries and deterministic random encodings.
    for i in range(4, 20):
        center = bits(f32(2**i))
        values.extend(from_bits(center+j) for j in range(-4, 5) if 4 <= from_bits(center+j) < 655360)
    for i in range(100000):
        values.append(from_bits(rng.randrange(bits(4.0), bits(655360.0))))
        center = bits(f32(rng.randrange(80, 13107100)/20.0))
        values.extend(from_bits(center+j) for j in (-1, 0, 1) if 4 <= from_bits(center+j) < 655360)
    for steps in values:
        reserve = reference_reserve(steps)
        assert split_reserve(steps) == reserve
        assert target(reserve-1, steps) is None
        assert target(reserve, steps) == 0
        assert target(reserve+123, steps) == 123
    print(f'PASS: exact 20 mm reserve against rational oracle, {len(values)} binary32 scales; short-limit controls')
    steps = f32(4.761875*32)
    for name,length,offset in [('RF1000',245,0),('RF2000 dual',245,0.1),('RF2000v2',290,0),('RF2000-X44 (single)',245,0)]:
        maximum = int(f32(steps*f32(f32(length)+f32(offset))))
        destination = target(maximum, steps)
        assert destination is not None
        assert maximum-destination == reference_reserve(steps)
        print(f'{name}: nominal Y length {length}, tool allowance {offset}, physical limit {maximum} steps, target {destination} steps ({destination/steps:.5f} mm), reserve {(maximum-destination)/steps:.5f} mm')
    assert target(1, steps) is None and target(0, steps) is None
    for invalid in (math.nan, math.inf, -1.0, 0.0):
        assert target(10000, invalid) is None
    print('PASS: invalid calibration/short limits; oracle only, not a physical endpoint test')


if __name__ == '__main__':
    main()
