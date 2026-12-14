"""Independent event and accounting checks for the combined AVR trials."""
from bisect import bisect_left
from collections import Counter
import hashlib
import json
from pathlib import Path
import zlib

from g1_ratio_matrix import SHA,DIGEST
from g1_ratio_services import check as timing
from g1_xe_energy import electrical


CLOCK=16_000_000
MS=16_000
THERMAL='Extruder::manageTemperatures()'


def geometry(kind):
    if kind=='rx':
        return list(zip(
            [16,16,0,0,0,0,16,16,0,0,16,0,0,8,0,0,16,16],
            [0,0,0,0,0,0,8,8,0,0,0,0,0,16,0,0,0,0],
            [4,4,-12,-8,8,12,4,4,9,-9,0,-1,1,4,16,-16,4,4]))
    if kind=='pure':
        return [(0,0,256)]*6
    if kind=='load':
        return [(8,0,2)]*64
    assert kind in ('track','long','control','sweep')
    return [(512,0,64)]*6


def transport(r,moves,offset):
    h=r['hostCredit']
    cmd=h['commands']
    ack=h['acknowledgements']
    rx=r['actualRx']
    wire=rx['byteReads']
    consumed=r['actualForeground']['rxCommittedReads']
    tail=b';xxxxxx\n'*{'rx':300,'long':1250,'sweep':1250}.get(r['case'],0)
    lengths=[10+4*sum(bool(a) for a in v) for v in moves]
    n=sum(lengths)
    assert r['inputBytes']==n and len(wire)==len(consumed)==n+len(tail)
    assert not rx['lostByteIds'] and rx['dorEvents']==rx['firmwareLossFlags']==0
    assert not rx['softwareRingRemainingBytes'] and not rx['softwareRingInitialBytes']
    assert rx['fifo2Certificate']['sufficient'] and rx['maximumFifoOccupancy']<=2
    assert hashlib.sha256(bytes(b['value'] for b in wire[:n])).hexdigest()==r['inputFrameSha256']
    assert h['limit']==127 and len(cmd)==len(ack)==len(moves)
    outstanding=0
    peak=0
    queue=[]
    at=done=0
    for v in h['ledger']:
        assert at<=v['cycle']
        at=v['cycle']
        size=lengths[v['line']-1]
        if v['kind']=='queue':
            queue.append(at)
            assert v['line']==len(queue) and v['delta']==size
        else:
            assert v['kind']=='ackReceived' and v['delta']==-size
            assert at>=v['receivedAt']==ack[done]['receivedAt']
            done+=1
            assert v['line']==done
        outstanding+=v['delta']
        assert 0<=outstanding==v['outstanding']<=127
        peak=max(peak,outstanding)
    assert outstanding==0 and len(queue)==done==len(moves) and peak==h['peakReservedBytes']
    expected=65536+offset
    j=0
    tx=r['actualTx']['completedFrames']
    k=0
    for i,(command,answer,size) in enumerate(zip(cmd,ack,lengths),1):
        start=max(queue[i-1]+1,expected)
        assert command==dict(line=i,queued=queue[i-1],wireStart=start,bytes=size,
                             lastFrameComplete=start+size*640-24)
        assert [x['start'] for x in wire[j:j+size]]==[start+t*640 for t in range(size)]
        j+=size
        expected=start+800*size
        text=f'ok {i}\r\n'.encode()
        assert bytes(b['value'] for b in tx[k:k+len(text)])==text
        k+=len(text)
        stamp=tx[k-1]['complete']
        assert stamp>command['lastFrameComplete']
        assert answer==dict(line=i,bytes=size,wireComplete=stamp,receivedAt=stamp+640)
    assert k==len(tx) and j==n
    if tail:
        assert ack[-1]['receivedAt']<122*MS
        for i,b in enumerate(wire[n:]):
            assert b['value']==tail[i] and b['start']==122*MS+3200*(i//4)+640*(i%4)
    for i,(b,u) in enumerate(zip(wire,consumed)):
        assert b['id']==i and b['status']==0 and b['complete']==b['start']+616
        assert b['complete']<=b['readAccess']<b['readComplete']<=u['cycle']
        assert u['value']==b['value'] and u['index']==i%128
    start=cmd[0]['wireStart']
    span=ack[-1]['receivedAt']-start
    assert r['actualCreditPacedBytesPerSecondThroughLastAck']==n*CLOCK/span
    cost=r['observedCostPartition']['exclusiveObservedCycles']
    assert sum(cost.values())==span
    # The UDR read precedes the ISR's ring publication by a few cycles.
    # This metric includes any byte still in this short handoff.
    consumed_times=[u['cycle'] for u in consumed]
    assert all(a<b for a,b in zip(consumed_times,consumed_times[1:]))
    backlog=max(i+1-bisect_left(consumed_times,b['readComplete']) for i,b in enumerate(wire))
    return dict(binary=n,comments=len(tail),ackCycles=span,accepted=n*CLOCK/span,
                udrToCommitBacklog=backlog,
                dispatch=n*CLOCK/(r['lastCommandExecutionCycle']-start),
                charges=cost,udr=rx['maximumFrameCompleteToUdrCycles'],
                maxLag=max(v['cycle']-b['complete'] for b,v in zip(wire,consumed)),
                inputSha256=r['inputFrameSha256'])


def heating(r,passes):
    a=r['actualPeripherals']
    f=r['actualForeground']
    h=a['actualPoweredLease']
    edges=h['actualOutputEdges']
    assert len(edges)==1 and edges[0]['high'] and h['finalDuty']==255
    assert f['temperatureControllers'][0]['targetC']==200.
    assert f['thermalCompletions']==passes
    assert a['initialState']['timer5Ocr'][0]==12500
    wd=a['watchdogResetInstructions']
    calls=f['completedCalls'][THERMAL]
    writes=a['timer5DeadlineWrites']
    assert len(wd)==len(calls)==len(h['grants'])==len(h['deadlineWrites'])==len(writes)==passes
    limit=12500
    margins=[]
    for call,grant,sample,feed,write in zip(calls,h['grants'],h['deadlineWrites'],wd,writes):
        assert call['start']<sample['cycle']<grant['cycle']<grant['maskCycle']<write['cycle']<feed['cycle']<call['end']
        assert sample['deadline']==grant['deadline']==(sample['counter']+12500)&65535
        assert grant['duty']==255 and not feed['flags']&2
        # The previous permission is tested BEFORE the new deadline is
        # written. Use the actual write as a conservative guard proxy.
        margin=(limit-4)*256-write['cycle']
        assert margin>0
        margins.append(margin)
        assert write['value']==feed['deadline']
        left=(feed['deadline']-feed['counter'])&65535
        assert 4<left<=12500 and feed['counter']==feed['cycle']//256
        limit=feed['counter']+left
    assert (limit-4)*256>r['elapsedCycles'] and not a['timer5']['flags']&2
    assert h['minimumObservedLeaseLeftTicks']>4 and not a['timer3']['flags']&2
    first=edges[0]['cycle']
    assert h['grants'][0]['maskCycle']<first<h['grants'][1]['cycle']
    return dict(rise=first,passes=passes,watchdogGuardCycles=min(margins),
                leaseGuardTicks=h['minimumObservedLeaseLeftTicks']-4,
                maxThermalCycles=max(c['end']-c['start'] for c in calls))


def motion(r,moves,advance):
    p=r['actualPlanner']
    l=p['activations'][3:]
    order=[-3,-2,-1]+list(range(1,len(moves)+1))
    assert [a['generation'] for a in p['activations']]==order
    assert [a['generation'] for a in p['retirements']]==order
    assert not p['retirements'][-1]['countAfter']
    counts=[v['count'] for v in p['countEvents']]
    assert 0<max(counts)<=40 and min(counts)>=0
    expected=Counter()
    for i,(a,(x,y,e)) in enumerate(zip(l,moves),1):
        assert a['deltaSigned']==[x,y,0,e]
        size=max(x,y,abs(e))
        assert a['primaryAxis']==(0 if x==size else 1 if y==size else 3)
        assert a['remaining']==size
        gain=(e*32768//(25*size) if advance and (x or y) and e>0 else 0)
        assert a['leadGain']==gain
        expected[i,'X']=x
        expected[i,'Y']=y
    stops=[]
    for b,a in zip(l,l[1:]):
        if ((b['primaryAxis']==3)!=(a['primaryAxis']==3)
                or b['deltaSigned'][3]*a['deltaSigned'][3]<0):
            assert b['endRate']==a['startRate']==0
            stops.append(b['generation'])
    assert l[0]['startRate']==l[-1]['endRate']==0
    actual=Counter()
    xrise=[]
    active=set()
    for v in p['physicalXYZEdges']:
        g=v['generation']
        if g<0:
            continue
        key=(g,v['axis'])
        assert v['sign']==1 and key in expected
        if v['value']:
            assert key not in active
            active.add(key)
            actual[key]+=1
            if key[1]=='X':
                xrise.append(v['cycle'])
        else:
            assert key in active
            active.remove(key)
    assert not active and actual==+expected
    records=r['newGenerationEnergyBoundaries']['records']
    assert Counter(a['consumedGeneration'] for a in records if a['consumedSlots'])=={
        i:v['remaining'] for i,v in enumerate(l,1)}
    assert all(v['consumedSlots']==1 and v['consumedPeriod']>0 for v in records if v['consumedSlots'])
    interval=40 if r['board']=='RF2000v2' else 36
    assert r['initialPlanner']['extrusionIntervalTicks']==interval
    signed=[e for x,y,e in moves]
    elec,_=electrical(r['extrusion'],records,r['irqSpans'],advance,interval,
                      signed_e=signed,lines=l)
    assert elec['base']==elec['net']==sum(signed)
    assert elec['finalLead']==elec['finalPending']==0
    if not advance or r['case']=='pure':
        assert elec['maxLead']==0
        assert elec['negative']==sum(-e for e in signed if e<0)
    else:
        assert elec['maxLead']>0
    if r['case']=='rx':
        assert len(stops)==12
    pulses=r['extrusion']['pulses']
    first=l[0]['cycle']
    last=max(p['retirements'][-1]['cycle'],pulses[-1]['fall'])
    rises=xrise or [v['cycle'] for v in pulses]
    assert first<=rises[0]<rises[-1]<=last
    i,j=len(rises)//4,3*len(rises)//4
    middle=(j-i)*CLOCK/(rises[j]-rises[i])
    return dict(x=len(xrise),y=sum(v[1] for v in moves),stops=stops,e=elec,
                queuePeak=max(counts),planned=max(v['maximumRate'] for v in l),
                minPeriod=min(v['consumedPeriod'] for v in records if v['consumedSlots']),
                first=first,last=last,middle=middle,whole=CLOCK*len(rises)/(last-first),
                peakIntervalGap=max(b-a for a,b in zip(rises,rises[1:]))),xrise


def shared_window(r,xrise,heat):
    if r['case'] not in ('rx','long','control','sweep'):
        return None
    t=122*MS
    windows=[t+100*MS*i for i in range(6)] if r['case']!='rx' else [t,t+120*MS]
    assert heat['rise']<t
    def counts(times):
        return [bisect_left(times,b)-bisect_left(times,a) for a,b in zip(windows,windows[1:])]
    x=counts(xrise)
    e=counts([v['cycle'] for v in r['extrusion']['pulses']])
    raw=counts([v['complete'] for v in r['actualRx']['byteReads']])
    if r['case']=='rx':
        assert raw==[2400]
    else:
        assert raw==[2000 if r['case'] in ('long','sweep') else 0]*5
    assert min(x)>0 and min(e)>0
    return dict(x=x,e=e,rx=raw)


def cutoff(p):
    assert (p['vector'],p['mask'],p['attempt'],p['fault'],p['duty'])==(22,2,0,1,0)
    assert THERMAL in p['active']
    assert [v[1] for v in p['heaterEdges']]==[True,False]
    end=p['clock']
    assert p['heaterEdges'][0][0]<p['heaterEdges'][1][0]<end
    assert p['timer3']==p['timer5']==end//256
    assert not p['flag3']&2 and p['flag5']&2
    assert p['deadline3']==p['grants'][-1]['deadline']
    assert p['deadline5']==p['watchdog'][-1]['deadline']==p['deadlines'][-1]['value']
    assert p['deadline3']-p['timer3']>4 and p['timer5']>=p['deadline5']
    deadline=p['deadline5']*256
    first=deadline-200*MS
    assert first<=p['watchdog'][-1]['cycle']<deadline<p['heaterEdges'][1][0]
    def overlap(a,b):
        return max(0,min(deadline,b)-max(first,a))
    fg=sum(overlap(a,b) for a,b in p['foreground'])
    outer=[s for s in p['irqSpans'] if not s['nested']]
    t1=sum(overlap(s['start'],s['end']) for s in outer if s['vector']==17)
    assert fg+sum(overlap(s['start'],s['end']) for s in outer)==200*MS
    return dict(lastWdr=p['watchdog'][-1]['cycle'],deadline=deadline,
                lastGrant=p['grants'][-1]['cycle'],heaterLeft=p['deadline3']-p['timer3'],
                pinLow=p['heaterEdges'][1][0],boundary=end,pc=p['pc'],
                retired=len(p['retirements'])-3,foreground=fg,timer1Inclusive=t1,
                x=sum(v['value'] for v in p['xyzEdges'] if v['generation']>0 and v['axis']=='X'))



def reject(test,obj,key,bad):
    old=obj[key]
    assert old!=bad
    try:
        obj[key]=bad
        test()
    except AssertionError:
        return 1
    finally:
        obj[key]=old
    raise AssertionError(f'negative control accepted for {key}')


def verify(path,job,elf):
    board,kind,mode,feed,finish,offset=job
    data=path.read_bytes()
    doc=json.loads(zlib.decompress(data))
    assert doc['testedMerge']==SHA and doc['archiveSha256']==DIGEST
    assert (doc['board'],doc['kind'],doc['advance'],doc['elf'])==(board,kind,mode,elf)
    assert doc['credit']==127 and doc['releaseProof'] is False
    expected={'g1_combined.py','g1_stream_linked.py','mesh_host_credit.py','mesh_powered.py'}
    if kind in ('long','control','sweep'):
        expected.add('g1_combined_long.py')
    if kind=='sweep':
        expected.add('g1_combined_sweep.py')
    assert set(doc['sources'])==expected
    for name,value in doc['sources'].items():
        assert value==hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    moves=geometry(kind)
    w=doc['work']
    advance=mode=='on'
    assert w['moves']==[list(v) for v in moves] and w['powered'] and w['count']==len(moves)
    assert (w['feed'],w['finishMs'],w['start'])==(feed,finish,65536+offset)
    assert (w['prefixSlots'],w['prefixMaximumRate'],w['prefixJoinRate'])==(48,2000,2000)
    assert w['advanceMs']==20*advance and w['thermalPasses']==finish//100
    results=[check_row(r,job,w,moves,hashlib.sha256(data).hexdigest()) for r in doc['rows']]
    if job==('RF2000','load','off',40,644,0):
        first,other=doc['rows']
        a,b=results
        for r,order in zip((first,other),('complete-before-store','store-before-complete')):
            assert r['actualTx']['emptyCompletionStore']==dict(cycle=3474048,value=32,order=order,
                                                              completedFrameId=370,priorTxc=True)
        acks=first['hostCredit']['acknowledgements']
        again=other['hostCredit']['acknowledgements']
        assert [x['line'] for x,y in zip(acks,again,strict=True) if x!=y]==[55]
        assert acks[54]['receivedAt']-again[54]['receivedAt']==64
        # Both controller orders run all checks. One nested interrupt shifts
        # a physical rising edge without moving the next falling edge.
        left,right=first['actualPlanner'],other['actualPlanner']
        assert {k for k in left if left[k]!=right[k]}=={'physicalXYZEdges','completedCalls'}
        def change(key,index,**values):
            x,y=left[key],right[key]
            assert x[:index]==y[:index] and x[index+1:]==y[index+1:]
            assert dict(x[index],**values)==y[index]
        edge=left['physicalXYZEdges'][662]
        assert edge==dict(cycle=3482399,generation=24,axis='X',value=1,sign=1)
        assert left['physicalXYZEdges'][663]['cycle']==3482656
        change('physicalXYZEdges',662,cycle=3482482)
        call=left['completedCalls'][757]
        assert (call['line'],call['start'],call['end'])==(55,3476621,3476659)
        change('completedCalls',757,start=3476682,end=3476720)
        assert first['newGenerationEnergyBoundaries']==other['newGenerationEnergyBoundaries']
        assert first['extrusion']==other['extrusion']
        assert first['actualPeripherals']['actualPanelLcd']==other['actualPeripherals']['actualPanelLcd']
        assert a==b, {k for k in a if a[k]!=b[k]}
        a['alternateOrder']=b
        return a
    single,=results
    return single


def check_row(r,job,w,moves,digest):
    board,kind,mode,feed,finish,offset=job
    advance=mode=='on'
    out=dict(board=board,kind=kind,advance=mode,feed=feed,offset=offset,
             captureSha256=digest,status=r['status'])
    if r['status']=='rx-loss':
        assert kind=='sweep'
        p=r['loss']
        out['loss']=rx_loss(p,advance,offset)
        test=lambda:rx_loss(p,advance,offset)
        out['rejected']=sum(reject(test,p,k,b) for k,b in (
            ('flags',8),('head',p['tail']),('powered',False),('drops',[[0,0]])))
        return out
    if r['status']=='progress-cut':
        p=r['cut']
        out['cut']=cutoff(p)
        test=lambda:cutoff(p)
        out['rejected']=sum(reject(test,p,k,b) for k,b in (
            ('duty',255),('flag5',p['flag5']&~2),('flag3',p['flag3']|2),('fault',0)))
        return out
    assert r['status']=='completed' and r['case']==kind and r['board']==board
    assert not r['releaseProof'] and finish*MS<=r['elapsedCycles']<(finish+48)*MS
    assert r['inputs']=={k:v for k,v in w.items() if k!='transportStart'}
    def check_link():
        return transport(r,moves,offset)
    def check_heat():
        return heating(r,finish//100)
    def check_run():
        return motion(r,moves,advance)
    net=check_link()
    heat=check_heat()
    move,xrise=check_run()
    joint=shared_window(r,xrise,heat)
    service=timing(r,net['binary']+net['comments'])
    stack=r['stackTrace']
    assert stack['entrySp']==stack['endSp']==8703-r['actualForeground']['mainStackBytes']
    assert stack['rawMinimum']<=stack['lowestSp']<=stack['entrySp']
    assert any(v['cycle']>heat['rise'] for v in r['extrusion']['pulses'])
    n=0
    pulse=r['extrusion']['pulses'][0]
    n+=reject(check_run,pulse,'sign',-pulse['sign'])
    lines=r['actualPlanner']['activations'][3:]
    line=next((v for v in lines if v['primaryAxis']==3),lines[0])
    n+=reject(check_run,line,'leadGain',line['leadGain']+1)
    if xrise:
        edge=next(v for v in r['actualPlanner']['physicalXYZEdges'] if v['generation']>0)
        n+=reject(check_run,edge,'sign',-1)
    b=r['actualRx']['byteReads'][-1]
    n+=reject(check_link,b,'value',b['value']^1)
    n+=reject(check_link,r['hostCredit']['acknowledgements'][-1],'receivedAt',0)
    a=r['actualPeripherals']
    n+=reject(check_heat,a['actualPoweredLease'],'finalDuty',0)
    n+=reject(check_heat,a['watchdogResetInstructions'][0],'flags',2)
    out.update(transport=net,heater=heat,motion=move,service=service,shared=joint,
               stackBytes=8703-stack['lowestSp'],rejected=n,
               maxIclear=r['actualForeground']['maximumObservedIclearCycles'])
    return out



def rx_loss(p,advance,offset):
    assert p['flags']==1 and p['powered'] and p['fault']==0 and not p['drops']
    assert p['grants'][-1]['duty']==255 and p['watchdog']
    assert len(p['acks'])==len(p['commands'])==6
    for i,(command,ack) in enumerate(zip(p['commands'],p['acks'])):
        a=65536+offset+14400*i
        assert command==dict(line=i+1,queued=0,wireStart=a,bytes=18,lastFrameComplete=a+11496)
        assert ack['line']==i+1 and ack['bytes']==18
        assert command['lastFrameComplete']<ack['wireComplete']==ack['receivedAt']-640<122*MS
    wire=p['reads']
    consumed=p['consumed']
    assert len(wire)==len(consumed)+128 and len(consumed)>=108
    assert (p['head']+1)%128==p['tail']==len(consumed)%128
    assert p['head']==(len(wire)-1)%128
    assert wire[-1]['readComplete']<p['cycle'] and consumed[-1]['cycle']<p['cycle']
    for i,v in enumerate(wire):
        assert v['id']==i and not v['status']
        assert v['start']+616==v['complete']<=v['readAccess']<v['readComplete']
        if i<108:
            assert v['start']==65536+offset+(i//18)*14400+(i%18)*640
        else:
            j=i-108
            assert v['start']==122*MS+(j//4)*3200+(j%4)*640
            assert v['value']==b';xxxxxx\n'[j%8]
        if i<len(consumed):
            u=consumed[i]
            assert u['index']==i%128 and u['value']==v['value'] and v['readComplete']<u['cycle']
    lines=p['activations'][3:]
    assert lines and all(v['deltaSigned']==[512,0,0,64] and
                         v['leadGain']==163*advance for v in lines)
    x=sum(v['value'] for v in p['xyzEdges'] if v['generation']>0 and
          v['axis']=='X' and v['cycle']>=122*MS)
    e=sum(1 for v in p['pulses'] if v['cycle']>=122*MS)
    assert x>0 and e>0
    return dict(cycle=p['cycle'],pc=p['pc'],elapsed=p['cycle']-122*MS,
                offered=len(wire)-108,consumed=len(consumed)-108,
                inputSha256=hashlib.sha256(bytes(b['value'] for b in wire[:108])).hexdigest(),
                x=x,e=e,head=p['head'],tail=p['tail'])
