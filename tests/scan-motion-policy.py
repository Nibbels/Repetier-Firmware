#!/usr/bin/env python3
"""Exercise the actual optional XY cap against exact rational physical bounds.

No motion/ISR emulation: this verifies unpublished preparation and rejection.
Default-zero and failed cap requests preserve both acceleration fields.
"""
from fractions import Fraction
import json
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def bits(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]


def unbits(value):
    return struct.unpack('<f', struct.pack('<I', value))[0]


def extract(source, signature):
    start = source.index(signature)
    begin = source.index('{', start)
    depth = 1
    at = begin + 1
    while depth:
        depth += (source[at] == '{') - (source[at] == '}')
        at += 1
    return source[start:at]


def scaled(value):
    result = f32(f32(262144.0 * f32(value)) / 16000000.0)
    return int(result) if 1 <= result < 16777216 else None


def reference(case):
    dx, dy, sx, sy, original, limit, flags, direct, primary_axis, primary = case
    if limit == 0:
        return original
    if limit < 100 or direct or not flags & 3 or flags & 12:
        return None
    if min(dx, dy) < 0 or primary <= 0 or primary_axis > 1 or (dx, dy)[primary_axis] != primary:
        return None
    result = original
    for steps, raw in ((dx, sx), (dy, sy)):
        if not steps:
            continue
        if steps > primary:
            return None
        if not (0x00800000 <= raw < 0x7f800000):
            return None
        scale = Fraction(unbits(raw))
        exact = Fraction(limit) * scale
        try:
            product = f32(float(exact))
        except OverflowError:
            return None
        if not 0 < product < float('inf'):
            return None
        if product >= 2147483648:
            continue
        axis_cap = int(unbits(bits(product) - 1))
        if not axis_cap:
            return None
        assert Fraction(axis_cap) <= exact
        result = min(result, axis_cap * primary // steps)
    return result if scaled(result) is not None else None


def main():
    source = (ROOT/'Repetier/MotionPlanner.cpp').read_text()
    helper = extract(source, 'bool MotionPlanner::limitXYAcceleration(')
    fixture = r'''
#include <cstdint>
#include <iostream>
#include "MotionNumericDomain.h"
enum {X_AXIS=0,Y_AXIS=1};
#define ACCELERATION_MIN_XY 100
struct PrintLine {
    static PrintLine direct;
    struct {uint32_t accelerationPrim;} lookahead;
    struct {uint32_t fAcceleration;} stepProfile;
    int32_t delta[4]{};
    int32_t stepsRemaining=0;
    uint8_t primaryAxis=0, flags=0;
    bool isXOrYMove()const{return flags&3;}
    bool isZMove()const{return flags&4;}
    bool isEMove()const{return flags&8;}
};
PrintLine PrintLine::direct;
struct Printer {
    static float scales[2];
    static float stepsPerMm(uint8_t axis){return scales[axis];}
};
float Printer::scales[2];
struct MotionPlanner {static bool limitXYAcceleration(PrintLine&,uint16_t);};
''' + helper + r'''
int main(){
    int32_t dx,dy,remaining; uint32_t sx,sy,old; unsigned limit,flags,direct,axis;
    while(std::cin>>dx>>dy>>sx>>sy>>old>>limit>>flags>>direct>>axis>>remaining){
        PrintLine local;
        PrintLine& move=direct?PrintLine::direct:local;
        move=PrintLine{};
        move.delta[0]=dx;move.delta[1]=dy;move.stepsRemaining=remaining;
        move.primaryAxis=axis;move.flags=flags;
        move.lookahead.accelerationPrim=old;move.stepProfile.fAcceleration=739;
        Printer::scales[0]=MotionNumericDomain::floatFromBits(sx);
        Printer::scales[1]=MotionNumericDomain::floatFromBits(sy);
        bool ok=MotionPlanner::limitXYAcceleration(move,limit);
        std::cout<<ok<<' '<<move.lookahead.accelerationPrim<<' '<<move.stepProfile.fAcceleration<<'\n';
    }
}
'''
    cases = []
    scales = [0.62, 0.62000006, 1.25, 80, 152.38, 160, 320, 1280, 65535.5, 102399.99]
    geometries = [(1, 0), (0, 1), (1000, 1000), (2000, 111), (111, 2000),
                  (2147483647, 2147483646), (2147483647, 1), (1, 2147483647), (137, 991)]
    for index, sx in enumerate(scales):
        for sy in (scales[index], scales[-index-1]):
            for dx, dy in geometries:
                for original in (62, 1000, 64000, 600000, 1023999936):
                    for limit in (0, 100, 500, 2000, 65535):
                        flags = bool(dx) + 2 * bool(dy)
                        cases.append((dx, dy, bits(sx), bits(sy), original, limit, flags, 0, int(dy > dx)))
    invalid = []
    for limit in (1, 99):
        invalid.append((10, 0, bits(160), bits(160), 64000, limit, 1, 0, 0))
    for flags in (0, 4, 5, 8, 9, 15):
        invalid.append((10, 0, bits(160), bits(160), 64000, 500, flags, 0, 0))
    for raw in (0, 1, bits(-1), 0x7fc00000, 0x7f800000, 0xff800000, 0x7f7fffff):
        invalid.append((10, 0, raw, bits(160), 64000, 500, 1, 0, 0))
    invalid.extend([(10, 0, bits(160), bits(160), 64000, 500, 1, 1, 0),
                    (10, 0, bits(160), bits(160), 64000, 500, 1, 0, 1),
                    (10, 0, bits(160), bits(160), 64000, 500, 1, 0, 2),
                    (0, 0, bits(160), bits(160), 64000, 500, 3, 0, 0)])
    cases.extend(invalid)
    cases = [(*case, max(case[:2])) for case in cases]
    # Real PrintLine deltas are signed. Refuse negative axis magnitudes and
    # inconsistent primary/remaining geometry without mutating either field.
    for dx, dy in ((-1, 10), (10, -1), (-2147483648, 10),
                   (10, -2147483648), (-1, -1)):
        cases.append((dx, dy, bits(160), bits(160), 64000, 500, 3, 0,
                      int(dy > dx), max(dx, dy)))
    for remaining in (-1, 0, 9, 11, 2147483647):
        cases.append((10, 0, bits(160), bits(160), 64000, 500, 1, 0, 0, remaining))
    cases.extend([(10, 11, bits(160), bits(160), 64000, 500, 3, 0, 0, 10),
                  (11, 10, bits(160), bits(160), 64000, 500, 3, 0, 1, 10)])
    with tempfile.TemporaryDirectory(prefix='scan-motion-policy-') as td:
        cpp, exe = Path(td)/'test.cpp', Path(td)/'test'
        cpp.write_text(fixture)
        subprocess.run(['g++', '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-I', str(ROOT/'Repetier'), str(cpp), '-o', str(exe)], check=True)
        result = subprocess.run([str(exe)], input=''.join(' '.join(map(str, case))+'\n' for case in cases),
                                stdout=subprocess.PIPE, text=True, check=True)
    rows = result.stdout.splitlines()
    assert len(rows) == len(cases)
    accepted = defaults = rejected = 0
    for case, row in zip(cases, rows):
        ok, actual, actual_scaled = map(int, row.split())
        expected = reference(case)
        assert bool(ok) == (expected is not None), (case, row, expected)
        if expected is None:
            rejected += 1
            assert actual == case[4] and actual_scaled == 739
            continue
        accepted += 1
        assert actual == expected and 62 <= actual <= case[4]
        if not case[5]:
            defaults += 1
            assert actual_scaled == 739
            continue
        assert actual_scaled == scaled(actual)
        primary = case[9]
        for steps, raw in ((case[0], case[2]), (case[1], case[3])):
            if steps:
                # This is the independent physical inequality, with exact
                # binary32 calibration interpreted as a rational number.
                assert Fraction(actual * steps, primary) <= case[5] * Fraction(unbits(raw))
    print(json.dumps({'cases': len(cases), 'accepted': accepted, 'zero_default_unchanged': defaults,
                      'rejected_without_mutation': rejected,
                      'assertions': 'exact rational per-axis acceleration bounds; geometry and calibrated scaling'}, indent=2))


if __name__ == '__main__':
    main()
