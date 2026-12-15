"""Classify heated X/E steps by actual publication, without assuming
that the timer takes the same branches in different phase conditions.

Accept one or more .z captures with the corresponding .charge outputs
from g1_rx_advance_cost.py. Use only after g1_rx_credit_check.py.
The first storeless interior step at or below exit admits the shortcut.
Count subsequent eligible steps up to a seam or a period publication.
These are inferred opportunities on the baseline, not a stored phase.
Each pair of numbers reports step count and total Timer1 own cycles,
including the rest of the slot, excluding nested interrupts.
"""
from pathlib import Path
from collections import Counter
import hashlib,json,sys,zlib
from math import isqrt
from bisect import bisect_right

def analyze(path):
    raw=path.read_bytes()
    receipt=json.loads(path.with_suffix('.charge').read_bytes())
    doc=json.loads(zlib.decompress(raw))
    rec=receipt['on']
    assert hashlib.sha256(raw).hexdigest()==rec['captureSha256']
    assert doc['testedMerge']==receipt['sha'] and doc['archiveSha256']==receipt['archive'] and doc['elf']==receipt['elf']
    assert doc['advance']=='on' and doc['work']['advanceMs']==20 and doc['credit']==127
    n=doc['work']['count']
    assert n in (12,24,32,48,64,96,128) and doc['board']==receipt['board']
    assert doc['kind']==f'credit-{n}' and doc['work']['moves']==[[3072//n,0,384//n]]*n
    row,=doc['rows']
    assert row['status']=='completed' and not doc['releaseProof'] and row['inputFrameSha256']==receipt['inputSha256']
    slots=[s for s in row['newGenerationEnergyBoundaries']['records'] if s['consumedSlots']]
    assert len(slots)==3072 and [s['consumedGeneration'] for s in slots]==[1+i//(3072//n) for i in range(3072)]
    spans=row['irqSpans']
    starts=[s['start'] for s in slots]
    nested=Counter()
    for s in spans:
        if s['nested']:
            i=bisect_right(starts,s['start'])-1
            if i>=0 and slots[i]['end']>s['start']:
                assert s['end']<slots[i]['end']
                nested[i]+=s['end']-s['start']
    counts,work,changes=Counter(),Counter(),[]
    prior=None
    for i,slot in enumerate(slots):
        b=slot['before'];c=b['clock'];t=slot['timerCommit'];p=b['profile']
        energy=c['ticks'];rate=c['peak'];cap=b['queuedExitEnergy']
        assert slot['consumedSlots']==1 and p['remaining']==3072//n-i%(3072//n)
        assert rate==isqrt(energy) and 0<=rate<=p['maximumRate']
        if prior is not None:
            assert prior==(b['generation'],cap,b['queuedRate'],c,slot['consumedPeriod'])
        left=p['remaining']-1
        if not left:
            key='seam'
            prior=None
        elif t['periodPublications']:
            key='arm'
            if prior and slot['after']['clock']['ticks']!=energy:
                changes.append((i+1,b['generation'],rate,slot['after']['clock']['peak']))
            prior=None
        else:
            assert b['queuedRate']==rate>0 and energy==rate**2 and (energy<=cap or left>c['steps'])
            assert slot['after']['clock']==c and slot['after']['queuedRate']==rate
            assert b['generation']==slot['after']['generation'] and slot['after']['queuedExitEnergy']==cap
            if energy<=cap:
                key='again' if prior else 'first'
                prior=(b['generation'],cap,b['queuedRate'],c,slot['consumedPeriod'])
            else:
                assert prior is None
                key='above'
        counts[key]+=1
        work[key]+=slot['end']-slot['start']-nested[i]
    assert sum(counts.values())==3072 and counts['seam']==n and sum(work.values())==rec['timer1Own']
    print(path.stem,receipt['board'],receipt['work']['feed'],n,*(f'{k}={counts[k]}/{work[k]}' for k in ('again','first','above','arm','seam')),len(changes),changes[:4],flush=True)

if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit('Run with assertions enabled and at least one .z capture')
    for name in sys.argv[1:]:
        analyze(Path(name))
