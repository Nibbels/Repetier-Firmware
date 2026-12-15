"""Compare verified straight X/E runs in disjoint 24-X intervals.

Use the 128-line credit receipts or their 256-line doubled-distance
counterparts, each next to the corresponding compressed capture.
This is physical X speed averaged over a block, not an acceleration limit.
"""
from argparse import ArgumentParser
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
from statistics import pstdev
import zlib


def read(file):
    j = json.loads(file.read_bytes())
    data = file.with_suffix('.z').read_bytes()
    assert j['captureSha256'] == sha256(data).hexdigest()
    doc = json.loads(zlib.decompress(data))
    obs, = j['observations']
    row, = doc['rows']
    assert j['testedMerge']==doc['testedMerge'] and j['archive']==doc['archiveSha256']
    assert j['elf']==doc['elf'] and not j['releaseProof'] and not doc['releaseProof']
    b, kind, mode, feed, finish, offset = j['job']
    n = doc['work']['count']
    assert (n,finish) in ((128,940),(256,1740))
    assert b==doc['board']=='RF2000' and kind==doc['kind']=='credit-'+str(n)
    assert mode==doc['advance']=='on' and doc['work']['advanceMs']==20
    assert doc['work']['moves']==[[24,0,3]]*n and doc['work']['start']==65536+offset
    assert doc['credit']==127 and doc['work']['powered'] and feed==doc['work']['feed']==75
    base = obs['base']
    assert obs['adc']=='fixed' and obs['armGuard']==160 and base['status']=='completed'
    assert (base['rejected'],obs['rejectedArmControls'],obs['rejectedTraceControls'])==(7,6,5)
    assert base['transport']['inputSha256']==row['inputFrameSha256']
    motion = base['motion']
    e = motion['e']
    assert e['net']==3*n and not e['finalLead'] and not e['finalPending']
    x = [v['cycle'] for v in row['actualPlanner']['physicalXYZEdges']
         if v['generation']>0 and v['axis']=='X' and v['value']]
    assert motion['x']==len(x)==24*n and sorted(set(x))==x
    neg = [bisect_left(x,p['cycle']) for p in row['extrusion']['pulses'] if p['sign']<0]
    assert len(neg)==e['negative']
    scale = row['initialPlanner']['stepsPerMm'][0]
    assert 152.379 < scale < 152.381
    durations = [x[i+24]-x[i] for i in range(6*n,18*n,24)]
    assert len(durations)==n//2 and sum(durations)==obs['windows']['middle']['observedTicks']
    speeds = [24*16000000/(scale*d) for d in durations]
    return dict(job=j['job'], capture=j['captureSha256'], wire=row['inputFrameSha256'],
                elapsed=sum(durations), whole=obs['wholeMmPerS'], middle=obs['windows']['middle']['observedMmPerS'],
                low=min(speeds), high=max(speeds), spread=pstdev(speeds),
                variation=sum(abs(b-a) for a,b in zip(speeds,speeds[1:])),
                reverseAtX=neg, stops=obs['continuity']['zeroRateAfterLine'],
                empty=obs['continuity']['emptyCyclesAfterLine'], releaseProof=False)


if __name__ == '__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('reference',type=Path)
    parser.add_argument('candidate',type=Path)
    args=parser.parse_args()
    a,b=read(args.reference),read(args.candidate)
    assert a['job']==b['job'] and a['wire']==b['wire']
    print(json.dumps(dict(before=a,after=b)))
