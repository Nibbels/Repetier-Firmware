"""Read-only RF2000 #289 repeat/IRQ diagnostic on the two previously verified credit captures.

python3 -B g1_rx_repeat_cost.py paired-48-60.z paired-96-60.z
Only the named captured paths are covered. No simulator, modified firmware or predicted speed.
"""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import zlib

CAPTURES = {48: '4cf87d21ceaa2e1dbffb4c6d1ce29cc75bfa7e499276dc0e886d2259f55ec4f6',
            96: '6956eaaf967e0b641a00ed8e02c149a0427c339041214a3912cb19c3c07ab35c'}
ELF = 'ceed04314283535668ee5d04997ff87527c7703653423b31f1612ced61cca371'
MERGE = '248fdb4d20639d72e07b82ef6e265c29e270464a'
EXPECTED = {48: (20, 20, 7), 96: (40, 31, 24)}


def measure(row, n):
    p = row['actualPlanner']
    assert row['status'] == 'completed' and not row['releaseProof']
    pubs = p['publications']
    per = 3072 // n
    assert [a['generation'] for a in pubs] == list(range(1, n+1))
    assert all(a['deltaSigned'] == [per, 0, 0, per//8] and a['remaining'] == per for a in pubs)
    assert len(p['logicalCommits']) == n and all(c['published'] for c in p['logicalCommits'])
    tails = {a['line']: a for a in p['oldTailTransactions']}
    reps = {a['line']: a for a in p['repeatTransactions']}
    assert len(tails) == len(p['oldTailTransactions']) == n-1
    assert len(reps) == len(p['repeatTransactions'])
    assert set(reps) == {a['generation'] for a in pubs if 'repeatOf' in a}
    outer = [s for s in row['irqSpans'] if not s['nested']]
    timer1 = {s['start']: s['end'] for s in outer if s['vector'] == 17}
    nested = sorted((s['start'], s['end']) for s in row['irqSpans'] if s['nested'])
    assert all(a[1] <= b[0] for a, b in zip(nested, nested[1:]))
    fg = row['actualForeground']['foregroundSlices']
    calls = {(c['line'], c['kind']): c for c in p['completedCalls']}
    totals = defaultdict(Counter)
    windows = []
    for line, new in enumerate(pubs, 1):
        prep = calls[line, 'MotionPlanner::prepareCheckedMove(']
        update = calls[line, 'MotionPlanner::updateLookahead(']
        grid = calls[line, 'MoveQueue::extendLookahead(']
        assert prep['end'] <= update['start'] < update['end'] <= new['cycle'] <= grid['start']
        kind = 'first'
        if line > 1:
            t = tails[line]
            prev = update['lookahead']['candidate']['snapshot']
            assert prev == t['before'] and prev['immutableHex'] == pubs[line-2]['immutableHex']
            assert t['countAtCommit'] >= 3 and not update['lookahead']['tailActivatedDuringCall']
            identical = prev['immutableHex'] == new['immutableHex']
            assert identical == (prev['maximumRate'] == new['maximumRate'])
            kind = 'equalAlreadyPaired' if identical else 'changedCeiling'
            if line in reps:
                kind = 'repeat'
                r = reps[line]
                assert identical and new['repeatOf'] == line-1 and r['slot'] == prev['slot'] == new['slot']
                assert t['after'] == r['before'] and r['draft']['immutableHex'] == new['immutableHex']
                assert r['count'] == new['countBefore'] == new['countAfter'] >= 3
                assert r['before']['endRate'] == r['draft']['startRate'] > 0
                assert r['after']['endRate'] == 0 and r['after']['flags'] == 32
                assert r['before']['joinFlags'] == (r['after']['joinFlags'] | 2)
                assert [s['offset'] for s in t['stores']] == [57, 56, 0]
                assert [s['offset'] for s in r['stores']] == [57, 56, 0, 1]
                assert not any(s['interruptsEnabled'] for s in t['stores']+r['stores'])
                a, b = t['end'], r['maskStart']
                assert a <= update['end'] < b < r['end'] == new['cycle']
                irqs = [s for s in outer if a <= s['start'] < b]
                assert all(s['end'] <= b for s in irqs)
                windows.append((b-a, r['count'], t['countAtCommit']-r['count'],
                                len(irqs), sum(s['vector'] == 17 for s in irqs), r['before']['endRate']))
            elif identical:
                assert prev['flags'] == 32 and new['countAfter'] == new['countBefore']+1
        costs = {}
        for label, e in (('checked', prep), ('pair', update), ('grid', grid)):
            own = sum(min(y,e['end'])-max(x,e['start']) for x,y in fg if x < e['end'] and e['start'] < y)
            assert own == e['ownBodyCycles'] > 0
            costs[label] = own
        totals[kind].update(count=1, **costs)
    assert tuple(totals[k]['count'] for k in ('repeat','equalAlreadyPaired','changedCeiling')) == EXPECTED[n]
    gaps, counts, drops, any_irq, t1, fixed = zip(*windows)
    assert min(drops) >= 0
    steps = [e for e in row['newGenerationEnergyBoundaries']['records'] if e['consumedSlots']]
    assert len(steps) == 3072
    timer = defaultdict(Counter)
    for i, e in enumerate(steps):
        g, b, a = e['consumedGeneration'], e['before'], e['after']
        assert g == b['generation'] == i//per+1 and e['consumedSlots'] == 1
        start, end = e['start'], e['end']
        assert timer1[start] == end
        c = e['timerCommit']
        q = c['calls'][0]
        assert q['symbol'] == 'StepExecutor::performQueueMove()' and not c['stepperWaitAfter']
        probe = c['reads'][1]
        assert probe['address'] == 132 and start < probe['cycle'] < end
        inner = nested[bisect_left(nested,(start,)):bisect_left(nested,(end,))]
        assert all(y <= end and not x < probe['cycle'] < y for x,y in inner)
        own = end-start-sum(y-x for x,y in inner)
        to_probe = probe['cycle']-start-sum(y-x for x,y in inner if x < probe['cycle'])
        extra = c['finalTop']-q['returnValue']
        assert 0 < to_probe <= own and extra >= 0
        kind = 'inner'
        if (i+1) % per == 0:
            kind = 'terminal' if g == n else 'repeat' if g+1 in reps else 'newSlot'
            if g < n:
                assert a['generation'] == g+1 and to_probe == 592
                assert (a['activePointer'] == b['activePointer']) == (kind == 'repeat')
                assert a['profile']['remaining'] == per
        else:
            assert a['generation'] == g
        timer[kind].update(count=1, own=own, beforeSample=to_probe, topExtension=extra,
                           middleTopExtension=extra if 768 <= i < 2304 else 0)
    assert timer['repeat']['count'] == len(reps) and timer['newSlot']['count'] == n-1-len(reps)
    for v in timer.values():
        v['meanOwn'] = round(v['own']/v['count'],2)
    return dict(count=n, physicalSlots=n-len(reps), gridTransactions=len(p['gridTransactions']),
                plannerOwnCycles=totals, timer1Cycles=timer, windowAfterPairBeforeRepeatMask=dict(
                    ticks=[min(gaps), max(gaps)], minimumDepth=min(counts), maximumDepthDrop=max(drops),
                    windowsWithInterrupt=sum(map(bool,any_irq)), windowsWithTimer1=sum(map(bool,t1)),
                    timer1Calls=sum(t1), fixedThenReopened=Counter(fixed)))


def analyze(path):
    raw = path.read_bytes()
    h = sha256(raw).hexdigest()
    if h not in CAPTURES.values():
        raise ValueError(f'Unrecognized original capture: {path}')
    doc = json.loads(zlib.decompress(raw))
    n = doc['work']['count']
    assert CAPTURES[n] == h and doc['testedMerge'] == MERGE and doc['elf'] == ELF
    assert doc['board'] == 'RF2000' and doc['credit'] == 127 and not doc['releaseProof']
    assert doc['work']['feed'] == 60 and doc['advance'] == 'on' and doc['kind'] == f'credit-{n}'
    row, = doc['rows']
    return dict(capture=h, **measure(row,n))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('capture', nargs='+', type=Path)
    data = [analyze(path) for path in arg.parse_args().capture]
    assert len({r['count'] for r in data}) == len(data)
    print(json.dumps(dict(merge=MERGE, elf=ELF, results=data, releaseProof=False,
        scope='Observed CPU clocks, nested IRQs excluded. Middle X intervals 768..2303. Interrupt presence does not prove a read of the tail. No predicted savings.'), indent=2))
