"""Certify aggregate real-command RF2000 E counts, keeping source and trace private."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def summarize(trace_path):
    raw=trace_path.read_bytes()
    d=json.loads(raw)
    assert d['board']=='RF2000' and d['sourceCount']==8 and d['firstSourceLine']==27368
    assert d['advanceMs']==35 and d['calibration'][3]==280 and d['hotendTargetC']==130
    assert d['creditReport']['inputFormat']=='binary-v2' and len(d['creditReport']['hostReceivedAckCycles'])==8
    events=d['signedEvents']
    groups=Counter((kind,sign) for _,kind,sign in events)
    assert groups['base',1]==169 and groups['base',-1]==168
    assert groups['pulse',1]==d['physicalForward'] and groups['pulse',-1]==d['physicalReverse']
    positive,negative=groups['ecmp',1],groups['ecmp',-1]
    assert positive-negative==d.get('extraE',0)
    assert d['finalPending']==0 and d['physicalSignedE']==1+positive-negative
    assert d['physicalSignedE']==d['physicalForward']-d['physicalReverse']
    assert d['thermalPasses'] and d['grants'] and d['heaterRises']
    rates=[[r['n'] if 'n' in r else max(r['x'],r['y'],r['e']),r['e'],r['direction'],r['gain'],r['maxRate']]
           for r in d['queue'] if 'flags' in r and not r['flags']&1]
    assert len(rates)==6
    summary=dict(sha=d['testedSha'],elfSha256=d['elfSha256'],privateTraceSha256=hashlib.sha256(raw).hexdigest(),
        firstLine=d['firstSourceLine'],lastLine=d['lastSourceLine'],motionCommands=len(rates),acknowledgements=8,
        primarySlots=sum(r[0] for r in rates),nominalBaseAdditions=[169,168],ecmpExtras=[positive,negative],
        physicalForwardReverse=[d['physicalForward'],d['physicalReverse']],signedPhysicalNet=d['physicalSignedE'],
        baseMinusPhysical=d['baseSignedLagRange'],targetMinusPhysical=d['targetSignedLagRange'],finalPending=0,
        activeThermalPasses=d['thermalPasses'],poweredHeaterEdges=len(d['heaterRises']))
    if 'ecmpRatio' in d:
        assert d['ecmpRatio']==419430 and d['finalEcmpRemainder']==419429 and d['initialEcmpRemainder']==(1<<23)-1
        summary.update(ratioQ23=d['ecmpRatio'],entryRemainder=d['initialEcmpRemainder'],finalRemainder=d['finalEcmpRemainder'])
    if 'foregroundCompensationUpdates' in d:
        assert d['foregroundCompensationUpdates']>0 and sum(d['zCorrectionPulseCounts'])>0
        summary.update(compensationRecalculations=d['foregroundCompensationUpdates'],appliedZCorrectionAtEntry=d['zCorrectionSteps'],
                       correctionTargetRange=d['correctionTargetRange'],physicalZCorrectionPulseCounts=d['zCorrectionPulseCounts'])
    return summary,rates


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('zero','ratio','mesh','out'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    zero,injected,mesh=[summarize(path) for path in (a.zero,a.ratio,a.mesh)]
    # Queue occupancy can vary; the independent envelope uses all 25 choices.
    for _,rows in (injected,mesh):
        assert [r[:4] for r in rows]==[r[:4] for r in zero[1]]
    assert len({v['sha'] for v,_ in (mesh,injected,zero)})==len({v['elfSha256'] for v,_ in (mesh,injected,zero)})==1
    assert mesh[0]['ecmpExtras']==injected[0]['ecmpExtras']==[10,9]
    a.out.write_text(json.dumps(dict(releaseProof=False,zero=zero[0],fixedPublishedRatio=injected[0],preparedMesh=mesh[0]),indent=2)+'\n')
