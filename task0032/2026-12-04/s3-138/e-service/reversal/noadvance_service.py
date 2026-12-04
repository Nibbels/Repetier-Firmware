"""Compare no-Advance queue admission with every actual compensated E batch."""
import argparse
import json
from pathlib import Path
import sys

from signed_envelope import SOURCE, deadlines, digest, supply


def check(source, archive, trace_path):
    d=json.loads(trace_path.read_bytes())
    sys.path.insert(0,str(source/'tools/task0032'))
    for name, sha in {**SOURCE, 'Repetier/StepExecutor.h':'aa1fa510ee25356a8b913a6883e21718823443bd14d58a1cc7555686f264438d'}.items():
        assert digest((source/name).read_bytes())==sha
    assert d['advanceMs']==0 and d['finalPending']==0 and d['ecmpRatio']==419430
    assert d['sourceCount']==len(d['creditReport']['hostReceivedAckCycles'])==8 and d['thermalPasses']>0 and d['grants']
    own,pending,arm=supply(archive,d)
    starts=[]; sizes=[]; signs=[]; completions=[]
    pulses=0
    for t,kind,s in d['signedEvents']:
        assert s in (-1,1)
        if kind=='base':
            assert not sizes or pulses==sizes[-1]
            starts.append(t)
            signs.append(s)
            sizes.append(1)
            pulses=0
        elif kind=='ecmp':
            assert signs[-1]==s and pulses==0 and sizes[-1]==1
            sizes[-1]+=1
        else:
            assert kind=='pulse' and signs[-1]==s and pulses<sizes[-1]
            pulses+=1
            if pulses==sizes[-1]:
                completions.append(t)
    assert pulses==sizes[-1] and len(starts)==len(completions)
    max_age=[max(end-start for start,end,size in zip(starts,completions,sizes) if size==n) for n in (1,2)]
    upper=[arm+deadlines(n,own,pending) for n in (1,2)]
    assert all(a<=u for a,u in zip(max_age,upper))
    gross=[sum(n for n,s in zip(sizes,signs) if s==direction) for direction in (1,-1)]
    assert gross==[d['physicalForward'],d['physicalReverse']]
    return dict(sha=d['testedSha'],elfSha256=d['elfSha256'],privateTraceSha256=digest(trace_path.read_bytes()),
                sourceFrameCount=d['sourceCount'],advanceMs=0,baseGroups=len(sizes),doubledGroups=sizes.count(2),
                exactForwardReversePulses=gross,netDisplacementSteps=sum(s*n for s,n in zip(signs,sizes)),
                guaranteedMaximumUnsignedDebt=2,observedSignedLag=d['targetSignedLagRange'],
                maximumFromFirstStoreToLastRiseClocksForSinglesAndDoubles=max_age,
                conditionalUpperFromFirstStoreThroughServiceClocksForSinglesAndDoubles=upper,
                nominalClockHz=16_000_000,physicalStepsPerMm=d['calibration'][3],finalDebt=d['finalPending'],
                compensationRecalculations=d['foregroundCompensationUpdates'],physicalZCorrections=d['zCorrectionPulseCounts'],
                releaseProof=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('source','archive','trace','out'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(check(a.source,a.archive,a.trace),indent=2)+'\n')
