#!/usr/bin/env python3
"""Task0044 diagonal in both Solo images. Warm V2 planner fixture, no wire or heating."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
from math import isqrt
from pathlib import Path
import runpy
import re
from unittest.mock import patch
from zipfile import ZipFile
import consumers
import sys
from types import ModuleType, SimpleNamespace

from consumers import BOARD, inputs


def load(root, archives):
    inputs(root, archives)
    folder = root / 'tools/task0044'
    sys.path[:0] = [str(folder), str(root / 'tools/task0032'), str(root / 'tools/avr-motion-diagnostics'),
                    str(root / 'research/task0044-lookahead')]
    # Pins.h: X/Y on PF0/PF6 and E0 on PA4 stay. Z STEP is PF3 (already
    # enabled by DDRF=0xcb) instead of PL3. PL1 is still Z DIR.
    path = folder / 'task0044_admission_timer.py'
    module = ModuleType(path.stem)
    module.__file__ = str(path)
    sys.modules[path.stem] = module
    source = path.read_text()
    for before, after in (("cpu.img.board == 'RF1000'", "cpu.img.board == 'RF2000-X44'"),
                          ("(0x10a, 0x0a)", "(0x10a, 0x02)")):
        assert source.count(before) == 1
        source = source.replace(before, after)
    exec(compile(source, path, 'exec'), vars(module))
    return runpy.run_path(str(folder / 'task0044-advance-attribution.py'))


def verify(report, published, moves, events):
    assert report['case'] == 'diagonal' and report['prefill'] == 20
    assert report['interruptedEmpty'] == 0 and report['stopped']
    assert len(published) == len(moves) == report['moves']
    base = x = 0
    for i, (p, move) in enumerate(zip(published, moves), 1):
        assert p['line'] == move['line'] == i and p['tick'] < move['tick']
        assert p['base'] == move['base'] and p['x'] == move['x']
        # The single-axis projection cannot apply to the diagonal.
        assert p['x'] in (5, 6)
        assert p['gain'] == 128 * report['advance'] * 65536 // (250 * 1000 * p['x'])
        base += move['base']
        x += move['x']
        # Absolute 0.002 mm E at 256 steps/mm and 0.05 mm XY at 152.38
        # steps/mm on each 45-degree projection. Round using integer math.
        assert base == (128 * i + 125) // 250
        assert x == (isqrt(2 * (7619 * i) ** 2) // 1000 + 1) // 2, (i, x)
    assert x == report['x'] == report['y']
    lead = pending = net = issued = peak = 0
    reductions = {}
    reverse = []
    directions = Counter()
    latest = -1
    for e in events:
        assert latest < e['tick'] <= report['endCycle']
        latest = e['tick']
        assert e['before'] == pending
        if e['kind'] == 'pulse':
            assert e['delta'] in (-1, 1)
            directions[e['delta']] += 1
            net += e['delta']
            pending -= e['delta']
            if e['delta'] < 0:
                assert reductions[e['request']] == e['line']
                reverse.append(e['line'])
        else:
            pending += e['delta']
            assert pending == e['after']
            if e['kind'] == 'lead':
                lead += e['delta']
                if e['delta'] < 0:
                    reductions[e['tick']] = e['line']
            else:
                assert e['kind'] == 'base' and e['delta'] == 1
                issued += 1
        assert lead == e['lead'] and issued + lead == net + pending
        peak = max(peak, abs(pending))
    assert lead == pending == 0 and net == issued == base == report['eNet']
    assert (directions[1], directions[-1]) == (report['eForward'], report['eReverse'])
    return peak, reverse


def controls(report, published, moves, events):
    # Shift a base step from G1 1 to 2 on both sides of the queue, or
    # corrupt only one lead value. Both leave the final net E unchanged.
    def shift(rows):
        assert rows[0]['base'] == 1 and rows[1]['base'] == 0
        return [dict(rows[0], base=0), dict(rows[1], base=1), *rows[2:]]

    for changed in ((shift(published), shift(moves), events),
                    (published, moves, [dict(events[0], lead=events[0]['lead'] + 1), *events[1:]])):
        try:
            verify(report, *changed)
        except AssertionError:
            continue
        raise AssertionError('accepted compensated error')


def replay(d, archive, advance, count=1000):
    m = d['admission']
    image = m['prepare_image'](m['avr'], m['avr'].Image(archive, BOARD))
    args = SimpleNamespace(case='diagonal', prefill=20, gap_after=0, expect_single_scale=False,
                           mode='normal', moves=count, advance=advance)
    out = StringIO()
    with redirect_stdout(out):
        cpu = d['timed']['trial'](image, args, cpu_type=lambda img: d['Observe'](
            img, skip_cap=set(), carry=0., legacy_reentry=False))
    report = json.loads(out.getvalue())
    trace = report, cpu.published, cpu.moves, cpu.events
    peak, reverse = verify(*trace)
    controls(*trace)
    print(archive.name, advance, report['endCycle'], 'peak', peak, 'reverse', reverse, flush=True)
    return trace


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Assertions required')
    root, arduino, native = map(Path, sys.argv[1:4])
    level = int(sys.argv[4])
    assert level in (0, 20, 30)
    count = int(sys.argv[5])
    if len(sys.argv)==6:
        d=load(root.resolve(), (arduino, native))
    else:
        build,left,right=sys.argv[6:]
        assert re.fullmatch('[a-f0-9]{40}',build)
        assert left!=right and all(re.fullmatch('[a-f0-9]{64}',pin) for pin in (left,right))
        with patch.multiple(consumers,SHA=build,DIGESTS=(left,right)):
            d=load(root.resolve(), (arduino, native))
        with ZipFile(native) as n:
            linked=json.loads(n.read('overflow-readiness.json'))
            assert linked['testedMerge']==build and linked['sha256']==left
    assert count == 1000 or (count == 35 and level == 30)
    assert replay(d, arduino, level, count) == replay(d, native, level, count)
