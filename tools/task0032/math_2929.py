#!/usr/bin/env python3
"""Task0032, exact #2929 C27/C28 probes and controlled profile comparison.

Pass the original Canonical ZIP as the sole argument. No firmware changes.
Helper measurements include return, exclude caller, queue work and nested IRQs.
Profiles assume a fixed target rate at maximum, starting or ending at rest.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

from g1_helper_profile import BOARDS, authenticate_image
from linked_exact_floor import check_exact_floor
from linked_period_hint import run_period, unified_period_details
from linked_motion import CPU, Image

DIGEST = '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
COMMIT = '5d4b3a188efc128fde2696e277eb536787b5f308'


def exact_root(img, x):
    c = CPU(img)
    c.r[22:26] = x.to_bytes(4, 'little')
    c.r[2:18] = bytes(range(2, 18))
    c.r[28:30] = bytes((0x55, 0xaa))
    c.sreg = 128
    c.run(img.symbols['HAL::integerSqrt(long)'], limit=1000)
    assert int.from_bytes(c.r[24:26], 'little') == math.isqrt(x)
    assert c.r[1] == 0 and c.r[2:18] == bytes(range(2, 18)) and c.r[28:30] == bytes((0x55, 0xaa))
    assert c.flag(7) and not c.edges and not c.return_stack and c.sp == 0x21ff
    return c.cy


def profiles(img, period):
    # Reuse the stock C27 energy vectors in both directions. The end of a
    # deceleration is 0, the end of acceleration equals the target. Neither
    # endpoint executes HAL::integerSqrt in armQueuedEnergy.
    roots, periods = {}, {}
    output = []
    for q in period['profiles']:
        top = q['maximumRate']**2
        energies = list(range(0, top, 2*q['acceleration'])) + [top]
        if q['direction'] == 'decelerate':
            energies.reverse()
        costs = []
        for begin, end in zip(energies, energies[1:]):
            d = math.isqrt(begin) + math.isqrt(end)
            assert 0 < d <= 62500 and begin != end
            if d not in periods:
                periods[d] = run_period(img, img.symbols[period['symbol']], d)[0]
            if end not in (0, top) and end not in roots:
                roots[end] = exact_root(img, end)
            cycles = 0 if end in (0, top) else roots[end]
            costs.append((periods[d], cycles))
        assert len(costs) == q['slots'] and sum(x for x, _ in costs) == q['cycles']
        assert max(x for x, _ in costs) == q['maxCycles']
        out = (q['maximumRate'], q['acceleration'], len(costs), q['cycles'],
               sum(y for _, y in costs), max(x+y for x, y in costs))
        if q['direction'] == 'accelerate':
            output.append(out)
        else:
            assert q['direction'] == 'decelerate' and output[-1][:5] == out[:5]
            output[-1] += (out[5],)
    assert len(output) == 7
    return output


def summary(archive, board, evidence):
    img = Image(archive, board)
    with ZipFile(archive) as z:
        data = json.loads(z.read('summary.json'))
        assert data['sha'] == COMMIT and not data['failures']
        z.extract(board+'/build/Repetier.ino.elf', evidence)
        ramp = json.loads(z.read('task0032/linked-ramp.json'))
        assert ramp['candidate_sha'] == COMMIT
        old = ramp['boards'][board]['sharedPeriod']
    identity = authenticate_image(archive, board, img, data, evidence)
    p = unified_period_details(img, exhaustive_high=True)
    assert p['allDenominatorsExecuted'] and p['numericMismatches'] == 0
    assert [p['groups'][k]['cases'] for k in ('fallback','low','high')] == [512,7680,57344]
    assert p['tables'] == old['tables'] and p['symbol'] == old['symbol']
    for k in ('fallback','low'):
        assert p['groups'][k]['rowsSha256'] == old['groups'][k]['rowsSha256']
    f = check_exact_floor(img)
    assert f['cases'] == f['fast']['cases'] + f['fallback']['cases'] and f['numericMismatches'] == 0
    print(board, identity['elfSha256'], 'C27', json.dumps(p['groups'], sort_keys=True),
          'highUpper', p['highAcyclicOwnCyclesUpper'], 'C28', f, flush=True)
    result = profiles(img, p)
    print(board, 'vmax acc slots periodTotal rootTotal peakUp peakDown', result, flush=True)
    return p['groups'], f['fast'], f['fallback'], result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source = Path(sys.argv[1])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == DIGEST
    with tempfile.TemporaryDirectory() as work:
        reports = [summary(source, b, Path(work)) for b in BOARDS]
    assert len(reports) == 4 and all(r == reports[0] for r in reports)
    print('PASS 4 x 65536 C27, 4 x 8188 C28 + ramp roots, 4 x 14 paired arithmetic profiles')
