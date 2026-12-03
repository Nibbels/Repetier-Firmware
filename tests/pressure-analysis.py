#!/usr/bin/env python3
"""Bounded pressure service regressions and independent double-precision oracle.

No plant or hardware claim: the C++ implementation uses float even on the
host, matching AVR's precision. The retained Python research estimator has
separate implementation and its own fixed-knot QR reference tests.
"""
import importlib.util
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True


def load_reference():
    spec = importlib.util.spec_from_file_location('reference_hinge', ROOT / 'tools/scan-hinge-fit.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixtures():
    cases = []
    rng = random.Random(20261203)
    for offset in (-30000, 0, 30000):
        for baseline in (-4000, 0, 650, 4000):
            for slope in (1, 16, 32):
                z = [offset + v for v in (-250, -200, -175, -150, -125, -75, -25, 0)]
                c = offset - 100.25
                cases.append({'kind': 'rounded_sharp', 'tuples': [(x, round(baseline-slope*max(0, c-x))) for x in z]})
    for _ in range(96):
        offset = rng.choice((-25000, 0, 25000))
        baseline = rng.randrange(-2000, 2001)
        slope = rng.uniform(2, 28)
        c = offset - rng.uniform(100, 120)
        loaded = sorted(rng.sample(range(-280, -135), 5))
        free = sorted(rng.sample(range(-90, 1), 4))
        z = [offset + value for value in loaded + free]
        cases.append({'kind': 'irregular_noisy', 'tuples': [
            (x, round(baseline-slope*max(0, c-x) + rng.uniform(-1, 1))) for x in z]})
    for slope in (-15, 0, 15):
        z = list(range(-250, 1, 25))
        cases.append({'kind': 'affine', 'tuples': [(x, 650+slope*x) for x in z]})
    # Kinks at data coordinates test strict support vs a closed split.
    for c in (-175, -150, -125, -100, -75):
        z = list(range(-250, 1, 25))
        cases.append({'kind': 'boundary', 'tuples': [(x, 650-16*max(0, c-x)) for x in z]})
    # The larger trace is for slowly relaxing physical cases. Exercise its
    # actual numerical capacity with long loaded support and large origins.
    for count in range(20, 25):
        for offset in (-30000, 0, 30000):
            for baseline in (-4000, 0, 650, 4000):
                for slope in (1, 16, 32):
                    z = [offset + 25*(i-count+1) for i in range(count)]
                    c = offset - 100.25
                    cases.append({'kind': 'capacity_edge', 'tuples': [
                        (x, round(baseline-slope*max(0, c-x))) for x in z]})
        z = [25*(i-count+1) for i in range(count)]
        cases.append({'kind': 'capacity_min_free', 'tuples': [
            (x, round(650-4*max(0, -37.5-x))) for x in z]})
    # Three loaded locations can cluster near one signed-16 limit while the
    # free endpoint is far away. A raw-second-moment subtraction would lose
    # the tiny suffix variance; the shared centered kernel must retain it.
    for z, c in (([-32768, -32767, -32766, -20000, 0, 32767], -32765.75),
                 ([-32768, -32767, -32766, -32764, 32766, 32767], -32765.75),
                 ([32760, 32761, 32762, 32764, 32765, 32767], 32762.25)):
        for baseline in (-30000, 650, 30000):
            for slope in (4, 16, 32):
                cases.append({'kind': 'int16_cluster', 'tuples': [
                    (x, round(baseline-slope*max(0, c-x))) for x in z]})
    for count in range(20, 25):
        z = [round(-32768 + i*65535/(count-1)) for i in range(count)]
        c = (z[-4]+z[-3])/2 + 0.25
        for slope in (0.125, 0.5, 1):
            cases.append({'kind': 'full_domain', 'tuples': [
                (x, round(28000-slope*max(0, c-x))) for x in z]})
    for count in (5, 20, 24):
        z = [round(-32767 + i*65534/(count-1)) for i in range(count)]
        for slope in (-1, 0, 1):
            cases.append({'kind': 'full_domain_null', 'tuples': [(x, slope*x) for x in z]})
    assert all(-32768 <= z <= 32767 and -32768 <= p <= 32767
               for case in cases for z, p in case['tuples'])
    return cases


def main():
    reference = load_reference()
    cases = fixtures()
    with tempfile.TemporaryDirectory(prefix='pressure-analysis-') as td:
        binary = Path(td) / 'pressure-analysis'
        subprocess.run(['g++', '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-I', str(ROOT/'Repetier'), str(ROOT/'tests/pressure-analysis.cpp'),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
        payload = ''.join(str(len(case['tuples'])) + '\n' + ''.join(
            f'{z} {p}\n' for z, p in case['tuples']) for case in cases)
        result = subprocess.run([str(binary), 'fit'], input=payload, text=True,
                                stdout=subprocess.PIPE, check=True)
    rows = result.stdout.splitlines()
    assert len(rows) == len(cases)
    accepted = 0
    maximum_z_difference = 0.0
    maximum_sse_difference = 0.0
    for index, (case, line) in enumerate(zip(cases, rows)):
        fields = line.split()
        status = fields[0]
        z, baseline, slope, sse = map(float, fields[1:])
        fit = reference.fit_hinge([(-x, -p) for x, p in case['tuples']],
                                  model='A', min_left_distinct=2)
        expected = fit['status'] == 'fitted' and fit['support']['distinct_strictly_below_c'] >= 2 and fit['support']['distinct_strictly_above_c'] >= 3
        assert (status == 'Ready') == expected, (index, case['kind'], status, fit)
        if not expected:
            continue
        accepted += 1
        z_difference = abs(z + fit['c'])
        sse_difference = abs(sse - fit['sse'])
        maximum_z_difference = max(maximum_z_difference, z_difference)
        maximum_sse_difference = max(maximum_sse_difference, sse_difference)
        # Float publication includes a large machine-coordinate origin;
        # this numerical tolerance is < 0.01 step, not a sensor tolerance.
        assert z_difference < 0.01, (index, z, fit['c'], z_difference)
        assert math.isclose(sse, fit['sse'], abs_tol=0.02, rel_tol=0.005), (index, sse, fit['sse'])
        assert math.isclose(baseline, -fit['b'], abs_tol=0.02, rel_tol=0.00001)
        assert math.isclose(slope, fit['q'], abs_tol=0.0001, rel_tol=0.0001)
    print(json.dumps({'cases': len(cases), 'identified': accepted,
                      'max_z_difference_steps': maximum_z_difference,
                      'max_sse_difference': maximum_sse_difference,
                      'scope': 'float host vs independently verified double reference; no physical accuracy claim'}, indent=2))


if __name__ == '__main__':
    main()
