#!/usr/bin/env python3
"""Recompute minimum RX reserve and UDR-to-reader peak from two sets of 40 traces.

Use a #289 reference directory with paired-{fixed,ramp}-64/, a directory
containing the ten unpacked rx-phase parts, the candidate archive and its
trial name. All receipts must have passed g1_rx_ring.py on their own build.
"""
import argparse
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from zipfile import ZipFile
import zlib

from g1_rx_grant_series import PHASES
from g1_rx_mask_phase import audit

REFERENCE = ('248fdb4d20639d72e07b82ef6e265c29e270464a',
             'ceed04314283535668ee5d04997ff87527c7703653423b31f1612ced61cca371')


def read(root, pin, trial, adc, feed, t, pwm_start=64):
    name = f'RF2000.sweep.on.{feed}' + (f'.p{t}' if t else '') + '.stats'
    p, = root.glob(f'**/{trial}-{adc}-{pwm_start}/{name}')
    data = json.loads(p.read_bytes())
    rows = data.get('orders', [data])
    events = list(audit(p))
    assert 1 <= len(rows) <= 2 and len(events) >= len(rows)
    assert all(e['received'] == 10108 for e in events)
    if trial != 'paired':
        assert events == [json.loads(v) for v in p.with_suffix('.jsonl').read_text().splitlines()]
    doc = json.loads(zlib.decompress(p.with_suffix('.z').read_bytes()))
    for v, raw in zip(rows, doc['rows'], strict=True):
        assert v['mode'] == 'on' and v['offset'] == t and v['feed'] == feed and v['B'] == pwm_start
        assert v['adc'] == trial+'-'+adc and v['status'] == 'completed' and v['releaseProof'] is False
        assert (v['sha'], v['elf']) == pin[:2]
        if len(pin) == 3:
            assert doc['archiveSha256'] == pin[2]
        per = raw['actualPeripherals']
        assert per['initialState']['timer0Ocr'] == [0, pwm_start]
        assert [v['due'] for v in per['actualPwmServices']] == list(
            range(64*(pwm_start+1),raw['elapsedCycles']+1,4096))
        reads = raw['actualRx']['byteReads']
        times = [x['cycle'] for x in raw['actualForeground']['rxCommittedReads']]
        assert len(reads) == len(times) == 10108 and all(x < y for x, y in zip(times, times[1:]))
        peak = max(i+1-bisect_left(times, b['readComplete']) for i, b in enumerate(reads))
        assert 0 < peak == v['peak'] <= 255
    stamp, = {v['stamp'] for v in rows}
    return dict(minimum=min(v['gap'] for v in rows), peak=max(v['peak'] for v in rows),
                stamp=stamp, orders=len(rows), events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'outputs', 'archive'):
        parser.add_argument(name, type=Path)
    parser.add_argument('trial')
    parser.add_argument('--candidate-pwm-start', type=int, choices=(64,159), default=64)
    a = parser.parse_args()
    assert a.trial.isalnum() and a.trial != 'paired'
    with ZipFile(a.archive) as z:
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and len(meta['targets']) == 4
        elf = sha256(z.read('RF2000/build/Repetier.ino.elf')).hexdigest()
        assert elf == meta['targets']['RF2000']['elf_sha256']
    pin = meta['sha'], elf, sha256(a.archive.read_bytes()).hexdigest()
    result = dict(reference=REFERENCE, candidate=pin, candidatePwmStart=a.candidate_pwm_start, releaseProof=False, series={})
    for adc, feed, gap, peak in [('fixed', 75, 199, 149), ('ramp', 60, 156, 104)]:
        pairs = []
        for t in PHASES:
            old = read(a.reference, REFERENCE, 'paired', adc, feed, t)
            new = read(a.outputs, pin, a.trial, adc, feed, t, a.candidate_pwm_start)
            assert old['stamp'] == new['stamp'] and old['orders'] == 1
            pairs.append(dict(start=t, reference=old, candidate=new))
        assert len(pairs) == 20
        series = dict(pairs=pairs)
        for key in ('reference', 'candidate'):
            v = [r[key] for r in pairs]
            series[key] = dict(minimum=min(r['minimum'] for r in v), median=median(r['minimum'] for r in v),
                               peak=max(r['peak'] for r in v), orders=sum(r['orders'] for r in v))
        ref = series['reference']
        assert (ref['minimum'], ref['peak']) == (gap, peak)
        diffs = [r['candidate']['minimum']-r['reference']['minimum'] for r in pairs]
        series.update(gain=sum(d > 0 for d in diffs), equal=diffs.count(0), loss=sum(d < 0 for d in diffs))
        result['series'][adc] = series
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
