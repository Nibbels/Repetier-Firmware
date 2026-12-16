"""Small diagnostic for already verified L20 96/128/256 runs.

Uses clock samples and queue records in the existing trace, no new AVR run.
Returns (total absolute cap change, per-line observations). Values are not
cross-image predictions. The model covers only the two explicit X grids.
"""
from bisect import bisect_left, bisect_right
import argparse
from hashlib import sha256
import json
from pathlib import Path
import zlib
from g1_rx_credit_pairs import reference, REFERENCE, JOBS


def supply_history(raw):
    work = raw['inputs']
    n = work['count']
    assert n in (96, 128, 256)
    steps, feed = (32, 60) if n == 96 else (24, 75)
    assert work['feed'] == feed and work['moves'] == [[steps, 0, steps//8]] * n
    assert work['advanceMs'] == 20
    clock = raw['actualPeripherals']['actualOverflowServices']
    millis = raw['actualForeground']['completedCalls']['millis']
    planner = raw['actualPlanner']
    ends = [o['end'] for o in clock]
    queries = [m['start'] for m in millis]
    assert queries == sorted(queries) and ends == sorted(ends)
    def read(a, b):
        times = queries[bisect_left(queries,a):bisect_left(queries,b)]
        if times:
            t, = times
            o = clock[bisect_right(ends,t)]
            assert t < o['start']
            return o['clockBefore'][0]
    def calls(name):
        return [r for r in planner['completedCalls'] if r['kind']==name+'(']
    records = zip(calls('PrintLine::setSegmentGeometry'),
                  calls('MotionPlanner::prepareCheckedMove'),
                  calls('MotionPlanner::updateLookahead'),
                  planner['publications'], planner['activations'][3:], strict=True)
    elapsed = rate = count = last = 0
    result = []
    for line,(g,p,l,u,a) in enumerate(records,1):
        assert g['line']==p['line']==l['line']==u['generation']==a['generation']==line
        assert g['end']<=p['start']<p['end']<=l['start']<l['end']<=u['cycle']<a['cycle']
        q = g['countAtEntry']
        now = read(p['start'],p['end'])
        stamp = read(l['end'],u['cycle'])
        assert 0 < q <= 26 and stamp is not None and (now is None)==(rate==0)
        # q is read before segment geometry. Neither the upper queue bias nor
        # near-full retirement is reached by the cases admitted here.
        pace = rate if rate and now-last<=8 else 0
        if q < 14:
            pace -= pace//32
        ticks = 16_000_000 * steps / 152.3800048828125 / feed
        if q < 10 and (not pace or q<=5):
            ticks += 3*(250_000-ticks)/(q+1)
        maximum = 16_000_000 // int(ticks/steps)
        if pace:
            maximum = min(maximum,pace)
        assert maximum==u['maximumRate']==a['maximumRate'], (line,q,rate,pace,maximum,u['maximumRate'])
        gap = stamp-last if line>1 else None
        sample = None
        if not count or gap>8:
            rate = elapsed = 0
            count = 1
        else:
            count += 1
            elapsed += gap
            if count == 9:
                sample = min(31250, 8000*steps//elapsed) if elapsed>=4 else 0
                rate = rate+int((sample-rate)/4) if rate and sample else sample
                elapsed = 0
                count = 1
        result.append(dict(line=line,q=q,maximum=maximum,prepare=now,record=stamp,
                           gap=gap,sample=sample,rateAfter=rate))
        last=stamp
    assert len(result)==n
    return dict(variation=sum(abs(b['maximum']-a['maximum']) for a,b in zip(result,result[1:])),
                segments=result)


def inspect(path, digest, pin, key):
    data=path.read_bytes()
    assert sha256(data).hexdigest() == digest
    # The digest is from the full credit-pair checker. This secondary
    # attribution supports single-order captures only. Avoid materializing
    # several hundred MB of unrelated interrupt records.
    payload=zlib.decompress(data).decode('ascii')
    def field(name):
        marker='"'+name+'":'
        assert payload.count(marker)==1, name
        return json.JSONDecoder().raw_decode(payload,payload.index(marker)+len(marker))[0]
    assert field('testedMerge')==pin['testedMerge'] and field('archiveSha256')==pin['archive']
    assert field('elf')==pin['elf'][key[0]]
    work=field('inputs')
    assert (work['count'],work['feed'],work['start'])==(key[1],key[2],65536+key[3])
    return supply_history(dict(inputs=work,actualPeripherals=dict(actualOverflowServices=field('actualOverflowServices')),
        actualForeground=dict(completedCalls=dict(millis=field('millis'))),actualPlanner=field('actualPlanner')))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checked', type=Path, help='complete g1_rx_credit_pairs.py JSON')
    parser.add_argument('outputs', type=Path, help='candidate captures directly in OUTPUTS')
    parser.add_argument('--rxdata',required=True,type=Path)
    parser.add_argument('--experiments',required=True,type=Path)
    args=parser.parse_args()
    report=json.loads(args.checked.read_bytes())
    assert report['complete'] and report['reference']==REFERENCE
    assert sorted(tuple(d['key']) for d in report['cases'])==sorted(JOBS)
    results=[]
    for d in report['cases']:
        key=tuple(d['key'])
        if key[1] not in (96,128,256):
            continue
        entry=dict(key=key)
        for role in ('reference','candidate'):
            assert len(d[role]['rows'])==1
            path=(reference(args,key).with_suffix('.z') if role=='reference'
                  else args.outputs/('-'.join(map(str,key))+'.z'))
            entry[role]=inspect(path,d[role]['capture'],report[role],key)
        results.append(entry)
    assert len(results)==19
    print(json.dumps(dict(releaseProof=False,cases=results),indent=2))
