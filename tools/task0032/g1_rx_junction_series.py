#!/usr/bin/env python3
"""Summarize the #289 / shared-junction comparison from matched windows.

Pass all 20 JSON outputs of g1_rx_charge_windows.py and the two raw
RF2000v2 96-line offset-16000 captures, reference first. Equal-cycle TX
alternatives give bounds on a single offset's contribution to each mean.
"""
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys
import zlib

OFFSETS = (0, 320, 2048, 8000, 12000, 16000)
BOARDS = [('RF2000', 128, 75), ('RF2000', 96, 60), ('RF2000v2', 96, 60),
          ('RF2000', 48, 60), ('RF2000', 12, 60)]
BEFORE = 'b9137506e93b537b9f9953c8eebf504b9a688bee'
AFTER = '4a82ba75700707d3d1e98e1308a43d9e37410ece'


def relative(path, target):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == target['capture']
    row, = json.loads(zlib.decompress(data))['rows']
    x = [v['cycle'] for v in row['actualPlanner']['physicalXYZEdges']
         if v['generation'] > 0 and v['axis'] == 'X' and v['value']]
    pulses = row['extrusion']['pulses']
    assert [v['sign'] for v in pulses] == [1] * 391 + [-1] * 7
    assert [bisect_left(x, v['cycle']) for v in pulses[-7:]] == target['reverseAtX']
    steps = [s for s in row['newGenerationEnergyBoundaries']['records'] if s['consumedSlots']]
    assert len(x) == len(steps) == 3072
    return dict(secondReverseFromX3056=pulses[-6]['cycle'] - x[3055],
                periods=[s['consumedPeriod'] for s in steps[3053:3057]])


def series(paths, before, after):
    jobs = {}
    for path in paths:
        trials = json.loads(path.read_bytes())
        first = trials[0]
        key = (first['board'], first['count'], first['feed'], first['start'] - 65536)
        assert key not in jobs
        jobs[key] = trials
    output = []
    for board, n, feed in BOARDS:
        windows = []
        for start in OFFSETS if n > 48 else (0,):
            key = (board, n, feed, start)
            trials = jobs.pop(key)
            tie = key == ('RF2000', 96, 60, 320)
            assert len(trials) == (2 if tie else 1)
            if tie:
                orders = [t['candidate']['txOrder'] for t in trials]
                assert [v['order'] for v in orders] == ['complete-before-store', 'store-before-complete']
                assert all(v['cycle'] == 2826880 for v in orders)
            for t in trials:
                assert (t['board'], t['count'], t['feed'], t['start'] - 65536) == key
                assert not t['releaseProof'] and t['inputSha256'] == trials[0]['inputSha256']
                ref, test = t['reference'], t['candidate']
                assert ref['sha'] == BEFORE and test['sha'] == AFTER
                assert ref['txOrder'] is None and bool(test['txOrder']) == tie
                delta = t['delta']
                assert delta == {k: test['costs'][k] - v for k, v in ref['costs'].items()}
                assert delta['middle'] == sum(delta[k] for k in
                                              ('byCeiling', 'aboveCeilingPeriods', 'edgeRemainder'))
                change = key == ('RF2000v2', 96, 60, 16000)
                assert t['sameReversePositions'] == (not change)
                assert ref['reverseAtX'] == [3055, 3055 + int(change), 3064, 3069, 3071, 3072, 3072]
                assert test['reverseAtX'] == [3055, 3055, 3064, 3069, 3071, 3072, 3072]
                if change:
                    edge = [relative(before, ref), relative(after, test)]
                    assert [r['secondReverseFromX3056'] for r in edge] == [304, -729]
                    assert edge[0]['periods'] == edge[1]['periods'] == [5504, 5659, 5828, 6013]
            windows.append(trials)
        summary = {}
        for metric in windows[0][0]['delta']:
            values = [[t['delta'][metric] for t in window] for window in windows]
            summary[metric] = dict(lower=mean(map(min, values)), upper=mean(map(max, values)),
                                   positiveStarts=sum(min(v) > 0 for v in values))
        output.append(dict(board=board, count=n, feed=feed, starts=len(windows), delta=summary))
    assert not jobs
    return dict(groups=output, v2Edge=edge, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    files = list(map(Path, sys.argv[1:]))
    print(json.dumps(series(files[:-2], files[-2], files[-1])))
