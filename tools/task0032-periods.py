"""Reproduce the X timing split on the 256-command heated XEF burst.

Use the same arguments and environment as task0032-junction-flow.py.
The simulation and its oracles run first. Each tie order is a separate
observation. Everything below runs after simulated time has stopped.
"""
from collections import Counter
from math import isclose
from pathlib import Path
import runpy
from statistics import mean, pstdev
from unittest.mock import patch

HZ = 16_000_000


def timing(row, motion):
    planner = row['actualPlanner']
    edges = [e for e in planner['physicalXYZEdges'] if e['axis']=='X' and e['value']]
    periods = row['armedPrimaryPeriods']
    rates = {a['generation']: a['maximumRate'] for a in planner['activations']}
    assert [v['generation'] for v in periods] == [e['generation'] for e in edges]
    scale = row['initialPlanner']['stepsPerMm'][0]
    lines = []
    for i, (e, t) in enumerate(zip(edges, periods)):
        n = e['generation']
        if not 79 <= n <= 206:
            continue
        assert e['sign']==1 and i
        actual = e['cycle'] - edges[i-1]['cycle']
        armed = t['period']
        assert actual >= armed > 0 and armed*rates[n] >= HZ
        lines.append((n, rates[n], armed, actual, edges[i-1]['generation'] != n))
    return analyze(lines, scale, motion)


def analyze(lines, scale, motion):
    # The first period of the first command falls outside each 8-G1 window.
    assert sorted(set(v[0] for v in lines)) == list(range(79,207))
    assert [n for n,_,_,_,new in lines if new] == list(range(79,207))
    assert len(lines)==motion['rises'] and motion['window']=='N79-206'
    positions = [i for i,v in enumerate(lines) if v[-1]] + [len(lines)]
    windows = []
    for start, end in zip(positions, positions[8:]):
        samples = lines[start+1:end]
        fastest = mean(HZ/rate for _,rate,_,_,_ in samples)
        armed = mean(t for _,_,t,_,_ in samples)
        actual = mean(g for _,_,_,g,_ in samples)
        boundary = sum(g-t for _,_,t,g,new in samples if new)/len(samples)
        windows.append((fastest, armed-fastest, boundary, actual-armed-boundary, actual))
    assert len(windows)==121
    columns = list(zip(*windows))
    actual = columns[-1]
    speeds = [HZ/scale/g for g in actual]
    assert isclose(100*pstdev(speeds)/mean(speeds),motion['cv8_pct'],abs_tol=1e-10)
    assert isclose(min(speeds),motion['min8_mm_s']) and isclose(max(speeds),motion['max8_mm_s'])
    gaps = lines[1:]
    total = sum(v[3] for v in gaps)
    assert isclose(100*sum(g-t for _,_,t,g,_ in gaps)/total,motion['extra_pct'])
    assert isclose((len(lines)-1)*HZ/scale/total,motion['X_mm_s'])
    # Population deviations in ticks per step. Variance shares are signed
    # covariances with actual, so cancellation is visible.
    def share(col):
        mx, my = mean(col), mean(actual)
        return sum((x-mx)*(y-my) for x,y in zip(col,actual))/sum((y-my)**2 for y in actual)
    assert pstdev(actual)>0 and isclose(sum(map(share,columns[:-1])),1,abs_tol=1e-9)
    return dict(mean=list(map(mean,columns)),sigma=list(map(pstdev,columns)),
                shares=list(map(share,columns[:-1])),
                boundarySteps=sum(v[-1] for v in gaps),
                rates=sorted(Counter(v[1] for v in gaps).items()),
                peakExtra=max((g-t,n,new) for n,_,t,g,new in gaps),
                windows=windows)


def run():
    runner = runpy.run_path(str(Path(__file__).with_name('task0032-junction-flow.py')))['run']
    flow = runner.__globals__['FLOW']
    original = flow['measure']

    def measure(row, mode, snapshots):
        reports = list(original(row,mode,snapshots))
        reports[-1]['ticks8'] = timing(row,reports[-1])
        return reports

    with patch.dict(flow,measure=measure):
        runner()


if __name__ == '__main__':
    run()
