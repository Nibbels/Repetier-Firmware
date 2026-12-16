#!/usr/bin/env python3
"""Task0032, run 24. Sum actual COMPB spans, check the RF2000/v2 instruction split.

Input one or more phase partition ZIPs and the matching firmware ZIP.
Warm powered X+E only. Per TX order. No artificial charge outside the
recorded interval, no extrapolated deadline or release proof. The breakdown
is for complete services between first/last X rises only. Clipped edge
services are separately included in the observed busy fraction.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from zlib import decompress

HEAD = 'be693f4dd5bfadd77ed0720012dcbe956ced3b1f'
ARCHIVE = 'ef9b841184078687670e99dc609ae9abd1653886b885f5d490ecc3988c70c3ea'
ELF = dict(RF2000='e76796dcbba130547eb5c34b6849eb7fa55fbe2e9f25fd52aa9dd437fdaad819',
           RF2000v2='6d6a560d3cb6c6f0edcf12581fe598265397c78039fc7dba37d2f5f2cc7d7197')
sha = lambda b: hashlib.sha256(b).hexdigest()


def profile(r, *, alternate=False):
    assert r['status'] == 'completed' and not r['releaseProof']
    p = r['actualPeripherals']
    init = p['initialState']
    assert init['timer0Ocr'] == [0,159] and init['initialHeaterPwmPhase'] == 204
    pwm = p['actualPwmServices']
    adc = p['adc']['resultReads']
    assert len(pwm) == len(adc) == p['adcSamplesConsumed']
    assert p['adcBatchesPublished'] == len(adc)//32
    assert not p['adc']['lostResultsWhileLocked']
    assert [s['due'] for s in pwm] == list(range(10240,r['elapsedCycles']+1,4096))
    # COMPB remains masked internally. A Timer1 parent does not own its child cycles.
    spans = sorted((s['start'],s['end']) for s in r['irqSpans'] if s['vector']==22)
    assert spans == [(s['start'],s['end']) for s in pwm]
    assert all(e <= f for (_,e),(f,_) in zip(spans,spans[1:]))
    other = sorted((s['start'],s['end']) for s in r['irqSpans'] if s['vector']!=22)
    j=0
    for a,b in spans:
        while j<len(other) and other[j][0]<a:
            assert other[j][1]<=a or other[j][1]>=b
            j+=1
        assert j==len(other) or other[j][0]>=b
    hot = p['actualPoweredLease']
    frames = {f['start']:f for f in hot['pwmFrames']}
    assert len(frames)==len(hot['pwmFrames'])
    assert all(g['duty']==255 for g in hot['grants'])
    x = [e['cycle'] for e in r['actualPlanner']['physicalXYZEdges']
         if e['generation']>0 and e['axis']=='X' and e['value']]
    assert len(x) in (3072,6144) and all(a<b for a,b in zip(x,x[1:]))
    left,right=x[0],x[-1]
    charges = Counter()
    histogram = Counter()
    clips = total = count = peaks = overlap = 0
    duty = 0
    for i, (s, read) in enumerate(zip(pwm,adc),1):
        a,b = s['start'],s['end']
        assert s['vector']==22 and s['due'] <= a < s['acknowledge'] < s['rearm'] < read['lowCycle'] < read['highCycle'] < b
        assert s['rearm']-a==83 and read['highCycle']-read['lowCycle']==2
        old=(204 + 2*(i-1)) % 256
        frame = old==0
        assert frame == (a in frames)
        if frame:
            f=frames[a]
            assert f['end']==b and f['phase']==0 and f['frameDuty'] in (0,254)
            duty=f['frameDuty']
            assert f['outputHigh']==bool(duty)
        # The alternate panel trial changes only SBRS r24,2 to SBRS r24,1.
        key = bool((old+2)&(2 if alternate else 4))
        # Disassembly addresses for RF2000, RF2000v2 layout shifted.
        # Entry+JMP 8, 124d8..1251c 65, 128d8..12918 incl. RETI 67.
        # Timer3 guard + OCR0B at 1251e..12532. Compensation 12534..12562.
        # 12564..12604 heater, 12606..1261a fan (OFF), 12664..12690 ticks.
        # ADCL completion recorded at the second cycle of the LDS, +7
        # from ADCSRA. Check the entire prefix independently of the tail.
        wdi = 8 + {62:65,0:67}.get(i%125,0)
        ticks = 28 + 6*(i%39==0) + {196:-3,0:10}.get(i%391,0)
        heater = 31 + (110+10*bool(duty) if frame else 2*(old==duty==254))
        assert read['lowCycle']-a==83 + wdi + heater + 13 + ticks + 7, (i,s,read,duty)
        # 12694..127bc incl. normal accumulation via 129e0 costs 36.
        # Idle keyboard 127c0..128d6 costs 5 or 74. Extra cycles in the
        # ADC tail are conditional on a true 32nd sample, including wrap.
        keys = 5+69*key
        extra = b-read['lowCycle']-29-keys-67
        if i%32:
            assert extra==0
        else:
            assert key!=alternate and extra in (174,221,224,349), (i,extra)
        z=dict(entryExit=140,guard=7,rearm=3,compensation=wdi,heaters=heater,
               fansOff=13,ticks=ticks,adc=36,publication=extra,keys=keys)
        assert sum(z.values())==b-a
        total += b-a
        if left<=a<b<=right:
            charges.update(z)
            count+=1
            histogram[b-a]+=1
            peaks=max(peaks,b-a)
            overlap+=bool(extra and key)
        else:
            clips+=max(0,min(right,b)-max(left,a))
    busy = sum(charges.values())+clips
    assert busy==sum(max(0,min(right,b)-max(left,a)) for a,b in spans)
    return dict(stop=r['elapsedCycles'],allBusy=total,allCalls=len(pwm),window=right-left,
                busy=busy,pct=100*busy/(right-left),calls=count,clipped=clips,
                peak=peaks,adcKey=overlap,totals=charges,histogram=histogram)


def read(path):
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        for name in sorted(n for n in z.namelist() if n.endswith('.z')):
            buf = z.read(name)
            digest=sha(buf)
            if '/' not in name:
                assert json.loads(z.read(name[:-2]+'.json'))['captureSha256']==digest
            doc=json.loads(decompress(buf))
            assert doc['testedMerge']==HEAD and doc['archiveSha256']==ARCHIVE and doc['elf']==ELF[doc['board']]
            assert not doc['releaseProof']
            for order,r in enumerate(doc['rows']):
                assert r['board']==doc['board'] and {k:v for k,v in doc['work'].items() if k!='transportStart'}==r['inputs']
                yield dict(name=name,order=order,capture=digest,board=r['board'],**profile(r))
            del r,doc


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert len(sys.argv)>=3 and sha(Path(sys.argv[1]).read_bytes())==ARCHIVE
    with ZipFile(sys.argv[1]) as z:
        for b,h in ELF.items():
            assert sha(z.read(b+'/build/Repetier.ino.elf'))==h
    seen=set()
    for path in sys.argv[2:]:
        for row in read(path):
            k=row['name'],row['order']
            assert k not in seen
            seen.add(k)
            print(json.dumps(row),flush=True)
