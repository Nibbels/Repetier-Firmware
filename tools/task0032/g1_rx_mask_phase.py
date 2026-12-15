#!/usr/bin/env python3
"""Classify the minimum RX reserve against foreground intervals in a checked sweep.

Input: one or more .stats from g1_rx_ring, beside the matching .z files.
No PC identification from duration alone. Half-open ranges, in CPU cycles.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from g1_rx_ring import orders


def audit(path):
    stats = json.loads(path.read_bytes())
    data = path.with_suffix('.z').read_bytes()
    doc = json.loads(zlib.decompress(data))
    rows = doc['rows']
    labels = orders(rows)
    results = stats.get('orders', [stats])
    assert len(labels) == len(results)
    for row, label, result in zip(rows, labels, results):
        assert result['job'] == path.with_suffix('.z').name
        assert row['status'] == result['status'] == 'completed'
        assert row['board'] == result['board'] == 'RF2000' and row['case'] == 'sweep'
        assert result['sha'] == doc['testedMerge'] and result['elf'] == doc['elf']
        assert result['stamp'] == row['inputFrameSha256']
        assert result['offset'] + 65536 == doc['work']['start']
        assert result['feed'] == doc['work']['feed'] and result['mode'] == doc['advance']
        rx = row['actualRx']
        reads = rx['byteReads']
        assert rx['offeredFrames'] == rx['udrReads'] == rx['softwareRingConsumedBytes'] == len(reads)
        assert not rx['softwareRingRemainingBytes'] and not rx['dorEvents']
        assert reads[result['index']]['readComplete'] == result['read']
        assert reads[result['index'] + 2]['complete'] == result['third']
        gaps = [(third['complete'] - first['readComplete'], i)
                for i, (first, third) in enumerate(zip(reads, reads[2:]))]
        gap = min(gaps)[0]
        assert gap == result['gap'] > 0 and (gap, result['index']) in gaps
        fg = row['actualForeground']
        for reserve, i in gaps:
            if reserve != gap:
                continue
            a, b = reads[i]['complete'], reads[i]['readComplete']
            assert b < reads[i+2]['complete'] and reads[i]['id'] == i
            slices = [(s, e) for s, e in fg['foregroundSlices'] if s <= a < e]
            masks = [(s, e) for s, e in fg['observedIclearIntervals'] if s <= a < e]
            assert len(slices) <= 1 and len(masks) <= 1
            overlap = None
            if slices and masks:
                s, e = masks[0]
                left, right = slices[0]
                overlap = [max(s, left), min(e, right)]
                assert overlap[0] <= a < overlap[1] <= b
            thermal = any(v['start'] <= a < v['end']
                          for v in fg['completedCalls']['Extruder::manageTemperatures()'])
            yield dict(sha=result['sha'], capture=sha256(data).hexdigest(), adc=result['adc'],
                       offset=result['offset'], feed=result['feed'], order=label, byte=i, gap=gap,
                       received=len(reads), wire=result['stamp'],
                       complete=a, read=b, foregroundMask=overlap, inThermalPass=thermal)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    for source in map(Path, sys.argv[1:]):
        for row in audit(source):
            print(json.dumps(row), flush=True)
