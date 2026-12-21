"""Locate reverse E rises in the full heated RF2000v2 all75 replay.

Use actual X rises, lead and base publications and E pin events from the
unchanged linked simulator. No interpolated positions or assumed wall time.
A reverse at or before the final X edge is reported separately from those
after the endpoint. The StepExecutor lead oracle still runs on every slot.
"""
from bisect import bisect_right
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import g1_stream_linked as stream


TRACE='5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'
IMAGES={
    '5c36d3838cc6bc8434108440e5c4d06cbeff8fe67118098efd8c8b35b66ba0bf':'unit',
    'f6568a72071c0f780115cc79a13505ccb191e8496e7d4a0aa6a3aa0b56e27332':'unit',
    'd5770d28e50a0c83ad953ece8df5c7188bade49b52630640c9296fe6bb6c544e':'unit',
    '76a39443ecfecc7940e561c37d0ef2e5d35d70f3a2017ac9e215adc7cf187a4c':'unit',
    '9f8869dd62021e18493f1a5fa6118d790dcc8c9cdfa302a8212aa904c5653e67':'unit',
    '9c409bb4082b92cf1164329fc34cde73d9b2129d1ea4860dcde20e16df5553a1':'unit',
    'f74e88f87032f869f09b6ed293881ed482d7f5f0ecab377fff42089ca7eb59ea':'unit',
    'c387b504f6bd4f10bffeac81aaf53151bb15f8a3b40a3c69845e249a2179e466':'unit',
    '13fb91cf5e02b2982e87ddc58eb628227c7f4faa585c30f5204004ff76c81708':'unit',
    '8b97c978722d255f6f3b8fae1b259d27c3341d1ff5ac238751d03702c363c4fd':'unit',
    '744fc3b32bba2d4416b7562cf3f60e64bff53ebe61e2dd094ac6a299739a30fe':'unit',
    '307fb4dddddd747b9255afe6da20fd202e53be3b5aa36f7a0d34c21b96008806':'unit',
    'eae8f8014bfda2cbfa0f28317c68e686573eaca41755d4ac1e29c3c423a58844':'unit',
    '8bcb7a94f56a8be5c8ba8c3f3e43106ef2008ff26c8f2716055532a2167e1035':'reference',
    '036235dcee43a677468ddb36ae94d30b381002b0086dce35d79545b3a440ee80':'candidate',
}


def equal_step_oracle(original):
    # Here N16..N270 advance exactly 1/16 mm X and 1/256 mm E.
    # Both relative targets are binary-exact. No fractional E carry.
    def check(initial,case):
        manifest,specs=original(initial,case)
        f32=stream.f32
        assert len(specs)==256 and initial['stepsPerMm'][3]==256
        raw=f32(f32(152.38)/16)
        for i,spec in enumerate(specs):
            assert spec['line']==15+i and spec['requestedESteps']==1
            d=spec['primarySteps']
            if i==0:
                assert d==1422 and spec['leadGain']==0
                continue
            assert d in (9,10) and spec['leadGain']==(145 if d==9 else 131)
            assert 0.01*raw<abs(d-raw)<1 and abs(d-raw)<=raw/8
            spec['leadGain']=int(f32(f32(1/raw)*f32(20*f32(65.536))))
            assert spec['leadGain']==137
        return manifest,specs
    return check


def analyze(e,x,g,counts,periods,marks,wire,order):
    assert wire==TRACE and [s['generation'] for s in g]==[-3,-2,-1]+list(range(15,271))
    assert [s['nominal'][3] for s in g]==[0]*3+[1]*256
    assert e['nominalSteps']==e['signedPhysicalSteps']==256 and e['finalLead']==e['finalPending']==0
    pulses=e['pulses']
    assert pulses and pulses[0]['sign']==1
    assert all(a['cycle']<a['fall']<b['cycle'] for a,b in zip(pulses,pulses[1:]))
    assert all(r['fall']-r['cycle']>=31 for r in pulses)
    assert [r['generation'] for r in x]==[v['generation'] for v in periods]
    assert [v['generation'] for v in marks]==list(range(15,271))
    by_line={v['generation']:v for v in marks}
    xs=[v['cycle'] for v in x]
    assert xs==sorted(set(xs))
    assert all(v['sign']==(-1 if v['generation']==15 else 1) for v in x)
    assert sum(v['sign'] for v in x)==2438-1000 and x[-1]['generation']==270
    assert sum(v['generation']>15 for v in x)==2428
    # The signed backlog at any E edge is reconstructed without assuming
    # that all pulses attributed to a command occur before its retirement.
    pub=e['publications']
    assert all(v['kind']=='lead' or (v['kind']=='base' and v['delta']==1) for v in pub)
    assert all(a['cycle']<b['cycle'] for a,b in zip(pub,pub[1:]))
    base=lead=physical=peak=pos=0
    last_drop=None
    rev=[]
    for i,r in enumerate(pulses):
        t=r['cycle']
        while pos<len(pub) and pub[pos]['cycle']<t:
            rec=pub[pos]
            pos+=1
            if rec['kind']=='base':
                base+=1
            else:
                lead+=rec['delta']
                assert lead>=0
                if rec['delta']<0:
                    last_drop=(rec['cycle'],lead-rec['delta'],lead)
            peak=max(peak,abs(base+lead-physical))
        assert pos==len(pub) or pub[pos]['cycle']>t
        pending=base+lead-physical
        assert r['sign'] in (-1,1) and pending*r['sign']>0
        if r['sign']<0:
            assert i and last_drop
            j=bisect_right(xs,t)-1
            assert 0<=j<len(x) and xs[j]<t
            current=1000+sum(v['sign'] for v in x[:j+1])
            prior=t-pulses[i-1]['cycle']
            later=pulses[i+1]['cycle']-t if i+1<len(pulses) else None
            assert prior>=2560 and (later is None or later>=2560)
            recent=[v for v in counts if v['cycle']<=t]
            drop_j=bisect_right(xs,last_drop[0])-1
            assert 0<=drop_j<=j
            mark=by_line[x[j]['generation']]
            rev.append(dict(index=i,at=t,previous=prior,next=later,
                xSincePrior=j+1-bisect_right(xs,t-prior),
                xUntilNext=bisect_right(xs,t+later)-j-1 if later else None,
                priorSign=pulses[i-1]['sign'],nextSign=pulses[i+1]['sign'] if later else None,
                x=current,lastXLine=x[j]['generation'],lastX=xs[j],terminal=t>xs[-1],
                queue=recent[-1]['count'],period=periods[j]['period'],
                gain=mark['leadGain'],cap=mark['maximumRate'],countBefore=mark['countBefore'],
                gainNext=by_line[x[j+1]['generation']]['leadGain'] if j+1<len(x) else None,
                xLineAtDrop=x[drop_j]['generation'],stepsSinceDrop=j-drop_j,
                base=base,lead=lead,actualBefore=physical,pending=pending,drop=last_drop))
        physical+=r['sign']
    assert pos==len(pub) and base==physical==256 and lead==0
    assert peak==e['maximumObservedPending']
    return dict(wire=wire,tx=order,peak=peak,forward=len(pulses)-len(rev),reverse=len(rev),
        changes=sum(a['sign']!=b['sign'] for a,b in zip(pulses,pulses[1:])),
        runs=sum(v['priorSign']==1 for v in rev),
        followedByForward=sum(v['nextSign']==1 for v in rev),
        terminal=sum(v['terminal'] for v in rev),lastX=xs[-1],retired=g[-1]['retirementCycle'],
        signs=sha256(bytes(r['sign']&255 for r in pulses)).hexdigest(),pulses=rev,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    evidence,archive,board,mode=sys.argv[1:]
    assert (board,mode)==('RF2000v2','all75')
    elf=sha256((Path(evidence)/board/'build/Repetier.ino.elf').read_bytes()).hexdigest()
    source=Path(__file__).with_name('task0032-v1-series.py')
    assert sha256(source.read_bytes()).hexdigest()=='f859b21686ab000fc6f6067cdb07c397044be69eedf968a5ea376521e5b1847a'
    original=stream.trial
    results=[]
    def inspect(*args,**kw):
        if elf in IMAGES and IMAGES[elf]=='unit':
            with patch.object(stream,'make_manifest',equal_step_oracle(stream.make_manifest)):
                row=original(*args,**kw)
        else:
            row=original(*args,**kw)
        p=row['actualPlanner']
        x=[v for v in p['physicalXYZEdges'] if v['axis']=='X' and v['value']]
        order=(row['actualTx'].get('emptyCompletionStore') or {}).get('order')
        result=analyze(row['extrusion'],x,p['generations'],p['countEvents'],row['armedPrimaryPeriods'],
                       p['publications'],row['inputFrameSha256'],order)
        results.append(dict(result,elf=elf,image=IMAGES[elf],sha=os.environ['TARGET_SHA']))
        return row
    with patch.object(stream,'trial',inspect):
        runpy.run_path(str(source),run_name='__main__')
    assert [r['tx'] for r in results] in ([None],['complete-before-store','store-before-complete'])
    for result in results:
        print('REVERSE',json.dumps(result,sort_keys=True,separators=(',',':')))
