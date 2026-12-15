#!/usr/bin/env python3
"""Compare RF2000 Canonical 2899 and 2902 after adc_set and gauge_linked.

Pass the meter checkout at 390f2b343d8f34ab095800a56bffc1076132ed07
(sensor and gauge_budget), followed by reference and candidate result roots.
Each root contains gauge.json, fixed-high.json, ramp/adc.json and raw captures
under joint, high and ramp. Preserve the separate strict equal-length check.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys
import zlib

IMAGES = (
    ('b3af25ad0410a1670906705eb63454397276ca33',
     '1bceea03124acd15696759fe79e51266714ba14a2c82bb2aa556a74f6ce9e6eb',
     '9df22dd8d5f8aab71240ed7131f2185f56049520910e5c23011335a7b96dc2ad'),
    ('a7c466af8c2481516c4abe25b90ce01f695491b0',
     'd17d9448c23001bd7abf9c159c0cbb0e651565e10ad62b0b10e73a7e9193ddd6',
     '75b197d222b33675abf27407c23deb5b266c46846e7f06e7f60819212f3f9f60'))
END = 940 * 16000


def chronology(twi, end):
    """Two reads then a command per result. Only the seventh may be incomplete."""
    data = twi['sensor']
    tx = twi['transactions']
    conv = data['conversions']
    assert END <= end < 988 * 16000
    assert twi['phase'] == 'idle' and not twi['pending'] and not twi['statusPending']
    assert 18 <= len(tx) <= 21 and len(conv) == 1 + len(tx) // 3
    assert [c['raw'] for c in conv] == [0, 0, 3000, 3000, 3000, 0, 0, 0][:len(conv)]
    assert data['completions'] == [c for c in conv if c['readyCycle'] <= end]
    age, extra = [], []
    previous = 0
    for i, t in enumerate(tx):
        c = conv[i // 3]
        assert previous < t['startWrite'] < t['stopComplete'] <= end
        previous = t['stopComplete']
        if i % 3 == 2:
            assert not t['received'] and t['addressByte'] == 146
            at = conv[i // 3 + 1]['acceptedCycle']
            assert t['startWrite'] < at < previous
            assert t['transmitted'] == [dict(cycle=at, value=156)]
            continue
        assert t['addressByte'] == 147 and not t['transmitted']
        assert t['startWrite'] >= c['readyCycle']
        assert all(b['resultId'] == c['id'] and b['busyConversionId'] is None for b in t['received'])
        assert [b['value'] for b in t['received']] == [c['raw'] >> 8, c['raw'] & 255, 28]
        if i < 18:
            age.append(previous - c['readyCycle'])
        else:
            extra.append(previous)
    assert len(age) == 12
    return dict(maxAge=max(age), start7=conv[6]['acceptedCycle'], stop7=extra,
                ready7=conv[6]['readyCycle'] <= end, started8=len(conv) == 8, end=end)


def read(folder, image):
    from g1_rx_adc_set import gauge_budget, sensor
    one = json.loads((folder / 'gauge.json').read_bytes())
    assert (one['sha'], one['digest'], one['elf']) == image and not one['releaseProof']
    probe = {(r['case'], r['age'], r['clock']): r for r in one['rows']}
    assert len(probe) == len(one['rows']) == 15
    results = {}
    for fixed, relative, count in ((True, 'fixed-high.json', 16), (False, 'ramp/adc.json', 28)):
        report = json.loads((folder / relative).read_bytes())
        assert (report['testedMerge'], report['archiveSha256'], report['elf']) == image
        assert not report['releaseProof'] and len(report['rows']) == count
        for r in report['rows']:
            feed, mode, phase = r['feed'], r['mode'], r['phase']
            key = fixed, feed, mode, phase
            stem = f'RF2000.sweep.{mode}.{feed}' + (f'.p{phase}' if phase else '')
            sub = ('high' if phase else 'joint') if fixed else 'ramp'
            data = (folder / sub / (stem + '.z')).read_bytes()
            assert sha256(data).hexdigest() == r['source']
            doc = json.loads(zlib.decompress(data))
            assert (doc['testedMerge'], doc['archiveSha256'], doc['elf']) == image
            assert doc['board'] == 'RF2000' and not doc['releaseProof']
            raw, = doc['rows']
            assert r['status'] == raw['status'] and r['uart'] > 0
            assert key not in results and doc['advance'] == mode
            work = doc['work']
            assert (work['start'], work['feed'], work['finishMs']) == (65536 + phase, feed, 940)
            if r['status'] == 'completed':
                assert feed != 75 and r['peak'] <= 127 and r['internal'] == 3066 and r['heater']['passes'] == 9
                assert r['gauge'] == gauge_budget(raw['actualForeground'])
                twi = raw['actualPeripherals']['actualTwi']
                assert r['sensor'] == sensor(twi)
                r.update(chronology(twi, raw['elapsedCycles']))
                wire = raw['actualRx']['byteReads']
                assert len(wire) == 10108
            else:
                assert feed == 75 and r['status'] == 'rx-loss' and r['peak'] == 128
                wire = raw['loss']['reads']
                assert len(wire) == r['firstLoss'] + 108 == len(raw['loss']['consumed']) + 128
            assert sha256(bytes(b['value'] for b in wire[:108])).hexdigest() == r['input']
            results[key] = work, r
            del doc, raw
    assert len(results) == 44
    return probe, results


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    for name in ('meter', 'reference', 'candidate'):
        arg.add_argument(name, type=Path)
    opt = arg.parse_args()
    sys.path.insert(0, str((opt.meter / 'tools/task0032').resolve()))
    p, x = read(opt.reference, IMAGES[0])
    q, y = read(opt.candidate, IMAGES[1])
    assert p.keys() == q.keys() and x.keys() == y.keys()
    for k, r in p.items():
        s = q[k]
        assert all(r[f] == s[f] for f in ('control', 'display'))
        assert r['counts']['thermal'] == 2 and s['counts']['thermal'] == (2 if k[0] == 'ready' else 1)
        assert all(r['counts'][f] == s['counts'][f] for f in ('context', 'revoke'))
        print('visit', k, r['cycles'], s['cycles'], r['cache'], s['cache'])
    pairs = []
    for k, (job, r) in x.items():
        after, s = y[k]
        assert job == after and r['input'] == s['input'] and r['status'] == s['status']
        if r['status'] == 'rx-loss':
            print('first loss', k, r['firstLoss'], s['firstLoss'])
            continue
        pairs.append((r, s))
    assert len(pairs) == 36
    for side, expected in enumerate(({(False,0,False):32, (True,0,False):4},
            {(False,0,False):24, (True,0,False):2, (True,1,False):4, (True,2,False):2, (True,2,True):4})):
        rows = [pair[side] for pair in pairs]
        assert Counter((r['ready7'], len(r['stop7']), r['started8']) for r in rows) == expected
        print('image', IMAGES[side][0], 'tail', expected, 'after 940 ms', sum(t > END for r in rows for t in r['stop7']),
              'mean CPU share', mean(r['gauge']['total'] / r['end'] for r in rows))
    for label, fn in [('age', lambda r: r['maxAge']), ('trigger7', lambda r: r['start7']),
                      ('cycles', lambda r: r['gauge']['total']), ('calls', lambda r: r['gauge']['calls']),
                      ('mean visit', lambda r: r['gauge']['total'] / r['gauge']['calls']),
                      ('uart', lambda r: r['uart']), ('peak', lambda r: r['peak'])]:
        old, new = zip(*[(fn(a), fn(b)) for a, b in pairs])
        delta = [v - u for u, v in zip(old, new)]
        print(label, 'old, new, delta ranges', *( (min(d), max(d)) for d in (old, new, delta)),
              'lower, higher', sum(v < 0 for v in delta), sum(v > 0 for v in delta))
    print('36 paired completions, 8 paired losses, 15 isolated visits, releaseProof=False')


if __name__ == '__main__':
    main()
