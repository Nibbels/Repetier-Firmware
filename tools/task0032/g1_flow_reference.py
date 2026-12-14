"""Oracle for warm flat-mesh XE with a three-conversion pressure pulse."""
from bisect import bisect_right
from math import isqrt
import struct
from g1_stream_linked import f32
from g1_multistep_ring import verify, energy_controls, negative_controls
from g1_xe_energy import electrical, timer, phase_depth
from g1_shared_energy import contract
from g1_energy_witness import _verify_slot_boundaries, _verify_slot_timer_commits

def observed_result(row,transfer):
    """First service that observes the STOP bit clear for the result read.

    The second three-byte read starts a STOP and returns immediately.
    Hardware completion alone does not publish the sample. The next
    successful service of the pending transfer calls StrainGauge::publish
    before returning. Feature ticks on this thread occur outside service.
    """
    twi=row['actualPeripherals']['actualTwi']
    start,end=transfer['stopWrite'],transfer['stopComplete']
    assert end-start==160 and transfer['addressByte']==147
    assert transfer['received'][-1]['value']==28
    writes=[r for r in twi['registerWrites'] if r['register']=='0xbc' and r['cycle']>=start]
    assert writes[0]['cycle']==start and writes[0]['value']==0x94
    polls=[r for r in twi['registerReads'] if r['register']=='0xbc' and r['cycle']>start]
    calls=row['actualForeground']['completedCalls']['Commands::serviceStrainGauge()']
    earlier,=[c for c in calls if c['start']<start<c['end']]
    if not polls:
        # A trace may end after STOP but before the next service call.
        # Require the matching final write, no new owner and no read.
        assert transfer==twi['transactions'][-1] and writes==[twi['registerWrites'][-1]]
        assert earlier==calls[-1] and twi['finalControl']==4
        assert end<row['elapsedCycles'] and twi['registerReads'][-1]['cycle']<start
        return None
    first=next(i for i,r in enumerate(polls) if not r['value']&0x10)
    read=polls[first]
    assert all(p['value']&0x10 and p['cycle']<end for p in polls[:first])
    assert read['value']==4 and end<=read['cycle']<read['lastCycle']
    assert len(writes)==1 or read['lastCycle']<writes[1]['cycle']
    owner,=[c for c in calls if c['start']<read['cycle']<read['lastCycle']<c['end']]
    assert earlier['end']<owner['start']
    assert not any(owner['start']<=s[0]<=owner['end'] for s in row['xeBranches']['schedule'])
    return owner['end']


def regulation(row,layout):
    # Both reads of a conversion must actually complete on the simulated bus.
    twi=row['actualPeripherals']['actualTwi']
    scale_log=row['xeBranches']
    assert scale_log['sensor']==twi['sensor']
    series=twi['sensor']['conversions']
    assert len(series)>=8
    for i,rec in enumerate(series,1):
        assert rec['id']==i and rec['raw']==(3000 if 3<=i<=5 else 0)
        assert rec['readyCycle']==rec['acceptedCycle']+(80 if i==1 else 100)*16000
    reads=[v for v in twi['transactions'] if v['received']]
    results=[(0,0)]
    for i,r in enumerate(reads):
        v=r['received']
        n=i//2+1
        assert [x['resultId'] for x in v]==[n]*3
        assert series[n-1]['readyCycle']<=v[0]['byteStart']<v[2]['byteComplete']<r['stopComplete']
        raw=series[n-1]['raw']
        assert [x['value'] for x in v]==[raw>>8,raw&255,28]
        if i%2:
            publication=observed_result(row,r)
            if publication is not None:
                results.append((publication,raw))
    changes=[(0,0)]
    factor=f32(1.)
    total=0
    data=scale_log['schedule']
    lo,hi=layout['flowBounds']['ranges']['digit']
    assert all(lo<=v[3]<hi for v in data)
    assert all(p[0]<q[0] for p,q in zip(data,data[1:]))
    start=[i for i,v in enumerate(data) if v[1]==12 and (v[2]==4 or (i+1<len(data) and data[i+1][1]==11))]
    assert start[0]==0 and len(start)>14
    masks=row['actualForeground']['observedIclearIntervals']
    mts=[m[0] for m in masks]
    for i,index in enumerate(start):
        records=data[index:start[i+1] if i+1<len(start) else len(data)]
        t=records[0][0]
        digits=results[bisect_right([v[0] for v in results],t)-1][1]
        total+=digits
        filtered=digits
        if i>=3:
            filtered=total//4
            total-=filtered
            # This input crosses both thresholds, but no slew step lands
            # within one percent of an interpolated target.
            target=min(1.,max(.5,1.-.5*(filtered-1200)/800))
            assert target==1. or abs(factor-target)>.011
            if factor<target:factor=min(1.,f32(factor+f32(.01)))
            if factor>target:factor=f32(factor-f32(.01))
        assert records[0][2]==min(4,i+1)
        assert records[1][1]==11 and records[2][1]==10
        assert records[2][6]==records[1][2]*256+records[2][2]==filtered
        if i>=3:assert records[3][1:3]==[12,3]
        written={r[1]:r[2] for r in records}
        assert bytes(written[k] for k in range(13,17))==struct.pack('<f',1.)
        if 17 in written:assert bytes(written[k] for k in range(17,21))==struct.pack('<f',factor)
        scale=0 if factor==1. else int(f32(1024./factor))
        expected=[12,11,10]+([12] if i>=3 else [])+[13,14,15,16]
        if i<3 or scale!=changes[-1][1]:expected+=[17,18,19,20]
        if scale!=changes[-1][1]:expected+=[22,21]
        assert [x[1] for x in records]==expected
        if scale!=changes[-1][1]:
            high,low=records[-2:]
            assert high[1]==22 and low[1]==21 and high[2]*256+low[2]==scale
            assert low[0]==high[0]+2 and not high[4] and not low[4]
            a,b=masks[bisect_right(mts,high[0])-1]
            assert a<=high[0]<low[0]<b
            changes.append((low[0],scale))
        else:
            assert 21 not in written and 22 not in written
    assert len(changes)>5 and changes[-1][1]==0
    return changes

def apply_flow(row,c,changes):
    # Every arm in this input can stop within the received profile.
    # Derive the target from publications that precede the arm, while the
    # already running interval remains owned by the previous arm.
    records=row['newGenerationEnergyBoundaries']['records']
    from g1_eight_step import RATIOS
    if row['case'] in RATIOS:
        # A stationary boundary consumes a period without arming another.
        # The next start owns a separate Timer1 invocation.
        stops=5 if row['inputs']['advanceMs'] else 3
        assert len(c['joins'])==127-stops
        records=[r for r in records if r['after']['generation'] is not None
                 and (r['consumedSlots'] or r['before']['generation'] is None)]
        assert len(records)==1024
    else:
        assert len(records)==1025 and len(c['joins'])==127
    times=[e[0] for e in changes]
    old=0
    slots=0
    for g in c['generations']:
        if g>1 and g-1 not in c['shortExitReserves']:
            prev=c['profiles'][g-1]['profile']['endRate']
            curr=c['profiles'][g]['profile']['startRate']
            if not prev:
                assert not curr and not old and (g-1,g) not in c['joins']
            else:
                old=(curr*min(prev,isqrt(old))//prev)**2
        for arm in c['slots'][g]:
            r=records[slots]
            slots+=1
            q=changes[bisect_right(times,r['start'])-1][1]
            profile=arm['profile']
            maximum=profile['maximumRate']
            target=maximum if not q else maximum*1024//q
            drop=profile['acceleration']*2
            left=arm['remainingBefore']
            cap=arm['exitEnergy']+drop*(left-1)
            end=min(cap,old+drop,max(0,old-drop,target**2))
            assert end<=maximum**2 and abs(end-old)<=drop
            rate=isqrt(old)
            denom=rate+isqrt(end)
            assert denom
            delay=(32000000+denom-1)//denom
            reuse=(left<8 and left>arm['clock']['steps'] and prevq==q and
                   previous_rate==rate==target and old==target**2)
            arm.update(entryRate=rate,period=delay,periodStoreExpected=not reuse,
                       intervalScale=q)
            arm['clock'].update(ticks=end,peak=isqrt(end))
            old=end
            prevq=q
            previous_rate=rate
    assert slots==1024 and old==0

def idle_and_discard(b, layout, stopped, count):
    """Distinguish stopped motion, discard, wire admission and later idle."""
    start, end = b['start'], b['end']
    first, final = b['initial'], b['final']
    drain, pc, d = b['drain']
    clear, z = b['clear']
    assert pc == layout['printStopDrainPc']
    assert start < stopped < drain < clear <= end-48000 and end-start < 1600000
    assert b['records'][-1]['end'] < drain
    assert all(v['fall'] < drain for v in b['pulses'])
    assert all(v['cycle'] < drain for v in b['publications']+b['edges'])
    assert d['inhibit'] == 0 and d['wait'] == 0
    a = b['records'][-1]['after']
    assert d['count'] == a['count'] == count
    assert d['active'] == int(a['activePointer'], 16) and d['read'] == a['readIndex']
    assert first['read'] == first['write'] and first['count'] == 40
    for v in (d, z, final):
        assert v['phase'] == 9 and v['fault'] == v['pending'] == v['lead'] == 0
        assert v['write'] == first['write'] and v['published'] == first['published']
        assert v['retired'] == first['retired']+1
        assert v['edges'] == first['edges']+len(b['edges'])
        assert v['pulses'] == first['pulses']+len(b['pulses'])
    for v in (z, final):
        assert v['inhibit'] == 1 and v['read'] == v['write']
        assert v['active'] == v['count'] == v['wait'] == 0
    bounds = layout['flowBounds']
    q, wait = bounds['queue'], bounds['wait']
    (pc, t, old, new), = b['mask']
    lo, hi = bounds['ranges']['reset']
    assert lo <= pc < hi and old in (5,7) and new == 5
    lo, hi = bounds['ranges']['discard']
    assert drain < t < b['stores'][0][0] and b['stores'][-1][0] == clear
    expected = [(q+4,0),(q+2,d['write']),(q+1,0),(q,0)] + [(wait+i,0) for i in range(4)]
    for (cycle, pc, addr, value), pair in zip(b['stores'], expected, strict=True):
        assert t < cycle and lo <= pc < hi and (addr, value) == pair
        t = cycle
    idle = [i for i in b['irqs'] if i['vector']==17 and i['start']>clear]
    assert len(idle) == b['idle'] >= 2 and idle[-1]['end'] <= end
    assert len(b['idleWait']) == 4*len(idle)
    for k, irq in enumerate(idle):
        for j in range(4):
            t, pc, addr, value = b['idleWait'][4*k+j]
            assert irq['start'] < t < irq['end'] and addr == wait+j and value == 0

    # A G1 can be inside execute when braking starts. A published line
    # returns normally. A blocked wait must return failure, without a move.
    n, published, dispatched = b['admitted'], first['published'], b['dispatched']
    assert dispatched <= published <= n <= dispatched+1
    assert b['commands'] == n and b['fifo'] == 0
    assert b['remaining'] == [0,0,0]
    assert 18*n <= b['wireStart'] <= b['wireEnd'] == b['consumed'] <= 128*18
    assert b['wireEnd']%18 == 0
    assert [line for _,line in b['blocked']] == list(range(n+1,b['wireEnd']//18+1))
    assert b['blocked'] and all(start < t < end for t,_ in b['blocked'])
    assert all(u[0]<v[0] for u,v in zip(b['blocked'],b['blocked'][1:]))
    assert [v['line'] for v in b['dropped']] == list(range(published+1,n+1))
    assert [v['line'] for v in b['completed']] == list(range(dispatched+1,published+1))
    for v in b['completed']+b['dropped']:
        assert start < v['cycle'] < end and v['count']==0
    if n > dispatched:
        assert b['unwind'][-1][1:] == ['execute', n, None]
    else:
        assert not b['unwind']
    for t, kind, line, code in b['unwind']:
        assert start < t < end and line == n
        if kind!='execute':
            assert code == (0 if n>published else 2 if 'prepareQueueMove' in kind else 1)
    return dict(drainCycle=drain, clearCycle=clear, depthBeforeDiscard=count,
                clearanceCycles=clear-start, observedAfterClear=end-clear, idle=len(idle),
                blocked=len(b['blocked']), dropped=len(b['dropped']), completed=len(b['completed']))


def brake(b, same, g, parent, c, checkpoints, advance, interval, layout, changes):
    """After one already armed step, use zero reserve and a zero target."""
    original = parent[g,1]
    start = original['start']
    records = b['records']
    assert b['start'] == start == records[0]['start']
    assert b['events'] == [dict(symbol='Printer::printJob', width=1, offset=0, old=1, value=7, start=start)]
    a, first = original['before'], b['initial']
    assert records[0]['before'] == a
    assert first['read'] == a['readIndex'] and first['active'] == int(a['activePointer'],16)
    assert first['phase']==1 and first['inhibit']==first['fault']==first['wait']==0
    assert (first['pending'],first['lead']) == checkpoints[start][:2]
    assert first['scale'] == max(v for v in changes if v[0]<=start)[1] > 1024
    assert a['profile']['flags']&96 == (32 if same else 96)
    assert a['count']==40 and a['profile']['remaining']==1
    assert [(r['start'],r['end']) for r in records] == [
        (i['start'],i['end']) for i in b['irqs'] if i['vector']==17 and i['start']<b['clear'][0]]
    assert records[0]['timerCommit']['priorTop']==original['timerCommit']['priorTop']
    for prev,nxt in zip(records,records[1:]):
        assert prev['after']==nxt['before']
        assert prev['timerCommit']['finalTop']==nxt['timerCommit']['priorTop']
    slot = c['slots'][g][-1]
    epoch = original['timerCommit']['compareEpoch']
    energy, entry = slot['clock']['ticks'], slot['entryRate']
    period, reserve = slot['period'], slot['exitEnergy']
    maximum = slot['profile']['maximumRate']
    horizon = slot['clock']['steps']
    assert slot['intervalScale'] > 1024 and 0 < energy < maximum**2
    drop = 2*228570
    count = 1+(energy+drop-1)//drop
    assert len(b['edges'])==2*count and 1<count<=8
    periods, rates = [], []
    left, depth, index = 1, 40, first['read']
    rest = j = 0
    for k in range(count):
        while rest:
            wait = records[j]
            assert wait['before']==wait['after']
            epoch,rest=timer(wait,layout,epoch,None,None,rest)
            j+=1
        r = records[j]
        j+=1
        a, z = r['before'], r['after']
        assert r['consumedSlots']==1 and r['consumedGeneration']==a['generation']==g
        assert a['count']==depth and a['readIndex']==index
        ref=parent[g,left]['before']
        assert a['profile']==ref['profile'] and a['activePointer']==ref['activePointer']
        assert a['profile']['maximumRate']==maximum and a['profile']['acceleration']==drop//2
        assert a['queuedExitEnergy']==reserve and a['queuedRate']==entry
        assert a['clock']==dict(ticks=energy,steps=horizon,peak=isqrt(energy),epochs=0)
        assert a['stepIntervalTicks']==r['consumedPeriod']==period
        up, down = b['edges'][2*k:2*k+2]
        assert [x['value'] for x in (up,down)]==[1,0]
        assert all(x['axis']=='X' and x['generation']==g and x['sign']==1 for x in (up,down))
        assert up['cycle']+31<=down['cycle']<r['end']
        if k:
            assert up['cycle']-b['edges'][2*k-2]['cycle']>=period
        entry=isqrt(energy)
        periods.append(period)
        rates.append(entry)
        left-=1
        if not left:
            assert k==0
            depth-=int(not same)
            index=(index+int(not same))%40
            retired,=r['retirements']
            assert retired['generation']==g and retired.get('sharedSlotRetained',False)==same
            g, left, reserve = g+1, 8, 0
        else:
            assert not r['retirements']
        assert z['count']==depth and z['readIndex']==index
        assert z['generation']==g and z['profile']==parent[g,left]['before']['profile']
        assert z['queuedRate']==entry and z['queuedExitEnergy']==0
        assert z['activePointer']==parent[g,left]['before']['activePointer']
        pubs = r['timerCommit']['periodPublications']
        if not energy:
            assert k==count-1 and z['clock']['epochs']==2 and not pubs
            assert z['clock']['ticks']==z['clock']['peak']==0
            epoch,rest=timer(r,layout,epoch,None,up['cycle'])
            break
        end = max(0,energy-drop)
        assert end <= drop*(left-1)
        denom=entry+isqrt(end)
        period=(32000000+denom-1)//denom
        assert z['clock']==dict(ticks=end,steps=horizon,peak=isqrt(end),epochs=0)
        assert z['stepIntervalTicks']==period
        pub,=pubs
        assert pub['generation']==g and pub['period']==period and pub['clockTicks']==end
        assert [v['pc'] for v in pub['stores']]==layout['observerBinding']['periodStorePcs']
        assert int.from_bytes(bytes(v['value'] for v in pub['stores']),'little')==period
        epoch,rest=timer(r,layout,epoch,period,up['cycle'])
        energy=end
    assert not rest and rates[-1]==0 and all(rates[:-1])
    for r in records[j:]:
        epoch,rest=timer(r,layout,epoch,None,None)
        assert not rest and r['before']==r['after'] and r['after']['queuedRate']==0
    e,_=electrical(dict(b,finalLead=0,finalPending=0),records,b['irqs'],advance,interval,
                   initial=checkpoints[start])
    assert e['base']==count//2 and e['net']==e['base']-first['lead']+first['pending']
    cleanup = idle_and_discard(b,layout,records[j-1]['end'],depth)
    last_x=b['edges'][-1]['cycle']
    last_e=b['pulses'][-1]['fall']
    assert start < min(last_x,last_e) <= max(last_x,last_e) < cleanup['drainCycle']
    return dict(generation=original['before']['generation'], start=start, scale=first['scale'],
                steps=count, rates=rates, periods=periods, waits=j-count, e=e,
                lastXCycles=last_x-start, lastECycles=last_e-start, **cleanup)


def check(row,root,layout):
    ring=verify(row)
    checks=negative_controls(row)
    c=contract(row,root,layout)
    changes=regulation(row,layout)
    apply_flow(row,c,changes)
    energy=_verify_slot_boundaries(row,c)
    ticks=_verify_slot_timer_commits(row,c,layout)
    records=row['newGenerationEnergyBoundaries']['records']
    parent={(r['before']['generation'],r['before']['profile']['remaining']):r for r in records if r['consumedSlots']}
    assert len(parent)==1024
    advance=bool(row['inputs']['advanceMs'])
    interval=40 if row['board']=='RF2000v2' else 36
    e,balances=electrical(row['extrusion'],records,row['irqSpans'],advance,interval)
    assert e['base']==e['net']==512 and e['finalLead']==e['finalPending']==0
    full={g for (g,k),r in parent.items() if r['before']['count']==40}
    halves=[dict(linesAtFullDepth=sorted(full.intersection(x[i] for x in c['sharedSlotJoins']))) for i in [0,1]]
    first,second=phase_depth(row,parent,halves)
    assert e['maxPending']==row['extrusion']['maximumObservedPending']
    assert bool(e['negative'])==bool(e['maxLead'])==advance
    assert first and second and len(c['sharedSlotJoins'])==ring['sharedHandoffs']
    assert len(c['sharedSlotJoins'])+ring['physicalPublications']==128
    assert ticks['logicalArmsChecked']==1024
    assert verify(row)==ring
    checks += energy_controls(row,c,layout)

    stops=row['xeBranches']['stops']
    assert set(stops)=={'first','second'}
    trials={}
    def stop(name):
        same=name=='first'
        ids=first if same else second
        g=next(g for g in ids if g>=35 and parent[g,1]['before']['count']==40)
        b=stops[name]
        ref=b['initial']
        t=parent[g,1]['start']
        p=row['actualPlanner']
        assert ref['published']==sum(v['cycle']<t for v in p['publications'])
        assert ref['retired']==sum(v['cycle']<t for v in p['retirements'])
        assert ref['edges']==sum(v['cycle']<t for v in p['physicalXYZEdges'])
        previous=p['physicalXYZEdges'][ref['edges']-2:ref['edges']]
        up,down=previous
        assert [up['value'],down['value']]==[1,0] and up['axis']==down['axis']=='X'
        assert b['edges'][0]['cycle']-down['cycle']>=31
        assert b['edges'][0]['cycle']-up['cycle']>=c['slots'][g][-1]['period']
        assert ref['pulses']==sum(v['cycle']<t for v in row['extrusion']['pulses'])
        return brake(b,same,g,parent,c,balances,advance,interval,layout,changes)
    for name in stops:
        trials[name]=stop(name)

    def reject(label,obj,key,value,consumer):
        old=obj[key]
        assert value!=old
        obj[key]=value
        try:
            try:consumer()
            except (AssertionError,ValueError,KeyError):checks.append(label)
            else:raise RuntimeError('accepted invalid trace: '+label)
        finally:obj[key]=old
    trace=row['xeBranches']['schedule']
    scale=next(v for v in trace if v[1]==21)
    wire=next(v for v in row['actualPeripherals']['actualTwi']['transactions']
              if v['received'] and v['received'][0]['resultId']==3)
    def gauge():
        regulation(row,layout)
    reject('wrong sensor byte',wire['received'][0],'value',0,gauge)
    reject('scale byte',scale,2,scale[2]^1,gauge)
    reject('unprotected scale',scale,4,1,gauge)
    reject('foreign scale owner',scale,3,0,gauge)
    reject('late low byte',scale,0,scale[0]+1,gauge)
    for name,b in stops.items():
        def trial():
            stop(name)
        r=b['records'][0]
        reject(name+' false depth',b['initial'],'count',39,trial)
        reject(name+' wrong half',r['after'],'count',r['after']['count']-1,trial)
        reject(name+' braking energy',r['after']['clock'],'ticks',42,trial)
        reject(name+' early discard',b['drain'],0,b['start'],trial)
        reject(name+' stale wait',b['stores'][-1],3,1,trial)
        reject(name+' residual E',b['final'],'pending',1,trial)
        reject(name+' late X',b['final'],'edges',b['final']['edges']+2,trial)
        reject(name+' late E',b['final'],'pulses',b['final']['pulses']+1,trial)
        reject(name+' new publication',b['final'],'published',b['initial']['published']+1,trial)
        reject(name+' unpaid suffix',b,'blocked',b['blocked'][:-1],trial)
        reject(name+' late execution',b,'dispatched',b['admitted']+1,trial)
        reject(name+' stale host frame',b,'remaining',[0,0,1],trial)
        assert stop(name)==trials[name]

    # A full-depth step with an inherited reduction and a foreground
    # scale publication at full depth are different observations.
    marks=[]
    events=row['actualPlanner']['countEvents']
    starts=[r['start'] for r in records]
    stamps=[v['cycle'] for v in events]
    assert stamps==sorted(stamps)
    for t,q in changes[1:]:
        index=bisect_right(starts,t)
        if index>=len(records):
            continue
        assert index and records[index-1]['end']<t<starts[index]
        z=records[index]['before']
        g=z['generation']
        live=events[bisect_right(stamps,t)-1]['count']
        flags=z['profile']['flags']&96
        half={0:0,32:1,96:2}[flags]
        if half:
            assert any(join[half-1]==g for join in c['sharedSlotJoins'])
        marks.append(dict(cycle=t,scale=q,generation=g,half=half,
                          remaining=z['profile']['remaining'],depth=live))
    assert any(v['half']==2 and v['depth']==40 for v in marks)
    armed=[a for g in c['generations'] for a in c['slots'][g]]
    reduced=[v for v in armed if v['intervalScale']]
    assert reduced and len(reduced)<1024
    apex=max(q for _,q in changes)
    # Use a settled cruise here. Speeds from the final stop would distort
    # the reduction achieved by the sensor.
    maximum=max(v['profile']['maximumRate'] for v in armed)
    feed=row['inputs'].get('feedMmPerSecond',10)
    assert row['initialPlanner']['flowFeed']==feed
    assert maximum=={10:1523,5:761}[feed]
    pmin=maximum*1024//apex
    assert 0<pmin<maximum and any(v['intervalScale']==apex and
        v['entryRate']==v['clock']['peak']==pmin for v in reduced)
    assert sum(1 for v in marks if v['scale']==apex)==1
    assert regulation(row,layout)==changes
    print(row['board'],row['case'],'full',first,second,'changes',len(changes)-1,
          'max',apex,'min',pmin,'rejected',len(checks),flush=True)
    ring['flow']=dict(changes=changes,maximumScale=apex,slowCruise=pmin,marks=marks,
                      first=first,second=second,reduced=len(reduced),e=e,stops=trials)
    return dict(board=row['board'], case=row['case'], inputBytes=row['inputBytes'],
                inputFrameSha256=row['inputFrameSha256'],
                bytesPerSecondThroughLastAck=row['actualCreditPacedBytesPerSecondThroughLastAck'],
                emptyCompletionStore=row['actualTx'].get('emptyCompletionStore'),
                verification=ring, negativeControls=checks,
                numerical=dict(contract=c,energy=energy,timer=ticks))
