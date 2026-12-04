"""Bound E-free coast time without exposing private source coordinates."""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from math import floor,isqrt
from pathlib import Path
import json,runpy,sys
from job_input import ELF_SHA,JOB_SHA,SOURCE_SHA,f32,host,read_job,records,sample_e
from linked_fields import decode_fields

CLOCK=16000000
RATE=31250
ACC=(228570,228570,128000)
SCALE=(f32(4.761875*32),f32(4.761875*32),1280.)
SOFT=(180.,245.,200.)
ALLOWED=set(b'G1 G92 M106 G4 M104 M140 G90 M82 M190 M109 G28 M3001 M3909 M3912 T0 M3079 M84'.split())
MANIFEST_SHA='83317174a98c89cef40a7e8eac1ece30a508286e0c4ecabb6a3891136c527e31'

@lru_cache(None)
def period_sum(n,axis,entry_rest,exit_rest):
    if n<2:return 0
    a=ACC[axis]
    def root(k):
        energy=RATE**2
        if entry_rest:energy=min(energy,2*a*k)
        if exit_rest:energy=min(energy,2*a*(n-k))
        return isqrt(energy)
    # Disjoint internal primary-rise intervals only. Ignore the first slot,
    # any launch delays, cross-segment gaps, and the first recovery period.
    total=(n-1)*512
    near=set()
    if entry_rest:near.update(range(1,min(n,33)))
    if exit_rest:near.update(range(max(1,n-32),n))
    for k in near:
        largest_denominator=max(isqrt(a),root(k)+root(k+1))
        total+=(2*CLOCK+largest_denominator-1)//largest_denominator-512
    return total

def classify(rows,threshold):
    cap_pass=passed=0
    minimum=None
    for first,last,segments in rows:
        primary=[x for x in segments if x is None or x[0]]
        cap=sharpened=0
        for i,seg in enumerate(primary):
            if seg is None:continue
            count,axis=seg
            cap+=max(0,count-1)*512
            sharpened+=period_sum(count,axis,i==0,i+1==len(primary))
        cap_pass+=cap>threshold;passed+=sharpened>threshold
        if minimum is None or sharpened<minimum[0]:minimum=(sharpened,first,last)
    return dict(paired=len(rows),qualifyByRateCap=cap_pass,additionalByStationaryEndpoint=passed-cap_pass,
                qualify=passed,unproved=len(rows)-passed,minimumClocks=minimum[0],minimumSourceLines=minimum[1:])

def scan(raw,decode):
    xyz={};current_e=remainder=0.;active=None;closed=[];other=Counter();strokes=Counter()
    setup=[];first=False
    def q(t,axis):
        v=decode(t) if isinstance(t,bytes) else t
        assert 0<=v<SOFT[axis]
        return floor(f32(v*SCALE[axis])+.5)
    for line,cmd,fields in records(raw):
        assert cmd in ALLOWED
        if cmd in (b'G90',b'M82',b'G28',b'M3912',b'T0'):
            assert not first
            setup.append(cmd)
            if cmd==b'G28':assert not fields;xyz.clear()
            if cmd==b'M3912':
                assert fields=={b'S':b'2000',b'P':b'5000',b'I':b'2'}
                # Firmware constant in successful queueLines; subsequent internal
                # prime moves omit Z. No source XY coordinate is inferred.
                xyz={b'Z':f32(.35)}
            continue
        if cmd==b'G92':
            assert set(fields)=={b'E'} and decode(fields[b'E'])==0
            current_e=0.
            continue
        if cmd!=b'G1':
            if active:active[2].append(cmd.decode())
            continue
        assert setup==[b'G90',b'M82',b'G28',b'M3912',b'T0']
        first=True
        if b'E' in fields:
            target=decode(fields[b'E']);delta=f32(target-current_e)
            steps,remainder=sample_e(current_e,target,remainder)
            current_e=target
        if set(fields)=={b'E',b'F'}:
            assert decode(fields[b'F'])==1800 and .59999<abs(delta)<.60001
            strokes[steps]+=1
            if delta<0:
                assert active is None
                active=(line,[],[])
            else:
                assert active is not None
                assert not set(active[2])-{'M104','M106','G4'}
                other[' '.join(active[2]) or '(none)']+=1
                closed.append((active[0],line,active[1]))
                active=None
        elif active:
            assert b'E' not in fields and set(fields)&{b'X',b'Y',b'Z'}
            ds=[]
            for i,k in enumerate((b'X',b'Y',b'Z')):
                if k not in fields:ds.append(0);continue
                ds.append(None if k not in xyz else abs(q(fields[k],i)-q(xyz[k],i)))
            if None in ds:
                assert not closed
                active[1].append(None)
            else:
                n=max(ds);active[1].append((n,ds.index(n)))
        xyz.update({k:v for k,v in fields.items() if k in (b'X',b'Y',b'Z')})
    assert active and len(closed)==3068 and sum(strokes.values())==6137
    return closed,active[0],other,strokes

def verify(source,archive,historical):
    pins=json.loads(Path(__file__).with_name('source-pins.json').read_text())
    for path,digest in pins.items():
        assert sha256((source/path).read_bytes()).hexdigest()==digest,path
    assert sha256((historical/'manifest_service.py').read_bytes()).hexdigest()==MANIFEST_SHA
    sys.path.insert(0,str(source/'tools/task0032'))
    prior=runpy.run_path(str(historical/'manifest_service.py'))
    own,pending,arm=prior['supply'](archive,dict(testedSha=SOURCE_SHA,elfSha256=ELF_SHA))
    deadline=prior['deadlines'](13,own,pending)
    assert (own,pending,arm,deadline)==(283,5804,2442,136817)
    return own,pending,arm,deadline

def summarize(source,archive,prior,raw,values,stats):
    own,pending,arm,deadline=verify(source,archive,prior)
    result=dict(sourceJobSHA256=JOB_SHA,firmware=SOURCE_SHA,elfSHA256=ELF_SHA,
        ownersOwnClocks=own,pendingClocks=pending,queuedStoreToArmClocks=arm,deadlineFromEligible=deadline,
        strictThresholdFromStore=arm+deadline,linkedDecoderStats=stats,byWire={},releaseProof=False)
    for name,decode in [('ascii',lambda t:values[t]),('binary-v2',host)]:
        rows,terminal,other,strokes=scan(raw,decode)
        result['byWire'][name]=dict(all=classify(rows,arm+deadline),withSuccessfulPrime=classify(rows[:1],arm+deadline),
            independentOfInitialPrimeXYZ=classify(rows[1:],arm+deadline),unpairedTerminalRetractLine=terminal,
            otherCommandsWithinCoasts=other,neutralFlowNominalPureSteps=strokes)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','archive','historical','job','aggregate'):p.add_argument(name,type=Path)
    a=p.parse_args();raw=read_job(a.job)
    values,stats=decode_fields(a.source,a.archive,raw)
    result=summarize(a.source,a.archive,a.historical,raw,values,stats)
    a.aggregate.write_text(json.dumps(result,indent=2)+'\n')
