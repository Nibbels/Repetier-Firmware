"""Bracket the protected-prefix transition by varying only G1 225's extra pause.

Pass a 4e487094 production checkout as for task0032-rise-pulses.py.
Times are CPU cycles of the ideal host, not measured ISR latencies.
"""
from pathlib import Path
import runpy
from unittest.mock import patch

probe = runpy.run_path(str(Path(__file__).with_name('task0032-rise-pulses.py')))
pairs = probe['pairs']
fixture = pairs.fixture


def isolated(body):
    return pairs.sub(fixture(body), '?pause:0))', '?(i==225?pause:150000U):0))')


def main():
    replay = probe['replay']
    case = probe['CASES'][1]
    assert case == ('blocks', 4000, 2500, 150000, 20, 31)
    pauses = [146587, 146588, 150000, 150452, 150453]
    cases = [(*case[:3], delay, *case[4:]) for delay in pauses]
    with patch.object(pairs, 'fixture', isolated), patch.dict(replay.__globals__, CASES=cases):
        runs = replay(pairs.ROOT, (128, 0, 3))
    print('pause_us method arrival_X cycles_until_X6095 before vStart exit_X6156 next_X_gap reverse')
    for j, (events, row) in enumerate(runs):
        delay, variant = pauses[j//2], j%2
        admissions = [e for e in events if e[0] == 'A']
        edges = {}
        for e in events:
            if e[0] == 'T':
                edges.setdefault(e[2], e)
        _, at, x, i, _, before, _, start = admissions[225]
        assert i == 225 and at-admissions[224][1] == 16*(2500+delay)
        assert admissions[222][4] == 6095 and admissions[224][4] == 6156
        margin = edges[6095][1]-at
        assert margin == (2385393 if variant else 2447242) - 16*(2500+delay)
        exit_rate = edges[6156][6]
        gap = edges[6157][1]-edges[6156][1]
        assert (margin > 0) == (x < 6095)
        expected = (3, 675, 675, 23704, 28+variant) if margin > 0 else (2, 0, 0, 63500, 30+variant)
        actual = before, start, exit_rate, gap, int(row[9])
        assert actual == expected
        print(delay, variant*3, x, margin, *actual)


if __name__ == '__main__':
    main()
