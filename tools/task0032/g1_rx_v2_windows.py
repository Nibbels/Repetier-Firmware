#!/usr/bin/env python3
"""Check run 21 raw RF2000v2 windows and charge the IRQ overlap at each minimum.

Pass the ten partition ZIPs, in any order. These paths use a single TX order.
Keep the two starting compare targets distinct. Counts below one character
measure the lower tail of the time to the third completed byte after a UDR
read. No global deadline, physical pressure or release claim.
"""
from collections import Counter
from hashlib import sha256
import json
from statistics import median
import sys
from zipfile import ZipFile
from zlib import decompress

from g1_rx_v2_phase import PHASES, PINS


ELF = {
    'paired': '4d12c457f6185d1cf57e65114e62cca488de47b441271f7929e42db1c26f9a86',
    'pwm159': '8d0432935dc504f5bed1ee6f1ccb49b25fe039a3ec2d6eae5e835adfbb59d3d1',
}
STAMP = '34a536d5332cb1ff6ea183784be060f8fd033bc16b93d2eb98d72f5a3cec32b0'


def charge(spans, slices, a, b):
    active = [s for s in spans if s['end'] > a and s['start'] < b]
    fg = [s for s in slices if s[1] > a and s[0] < b]
    edges = sorted({a, b} | {max(s['start'], a) for s in active}
                   | {min(s['end'], b) for s in active}
                   | {p for s in fg for p in s if a < p < b})
    counter = Counter()
    for lo, hi in zip(edges, edges[1:]):
        owners = [s for s in active if s['start'] <= lo < hi <= s['end']]
        main = [s for s in fg if s[0] <= lo < hi <= s[1]]
        if owners:
            assert not main
            s = min(owners, key=lambda s: s['end'] - s['start'])
            assert all(o['start'] <= s['start'] and o['end'] >= s['end'] for o in owners)
            counter[s['vector']] += hi - lo
        else:
            assert len(main) == 1
            counter[0] += hi - lo
    assert sum(counter.values()) == b - a and counter[25] == 33
    return dict(counter)


def inspect(z, name):
    stats = json.loads(z.read(name))
    assert 'orders' not in stats and 'txTie' not in stats
    trial = stats['adc'].removesuffix('-fixed')
    head, digest, initial, control = PINS[trial]
    phase, offset = stats['B'], stats['offset']
    assert phase in (initial, initial % 64) and offset in PHASES
    filename = 'RF2000v2.sweep.on.30' + (f'.p{offset}' if offset else '')
    stem = f'{trial}-fixed-{phase}/{filename}'
    assert name == stem + '.stats'
    content = z.read(stem + '.z')
    assert stats['capture'] == sha256(content).hexdigest()
    # Decode only the unambiguous fields of these fixed, compact captures.
    # The planner timeline is large and unrelated to a UART window.
    data = decompress(content).decode('ascii')
    def field(key):
        marker = '"' + key + '":'
        assert data.count(marker) == 1, key
        pos = data.index(marker) + len(marker)
        return json.JSONDecoder().raw_decode(data,pos)[0]
    assert field('archiveSha256') == digest and field('testedMerge') == stats['sha'] == head
    assert field('elf') == stats['elf'] == ELF[trial] and stats['releaseProof'] is False
    work = field('work')
    assert work['moves'] == [[512, 0, 64]] * 6 and work['feed'] == 30
    assert '"emptyCompletionStore":' not in data
    assert data.count('"status":"completed"') == 1 and stats['status'] == 'completed'
    assert field('inputFrameSha256') == stats['stamp'] == STAMP
    assert stats['board'] == 'RF2000v2'
    assert not field('dorEvents') and not field('firmwareLossFlags')
    assert Counter(e['sign'] for e in field('pulses')) == {1:391, -1:7}
    per = field('actualPeripherals')
    assert per['initialState']['timer0Ocr'] == [0, phase]
    pwm = per['actualPwmServices']
    adc = per['adc']['resultReads']
    assert all(s['due'] == 64*(phase+1)+i*4096 for i,s in enumerate(pwm))
    # With the next B target at zero the first warm compare is already
    # serviced before the first ADC conversion completes.
    if phase == 0:
        assert pwm[0]['end'] < per['adc']['completions'][0]['cycle']
        pwm = pwm[1:]
    assert len(adc) == len(pwm)
    assert all(s['start'] < r['lowCycle'] < r['highCycle'] < s['end']
               and r['value'] == 512 for s,r in zip(pwm,adc))
    reads = field('byteReads')
    assert len(reads) == 10108 and all(r['id'] == i and not r['status'] for i,r in enumerate(reads))
    gaps = [r['complete'] - q['readComplete'] for r,q in zip(reads[2:], reads)]
    gap = min(gaps)
    index = gaps.index(gap)
    assert gap > 0 and stats['gap'] == gap and gaps[stats['index']] == gap
    if not offset and phase == initial:
        assert (gap, stats['peak'], stats['rearm']) == (control, 72, 485)
    a, b = reads[index]['complete'], reads[index]['readComplete']
    assert reads[index+2]['complete'] - a == 1280
    owners = charge(field('irqSpans'), field('foregroundSlices'), a, b)
    batches = [i for i, p in enumerate(pwm, 1) if not i % 32 and p['start'] < b and p['end'] > a]
    return dict(B=phase, offset=offset, gap=gap, index=index, complete=a, read=b, owners=owners,
                publication=batches, windows=len(gaps), belowChar=sum(g < 640 for g in gaps),
                belowHalf=sum(g < 320 for g in gaps), capture=stats['capture'])


def report(rows):
    out = {}
    for k in (64,159,0,31):
        group = [r for r in rows if r['B'] == k]
        assert len(group) == len(PHASES) and {r['offset'] for r in group} == set(PHASES)
        minimum = min(r['gap'] for r in group)
        out[k] = dict(minimum=minimum, median=median(r['gap'] for r in group),
                      minima=[r for r in group if r['gap'] == minimum],
                      withAdc=sum(bool(r['publication']) for r in group),
                      withOverflow=sum(23 in r['owners'] for r in group),
                      **{s: sum(r[s] for r in group) for s in ('windows','belowChar','belowHalf')})
    return out


def main(paths):
    assert len(paths) == 10
    rows = []
    for path in paths:
        with ZipFile(path) as z:
            files = sorted(n for n in z.namelist() if n.endswith('.stats'))
            assert len(files) == 8 and len(z.namelist()) == len(set(z.namelist()))
            rows.extend(inspect(z, f) for f in files)
    print(json.dumps(dict(summary=report(rows), rows=rows, releaseProof=False), indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main(sys.argv[1:])
