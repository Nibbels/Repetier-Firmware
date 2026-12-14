"""Independent checks for deposition, signed retraction and timed host bursts."""
from bisect import bisect_right
from g1_eight_step import RATIO_E
from g1_multistep_ring import verify, energy_controls, negative_controls
from g1_flow_reference import regulation, apply_flow
from g1_xe_energy import electrical
from g1_shared_energy import contract
from g1_energy_witness import _verify_slot_boundaries, _verify_slot_timer_commits


from collections import Counter
import hashlib


def transport(row):
    h=row['hostCredit']
    rx=row['actualRx']
    cmd=h['commands']
    ack=h['acknowledgements']
    groups=row['inputs']['bursts']
    wire=rx['byteReads']
    consumed=row['actualForeground']['rxCommittedReads']
    tx=row['actualTx']['completedFrames']
    assert len(ack)==len(cmd)==128 and h['peakReservedBytes']==126
    assert len(consumed)==len(wire)==2304
    assert not rx['lostByteIds'] and rx['dorEvents']==rx['firmwareLossFlags']==0
    assert rx['fifo2Certificate']['sufficient'] and rx['maximumFifoOccupancy']<=2
    assert not rx['softwareRingRemainingBytes'] and not rx['softwareRingInitialBytes']
    assert hashlib.sha256(bytes(b['value'] for b in wire)).hexdigest()==row['inputFrameSha256']
    # The host notices an ACK at the next observer sample. Use its recorded
    # cycle, keeping the physical delay separate from that sampling latency.
    pending=0
    qtime=[]
    at=0
    released=0
    for event in h['ledger']:
        assert at<=event['cycle']
        at=event['cycle']
        if event['kind']=='queue':
            qtime.append(at)
            assert event['line']==len(qtime) and event['delta']==18
        else:
            assert event['kind']=='ackReceived' and event['delta']==-18
            a=ack[released]
            released+=1
            assert event['line']==released and at>=a['receivedAt']==event['receivedAt']
            assert a['wireComplete']==event['wireComplete']
        pending+=event['delta']
        assert 0<=pending==event['outstanding']<=127
    assert pending==0 and len(qtime)==released==128
    last=65536-14400
    k=0
    for i,(command,answer) in enumerate(zip(cmd,ack)):
        queued=qtime[i]
        assert queued==(h['ledger'][7+2*(i-7)]['cycle'] if i>=7 else 0)
        if i>=7:
            assert queued>=ack[i-7]['receivedAt']
        release=16000*groups[(i-72)//8] if groups and i>=72 else 0
        start=max(last+14400,queued+1,release)
        last=start
        assert command==dict(line=i+1,queued=queued,wireStart=start,bytes=18,
                             lastFrameComplete=start+17*640+616)
        for j in range(18):
            index=18*i+j
            b,v=wire[index],consumed[index]
            assert b['id']==index and b['start']==start+j*640 and b['complete']==b['start']+616
            assert b['status']==0 and b['complete']<=b['readAccess']<b['readComplete']<=v['cycle']
            assert b['value']==v['value'] and v['index']==index%128
        for char in f'ok {i+1}\r\n'.encode('ascii'):
            b=tx[k]
            assert b['value']==char and b['id']==k and b['complete']==b['start']+640
            assert b['start']>=tx[k-1]['complete'] if k else b['start']>command['lastFrameComplete']
            k+=1
        assert b['complete']>command['lastFrameComplete']
        assert answer==dict(line=i+1,wireComplete=b['complete'],receivedAt=b['complete']+640,bytes=18)
    assert k==len(tx)
    worst=max(b['readComplete']-b['complete'] for b in wire)
    assert worst==rx['maximumFrameCompleteToUdrCycles']
    return dict(bytes=len(wire),acks=len(ack),fifo=rx['maximumFifoOccupancy'],udr=worst,
                ackWindowCycles=ack[-1]['receivedAt']-cmd[0]['wireStart'])


def resources(row):
    f=row['actualForeground']
    spans=row['irqSpans']
    top=sorted((s['start'],s['end']) for s in spans if not s['nested'])
    t=row['elapsedCycles']
    assert all(0<=a<b<=t for a,b in top)
    assert all(b<=c for (_,b),(c,_) in zip(top,top[1:]))
    assert sum(b-a for a,b in top)+f['ownCycles']==t
    assert Counter(str(s['vector']) for s in spans if not s['nested'])==row['vectorCounts']
    assert f['thermalCompletions']==16 and all(not item['targetC'] for item in f['temperatureControllers'])
    def busy(first,last):
        return sum(max(0,min(last,b)-max(first,a)) for a,b in top)
    cost=row['observedCostPartition']
    first,last=cost['firstWireStart'],cost['lastAckReceived']
    assert first==65536 and last==row['hostCredit']['acknowledgements'][-1]['receivedAt']
    assert last-first==sum(cost['exclusiveObservedCycles'].values())==cost['windowCycles']
    assert busy(first,last)==cost['exclusiveObservedCycles']['irq']
    blackout=max(b-a for a,b in f['observedIclearIntervals'])
    assert blackout==f['maximumObservedIclearCycles']
    timer=max(s['end']-s['start'] for s in spans if s['vector']==17)
    st=row['stackTrace']
    assert st['entrySp']==st['endSp']==0x21ff-f['mainStackBytes']
    assert 0x200<=st['rawMinimum']<=st['lowestSp'] and st['highLowPairs']>0
    sp=st['entrySp']
    for low in st['lows']:
        assert low['kind'] in ('push','spl') and low['sp']<sp
        sp=low['sp']
    assert sp==st['lowestSp']
    p=row['actualPlanner']
    counts=p['countEvents']
    x=[s['cycle'] for s in counts]
    wire73=row['hostCredit']['commands'][72]['wireStart']
    n=bisect_right(x,wire73)-1
    assert all(c['count']>0 for c in counts[:-1]) and counts[-1]['count']==0
    assert p['activations'][3]['generation']==1 and p['retirements'][-1]['generation']==128
    start=p['activations'][3]['cycle']
    stop=p['retirements'][-1]['cycle']
    assert start<stop<=t
    tail=[s for s in p['activations'] if s['generation']>=73]
    second={v['line'] for v in p['repeatTransactions']}
    stops=[s['generation'] for s in p['activations'][4:] if s['startRate']==0 and s['generation'] not in second]
    assert stops==([33,45,73,81,89] if row['inputs']['advanceMs'] else [33,45,89])
    assert len(tail)==56
    return dict(irqCycles=busy(start,stop),motionCycles=stop-start,tailCycles=stop-tail[0]['cycle'],
                maxIclear=blackout,maxTimer1Inclusive=timer,stack=0x21ff-sp,
                rawStack=0x21ff-st['rawMinimum'],stackAt=st['lows'][-1],
                thermal=f['thermalCompletions'],queueAt73=counts[n]['count'],
                queueAtPublish73=p['publications'][72]['countBefore'],stops=stops,
                tailRepeats=sum(s['line']>=73 for s in p['repeatTransactions']))


def corruptions(row,advance,interval,records):
    rejected=[]
    def change(name,test,obj,key,value):
        original=obj[key]
        assert value!=original
        obj[key]=value
        try:
            test(row)
        except AssertionError:
            rejected.append(name)
        else:
            raise RuntimeError('accepted invalid trace: '+name)
        finally:
            obj[key]=original
    h=row['hostCredit']
    change('timing of first refill',transport,h['commands'][72],'wireStart',0)
    change('stale wire byte',transport,row['actualRx']['byteReads'][33],'value',row['actualRx']['byteReads'][33]['value']^1)
    change('damaged ACK',transport,row['actualTx']['completedFrames'][-1],'value',0)
    change('wrong ACK delay',transport,h['acknowledgements'][0],'receivedAt',0)
    change('wrong high water',resources,row['stackTrace'],'lowestSp',0x21ff)
    change('missing IRQ accounting',resources,row['actualForeground'],'ownCycles',0)
    change('short blackout',resources,row['actualForeground'],'maximumObservedIclearCycles',0)
    change('lost reverse step',lambda r: electrical(r['extrusion'],records,r['irqSpans'],advance,
               interval,signed_e=RATIO_E),
           next(v for v in row['extrusion']['pulses'] if v['sign']==-1),'sign',1)
    return rejected




def check(row,root,layout):
    ring=verify(row)
    checks=negative_controls(row)
    assert ring==verify(row)
    c=contract(row,root,layout)
    changes=regulation(row,layout)
    apply_flow(row,c,changes)
    energy=_verify_slot_boundaries(row,c)
    ticks=_verify_slot_timer_commits(row,c,layout)
    checks+=energy_controls(row,c,layout)
    records=row['newGenerationEnergyBoundaries']['records']
    advance=bool(row['inputs']['advanceMs'])
    interval=40 if row['board']=='RF2000v2' else 36
    e,balances=electrical(row['extrusion'],records,row['irqSpans'],advance,interval,signed_e=RATIO_E)
    assert e['base']==e['net']==288 and e['finalLead']==e['finalPending']==0
    assert e['maxPending']==row['extrusion']['maximumObservedPending']
    assert bool(e['maxLead'])==advance
    assert ticks['logicalArmsChecked']==1024
    service=resources(row)
    link=transport(row)
    checks+=corruptions(row,advance,interval,records)
    print(row['board'],row['case'],e,flush=True)
    return dict(board=row['board'],case=row['case'],verification=ring,
                inputFrameSha256=row['inputFrameSha256'],resources=service,transport=link,
                tie=row['actualTx'].get('emptyCompletionStore'),flowChanges=changes,negativeControls=checks,extrusion=e,numerical=dict(energy=energy,timer=ticks))
