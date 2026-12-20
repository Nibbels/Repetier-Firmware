"""Finite line-rate trains of numbered XEF G1 under the 127-byte ACK gate.

Use the same archive, digest variables and PYTHONPATH as task0032-xef-real.
Run with: evidence firmware.zip BOARD (v2-75 | v2-20k | v2-100).
The legacy v2-20k label identifies 0.11 mm geometry. All three send at
line rate while credit permits. No sustained byte-rate target or universal
response bound. Time units are CPU cycles. Vector 0 denotes foreground.
"""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys,inspect,json
import g1_stream_linked as stream

from bisect import bisect_left,bisect_right
from collections import Counter

def short_waits(row):
    """The two short V2 geometries have a single dispatcher and idle recovery."""
    host=row['hostCredit']
    calls=row['actualForeground']['completedCalls']['PrintLine::waitForFreeLine()']
    events=row['actualPlanner']['countEvents']
    times=[q['cycle'] for q in events]
    assert len(calls)==256 and times==sorted(set(times))
    def depth(t):
        return events[bisect_right(times,t)-1]['count']
    ack=row['actualCommands']['ackTimeline']
    ends=[a['receivedAt'] for a in host['acknowledgements']]
    blocked=[]
    for call,pub in zip(calls,ack,strict=True):
        a,b=call['start'],call['end']
        assert call['planner']['line']==pub['line']
        assert depth(a)==call['queueCountAtEntry'] and depth(b)<40
        if depth(a)==40:
            retire=events[bisect_right(times,a)]
            assert retire['kind']=='retire' and retire['count']==39 and retire['cycle']<b
            assert pub['publicationCycle']<a
            assert not any(a<=other['publicationCycle']<b for other in ack)
            blocked.append(b-a)
    return dict(blockedCalls=len(blocked),maxBlocked=max(blocked,default=0),
        ackPublishedAt40=sum(depth(a['publicationCycle'])==40 for a in ack),
        maxAckGap=max(b-a for a,b in zip(ends,ends[1:])))


def verify(row):
    assert not row['releaseProof'] and row['plannedOfferedBytesPerSecond']==25000
    host=row['hostCredit']
    commands,acks=host['commands'],host['acknowledgements']
    rx,fg,decoded=row['actualRx'],row['actualForeground'],row['actualCommands']
    data,tails=rx['byteReads'],fg['rxCommittedReads']
    assert len(commands)==len(acks)==len(decoded['admissions'])==len(decoded['ackTimeline'])==256
    assert len(data)==len(tails)==256*22
    assert host['hostReceiveDelayCycles']==640
    assert host['limit']==127 and host['peakReservedBytes']==110
    assert host['minimumFrameStartPeriodCycles']==22*640
    assert all(c['wireStart']==85*16000+j*22*640 for j,c in enumerate(commands[:5]))
    releases=[e for e in host['ledger'] if e['kind']=='ackReceived']
    assert len(releases)==256 and host['ledger'][-1]['outstanding']==0
    trains=[1]
    for j,(c,a,y,t) in enumerate(zip(commands,acks,decoded['admissions'],decoded['ackTimeline'],strict=True)):
        assert c['bytes']==a['bytes']==22 and c['line']==a['line']==j+1
        assert y['line']==t['line']==j+15
        first=c['wireStart']
        assert all(data[j*22+k]['start']==first+k*640 for k in range(22))
        if j:
            ready=commands[j-1]['wireStart']+22*640
            assert first==max(ready,c['queued']+1)
            if first==ready:trains[-1]+=1
            else:trains.append(1)
        if j>=5:assert acks[j-5]['receivedAt']<=releases[j-5]['cycle']==c['queued']<first
        assert c['lastFrameComplete']==data[j*22+21]['complete']
        assert tails[j*22+21]['cycle']<y['cycle']<t['publicationCycle']<t['wireStart']
        assert t['wireComplete']==a['wireComplete']==a['receivedAt']-640
    # Charge all bytes before they enter the wire. Retire a byte only at
    # foreground tail commitment. Count an RX-ring slot from UDR completion,
    # even before the ISR publishes it. Arrivals win ties against slot release.
    committed=[t['cycle'] for t in tails]
    arrived=[r['complete'] for r in data]
    assert committed==sorted(set(committed)) and arrived==sorted(set(arrived))
    ring=0
    for i,(r,t) in enumerate(zip(data,tails,strict=True)):
        assert r['id']==i and r['complete']==r['start']+616
        assert r['complete']<=r['readComplete']<=t['loadCycle']<t['cycle']
        assert r['value']==t['value']
        upper=i+1-bisect_left(committed,r['readComplete'])
        assert 1<=upper<=110
        ring=max(ring,upper)
    # Nested spans are stored in vector groups. Sort by start and charge
    # child instructions exactly once. Foreground covers only top-level gaps.
    spans=row['irqSpans']
    vectors=sorted((r for r in spans if r['vector']==25),key=lambda r:r['start'])
    assert len(vectors)==len(data)
    segments=[]
    for r in sorted(spans,key=lambda r:r['start']):
        a,b,v=r['start'],r['end'],r['vector']
        if r['nested']:
            lo,hi,parent=segments.pop()
            assert parent==17 and lo<=a<b<=hi
            segments.extend(((lo,a,17),(a,b,v),(b,hi,17)))
        else:
            lo=segments[-1][1] if segments else 0
            assert lo<=a<b
            segments.extend(((lo,a,0),(a,b,v)))
    starts=[a for a,b,v in segments]
    assert starts==sorted(starts)
    assert [(a,b) for a,b,v in segments if v==0]==[tuple(s) for s in fg['foregroundSlices'][:-1]]
    peak=0
    for r,v in zip(data,vectors,strict=True):
        a,b=r['complete'],r['readComplete']
        assert a<=v['start']<b<=v['end']
        own=Counter()
        for lo,hi,vec in segments[bisect_right(starts,a)-1:bisect_left(starts,b)]:
            own[vec]+=min(hi,b)-max(lo,a)
        assert sum(own.values())==b-a and own[25]>=b-v['start']
        if b-a>peak:
            peak=b-a
            worst=dict(id=r['id'],complete=a,nested=v['nested'],prefix=b-v['start'],cpu=dict(own))
    assert peak==rx['maximumFrameCompleteToUdrCycles']
    margin=min(t-r['readComplete'] for t,r in zip(arrived[2:],data))
    assert margin==rx['fifo2Certificate']['minimumObservedPairSlackCycles']>0
    per=row['actualPeripherals']
    ovf=max(v['acknowledge']-v['due'] for v in per['actualOverflowServices'])
    pwm=max(v['rearm']-v['due'] for v in per['actualPwmServices'])
    assert ovf<16384 and pwm<4032
    q=row['actualPlanner']['countEvents']
    waits=short_waits(row) if row['inputFrameSha256'][:8] in ('8a027845','3d37d1e4') else None
    return dict(board=row['board'],bytes=len(data),mode=row['inputFrameSha256'][:8],waits=waits,
        burstCmds=max(trains),burstCount=len(trains),ringUpper=ring,udr=peak,fifoSlack=margin,
        ackEnd=max(a['receivedAt']-c['lastFrameComplete'] for c,a in zip(commands,acks)),
        creditLag=max(c['cycle']-a['receivedAt'] for c,a in zip(releases,acks)),
        ovf=ovf,pwm=pwm,icl=fg['maximumObservedIclearCycles'],lowLease=per['actualPoweredLease']['minimumObservedLeaseLeftTicks'],
        queueMax=max(v['count'] for v in q),earlyEmpty=sum(v['count']==0 for v in q[:-1]),
        nestedRx=sum(v['nested'] for v in vectors),worst=worst,releaseProof=False)


def tx_observation(row):
    marker=row['actualTx']['emptyCompletionStore']
    assert (marker['cycle'],marker['value'])==(20353728,49)
    assert row['board']=='RF1000' and row['inputFrameSha256'].startswith('caab37c7')
    return dict(order=marker['order'],cycle=marker['cycle'],value=marker['value'],
        ack=[(x['line'],x['wireComplete']) for x in row['actualCommands']['ackTimeline']],
        send=[(x['line']+14,x['wireStart']) for x in row['hostCredit']['commands']],
        x=[((e['generation'],e['value'],e['sign']),e['cycle'])
           for e in row['actualPlanner']['physicalXYZEdges'] if e['axis']=='X'],
        e=[((j,p['sign']),p['cycle']) for j,p in enumerate(row['extrusion']['pulses'])])


def tx_difference(a,b):
    assert (a['order'],b['order'])==('complete-before-store','store-before-complete')
    def deltas(key):
        assert [tag for tag,t in a[key]]==[tag for tag,t in b[key]]
        return [(tag,v-t) for (tag,t),(_,v) in zip(a[key],b[key]) if v!=t]
    d={k:deltas(k) for k in ('ack','send','x','e')}
    assert d==dict(ack=[(195,-64)],send=[(200,-64)],
        x=[((157,0,1),82),((157,1,1),-56),((157,0,1),-56)],e=[((511,1),82)])
    return dict(cycle=a['cycle'],value=a['value'],storeFirstMinusCompleteFirst=d)


def adapt(src, substitutions):
    for old,new in substitutions.items():
        assert src.count(old)==1,old
        src=src.replace(old,new)
    return src

def run():
    assert __debug__ and sys.argv[-1] in ('v2-20k','v2-75','v2-100')
    xef=Path(__file__).with_name('task0032-xef-real.py')
    src=xef.read_bytes()
    assert sha256(src).hexdigest()=='55967972162f14620cb3527b2d1a366691a026b41c0ffead3cc46bc326c666da'
    assert sha256(Path(stream.__file__).read_bytes()).hexdigest()=='23bf38173b083dcddce0db5470788582c81e22403b122750e86a5b9bb26c243a'
    # Only the host minimum frame-start spacing, its expected value and
    # reporting labels change. Leave the geometry-only 20k budget untouched.
    body=adapt(inspect.getsource(stream.trial),{'frame_period=size*800':'frame_period=size*640',
       'plannedOfferedBytesPerSecond=20000':'plannedOfferedBytesPerSecond=25000',
       'targetAttainedThroughLastAck=rate>=20000':'targetAttainedThroughLastAck=rate>=25000'})
    owner={}
    exec(compile(body,stream.__file__,'exec'),vars(stream),owner)
    original=owner['trial']
    code=adapt(src.decode(),{"'22*800'":"'22*640'", "['plannedOfferedBytesPerSecond']==20000":"['plannedOfferedBytesPerSecond']==25000",
        'mode=mode,period=size*800':'mode=mode,period=size*640','offered=20000':'offered=25000'})
    mode=sys.argv[-1]
    out=[]
    ties=[]
    def capture(*args,**kwargs):
        row=original(*args,**kwargs)
        tie=args[5].tied_store
        key='default' if tie is None else tie[2]
        if tie is not None and row['board']=='RF1000' and mode=='v2-100':
            ties.append(tx_observation(row))
        out.append(dict(verify(row),case=mode,txOrder=key))
        return row
    with patch.object(stream,'trial',capture):
        exec(compile(code,str(xef),'exec'),dict(__name__='__main__',__file__=str(xef)))
    assert [r['txOrder'] for r in out] in (['default'],['complete-before-store','store-before-complete'])
    if ties:
        print('BURST_ORDERS',json.dumps(tx_difference(*ties)),flush=True)
    for result in out:
        print('BURST',json.dumps(result,sort_keys=True),flush=True)

if __name__=='__main__':
    if not __debug__: raise SystemExit('Python assertions required')
    run()
