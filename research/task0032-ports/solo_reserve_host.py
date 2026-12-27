"""0032. Replay #2995 Solo extended host cases and the two-line hold trial.

Use beside solo_pacing.py, or add its folder to PYTHONPATH. No source edits.
"""
from pathlib import Path
import random
import sys
from unittest.mock import patch
import solo_reserve as reserve

solo = reserve.solo
FEEDS = (5880, *range(6000, 9001, 60))  # mm/min through 150 mm/s


def extended():
    rng = random.Random(310025)
    rows = []
    while len(rows) < 1300:
        k = (rng.randint(8, 64), rng.choice((600,1200,2400,3600,5880,7800)),
             rng.choice((1000,2500,6000,12000,16000,19500,20500,24000,30000,32000)),
             rng.choice((2,3,4,5,7,8,15,16)),
             rng.choice((40000,64000,80000,130000,150000,170000,220000)))
        if k not in rows and k not in reserve.GRID:
            rows.append(k)
    return tuple(rows)


def variant(text, policy):
    if policy == 'reference':
        return text
    assert policy in ('half','flat','hold')
    replace = solo.study.replace
    old = '        if (queued>=MoveQueue::capacity-8) limit+=limit/8;'
    if policy=='half':
        return replace(text, old, old.replace('/8;', '/16;'))
    text = replace(text, old, '')
    if policy=='flat':
        return text
    return replace(text, 'supply.rate>=move.stepProfile.vMax', 'supply.rate>move.stepProfile.vMax')


def summarize(group, cases, base, test):
    print(group, 'cases', len(cases), 'changed', sum(base[k] != test[k] for k in cases))
    for j, label in enumerate(reserve.LABELS, 3):
        delta = {k: test[k][j]-base[k][j] for k in cases}
        worst = max(cases, key=delta.get)
        print(label, 'more', sum(d>0 for d in delta.values()), 'less', sum(d<0 for d in delta.values()),
              'sum', sum(delta.values()), 'worst', worst, base[worst][j], test[worst][j])
    k = max(cases, key=lambda x: test[x][-1]/base[x][-1])
    print('elapsed max', k, '%.4f%%' % (100*(test[k][-1]/base[k][-1]-1)))


def main():
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Supply checkout-1b16d032 and 2995.zip with assertions enabled')
    root = Path(sys.argv[1]).resolve()
    solo.verify(root, Path(sys.argv[2]))
    sys.path.insert(0, str(root/'research/task0044-lookahead'))
    import mixed_refill as replay
    original = replay.timed_path

    def timed(*args):
        *case, f = args
        words = original(*case).split()
        assert len(words) == 1289 and words[13::5] == ['6000']*256
        words[13::5] = [str(f)]*256
        return ' '.join(words)+'\n'

    grid = extended()
    mixed = tuple(((*k,f), caps) for k,caps in solo.MIXED for f in FEEDS)
    keys = grid+tuple(k for k,_ in mixed)
    results = []
    with patch.object(solo, 'CASES', grid), patch.object(solo, 'MIXED', mixed), \
         patch.object(replay, 'timed_path', timed), patch.object(solo.study, 'variant', variant):
        for policy in ('reference','hold','half','flat'):
            values = solo.scenarios(root, policy, True)
            results.append(dict(zip(keys, values, strict=True)))
            print(policy, len(values), flush=True)
    base, test, half, flat = results
    assert len(base) == len(keys) and all(base[k][:3] == test[k][:3] for k in keys)
    assert all(base[k] == test[k] for k in grid)
    assert all(test[k][4]<=base[k][4] and test[k][6]<=base[k][6] for k in keys)
    # A shorter largest gap and fewer queue drains can hide more zero exits.
    assert [(k[0], k[-1], base[k][5], test[k][5]) for k in keys if test[k][5]>base[k][5]] == [
        ('blocks',5880,5,7), ('blocks',6780,5,6)]
    for label,trial in [('half',half),('flat',flat)]:
        assert len(trial)==len(keys) and all(base[k][:3]==trial[k][:3] for k in keys)
        summarize(label+' extended', grid, base, trial)
        for k,_ in solo.MIXED:
            cases=tuple((*k,f) for f in FEEDS)
            summarize(label+' '+k[0],cases,base,trial)
            print(label,'F5880',k[0],base[cases[0]][1:],trial[cases[0]][1:])
    summarize('extended', grid, base, test)
    for k,_ in solo.MIXED:
        cases = tuple((*k, f) for f in FEEDS)
        summarize(k[0], cases, base, test)
        print('F X E reverse drains stops gap ticks | hold reverse drains stops gap ticks')
        for q in cases:
            print(q[-1], *base[q][1:], '|', *test[q][3:])


if __name__ == '__main__':
    main()
