"""Credit and contiguous 22-byte packets up to the first changed selection.

All clocks are integer CPU cycles. This is a fixed-prefix calculation.
Nothing after an opportunity actually taken or skipped differently is
predicted. Neither host polling latency nor a particular baud jitter is
inferred from a trace. Requires NumPy and joint_reach_capture output.
"""
from bisect import bisect_left, bisect_right
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import sys

import numpy as np

from joint_dated import ELF
from joint_three import ALL_TRACES
from solo_compare import CI_SHA


def packet(times, picks, gates, size=22, step=640, ready=616, read=33, bounds=None):
    """Minimum wire start preserving all prior picks, not their wire times.

    At each byte, earlier service partitions the available starts into
    disjoint intervals. Only starts retaining this pick continue. In a
    FIFO the next byte cannot claim the previous byte's opportunity.
    Across packets it suffices to retain the earliest feasible preceding
    start, since packet separation is only bounded below.
    """
    assert len(picks) == len(gates)*size
    prior, earliest = -1, 0
    peak = (-1,)
    rows = []
    for n, gate in enumerate(gates):
        low, high = max(gate, earliest), None
        first = low
        for j in range(size):
            i = n*size+j
            k = picks[i]
            offset = ready+j*step
            assert prior < k < len(times)
            # Later than this bound, this selection would be missed.
            limit = int(times[k])-offset
            high = limit if high is None else min(high, limit)
            assert low <= high
            if bounds is not None:
                bounds.append((low+offset, high+offset))
            left = bisect_left(times, low+offset, prior+1, k+1)
            right = bisect_left(times, high+offset, left, k+1)
            assert prior < left <= right <= k
            # The first opportunity is limited by the prefix. All the
            # rest use integer gaps, even if the last interval is clipped.
            age = int(times[left])-low-offset+read
            peak = max(peak, (age, i, int(times[left]), low))
            if right > left:
                delta = np.diff(times[left:right+1])
                pos = int(np.argmax(delta))
                start = int(times[left+pos])+1-offset
                assert low < start <= high
                peak = max(peak, (int(delta[pos])+read-1, i, int(times[left+pos+1]), start))
            assert right == k
            if k > prior+1:
                low = max(low, int(times[k-1])+1-offset)
            assert low <= high
            prior = k
        rows.append((first, low, high))
        earliest = low + size*step
    return peak, rows


def controls():
    """Compare against all small wire starts, directly assigning FIFO picks."""
    count = 0
    for intervals in product((1, 3, 5), repeat=5):
        times = np.cumsum(intervals).tolist()
        for picks in combinations(range(5), 4):
            for gates in ((0, 0), (1, 7)):
                prior, peak, rows, earliest = -1, -1, [], 0
                for n, g in enumerate(gates):
                    candidates = []
                    for start in range(max(g, earliest), times[-1]+1):
                        pos = prior
                        for j in range(2):
                            now = start+2+j*3
                            pos = bisect_left(times, now, pos+1)
                            if pos > picks[2*n+j]:
                                break
                            peak = max(peak, times[pos]-now+1)
                            if pos < picks[2*n+j]:
                                break
                        else:
                            candidates.append(start)
                    if not candidates:
                        break
                    rows.append((max(g, earliest), min(candidates), max(candidates)))
                    assert candidates == list(range(min(candidates), max(candidates)+1))
                    earliest = min(candidates)+6
                    prior = picks[2*n+1]
                else:
                    p, found = packet(times, picks, gates, 2, 3, 2, 1)
                    assert peak == p[0] and rows == found
                    count += 1
    assert count > 100
    return count


# (largest gap + 32, observed max, contiguous prefix max, first-byte
# chains with all three Timer0 services, prefixes including Z parent).
REFERENCE = {
    'x8': (1068, 822, 914, 4, 9), 'x19': (1070, 934, 935, 4, 5),
    'x45': (1090, 780, 862, 1, 0), 'x47': (1070, 986, 986, 2, 0),
    'zero17': (1070, 784, 1070, 3, 1), 'phase29': (1178, 825, 1001, 5, 3),
    'phase91': (1258, 782, 885, 0, 3),
}


def load(folder):
    record = json.loads((folder/'trace.json').read_bytes())
    knot, _, _, phase = ALL_TRACES[record['name']]
    assert record['result']['x'] == knot and record['result']['compensation'] == phase
    assert record['result']['epochs'] == len(record['epochs'])
    assert len(record['z']) == record['result']['rises']
    assert record['archive'] == CI_SHA and record['elf'] == ELF
    assert record['releaseProof'] is record['result']['releaseProof'] is False
    arrays = []
    for key in ('slots', 'pc'):
        arr = np.memmap(folder/key, mode='r', dtype='<u4')
        assert record[key] == sha256(arr).hexdigest()
        arrays.append(arr)
    slots, pcs = arrays
    assert len(pcs) == len(slots) and slots[-1] <= record['end']
    assert np.all(slots[:-1] < slots[1:])
    assert np.all((pcs & 0xFEFC0001) == 0)
    return record, slots, pcs


def verify(record, slots, pcs):
    spans = sorted(record['spans'], key=lambda x: x['start'])
    calls = {v: [] for v in (17, 21, 22, 23, 25, 26)}
    t1 = leaf = 0
    for event, state in zip(spans, record['services'], strict=True):
        t, v, pc, nested, extra, _ = state
        end = event['end']
        assert t == event['start'] and v == event['vector'] and nested is event['nested']
        assert leaf <= t < end <= record['end'] and nested == (t < t1)
        if v == 17:
            assert not nested
            t1 = end
        else:
            assert not nested or end < t1
            leaf = end
        if v in (25, 26):
            k = bisect_left(slots, t)
            assert slots[k] == t and pcs[k] == pc + (int(nested) << 24)
        if v == 21:
            assert extra <= t
        calls[v].append((t, end))
    assert [(e[1], e[2]) for e in record['epochs']] == calls[17]
    for v, kind, period in ((22, 'pwm', 4096), (23, 'overflow', 16384)):
        rows = record[kind]
        assert [(a['start'], a['end']) for a in rows] == calls[v]
        for j, a in enumerate(rows):
            assert a['due'] == rows[0]['due'] + j*period
            assert a['due'] <= a['start'] < a['acknowledge'] == a['start']+5
            assert a['acknowledge'] < a['due']+period
            if v == 22:
                assert a['rearm'] < a['due']+4032
    cmd = record['credit']['commands']
    ack = record['credit']['acknowledgements']
    assert record['credit']['limit'] == 127
    assert len(ack) == len(cmd) == 256 and len(record['rx']) == 5632
    for n, (c, a) in enumerate(zip(cmd, ack, strict=True)):
        assert c['line'] == a['line'] == n+1 and c['bytes'] == a['bytes'] == 22
        assert c['lastFrameComplete'] == c['wireStart']+616+21*640
        assert c['lastFrameComplete'] < a['wireComplete'] <= a['receivedAt']
        if n:
            assert cmd[n-1]['wireStart']+22*640 <= c['wireStart']
            assert ack[n-1]['wireComplete'] < a['wireComplete']
    gates = [0 if i < 5 else ack[i-5]['wireComplete'] for i in range(len(cmd))]
    picks, floor = [], 0
    for i, (rx, (start, end)) in enumerate(zip(record['rx'], calls[25], strict=True)):
        n, j = divmod(i, 22)
        ready = rx['complete']
        assert rx['status'] == 0 and rx['id'] == i and rx['readComplete'] == start+33 < end <= start+86
        assert ready == cmd[n]['wireStart'] + 616 + 640*j
        assert gates[n] <= cmd[n]['queued'] <= cmd[n]['wireStart']
        assert ready <= start and start+33 < ready+1280
        pos = bisect_left(slots, ready, floor)
        assert slots[pos] == start
        picks.append(pos)
        floor = pos+1
    bounds = []
    worst, rows = packet(slots, picks, gates, bounds=bounds)
    assert all(lo <= c['wireStart'] <= hi for (_, lo, hi), c in zip(rows, cmd, strict=True))
    observed = max(v['readComplete']-v['complete'] for v in record['rx'])
    assert observed <= worst[0] <= record['result']['rx'][0] < 1280
    return spans, calls, picks, worst, rows, observed, bounds


def accounting(spans, calls, record):
    """Charge each cycle once, including a parent active across the cut."""
    starts = [s['start'] for s in spans]
    epochs = {e[1]: e for e in record['epochs']}
    busy = [s for s in spans if not s['nested']]
    entries = [s['start'] for s in busy]

    def ledger(lo, hi):
        assert 0 <= lo < hi <= record['end']
        prior = bisect_right(entries, lo)-1
        left = busy[prior]['start'] if prior >= 0 else 0
        cpu = Counter({0: hi-lo})
        events = []
        z = False
        for s in spans[bisect_left(starts, left):bisect_left(starts, hi)]:
            v, t = s['vector'], s['start']
            duration = min(hi, s['end'])-max(lo, t)
            if duration > 0:
                cpu[17 if s['nested'] else 0] -= duration
                cpu[v] += duration
                events.append((v, t, duration))
                z |= v == 17 and bool(epochs[t][-1])
        assert sum(cpu.values()) == hi-lo and min(cpu.values()) >= 0
        return +cpu, events, z

    groups = Counter()
    longest = {}
    rx = record['rx']
    for i, (start, end) in enumerate(calls[25]):
        if not i or calls[25][i-1][1] < rx[i]['complete']:
            cut = rx[i]['complete']
            first = start
            index = i
        cpu, work, z = ledger(cut, end)
        assert work[-1][:2] == (25, start)
        assert sum(v == 25 for v, _, _ in work) == i+1-index
        # While an RX is continuously pending, a new TX may not win.
        assert all(t < cut for v, t, _ in work if v == 26)
        peak = (start+33-rx[i]['complete'], i)
        tags = ['all', 'byte'+str(i+1-index)]
        if z:
            tags.append('withZ')
        if cpu[26]:
            tags.append('TX')
            if any(v == 17 and t < cut for v, t, _ in work):
                tags.append('txInT1')
        if cpu[21]:
            tags.append('A')
            if any(v == 21 and t < first for v, t, _ in work):
                tags.append('early')
                if cpu[22]:
                    tags.append('earlyB')
                    if cpu[23]:
                        tags.append('earlyBO')
                        if i == index:
                            tags.append('firstABO')
                if cpu[26]:
                    tags.append('earlyTX')
        if cpu[22] and cpu[23]:
            tags.append('BO')
        if any(v == 17 and t < cut for v, t, _ in work):
            tags.append('T1carry')
        if any(v == 22 and t < cut for v, t, _ in work):
            tags.append('Bcarry')
        for tag in tags:
            groups[tag] += 1
            longest[tag] = max(longest.get(tag, (-1,)), peak)
    return ledger, {tag: (groups[tag], *longest[tag]) for tag in sorted(groups)}


def exclusions(slots, pcs, picks, bounds, ledger, record):
    # For a gap between consecutive post-priority slots, a byte becoming
    # ready at left+1 could be read right-left+32 clocks later. An earlier
    # byte still occupying the FIFO needs the separate packet calculation.
    delta = np.diff(slots)
    k = int(delta.argmax())+1
    left, right = int(slots[k-1]), int(slots[k])
    cpu, events, z = ledger(left+1, right)
    assert sum(cpu.values())+33 == int(delta[k-1])+32
    i = bisect_left(picks, k)
    earliest = credit = None
    if i < len(picks):
        n, j = divmod(i, 22)
        ack = record['credit']['acknowledgements']
        credit = (ack[n-5]['wireComplete'] if n >= 5 else 0)+616+640*j
        lo, hi = bounds[i]
        candidate = max(lo, left+1)
        if candidate <= min(hi, right):
            earliest = candidate
    raw = right-left+32
    # Every interval where the raw bound would leave at most 128 clocks.
    close = np.flatnonzero(delta >= 1120)+1
    count, maximum = 0, 0
    for pos in close:
        n = bisect_left(picks, pos)
        if n == len(picks):
            continue
        lo, hi = bounds[n]
        r = int(slots[pos])
        t = max(lo, int(slots[pos-1])+1)
        if t <= min(r, hi):
            count += 1
            maximum = max(maximum, r-t+33)
    if record['name'] == 'phase91':
        assert (i, left+1, right, credit) == (3146, 16121453, 16122678, 16135848)
        assert dict(cpu) == {0:3, 17:654, 22:488, 23:80} and z
        assert [v for v, _, _ in events] == [17,22,17,23]
        assert len(close) == 1 and not count and earliest is None
    if record['name'] == 'zero17':
        assert (i, left+1, right, earliest) == (2706, 14155663, 14156700, 14155663)
        assert credit == 14151464 and dict(cpu) == {17:236, 22:490, 21:231, 23:80}
    return dict(raw=raw, start=left+1, next=right, cpu=dict(cpu), zParent=z, credit=credit,
                pc=[hex(int(pcs[p]) & 0xffffff) for p in (k-1, k)],
                nextIndex=i, release=earliest, close=len(close), feasible=count,
                maxAge=maximum)


def reject(call):
    try:
        call()
    except AssertionError:
        return
    raise AssertionError('Changed trace accepted')


def corrupt(record, slots, pcs):
    # Faults in different layers. No mutation of the recorded files.
    edits = [(record['services'][0], 0), (record['epochs'][0], 2),
             (record['pwm'][1], 'due'), (record['overflow'][0], 'acknowledge'),
             (record['rx'][0], 'readComplete'), (record['rx'][0], 'status'),
             (record['credit']['commands'][0], 'wireStart'),
             (record['credit']['acknowledgements'][0], 'wireComplete')]
    for obj, key in edits:
        old = obj[key]
        try:
            obj[key] = old+1000000
            reject(lambda: verify(record, slots, pcs))
        finally:
            obj[key] = old
    return len(edits)


def check(folder, negatives=False):
    rec, slots, pcs = load(folder)
    spans, calls, picks, worst, rows, real, bounds = verify(rec, slots, pcs)
    ledger, stats = accounting(spans, calls, rec)
    assert stats['all'][:2] == (5632, real)
    gaps = exclusions(slots, pcs, picks, bounds, ledger, rec)
    assert gaps['maxAge'] <= worst[0]
    if rec['name'] in REFERENCE:
        assert slots[0] == 141 and rec['end']-int(slots[-1]) == 2
        assert (gaps['raw'], real, worst[0], stats.get('firstABO', (0,))[0],
                stats.get('withZ', (0,))[0]) == REFERENCE[rec['name']]
        assert (gaps['release'] is not None) == (rec['name'] == 'zero17')
    age, i, selected, start = worst
    offset = 616+i%22*640
    assert start+offset+age == selected+33
    pos = bisect_left(slots, start+offset, picks[i-1]+1 if i else 0)
    assert int(slots[pos]) == selected and pos <= picks[i]
    # Check earlier selections in the same packet by direct replay.
    for j in range(i-i%22, i):
        arrival = start+616+j%22*640
        assert bisect_left(slots, arrival, picks[j-1]+1 if j else 0) == picks[j]
    assert sum(hi-lo+1 for _, lo, hi in rows) >= len(rows)
    result = dict(name=rec['name'], slots=len(slots), observed=real, spaced=rec['result']['rx'][0],
                  contiguous=worst, gap=gaps, classes=stats, releaseProof=False)
    if negatives:
        result['negative'] = corrupt(rec, slots, pcs)
    print(json.dumps(result), flush=True)
    return result


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit('Supply one or more joint_reach_capture directories')
    assert controls() == 937
    checked = [check(Path(folder), i == 0) for i, folder in enumerate(sys.argv[1:])]
    if len(checked) == 7 and {r['name'] for r in checked} == set(REFERENCE):
        assert sum(r['slots'] for r in checked) == 124563352
        for tag, count, peak in [('all',39424,986), ('firstABO',19,986), ('byte2',91,485),
                                 ('withZ',21,934), ('TX',7,99), ('txInT1',2,69)]:
            prices = [r['classes'].get(tag, (0,0)) for r in checked]
            assert sum(p[0] for p in prices) == count and max(p[1] for p in prices) == peak
