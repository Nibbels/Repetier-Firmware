"""Cross-check resume traces independently of the stream's final counters.

With two paths, generate linked traces with the pinned harness and build.
With one directory, replay the identical assertions on saved raw traces.
"""
from bisect import bisect_left
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import runpy
import subprocess
import sys

BOARDS = ('RF2000-Single', 'RF2000-X44')
WIRE = {
    34: '5c473ad98f4421f7dd83a7cbe1034a7d3fa88293b9ac8608b4da12dd3f267abd',
    38: 'ef5eca3b9376385b5a55839b4438035718cf1c25353a6ba0e9e387c60bc9da84',
}
# Frame 33 first byte completion or normal credit, frame 34 earliest start.
TIMINGS = ((0, 0), (0, 8000000), (6422282, 8000000), (6422282, 12800000))
WORST = {'RF2000-Single': (6422182, 21), 'RF2000-X44': (6422528, 374)}
SCRIPT = Path(__file__).with_name('task0032-single-resume.py')
DEBT = runpy.run_path(str(SCRIPT.with_name('task0032-single-debt.py')))
JOINT = runpy.run_path(str(SCRIPT.with_name('task0032-single-joint.py')))


def check(row, key):
    board, count, at, restart = key
    assert (row['board'], row['count'], row['at'], row['restart']) == key
    assert row['wire'] == WIRE[count] and row['releaseProof'] is False
    h, s, q, e = (row[k] for k in ('heat', 'stats', 'queue', 'e'))
    assert h['rx'] == s['bytes'] == 18 * count and h['slack'] == s['fifoSlack'] > 0
    j = row['joint']
    assert j['rx'] == h['rx'] and j['lease'] == h['lease']
    assert j['ovf'] == s['ovfAck'] and j['pwm'] == s['pwmRearm'] and j['adc'] > 0
    assert j['worst'][0] == s['udr'] and j['creditSlack'] >= j['envelopeSlack']
    assert j['creditSlack'] > 0 and j['releaseProof'] is False
    if key == ('RF2000-Single', 34, 6422182, 8000000):
        assert j['creditSlack'] == 21 and j['critical'] == [6423408,576]
    assert h['lease'] > 0 and h['grants'] == (9 if restart == 12800000 else 6)
    assert h['adcReplacement'] == 0 and 0 < s['pwmRearm'] < 4032 and 0 < s['ovfAck'] < 16384
    assert len(row['ack']) == len(row['commands']) == count
    for i, (cmd, ack) in enumerate(zip(row['commands'], row['ack']), 1):
        assert cmd['line'] == ack['line'] == i and cmd['bytes'] == ack['bytes'] == 18
        assert cmd['queued'] <= cmd['wireStart'] == cmd['lastFrameComplete'] - (17*640 + 616)
        assert cmd['lastFrameComplete'] < ack['wireComplete'] < ack['receivedAt']
        if i > 1:
            assert cmd['wireStart'] >= row['commands'][i-2]['wireStart'] + 18*800
            assert ack['wireComplete'] > row['ack'][i-2]['wireComplete']
    if at:
        assert row['commands'][32]['wireStart'] + 616 == at
    if restart:
        assert row['commands'][33]['wireStart'] == restart

    # The latest X44 maximum follows an already idle prefix. In this case
    # commands 33 and 34 arrive together under the normal credit spacing.
    late = at == 8388554
    if late:
        assert key == ('RF2000-X44',34,8388554,0)
        assert row['commands'][33]['wireStart'] == at-616+18*800
    if late or at == WORST[board][0]:
        assert len(row['window']) == 18
        # Probe each vector on its own time base. A child interval is
        # already contained in Timer1, so only assign it once.
        byte, a, b, intervals = row['window'][0]
        assert byte == 576 and a == at and a+1280-b == h['slack'] == (291 if late else WORST[board][1])
        partition = Counter()
        for clock in range(a,b):
            owners = [v for v,start,end,nested in intervals if start <= clock < end]
            assert len(owners) < 2 or (len(owners)==2 and owners[0]==17)
            partition[owners[-1] if owners else 0] += 1
        expected = ({0:365,17:227,22:554,23:80,25:33} if board == BOARDS[0] else
                    {0:1,17:226,22:566,23:80,25:33})
        if late:
            expected = {0:6,17:302,22:568,23:80,25:33}
        assert partition == expected, partition
    # A queue entry may merge several commands. Count generations at X rises.
    x = [t for t, _ in row['x']]
    assert x == sorted(set(x)) and row['nominal'] == [len(x), 0, 0]
    assert [g for _, g in row['x']] == [
        g for g in (*range(-3, 0), *range(1, count+1)) for _ in range(144 if g < 0 else 8)]
    assert row['actual'] == [len(x), 0, -8 if count == 34 else -6]
    assert q[0] == dict(cycle=0, kind='declared-prefix', count=3) and q[-1]['count'] == 0
    for a, b in zip(q, q[1:]):
        assert a['cycle'] < b['cycle'] and 0 <= b['count'] <= 40
        assert b['count'] - a['count'] == {'publish':1, 'warmup-publish':1,
                                              'retire':-1, 'warmup-retire':-1}[b['kind']]
    line = 33 if late else 34
    split = 432+8*(line-1)
    resumed = at-616 if late else restart
    residual = int(bool(at and not late))
    kinds = Counter(r['kind'] for r in q)
    assert kinds['warmup-publish'] == kinds['warmup-retire'] == (4 if resumed else 0)
    empty = [r['cycle'] for r in q if not r['count']]
    assert len(empty) == 1 + bool(restart) + bool(at) and empty[-1] > x[-1]

    events = [(r['cycle'], r['kind'], r['delta']) for r in e['publications']]
    events += [(r['cycle'], 'pulse', r['sign']) for r in e['pulses']]
    events += [(r['cycle'], 'dir', r['direction']) for r in e['alignments']]
    assert len(set(t for t, _, _ in events)) == len(events)
    minima = DEBT['pulse_limits'](e)
    if resumed:
        state, = row['resume']
        begin = state[1]
        assert empty[-2] < resumed < begin < x[split]
        assert state == [line, begin, -residual, 0, 1 if residual else -1, 0, 0, None]
        events.append((begin, 'resume', 0))
    else:
        assert not row['resume']

    # Reconstruct the balance at every change. A lead change changes the
    # outstanding balance, but cannot repay a nominal extrusion debt.
    base = correction = lead = net = pending = direction = peak = 0
    waiting = False
    opened = None
    episodes = []
    held = 0
    last = 0
    previous_event = None
    for cycle, kind, delta in sorted(events):
        assert cycle > last
        prev = pending
        if waiting:
            assert (kind, delta) == ('base', 1)
            assert cycle < x[split]
            held = cycle - last_event if residual else 0
            waiting = False
        if kind == 'resume':
            assert (base, correction, net) == (112 if late else 115, 4, (116 if late else 119)+residual)
            assert (pending, lead, direction) == tuple(state[2:5])
            assert last < resumed and x[split-1] < resumed
            if residual:
                assert previous_event == ("lead", -1, 0)
            last_event = last
            waiting = True
        elif kind == 'dir':
            assert delta in (-1, 1)
            direction = delta
        elif kind == 'pulse':
            assert delta == direction and pending * delta > 0
            net += delta
            pending -= delta
        else:
            assert kind in ('base', 'ecmp', 'lead')
            if kind == 'lead':
                lead += delta
                assert lead >= 0
            else:
                assert delta == 1
                base += int(kind == 'base')
                correction += int(kind == 'ecmp')
            pending += delta
        assert net + pending - lead == base + correction
        peak = max(peak, abs(pending))
        if opened is not None and (abs(pending) < 2 or pending*prev < 0):
            episodes.append((cycle - opened, bisect_left(x, cycle) - bisect_left(x, opened)))
            opened = None
        if opened is None and abs(pending) >= 2:
            opened = cycle
        previous_event = kind, delta, prev
        last = cycle
    assert not waiting and opened is None and episodes
    # Regression values for these inputs only. No global service bound.
    assert max(dt for dt, _ in episodes) <= 13785 and all(nx == 0 for _, nx in episodes)
    assert peak == e['maximumObservedPending'] <= 6
    assert base == e['nominalSteps'] == 7*count//2 and correction == 4
    assert net == e['signedPhysicalSteps'] == base + correction
    assert pending == lead == e['finalLead'] == e['finalPending'] == 0
    bounds = DEBT['trace'](board, row['profiles'], row['periods'],
                           [(c, g) for c, g in row['x'] if g > 0], e)
    assert max(dt for dt, _ in episodes) < DEBT['pause_family'](board)['signEpochClocks']
    return dict(net=net, peak=peak, episodes=len(episodes), held=held, debt=bounds, minima=minima, joint=j,
                clocks=max(dt for dt, _ in episodes), rises=max(nx for _, nx in episodes),
                slack=h['slack'], ovf=s['ovfAck'], pwm=s['pwmRearm'], lease=h['lease'])


def controls(row, key):
    for i, change in enumerate((
        lambda r: r['ack'].pop(),
        lambda r: r['e']['pulses'].pop(),
        lambda r: r['e']['pulses'][0].update(sign=-1),
        lambda r: r['e']['pulses'][0].update(fall=r['e']['pulses'][0]['cycle']+30),
        lambda r: r['e']['alignments'][0].update(cycle=r['e']['pulses'][0]['cycle']-2560),
        lambda r: r['e']['publications'].remove(next(a for a in r['e']['publications'] if a['kind']=='ecmp')),
        lambda r: r['resume'][0].__setitem__(2, 0),
        lambda r: r['resume'][0].__setitem__(6, 2),
        lambda r: r['heat'].update(slack=0),
        lambda r: r['x'].pop(),
        lambda r: r['profiles'][0].__setitem__(2, 1524),
        lambda r: r['profiles'][0].__setitem__(3, 574),
        lambda r: r['profiles'][0][1].__setitem__(3, 3),
        lambda r: r['periods'][1].__setitem__(1, 10505),
        lambda r: r['periods'][1].__setitem__(1, 999999),
    ), 1):
        damaged = deepcopy(row)
        change(damaged)
        try:
            check(damaged, key)
        except AssertionError:
            continue
        raise AssertionError(('accepted damaged trace', key, i))
    return i


def run(key):
    args = list(map(str, key))
    if len(sys.argv) == 2:
        log = (Path(sys.argv[1])/'-'.join(args)).read_text()
    else:
        log = subprocess.check_output([sys.executable, '-B', SCRIPT, *sys.argv[1:], *args], text=True)
    rows = [json.loads(line[6:]) for line in log.splitlines() if line.startswith('TRIAL ')]
    expected = ['complete-before-store', 'store-before-complete'] if key[0] == BOARDS[0] else [None]
    assert [(r['tx'] or {}).get('order') for r in rows] == expected
    metrics = [check(r, key) for r in rows]
    assert all(m == metrics[0] for m in metrics)
    assert all(r['e'] == rows[0]['e'] and r['resume'] == rows[0]['resume'] for r in rows)
    negatives = controls(rows[0], key) if key[2:] == TIMINGS[2] else 0
    return key, len(rows), metrics[0], negatives


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    cases = [(board, count, *timing) for board, count, timing in product(BOARDS, WIRE, TIMINGS)]
    cases.extend((board, 34, WORST[board][0], 8000000) for board in BOARDS)
    cases.append((BOARDS[1], 34, 8388554, 0))
    windows = DEBT['controls']()
    assert windows == 275184
    groups = DEBT['group_controls']()
    assert groups == 525600
    chains = JOINT['controls']()
    assert chains == (32768,32768)
    print('RX opportunity chains and occupancy controls', chains, flush=True)
    print('independent window comparisons', windows, 'grouped', groups, flush=True)
    results = {}
    total = negatives = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for key, n, result, tests in pool.map(run, cases):
            results[key] = result
            total += n
            negatives += tests
            print(*key, n, result, flush=True)
    for board, count in product(BOARDS, WIRE):
        early = results[board, count, *TIMINGS[2]]
        late = results[board, count, *TIMINGS[3]]
        assert early['held'] > 0 and late['held'] - early['held'] > 4500000
    assert len(results) == 19 and total == 28 and negatives == 60
    print('19 resume cases, 28 TX paths, 60 negative controls PASS, releaseProof=false')
