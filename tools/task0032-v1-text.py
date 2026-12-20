"""Attribute the existing all75 Timer1 measurement by linked text symbol.

Read the instruction timeline after each simulation call. Never alter its
clock, code or IRQ selection. The unmodified replay performs its own checks.
"""
from bisect import bisect_right
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import g1_stream_linked as stream


def resolver(text):
    symbols = []
    for line in text.splitlines():
        p = line.split(maxsplit=3)
        if len(p) == 4 and p[2] in ('T', 't', 'W', 'w'):
            start, size = int(p[0], 16), int(p[1], 16)
            if size:
                symbols.append((start, start+size, p[3]))
    symbols.sort()
    starts = [a for a, _, _ in symbols]

    @lru_cache(None)
    def name(pc):
        i = bisect_right(starts, pc)-1
        if i < 0 or pc >= symbols[i][1]:
            return 'outside'
        return symbols[i][2].split('(')[0].replace('StepExecutor::', '')
    return name


def own_time(seq, end, nested, name):
    """Charge pre-instruction times and remove all nested durations."""
    # The interpreter records the interrupted PC once more at RETI.
    # This snapshot at the deadline is not another instruction.
    if seq[-1][0] == end:
        seq = seq[:-1]
    gaps = sorted(nested, reverse=True)
    t0 = seq[0][0]
    assert 0 < t0 <= 10
    parts = Counter(entry=t0)
    for (a, pc, *_), (b, *_) in zip(seq, seq[1:]+[(end,)]):
        ticks = b-a
        pos = a
        while gaps and gaps[-1][0] < b:
            x, y = gaps.pop()
            assert pos <= x < y <= b
            pos = y
            ticks -= y-x
        assert 1 <= ticks <= 5, (hex(pc), a, b, ticks)
        parts[name(pc)] += ticks
    assert not gaps
    assert sum(parts.values()) == end-sum(b-a for a,b in nested)
    return parts


def report(detail, row, rows):
    work = row['commandExecutionCosts']
    start, end = work[63]['end'], work[191]['end']
    present = [v for v in row['irqSpans'] if not v['nested']]
    total = sum(max(0, min(end,v['end'])-max(start,v['start'])) for v in present)
    timer = []
    detail['irq_split'](row, start, end, total, timer)
    rises = [v for v in row['actualPlanner']['physicalXYZEdges'] if v['axis']=='X' and v['value']]
    expected = detail['charge'](timer, rises)
    assert len(timer) == len(rows)
    starts = [a for a, *_ in timer]
    events = defaultdict(list)
    for r in rises:
        if 79 <= r['generation'] <= 206:
            i = bisect_right(starts,r['cycle'])-1
            assert i >= 0 and r['cycle'] < timer[i][1]
            events[r['generation']].append(i)
    assert list(events) == list(range(79,207))
    groups = {}
    for ids in events.values():
        assert len(ids) in (9,10)
        groups[ids[0]], groups[ids[-1]] = 'first','last'
        for i in ids[1:-1]:
            groups[i] = 'interior'
    totals = defaultdict(Counter)
    activated = {a['generation']:a for a in row['actualPlanner']['activations']}
    successor = {ids[-1]:g+1 for g,ids in events.items()}
    horizons = Counter()
    quotients = Counter()
    for i, ((a,b,own,_), (first,last,parts,h)) in enumerate(zip(timer,rows)):
        assert (a,b,own) == (first,last,sum(parts.values()))
        if min(groups) <= i <= max(groups):
            totals[groups.get(i,'noX')].update(parts)
            if i in successor:
                act = activated[successor[i]]
                if not a <= act['cycle'] < b:
                    horizons['deferred'] += 1
                    continue
                ceiling = act['maximumRate']**2
                drop = 2*act['acceleration']
                assert 1 <= ceiling <= 31250**2 and 0 < drop < 2048000000
                exact = (ceiling-1)//drop+1
                quotients[exact] += 1
                fits = 0 < h < 4096 and drop < 1<<20
                if fits:
                    assert 0 < h*drop < 1<<32
                    assert (0 <= h*drop-ceiling < drop) == (h == exact)
                key = ('no_hint' if not fits else 'hit' if h == exact else 'miss')
                horizons[key] += 1
    assert sum(horizons.values()) == 128
    print('HORIZON',row['board'],dict(horizons),'exact',dict(quotients),flush=True)
    assert {k:sum(v.values()) for k,v in totals.items()} == expected['motionOwn']
    for k,v in totals.items():
        print('TEXT_COST',row['board'],k,expected['motionCalls'][k],
              json.dumps(dict(v.most_common())),flush=True)


def controls():
    seq = [(5,68),(8,76),(22,78)]
    name = lambda pc: str(pc)
    assert own_time(seq,24,[(10,22)],name) == {'entry':5,'68':3,'76':2,'78':2}
    assert own_time(seq+[(24,0x36c2a)],24,[(10,22)],name) == own_time(seq,24,[(10,22)],name)
    for bad in ([],[(7,9)],[(10,22),(11,19)],[(10,22),(24,25)]):
        try:
            own_time(seq,24,bad,name)
        except AssertionError:
            continue
        raise AssertionError('unaccounted interruption')


if __name__ == '__main__':
    if not __debug__ or sys.argv[-1] != 'all75':
        raise SystemExit('require assertions and all75')
    controls()
    with ZipFile(sys.argv[2]) as z:
        lookup = resolver(z.read(sys.argv[3]+'/symbols.txt').decode())
    base = Path(__file__).parent
    detail = runpy.run_path(str(base/'task0032-v1-detail.py'))
    original, trial = stream.NestedE.run, stream.trial
    checked = []

    def inspect(*args, **kwargs):
        rows = []

        def observe(clock, vector, entry, *rest, **kw):
            if vector == 17:
                prior = clock.c.symget('StepExecutor::stepClocks',4,15)
            end = original(clock,vector,entry,*rest,**kw)
            if vector == 17:
                nested = [(r['start']-entry,r['end']-entry)
                          for group in (clock.records,clock.rx_records,clock.tx_records,clock.peripheral_records)
                          for r in group]
                assert tuple(clock.c.timeline[-1][:2]) == (end-entry,clock.stop_pc) or (
                    clock.c.timeline[-1][0] < end-entry)
                parts = own_time(clock.c.timeline,end-entry,nested,lookup)
                rows.append((entry,end,parts,prior))
            return end

        with patch.object(stream.NestedE,'run',observe):
            row = trial(*args,**kwargs)
        report(detail,row,rows)
        checked.append(row['board'])
        return row

    with patch.object(stream,'trial',inspect):
        runpy.run_path(str(base/'task0032-v1-rate.py'),run_name='__main__')
    assert set(checked)=={sys.argv[3]}
