"""Verify rest-call operands, pair endpoint outputs and own-time partitions against the untouched capture.
Usage: python3 -B analyze.py original.z calls.json > summary.json
All cycle totals are conditional on this capture. No modified AVR program assumed.
"""
from pathlib import Path
import math,struct,hashlib,sys,zlib,json
assert __debug__
capture=Path(sys.argv[1]).read_bytes()
result=json.loads(Path(sys.argv[2]).read_text())
assert result['capture']==hashlib.sha256(capture).hexdigest()=='6956eaaf967e0b641a00ed8e02c149a0427c339041214a3912cb19c3c07ab35c'
doc=json.loads(zlib.decompress(capture))
row,=doc['rows']
p=row['actualPlanner']
assert result['elf']==doc['elf'] and result['byteIdentical'] and result['sites']==[0x93ce,0x941e]
op=row['observedCostPartition']
start,ack=op['firstWireStart'],op['lastAckReceived']
slices=row['actualForeground']['foregroundSlices']
def own(a,b):
    return sum(max(0,min(y,b)-max(x,a)) for x,y in slices if a<y and b>x)
def fl(b):
    return struct.unpack('<f',bytes.fromhex(b))[0]
def f(v):return struct.unpack('<f',struct.pack('<f',v))[0]
def q(value,inv,mx):
    r=f(f(value*inv)*mx)
    return min(mx,int(r)) if math.isfinite(r) and r>0 else 0
def key(obj):
    inv=bytes.fromhex(obj['immutableHex'])[38:42]
    return struct.pack('<IIH',obj['remaining'],obj['acceleration'],obj['maximumRate'])+inv
updates=[c for c in p['completedCalls'] if c['kind']=='MotionPlanner::updateLookahead(']
assert len(updates)==96
assert len(p['oldTailTransactions'])==len(p['publications'])-1==95
raw=result['records']
assert len(raw)==190
pairs=[]
for i,(c,t,new,left,right) in enumerate(zip(updates[1:],p['oldTailTransactions'],p['publications'][1:],raw[::2],raw[1::2]),2):
    assert i==c['line']==new['generation']==t['line']
    old=c['lookahead']['candidate']['snapshot']
    assert [left['ret']-4,right['ret']-4]==result['sites']
    assert left['response']==right['request']
    assert c['start']<left['entry']<left['end']<right['entry']<right['end']<c['end']
    assert own(c['start'],c['end'])==c['ownBodyCycles']
    assert old['immutableHex']==t['before']['immutableHex']
    for side,slot in ((left,old),(right,new)):
        assert side['key']==key(slot).hex()
        n,a,m,inv=struct.unpack('<IIHf',bytes.fromhex(side['key']))
        assert n>0 and 62<=a<1023999968 and 0<m<=31250 and math.isfinite(inv) and inv>0
        req,resp=map(fl,[side['request'],side['response']])
        assert 0<resp<=req and math.isfinite(req)
        assert q(req,inv,m)==side['requestedRate']
        assert q(resp,inv,m)==side['rate']
        stamps=side['marks'];at=side['at']
        assert side['own']==own(side['entry'],side['end'])
        assert all(at[k]==own(side['entry'],v) for k,v in stamps.items())
        assert 0<at['q1Call']<at['q1Return']<at['rateStored']<side['own']
        e=2*a*n
        assert side['rate']**2<=e
        if e<side['requestedRate']**2:
            root=math.isqrt(e)
            assert root==side['floor']==side['rate']
            assert at['q1Return']<at['floorCall']<at['floorReturn']<at['guessReady']<at['lastProjection']<at['rateStored']
            # Immediate next binary32 input must be inadmissible on a clipped projection.
            nxt=fl((int.from_bytes(bytes.fromhex(side['response']),'little')+1).to_bytes(4,'little').hex())
            assert q(nxt,inv,m)>root
        else:
            assert req==resp and 'floorReturn' not in at
    # Rebuild the caller's two integer outputs, including unequal-projection requantization.
    N,A,M,invA=struct.unpack('<IIHf',bytes.fromhex(left['key']))
    exit_rate=q(fl(right['response']),invA,M)
    entry_rate=right['rate']
    if not exit_rate or not entry_rate: exit_rate=entry_rate=0
    assert (exit_rate,entry_rate)==(t['after']['endRate'],new['startRate'])
    equal=left['key']==right['key']
    witness=False
    if equal:
        assert left['response']==right['response'] and left['rate']==right['rate']==exit_rate==entry_rate
        cap=math.isqrt(2*A*N)
        if cap<left['requestedRate']:
            w=f(f(cap+.5)/f(M*invA))
            witness=0<w<=fl(left['request']) and q(w,invA,M)==cap
            assert witness and exit_rate==cap
        else: assert exit_rate==left['requestedRate']
    pairs.append((i,equal,witness,c,left,right))
def totals(sel):
    report=dict(count=len(sel))
    for label,idx in [('first',4),('second',5)]:
        calls=[r[idx] for r in sel]
        report[label]=sum(r['own'] for r in calls)
        report[label+'Range']=[min(r['own'] for r in calls),max(r['own'] for r in calls)]
    report['both']=report['first']+report['second']
    report['updates']=sum(r[3]['ownBodyCycles'] for r in sel)
    report['innerUpdateRemainder']=report['updates']-report['both']
    report['insideAckBoth']=sum(own(max(start,s['entry']),min(ack,s['end'])) for r in sel for s in r[4:])
    report['throughFloorFirst']=sum(r[4]['at']['floorReturn'] for r in sel if r[2])
    report['floorToRateStoreFirst']=sum(r[4]['at']['rateStored']-r[4]['at']['floorReturn'] for r in sel if r[2])
    report['firstAfterFloorToStorePlusAllSecond']=report['floorToRateStoreFirst']+report['second']
    report['insideAckAbove']=sum(own(max(start,s['entry']),min(ack,s['end'])) for r in sel for s in [r[5]])+sum(own(max(start,r[4]['marks']['floorReturn']),min(ack,r[4]['marks']['rateStored'])) for r in sel if r[2])
    return report
same=[r for r in pairs if r[1]]
assert all(r[2] for r in same)
summary=dict(original=result['capture'],elf=result['elf'],releaseProof=False,byteIdentical=True,
    commandTotal=sum(c['ownCycles'] for c in row['commandExecutionCosts']),ackInterval=op['windowCycles'],
    ackG1=op['exclusiveObservedCycles']['g1Execution'],updateTotal=sum(c['ownBodyCycles'] for c in updates),
    allBodyTicks={k:sum(r[j]['own'] for r in pairs) for k,j in [('first',4),('second',5)]},
    matching=totals(same),matchingLines=[r[0] for r in same],
    rates=sorted({r[4]['rate'] for r in same}),projectedVMax=sorted({struct.unpack('<IIHf',bytes.fromhex(r[4]['key']))[2] for r in same}),
    coverage=dict(bodyExclusiveIrq=True,callSetupExcluded=True,rateStoreIncluded=True,
        upperBound='Equal-key subset only. First call from root return to after rate store plus whole second body. Excludes comparison, witness and replacement costs, may change compilation, IRQ phases and path timing.'),
    guardChecked=sum(int(r[2]) for r in pairs))
print(json.dumps(summary,indent=2))
