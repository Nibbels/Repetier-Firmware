"""Check the unchanged matched chain inputs, physical E amounts and delays.
Do not assume all unrelated cycle counts remain invariant.
"""
from collections import defaultdict
from hashlib import sha256
import json, sys
from zipfile import ZipFile

def read(fn):
    out={}
    with ZipFile(fn) as z:
        sm=json.loads(z.read('summary.json'))
        assert not sm['failures'] and len(sm['targets'])==4
        print(fn,sm['sha'],sha256(open(fn,'rb').read()).hexdigest(),flush=True)
        for k in ['linked-z-chain','linked-advance-debt']:
            r=json.load(z.open('task0032/'+k+'.json'))
            assert r['candidate_sha']==sm['sha']
            if k=='linked-advance-debt':
                assert r['releaseProof'] is False
            for b,board in r['boards'].items():
                assert b in sm['targets']
                for group,count in ([('Z',66)] if k=='linked-z-chain' else [
                    ('continuousChainCases',18),('nestedChainCases',8),('stableCmpChainCases',8)]):
                    rows=board if group=='Z' else board[group]
                    assert len(rows)==count
                    for i,row in enumerate(rows):
                        if group=='Z':
                            fields='name delta rate negative profile dynamicScale staticScale scaleChanges ratio correction advance calls zero_slot_deferrals service_only serialNominalEServices serialNominalECycles elapsed_ticks z_net'
                        elif group=='continuousChainCases':
                            fields='maximum joinRate ratioUnits finalRatioUnits advance intervalTicks completedSlots nominalESlots minimumSignedPending maximumSignedPending maximumObservedHeldAgeCycles maximumPending maximumExactLagCycles netBase netPhysicalE nominalDebtRetries maximumObservedOutstandingAgeCycles'
                        else:
                            fields='initialTimer0PrescalerPhase maximum ratioUnits advance stableCmpTarget intervalTicks completedSlots physicalRises finalPending maximumAtomicPending maximumOutstandingAgeCycles maximumDeliveredAgeCycles nominalRetryCount cancelledOppositePairs'
                        out[b,group,i]={f:row[f] for f in fields.split()}
            del r
    assert len(out)==400
    return out

def check(a,b):
    assert a.keys()==b.keys()
    diff=defaultdict(list)
    for k,row in a.items():
        for fld,x in row.items():
            y=b[k][fld]
            if x!=y:
                diff[(k[1],fld)].append((k[0],k[2],x,y))
    for k,v in diff.items():
        print(k,len(v),str(v[:2])[:170])
    assert not diff
    print('PASS 264 Z and 136 E chains')

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    check(read(sys.argv[1]),read(sys.argv[2]))
