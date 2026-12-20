"""Reproduce the Task0032 host comparison in two separate source trees.
Use this same script with each repo root. Keep the two outputs outside Git.
All paths are horizontal with absolute E = travelled mm / 25. The replay
stages 20 commands and uses ideal interrupt service. It checks every endpoint.
Zero rates are samples at X rises over 5..45 mm. Drains exclude final rest.
"""
from pathlib import Path
import sys
import json


def cases():
    for adv in (0, 20):
        for chord in (50, 110):
            for us in (1100, 1850, 3200, 4750, 7900, 8000, 8010, 8125, 8500, 9000,
                       10000, 16000, 22000, 30000, 31000, 31100, 32000):
                yield 'steady', chord, 60, us, 1000, 0, 'straight', adv
            for us in (1100, 1850, 3200, 4750):
                for batch in (8, 16, 24, 32, 48):
                    for gap in (4000, 7000, 8000, 8500, 10000, 16000, 22000, 28000):
                        yield 'burst', chord, 60, us, batch, gap, 'straight', adv
                for path in ('mixed', 'block'):
                    for gap in (0, 16000, 22000):
                        yield 'mixed', chord, 60, us, 8, gap, path, adv
        for wait in (0, 32000, 120000):
            yield 'control', 50, 40, 1100, 256, wait, 'straight', adv
    for chord in range(40, 161, 10):
        for us in (8000, 9500, 10000, 11000, 12000, 13500, 14000, 15000, 15500, 15900,
                   16000, 16100, *range(17000, 34001, 1000), 36000):
            yield 'boundary', chord, 60, us, 1000, 0, 'straight', 20
    for chord in (50, 75, 110, 150):
        for us in (5000, 8000, 9000, 10000, 11000, 15000):
            for batch in (2, 3, 8):
                for gap in (2000, 4000, 8000, 10000, 16000, 22000, 28000):
                    yield 'delayed', chord, 60, us, batch, gap, 'straight', 20

    # Separate long interruptions. Keep the 1000-move replay under its
    # existing 500,000-call watchdog. Bound added pause time to 11 s.
    for chord in (50, 110, 150):
        for us in (1100, 3200, 8125, 16000, 22000):
            for batch in (8, 32, 128, 256):
                for gap in (40000, 72000, 120000, 240000, 500000, 950000, 1010000):
                    if gap*1000 // batch <= 11000000:
                        yield 'pause', chord, 60, us, batch, gap, 'straight', 20


def stimulus(case):
    _, chord, feed, us, batch, gap, path, advance = case
    total, values = 0, []
    for i in range(1, 1001):
        extra = (path == 'mixed' and i % 13 == 0) or (path == 'block' and 250 <= i < 500)
        total += 250 if extra else chord
        values.append(f"{10+total/1000} 10 {total/25000} {feed*60}")
    return f"1 1000 0 {advance} 10 10 0 {us} {batch} {gap} " + " ".join(values) + "\n"


def run(root):
    sys.path.insert(0, str(Path(root).resolve() / 'research/task0044-lookahead'))
    from trace_replay import replay
    trials = list(cases())
    assert len(trials) == 2017
    result = replay((), capacity=40, schedules=map(stimulus, trials))
    rows = [list(map(int, line.split()[1:])) for line in result.splitlines() if line.startswith('pace ')]
    assert len(rows) == len(trials)
    for case, values in zip(trials, rows):
        assert values[:6] == [40, case[-1], *case[3:6], min(values[14], 6857) - 761]
        assert values[15] == values[16] - values[17] and values[18] <= values[19]
        print(json.dumps([case, values]))


def compare(first, second):
    read = lambda f: [json.loads(s) for s in Path(f).read_text().splitlines()]
    a, b = read(first), read(second)
    assert [k for k, _ in a] == [k for k, _ in b] == list(map(list, cases()))
    groups = {}
    for (key, x), (_, y) in zip(a, b):
        assert x[14:16] == y[14:16], key
        groups.setdefault(key[0], []).append((x, y))
    for label, rows in groups.items():
        print(label, len(rows))
        for index, name in [(8, 'variation_steps_per_s'), (9, 'valleys'), (10, 'zero'),
                            (11, 'empty'), (17, 'reverse'), (18, 'motion_cycles')]:
            first = sum(x[index] for x, _ in rows)
            second = sum(y[index] for _, y in rows)
            print(name, first, second, 'increased', sum(y[index]>x[index] for x, y in rows))
        print('motion_delta_pct', 100 * (second/first - 1))
        print('worst_time_ratio', max(y[18] / x[18] for x, y in rows))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit('Pass a repo root to produce rows or two saved row files to compare')
    if len(sys.argv) == 2:
        run(sys.argv[1])
    else:
        compare(*sys.argv[1:])
