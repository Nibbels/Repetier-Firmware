"""Check equal-rate Advance updates on the 108+16 traces from #8 or #11.

Run after g1_rx_delivery.py and g1_rx_ratios.py. Supply the delivery report
and the root containing joint/ and ratio/. This is a counterexample to
skipping the setter on equal rates, not a firmware failure.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile
import zlib

SHA = 'b9137506e93b537b9f9953c8eebf504b9a688bee'
ZIP = '518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c'
COUNTERS = {
    'RF1000-ratios-on': 18978326, 'RF2000-X44-ratios-on': 18992748,
    'RF2000-ratios-on': 18992069, 'RF2000v2-ratios-on': 18978765,
    'RF2000-bursts-on': 20057202, 'RF2000v2-bursts-on': 20065193,
}


PLATEAU = ('d0c32793471d2a6393b3570d657b9ae65271dae9',
           'e8c7656184bd803b5251983ee5704b4b8ea49f931e200daebd09f767b061bc3f')
PLATEAU_COUNTERS = {
    'RF1000-ratios-on': 18980280, 'RF2000-X44-ratios-on': 18982900,
    'RF2000-ratios-on': 18985366, 'RF2000v2-ratios-on': 18984425,
}


def expected(product, old, pending):
    # Independent interval projection. An integral product or positive
    # pending balance collapses the interval to the integer floor.
    lo = product//65536
    hi = (product+65535)//65536 if pending <= 0 else lo
    return min(hi, max(old, lo))


def one(args):
    file, digest, pair = args
    if file.suffix=='.json' and not file.exists():
        # One member per case, also when keeping the four original batches
        # in root/zips instead of extracting over a gigabyte of JSON.
        def members():
            for item in (file.parent.parent/'zips').glob('*.zip'):
                with ZipFile(item) as archive:
                    if 'ratio/'+file.name in archive.namelist():
                        yield archive.read('ratio/'+file.name)
        data, = members()
    else:
        data = file.read_bytes()
    assert sha256(data).hexdigest() == digest
    doc = json.loads(zlib.decompress(data) if file.suffix == '.z' else data)
    assert (doc['testedMerge'], doc['archiveSha256']) == pair
    row, = doc['rows']
    traces = {t['start']:t for t in row['extrusion']['timer1']}
    counts, examples = Counter(), []
    for entry in row['newGenerationEnergyBoundaries']['records']:
        if not entry['consumedSlots']:
            continue
        before = entry['before']
        profile = before['profile']
        if profile['remaining'] == 1:
            continue  # handoff uses the successor's gain
        timer = traces[entry['start']]
        if not timer['setters']:
            continue
        (old, pending, new), = timer['setters']
        rate, gain = before['clock']['peak'], profile['leadGain']
        product = rate*gain
        assert timer['leadAfter'] == new == expected(product, old, pending)
        same = rate == before['queuedRate']
        counts[same,old == new] += 1
        if same and old != new:
            assert entry['consumedGeneration'] == 114 and profile['remaining'] == 8
            assert gain == 163 and rate == (1523 if 'bursts' in file.name else 1493)
            assert (old,pending,new) == (4,1,3)
            assert timer['pendingBefore'] == timer['pendingAfter'] == 0
            assert expected(product,old,0) == old
            assert pending+new-old == 0 and pending+old-old != 0
            examples.append((file.stem,entry['start']))
    return counts, examples


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('report', type=Path)
    ap.add_argument('root', type=Path)
    a = ap.parse_args()
    j = json.loads(a.report.read_bytes())
    r = json.loads((a.root/'ratio/summary.json').read_bytes())
    pair = j['testedMerge'], j['archiveSha256']
    assert pair in ((SHA, ZIP), PLATEAU)
    for doc in (j,r):
        assert (doc['testedMerge'], doc['archiveSha256']) == pair and not doc['releaseProof']
    assert j['completed'] == len(j['rows']) == 108 and len(r['cases']) == 16
    regular = [(a.root/'joint'/v['uart']['job'],v['captureSha256'],pair)
               for v in j['rows'] if v['advance'] == 'on']
    mixed = [(a.root/'ratio'/(v['board']+'-'+v['timing']+'-on.json'),v['captureSha256'],pair)
             for v in r['cases'] if v['mode'] == 'on']
    assert len(set(regular)) == len(regular) == 65 and len(set(mixed)) == len(mixed) == 8
    checks = ((regular,118385,0,{}),(mixed,6568,6,COUNTERS)) if pair==(SHA,ZIP) else (
        (regular,118376,0,{}),(mixed,6564,4,PLATEAU_COUNTERS))
    with ProcessPoolExecutor(2) as pool:
        for files, stable, changed, cases in checks:
            counts, failures = Counter(), []
            for c, rows in pool.map(one,files):
                counts.update(c)
                failures.extend(rows)
            assert counts[True,True] == stable and counts[True,False] == len(failures) == changed
            assert dict(failures) == cases
            print(len(files), counts, sorted(failures))
