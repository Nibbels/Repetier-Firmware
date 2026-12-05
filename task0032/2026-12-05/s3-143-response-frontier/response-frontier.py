#!/usr/bin/env python3
"""Offline inverse response ledger for #1924, not a production admission proof.

Uses the same charge equations as slow-e-overflow.py and finite-window-demand.py
at the qualified proof checkpoint. Independent invocation envelopes remain
mandatory; a capacity row is not a claim that the firmware satisfies one.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

SHA = 'd9424b515673128d2348cba3c93a5c1f74cc2044'
DIGEST = '1817df454c8209b516d4c4df06aa65213e23bf36467938b7dc7276cc6d9039c3'
WRAP = 16384
ENTRY = 10

def pwm(q, n):
    e = q['22']['eventCostDiagnostic']
    assert e['entryCyclesExcluded']
    assert e['candidateMinAverageSpacingInvocations'] == dict(heaterFrame=128, compensation=62, adcPublication=32, keyScan=2)
    counts = dict(heaterFrame=(n+127)//128, compensation=(n+61)//62, adcPublication=(n+31)//32, keyScan=min(n, (n+1)//2+1))
    return n*ENTRY + min(n*e['peakBodyCycles'], n*e['baseBodyCycles'] + sum(counts[k]*e['eventSurchargeCycles'][k] for k in counts))

def own(q, vector):
    e = q[str(vector)]
    assert not e['interruptOpenSites'] and not e['unresolvedOwnCpuCycles']
    return e['ownCpuBodyCycles'] + ENTRY

def full_wire(q, w):
    # Match the canonical count ledger, including boundary carry and empty wakes.
    assert w//4096 == (w+64)//4096
    n = w//640+4
    tx = q['26']['txEventBodyCycles']
    return (pwm(q, w//4096+3) + (w//WRAP+3)*own(q,23) + n*own(q,25)
            + n*(tx['byteDelivered']+ENTRY) + (n+1)*(tx['emptyRing']+ENTRY))

def minimum_normal(q, row, motion, callbacks):
    ch = row['normalVector']['charges']
    fixed = ch['foregroundInitialBlackout'] + motion + callbacks*own(q,21) + ch['additionalInitialReserve']
    for h in range(1,30001):
        if h//4096 != (h+64)//4096:
            continue
        total = full_wire(q,h) + fixed
        if total < h:
            return dict(horizon=h, upper=total, fixed=fixed)
    return None

def frontier(q, d, n1, ne):
    # At visible TOV0 only 17,21,22 can newly win; include carry-in
    # of at most one nonnested equal/lower handler and all resumed work.
    carry = max(own(q,v) for v in (23,25,26,32))
    rows = []
    for n in range(3,7):
        k=2+n1+ne+n
        if k >= len(d):
            continue
        w=min(WRAP-1,(n-2)*4096-65)
        assert w//4096+3==n and w//4096==(w+64)//4096
        fixed=64+ENTRY+carry+ne*own(q,21)+pwm(q,n)+d[k]+5*k
        rows.append(dict(horizon=w, pwmCount=n, openInstructions=k, timer1OwnCapacity=w-fixed))
    return max(rows, key=lambda x:x['timer1OwnCapacity'], default=None)

def main(path):
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest==DIGEST
    with ZipFile(path) as z:
        a73=json.loads(z.read('a73-linked.json'))
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        proof=json.loads(z.read('task0032/slow-e-overflow.json'))
        assert a73['merge']==irq['testedMerge']==proof['testedMerge']==SHA
        assert a73['archiveSha256']==irq['sha256']==proof['archiveSha256']
        out=dict(testedMerge=SHA,canonicalArtifactSha256=digest,releaseProof=False,boards={})
        for b,row in proof['boards'].items():
            q=irq['boards'][b]; fg=a73['boards'][b]['foregroundMask']; d=fg['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount']
            assert fg['maskedCalleesAllClosed'] and fg['unresolvedContexts']==fg['changedReturnIContexts']==0
            assert d[0]==fg['largestClosedLocalCycles']
            p=q['17']['conditionalOwnCpuBudget']['pathBudget']
            assert p['closedConditionalPaths']
            classes=p['byAssumedMaxGroup']['1']['classes']; tags={'queueExecutor','queueEnergyPlan','correctionDeadline'}
            costs={k:max(x['bodyUpperCycles'] for x in classes if set(x['visitedLinkedWork'])<=v)+ENTRY for k,v in [('pureEWithoutLeadTag',tags),('pureEWithLeadTag',tags|{'advanceLead'}),('withCorrectionAndLeadTags',tags|{'correctionService','advanceLead'})]}
            assert costs['pureEWithLeadTag']==row['normalVector']['charges']['timer1IncludingLead']
            h0=row['normalVector']['horizon']; ch=row['normalVector']['charges']; assert full_wire(q,h0)==sum(ch[k] for k in ('pwm','timer0Overflow','uartRx','uartTxByte','uartTxEmpty','leaseTimer3'))
            h=minimum_normal(q,row,costs['pureEWithLeadTag'],2)
            # Same ready-clock, same two-group proof, replacing only the
            # arbitrarily chosen normal horizon by a smaller valid witness.
            low=max(h['horizon']+129,row['afterAnchorCycles']['settledReadyClock']+1,row['response']['2']['horizon']+1)
            high=65279-h['horizon'];assert low<=high
            assert low<=20129
            nolead=minimum_normal(q,row,costs['pureEWithoutLeadTag'],2)
            table=[]
            for n1 in range(1,6):
                for ne in (0,2,4,6,8):
                    f=frontier(q,d,n1,ne)
                    if f is not None:
                        table.append(dict(timer1Count=n1,eCount=ne,**f,maximumMeanTimer1Own=f['timer1OwnCapacity']//n1))
            # Independent current certificate remains a valid special case.
            for g in (1,2):
                f=frontier(q,d,g,2*g)
                assert f['timer1OwnCapacity']>=g*costs['pureEWithLeadTag']
            out['boards'][b]=dict(elfSha256=row['elfSha256'],linkedClassCosts=costs,normalFullWireMinimum=h,normalNoLeadTagSensitivity=nolead,refinedSameEpochPeriodCycles=[low,high],refinedSameEpochNominalMax=16_000_000/low,frontier=table)
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact',type=Path);parser.add_argument('output',type=Path)
    a=parser.parse_args();a.output.write_text(json.dumps(main(a.artifact),indent=2)+'\n')
