"""Disjoint G1-window ledger for the three heated XEF replays.

Invoke as task0032-xef-real.py. TARGET_SHA and ZIP_SHA are checked by its
underlying server replay. Observed costs only, no re-timed execution claim.
"""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import g1_stream_linked as stream


# Reviewed single-pulse graph and disassembly in the X-group experiment.
ELF = {
    'RF1000': 'e07ddcf805389d5be1ab777eb7aea30ab5eb91dd6946674b542ac2556d62513d',
    'RF2000': 'a21af3b85ae9041d15991d1f692f8ba1fb344fee3474ce30ebf590782346739f',
    'RF2000v2': '307fb4dddddd747b9255afe6da20fd202e53be3b5aa36f7a0d34c21b96008806',
    'RF2000-X44': 'b0d264367b8022de6dd4062f49a91d51010dfeab787e6ae01941549e2db35a2c',
}


def measure(row, mode):
    work = row['commandExecutionCosts']
    assert [w['line'] for w in work] == list(range(15, 271))
    a, b = work[63]['end'], work[191]['end']
    costs = stream.attribute_window(row['actualForeground'], row['actualCommands'],
                                    row['irqSpans'], a, b)['exclusiveObservedCycles']
    assert sum(costs.values()) == b-a
    assert costs['g1Execution'] == sum(x['ownCycles'] for x in work[64:192])

    top, children = [], []
    for r in row['irqSpans']:
        assert 0 <= r['start'] < r['end']
        if not r['nested']:
            assert not top or top[-1]['end'] <= r['start']
            top.append(r)
            children.append([])
        else:
            assert top and top[-1]['vector'] == 17 and r['vector'] != 17
            assert top[-1]['start'] <= r['start'] < r['end'] <= top[-1]['end']
            children[-1].append(r)
    for sub in children:
        sub.sort(key=lambda r:r['start'])
        assert all(x['end'] <= y['start'] for x,y in zip(sub,sub[1:]))
    starts = [r['start'] for r in top]
    edges = [e for e in row['actualPlanner']['physicalXYZEdges'] if e['axis']=='X' and e['value']]
    tags = [e['generation'] for e in edges]
    assert tags == [p['generation'] for p in row['armedPrimaryPeriods']]
    labels, selected = {}, set()
    counts = Counter()
    for i, e in enumerate(edges):
        t = e['cycle']
        pos = bisect_right(starts, t)-1
        assert pos>=0 and top[pos]['vector']==17 and starts[pos] < t < top[pos]['end']
        assert pos not in labels
        inner = 0<i<len(edges)-1 and tags[i-1] == tags[i] == tags[i+1]
        labels[pos] = 'inner' if inner else 'edge'
        if 79<=tags[i]<=206:
            assert e['sign']==1
            selected.add(pos)
        if a <= t < b:
            counts[labels[pos]] += 1
            counts['generation'+str(tags[i])] += 1

    def inside(r):
        return max(0, min(b, r['end']) - max(a, r['start']))

    # Separately group the 128 moves by their generation, independent of
    # what the queue has dispatched by either boundary of the time span.
    # Per-handler graph floor from task0032-x-group-floor.py, same ELF.
    expected = {'v2-75':1219, 'v1-100':3901, 'v2-100':3901, 'v2-20k':2145}[mode]
    assert len(selected)==expected
    floor = 673 if row['board']=='RF1000' else 670
    def own_ticks(idx):
        r = top[idx]
        return r['end']-r['start']-sum(c['end']-c['start'] for c in children[idx])
    assert min(map(own_ticks,selected))>=floor
    tagged = sum(map(own_ticks,selected))
    assert {t for t in tags if 79 <= t <= 206} == set(range(79,207))
    extra = [i for i in range(min(selected),max(selected)+1) if top[i]['vector']==17 and i not in selected]
    assert all(i not in labels for i in extra)
    no_x = sum(map(own_ticks,extra))
    if row['board']=='RF2000' and mode=='v1-100':
        assert tagged+no_x==6342340 and costs['g1Execution']==3928122
    vectors, calls, split = Counter(), Counter(), Counter()
    rx_costs = Counter()
    for pos,(r,sub) in enumerate(zip(top,children)):
        if not inside(r):
            continue
        assert a<=r['start']<r['end']<=b  # foreground to foreground, no cut handler
        v = r['vector']
        own = inside(r)-sum(map(inside,sub))
        assert own>0
        calls[v] += 1
        vectors[v] += own
        if v==25:
            rx_costs[own] += 1
        if v==17:
            split[labels.get(pos,'noX')] += own
        for child in sub:
            calls[child['vector']] += 1
            vectors[child['vector']] += inside(child)
            if child['vector']==25:
                rx_costs[inside(child)] += 1
    assert sum(vectors.values()) == costs['irq']
    assert sum(split.values()) == vectors[17]
    assert counts['edge'] + counts['inner'] == sum(a<=e['cycle']<b for e in edges)
    generations = sorted(int(k[10:]) for k in counts if k.startswith('generation'))
    assert generations == list(range(generations[0],generations[-1]+1))
    fg = b-a-costs['irq']-costs['g1Execution']
    rest = fg + costs['irq'] - split['inner']
    assert rest+split['inner']+costs['g1Execution']==b-a
    assert sum(rx_costs.values())==calls[25] and sum(k*v for k,v in rx_costs.items())==vectors[25]
    # A conditional design budget, not the elapsed time. Keep current
    # single-pulse outside paths and minimum observed RX price only.
    goal = {'v2-75':16000000*128//(75*16), 'v1-100':4096000,
            'v2-100':4096000, 'v2-20k':128*22*800}[mode]
    rx = 128*(19 if mode=='v1-100' else 22)*min(rx_costs)
    ceiling = goal - expected*floor - rx
    assert 0 < ceiling < costs['g1Execution']
    return dict(board=row['board'], mode=mode, start=a, end=b, elapsed=b-a,
                generationRange=[generations[0],generations[-1]], edge=counts['edge'],
                inner=counts['inner'], calls=dict(calls), irq=dict(vectors), timer1=dict(split),
                foregroundOther=fg, g1=costs['g1Execution'], observedRemainder=rest,
                targetCycles=goal, taggedX=expected, taggedXOwn=tagged, vectorFloor=floor,
                taggedNoX=no_x, taggedNoXCalls=len(extra),
                rxCosts=dict(rx_costs), projectedRX=rx, g1Ceiling=ceiling,
                releaseProof=False)


if __name__ == '__main__':
    script = Path(__file__).with_name('task0032-xef-real.py')
    if not __debug__:
        raise SystemExit('assertions required')
    assert sha256(script.read_bytes()).hexdigest()=='55967972162f14620cb3527b2d1a366691a026b41c0ffead3cc46bc326c666da'
    evidence, archive, board, mode = sys.argv[1:]
    image = Path(evidence)/board/'build/Repetier.ino.elf'
    assert sha256(image.read_bytes()).hexdigest() == ELF[board]
    checked = []
    real = stream.trial

    def observe(*args, **kwargs):
        row = real(*args, **kwargs)
        assert row['board'] == board
        result = measure(row, mode)
        print('DISJOINT', json.dumps(result,sort_keys=True), flush=True)
        checked.append(result)
        return row

    with patch.object(stream, 'trial', observe):
        runpy.run_path(str(script), run_name='__main__')
    assert len(checked)==1
