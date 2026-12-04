"""Summarize signed GPIO and singleton withdrawal in real unmodified input passages."""
import hashlib
import json
from pathlib import Path
import sys


def witness(path):
    raw=path.read_bytes()
    trace=json.loads(raw)
    segments=trace['slotEntryStates']
    events=trace['signedEvents']
    assert len(segments)==6 and trace['sourceCount']==len(trace['creditReport']['hostReceivedAckCycles'])==8
    assert trace['finalPending']==0 and trace['thermalPasses'] and trace['grants']
    assert [p['integerDemand'] for p in segments][2:5]==[-168,0,168]
    assert [p['oldLead'] for p in segments]==[0]*6
    assert all(p['startRate']==p['endRate']==0 for p in segments)
    assert trace['physicalSignedE']==trace['physicalForward']-trace['physicalReverse']
    assert trace['physicalSignedE']==sum(p['integerDemand'] for p in segments)
    assert all(a[0]<=b[0] for a,b in zip(events,events[1:]))
    start,cancel=events[:2]
    held=(start[1:]==['base',1] and cancel[1:]==['base',-1])
    assert held==(segments[2]['oldDebt']==1 and segments[2]['direction']==0)
    return dict(firstLine=trace['firstSourceLine'],lastLine=trace['lastSourceLine'],
                testedSha=trace['testedSha'],elfSha256=trace['elfSha256'],
                oldDebtBeforeRetract=segments[2]['oldDebt'],oldDirectionBeforeRetract=segments[2]['direction'],
                initialPositiveSingletonUntilWithdrawalClocks=cancel[0]-start[0] if held else None,
                physicalForward=trace['physicalForward'],physicalReverse=trace['physicalReverse'],
                signedNet=trace['physicalSignedE'],baseError=trace['baseSignedLagRange'],targetError=trace['targetSignedLagRange'],
                privateTraceSha256=hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    rows=[witness(Path(p)) for p in sys.argv[1:]]
    assert [r['firstLine'] for r in rows]==[27368,48950,87509]
    print(json.dumps(rows,indent=2))
