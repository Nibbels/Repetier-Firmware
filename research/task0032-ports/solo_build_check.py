"""X44 #2997 vs #1433, exact replay and CPU ownership through M114.
Inputs: independent binary.json, Arduino trace folder, Native trace folder.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import solo_tx_arrivals_check as replay
import solo_tx_sender as sender

PAUSES = (0, 200, 275, 500)
VECTORS = (17, 21, 22, 23, 25, 26)


def account(d):
    # Clip intervals at dispatch, not at ACK or at the last motor edge.
    lo, hi = (d['commands'][i] for i in (7,264))
    events, spans, whole = [], [], Counter()
    assert set(d['rows']) == set(map(str,VECTORS))
    for k in VECTORS:
        prev = 0
        for due,start,*_,end in d['rows'][str(k)]:
            assert due <= start < end and start >= prev
            prev = end
            a, b = max(lo,start), min(hi,end)
            if a < b:
                events.extend(((a,1,k),(b,-1,k)))
                whole[k] += b-a
                spans.append((a,b,k))
    # Charge each clock to the innermost active vector.
    paid = Counter()
    active, last = [], lo
    for t, sign, k in sorted(events):
        paid[active[-1] if active else 0] += t-last
        last = t
        if sign == 1:
            assert not active or active == [17]
            active.append(k)
        else:
            assert active.pop() == k
    assert not active and hi >= last
    paid[0] += hi-last
    # Second computation uses the union of closed-open intervals.
    last, union = lo, 0
    for a,b,k in sorted(spans):
        union += max(0,b-max(a,last))
        last = max(last,b)
    assert sum(paid.values()) == hi-lo == union+paid[0]
    assert all(paid[k] == whole[k] for k in VECTORS[1:])
    overlap = sum(whole.values())-union
    assert whole[17]-paid[17] == overlap > 0
    return (hi-lo, *(paid[k] for k in VECTORS), paid[0], overlap)


def bursts(d):
    # A byte already present at RETI extends the chain, including ties.
    last, clusters, peak = 0, [], [0,0]
    for (t,read,byte), (due,start,end) in zip(d['reads'],d['rows']['25'],strict=True):
        assert due == t and last <= start and read == start+33 and end == start+82
        assert t < read < t+1280 and 0 <= byte <= 255
        first = t > last
        if first:
            clusters.append(0)
        clusters[-1] += 1
        peak[int(not first)] = max(peak[int(not first)],read-t)
        last = end
    counts = Counter(clusters)
    assert sum(clusters) == 5734 and max(peak) == 948
    return (tuple(sorted(counts.items())), *peak)


def pair(arduino, native):
    names = ['replay.json']+[f'{stem}{ms}.json' for ms in PAUSES for stem in ('stop','arrivals')]
    assert arduino.resolve() != native.resolve()
    digest = sha256()
    for name in names:
        a, b = arduino/name, native/name
        data = a.read_bytes()
        assert not a.samefile(b) and data == b.read_bytes(), name
        digest.update(name.encode()+b'\0'+sha256(data).digest())
    print('BUILD_PAIR',len(names),digest.hexdigest(),flush=True)
    assert digest.hexdigest() == 'c3802e651c00bd9a13bff24d5ceb38a110106d12191879c4884f2a3630031fef'
    assert (arduino/'replay.json').read_bytes() == (arduino/'stop0.json').read_bytes()


def run(binary, arduino, native):
    pair(arduino,native)
    reference = json.loads(binary.read_bytes())
    replay.pauses.print_check.check(reference, 'binary')
    seen = {}
    for ms in PAUSES:
        d = json.loads((arduino/f'stop{ms}.json').read_bytes())
        side = json.loads((arduino/f'arrivals{ms}.json').read_bytes())
        summary = replay.pauses.inspect(d, ms, reference)
        for t, row in replay.events(d,side):
            assert seen.setdefault(t,row) == row
        rises = [t for t,axis,_,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
        assert len(rises) == 9174
        gaps = []
        for n in (237,238):
            k = 1402+int(152.38*(n-14)/5+.5)-30
            gaps.append(rises[k]-rises[k-1])
        assert gaps[0] == summary['gap']
        count = replay.motor(d)[0]
        pulses = [s for _,s,high,_ in d['extruder'] if high]
        assert sum(pulses) == 896 and len(pulses) == count and pulses.count(-1) == summary['reverse']
        cpu, rx = account(d), bursts(d)
        doubles = {0:24,200:22,275:20,500:20}[ms]
        assert rx == (((1,5734-2*doubles),(2,doubles)),948,391)
        assert gaps[1] == {0:4154,200:5057,275:49214,500:6445}[ms]
        assert cpu[0] == {0:31468030,200:32228507,275:32998603,500:36246611}[ms]
        print('BUILD_WORK',ms,cpu,rx,gaps,count,flush=True)
    credits = {t: (*r[:6],r[-2]) for t,r in seen.items() if r[-2]}
    assert len(seen) == 1128 and len(credits) == 14
    sender.check(arduino,credits)
    # Mutations beyond the artifact and replay hashes, at the cuts used
    # to count vector work, chain membership and receive latency.
    rows = d['rows']
    bad_rx = d['reads'][0].copy()
    bad_rx[1] += 1
    bad_due = rows['25'][0].copy()
    bad_due[0] -= 1
    bad_span = rows['21'][0].copy()
    bad_span[-1] = bad_span[1]
    at = next(s for _,s,*_ in rows['22'] if s > d['commands'][7])
    assert at+1 < d['commands'][264]
    bad_overlap = [at,at,at+1]
    for test, data in (
            (bursts, d | {'reads':[bad_rx]+d['reads'][1:]}),
            (bursts, d | {'rows':rows | {'25':[bad_due]+rows['25'][1:]}}),
            (account, d | {'rows':rows | {'21':[bad_span]+rows['21'][1:]}}),
            (account, d | {'rows':rows | {'23':[bad_overlap]}})):
        try:
            test(data)
        except AssertionError:
            continue
        raise AssertionError('mutated trace accepted')
    print('BUILD_CONTROLS',4)
    print('BUILD_MATCH',len(seen),len(credits),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
