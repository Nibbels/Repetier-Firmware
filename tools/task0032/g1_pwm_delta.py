#!/usr/bin/env python3
"""Pair two full-duty g1_pwm_compare or two partial-duty g1_pwm_hold reports.

For each group, compare like wire payloads, rate and phase only. The RX
margin is the least observed FIFO2 pair slack, in 16 MHz CPU cycles.
Multiple TX orders must be evaluated separately, never silently averaged.
"""
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
import sys

from g1_pwm_compare import ORIGINAL, HALF, JOBS, PHASES, KEY_ELF, KEYS


def summary(rows):
    out = dict(n=len(rows),margin=min(v['rx'] for v in rows),
               backlog=max(v['backlog'] for v in rows),
               adcAtMinimum=sum(v['critical']['adcPublication'] for v in rows),
               reverseExceptions=[(v['spec'],v['negative']) for v in rows if v['negative']!=7])
    if 'speed' in rows[0]:
        out.update({k:mean(r[k] for r in rows) for k in ('speed','middle','variation','lead')})
    if 'edges' in rows[0]:
        out.update(highCycles=mean(x for r in rows for x in r['highCycles']),
                   period=mean(x for r in rows for x in r['periods']),
                   edges=sorted({r['edges'] for r in rows}))
    return out


def pair(before, after):
    assert not before['releaseProof'] and not after['releaseProof']
    assert before['pin']['archive']==ORIGINAL
    left, right = before['rows'], after['rows']
    assert ('run' in before)==('run' in after)
    result = dict(releaseProof=False,groups=[])
    if 'run' in before:
        assert before['run']==24 and after['run'] in (28,30)
        if after['run']==30:
            assert after['pin']['testedMerge']==KEYS and after['pin']['elf']==KEY_ELF
        else:
            assert after['pin']['archive']==HALF
        assert before['riseBefore122ms'] and after['riseBefore122ms']
        expected = JOBS + [(m,t) for m in ('fixed','ramp') for t in PHASES]
        for doc in (before,after):
            assert doc['busy']==sum(x['busy'] for x in doc['rows'])
            assert doc['window']==sum(x['window'] for x in doc['rows'])
            assert doc['percent']==100*doc['busy']/doc['window']
        result['compbPercent'] = [before['percent'],after['percent']]
        speeds = [100*(y['speed']/x['speed']-1) for x,y in zip(left,right) if 'speed' in x]
        assert len(speeds)==21
        result.update(gainMeanPercent=mean(speeds),gainRangePercent=[min(speeds),max(speeds)],
                      faster=sum(v>0 for v in speeds),
                      middleFaster=sum(y['middle']>x['middle'] for x,y in zip(left,right) if 'middle' in x))
    else:
        assert after['pin']['archive']==HALF
        expected = [(f,t) for t in PHASES for f in (60,75)]
        for row in left+right:
            assert row['order'] is None
            row.update(spec=(row['feed'],row['offset']),rx=row['critical']['gap'],negative=row['reverse'])
    groups = defaultdict(list)
    for spec,x,y in zip(expected,left,right,strict=True):
        assert tuple(x['spec'])==spec==tuple(y['spec'])
        assert x['wire']==y['wire'] and x['rx']>0 and y['rx']>0
        groups[spec[:-1]].append((x,y))
    for k,items in groups.items():
        a,b = zip(*items)
        result['groups'].append(dict(group=k,before=summary(a),after=summary(b),
                                     rxLarger=sum(y['rx']>x['rx'] for x,y in items),
                                     rxSmaller=sum(y['rx']<x['rx'] for x,y in items),
                                     backlogSmaller=sum(y['backlog']<x['backlog'] for x,y in items)))
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(pair(*(json.loads(Path(p).read_bytes()) for p in sys.argv[1:])),indent=2))
