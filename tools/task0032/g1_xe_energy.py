"""Offline edge, reduction and controlled-braking checks for the fixed XE stream.

Use only after checking the parent ring, admission, energy and Timer1 trace.
The fork witnesses are alternatives to the parent suffix, never extra G1s.
"""
from bisect import bisect_right
from math import isqrt


def electrical(data, records, irqs, advance, interval, *, initial=(0,0,0,None,None,None), signed_e=None, lines=None):
    """Rebuild pending, lead and signed motor position in actual event order.

    A nominal E request belongs to a logical half. A physical E edge belongs
    to COMPA and may settle a previous request or a pressure reversal.
    """
    pending, lead, direction, setup, last, low = initial
    vectors = {i['start']:i['end'] for i in irqs if i['vector']==17}
    assert list(vectors)==[v['start'] for v in data['timer1']]
    services = [(i['start'],i['end']) for i in irqs if i['vector']==21]
    assert services==[(v['start'],v['end']) for v in data['timer0']]
    assert all(a[1]<=b[0] for a,b in zip(services,services[1:]))
    active = {r['start']:r for r in records}
    assert active.keys() <= vectors.keys()
    events, pulses, alignments = [], [], []
    for v in data['timer1']:
        t = v['start']
        r = active.get(t)
        events.extend([(t,'open',v),(vectors[t],'close',v)])
        if v['setters']:
            assert advance and len(v['setters'])==1 and t<v['setterCycle']<vectors[t]
            events.append((v['setterCycle'],'setter',v['setters'][0]))
        else:
            assert v['setterCycle'] is None and (not advance or not r or not r['consumedSlots'])
    for v in data['timer0']:
        # No Timer1 publication can execute inside this non-nesting vector.
        events.append((v['start'],'service',v))
    adds = data['publications']
    assert all(a['cycle']<b['cycle'] for a,b in zip(adds,adds[1:]))
    events += [(v['cycle'],'add',v) for v in adds]
    base = forward = reverse = 0
    peak = abs(pending)
    max_lead = lead
    opened = None
    checkpoints = {}
    widths, gaps = [], []
    # STS completion can coincide with entry of a nested vector.
    for t,kind,v in sorted(events,key=lambda e:(e[0], e[1])):
        if kind=='open':
            assert opened is None and v['pendingBefore']==pending
            opened = v
            checkpoints[t] = pending,lead,direction,setup,last,low
            r = active.get(t)
            need = 0
            if r and r['consumedSlots']:
                # Difference of consecutive rounded-up cumulative
                # requests. The executor resets E phase on each line.
                g=r['before']['generation']
                n=signed_e[g-1] if signed_e is not None else 4
                size=8
                if lines is not None:
                    assert signed_e is not None and r['consumedSlots']==1 and 1<=g<=len(lines)
                    size=lines[g-1]['remaining']
                k=size+1-r['before']['profile']['remaining']
                assert 1<=k<=size
                need=(((k*abs(n)+size-1)//size)-(((k-1)*abs(n)+size-1)//size))*(1 if n>=0 else -1)
            change = 0
            setter_seen = False
        elif kind=='setter':
            assert opened and not need and not setter_seen and v[:2]==[lead,pending]
            setter_seen = True
            after = r['after'] if r else None
            rate = after['queuedRate'] if after and after['generation'] is not None else 0
            gain=655
            if signed_e is not None and rate:
                i=after['generation']-1
                gain=lines[i]['leadGain'] if lines is not None else max(signed_e[i],0)*4096//25
            floor, fraction = divmod(gain*rate,65536)
            want = floor + int(fraction!=0 and floor<lead and pending<=0)
            assert v[2]==want
            change,lead = want-lead,want
            max_lead = max(max_lead,lead)
        elif kind=='add':
            assert opened and t<vectors[opened['start']]
            if v['kind']=='base':
                assert need==v['delta'] and abs(need)==1 and not setter_seen
                base+=need
                need=0
            else:
                assert v['kind']=='lead' and setter_seen and change==v['delta']!=0
                change=0
            pending+=v['delta']
        elif kind=='close':
            assert opened is v and not need and not change
            assert v['pendingAfter']==pending and v['leadAfter']==lead
            opened=None
        else:
            assert kind=='service' and (v['pending'],v['lead'],v['direction'])==(pending,lead,direction)
            if v['alignment']:
                direction,setup = v['alignment'],v['directionWrite']
                assert direction in (-1,1) and direction*pending>0 and t<setup<v['end']
                assert v['rise'] is None
                alignments.append(dict(cycle=setup,direction=direction))
            else:
                assert v['directionWrite'] is None
            if v['rise'] is None:
                assert v['fall'] is None and not v['stores']
            else:
                up,down = v['rise'],v['fall']
                assert direction*pending>0 and t<up<down<v['end']
                stamp,delta = v['stores'][0]
                assert len(v['stores'])==1 and t<stamp<v['end'] and delta==-direction
                assert down-up>=31 and setup is not None and up-setup>=40*64
                if last is not None:
                    assert up-low>=31 and up-last>=interval*64
                    gaps.append(up-last)
                last,low = up,down
                widths.append(down-up)
                pending+=delta
                forward+=int(direction==1)
                reverse+=int(direction==-1)
                pulses.append(dict(cycle=up,fall=down,sign=direction))
        peak=max(peak,abs(pending))
    assert opened is None and data['alignments']==alignments and data['pulses']==pulses
    assert (pending,lead)==(data['finalPending'],data['finalLead'])
    assert pending==initial[0]+base+lead-initial[1]-forward+reverse
    return dict(base=base,positive=forward,negative=reverse,net=forward-reverse,
                services=len(services),maxPending=peak,maxLead=max_lead,
                minimumHigh=min(widths),minimumRiseGap=min(gaps,default=None),
                finalPending=pending,finalLead=lead),checkpoints


def timer(record, layout, epoch, delay, x, rest=0):
    """Check TCNT1 samples, the return, guard, split waits and OCR1A bytes."""
    raw = record['timerCommit']
    assert raw['binding']==layout['observerBinding']
    assert raw['compareEpoch']==epoch and raw['stepperWaitBefore']==rest
    reads = raw['reads']
    for op,events in (('read',reads),('write',raw['writes'])):
        assert all(a['cycle']<b['cycle'] for a,b in zip(events,events[1:]))
        for event in events:
            site=layout['accesses'][event['pc']]
            assert site['operation']==op and site['address']==event['address']
            assert event['cycle']==record['start']+event['relativeCycle']
            assert record['start']<event['instructionStartCycle']<event['cycle']<record['end']
            assert event['cycle']-event['instructionStartCycle']==(2 if op=='write' else 1)
    assert [r['address'] for r in reads]==[54]+[132,133]*(1+int(x is not None))+[54,54]
    assert all(not e['value']&2 for e in reads if e['address']==54)
    for ix in range(1,len(reads)-2,2):
        lo,hi = reads[ix:ix+2]
        pair = layout['counterPairs'][lo['pc']]
        assert pair['role']==('guard' if ix==len(reads)-4 else 'queue-anchor')
        assert pair['highPc']==hi['pc'] and hi['cycle']==lo['cycle']+2
        assert lo['cycle']==epoch+lo['value']+256*hi['value']
    guard=reads[-4]
    assert record['start']<guard['cycle']<record['end']
    other = raw['calls']
    if x is None:
        assert not raw['periodPublications'] and record['consumedSlots']==0
        nominal = rest-1 if rest else 3000
    else:
        assert not rest and record['start']<x<reads[1]['cycle']<guard['cycle']
        nominal = 1000 if delay is None else reads[1]['cycle']-epoch+delay
        queue,*other = other
        assert queue['symbol']=='StepExecutor::performQueueMove()'
        assert int.from_bytes(bytes.fromhex(queue['returnAbiHex']),'little')==queue['returnValue']==nominal
    assert [a['returnValue'] for a in other]==([0] if nominal>=3000 or rest else [])
    assert all(a['symbol']=='StepExecutor::correctionDeadline()' for a in other)
    requested = 32768 if nominal>=65280 else nominal
    extra = 128 if nominal>=3000 or rest else 160
    assert layout['guardCommits'][guard['pc']]['offset']==extra
    top = max(requested,guard['cycle']-epoch+extra)
    assert raw['stepperWaitAfter']==max(0,nominal-top)
    writes = raw['writes']
    assert [w['address'] for w in writes]==[111,137,136,137,136,111]
    assert not writes[0]['value']&2 and writes[-1]['value']==writes[0]['value']|2
    assert [w['value'] for w in writes[1:5]]==[*divmod(61000,256),*divmod(top,256)]
    assert raw['finalTop']==top and raw['nextCompareEpoch']==epoch+top+1>record['end']
    if delay is not None or rest:
        assert raw['nextCompareEpoch']+raw['stepperWaitAfter']==epoch+nominal+1
    return raw['nextCompareEpoch'],raw['stepperWaitAfter']


def branch(name, b, parent, checkpoints, advance, interval, layout):
    stop = name!='reduce'
    g = 101 if name=='stop-second' else 100
    left = 2 if stop else 7
    original = parent[(g,left)]
    start = original['start']
    records = b['records']
    assert records[0]['before']==original['before'] and records[0]['start']==start
    assert [(r['start'],r['end']) for r in records]==[
        (i['start'],i['end']) for i in b['irqs'] if i['vector']==17]
    assert all(prev['after']==nxt['before'] for prev,nxt in zip(records,records[1:]))
    assert records[-1]['end']<=b['end']
    assert records[0]['timerCommit']['priorTop']==original['timerCommit']['priorTop']
    assert all(prev['timerCommit']['finalTop']==nxt['timerCommit']['priorTop']
               for prev,nxt in zip(records,records[1:]))
    if stop:
        assert b['events']==[dict(symbol='Printer::printJob',width=1,offset=0,old=1,value=7,start=start)]
        assert b['phase']==9 and type(b['drainPc']) is int
    else:
        def change(t,old,value):
            return dict(symbol='Printer::digitCompensation',width=2,offset=21,old=old,value=value,start=t)
        assert b['events']==[change(start,0,2048),change(records[9]['start'],2048,0)]
        assert b['phase']==1 and b['drainPc'] is None
    # From a verified steady arm, continue across the actual repeat or
    # physical boundary. These three injections never approach a low nominal
    # cap. The pressure lead must use the completed root, not the next one.
    ceiling,drop = 1523**2,2*228570
    epoch = original['timerCommit']['compareEpoch']
    energy,period,entry,reserve = ceiling,(16000000+1522)//1523,1523,ceiling
    edges = b['edges']
    count = 7 if stop else 16
    assert len(edges)==count*2 and len(records)>=count
    rates,periods = [],[]
    j=rest=0
    for k in range(count):
        while rest:
            wait=records[j]
            assert wait['before']==wait['after']==records[j-1]['after']
            epoch,rest=timer(wait,layout,epoch,None,None,rest)
            j+=1
        r=records[j]
        j+=1
        a,z = r['before'],r['after']
        assert r['consumedSlots']==1 and r['consumedGeneration']==a['generation']==g
        assert a['profile']['remaining']==left and a['profile']['maximumRate']==1523
        assert a['profile']['acceleration']==228570 and a['queuedExitEnergy']==reserve
        assert a['clock']==dict(ticks=energy,steps=6,peak=isqrt(energy),epochs=0)
        assert a['queuedRate']==entry and a['stepIntervalTicks']==r['consumedPeriod']==period
        ref=parent[g,left]['before']
        assert a['profile']==ref['profile']
        assert a['activePointer']==ref['activePointer']
        assert a['readIndex']==ref['readIndex'] and a['count']==ref['count']
        up,down=edges[2*k:2*k+2]
        assert [x['value'] for x in (up,down)]==[1,0]
        assert all(x['axis']=='X' and x['generation']==g and x['sign']==1 for x in (up,down))
        assert up['cycle']+31<=down['cycle']<r['end']
        if k:
            assert up['cycle']-edges[2*k-2]['cycle']>=period
        entry=isqrt(energy)
        rates.append(entry)
        periods.append(period)
        left-=1
        transfer=not left
        if transfer:
            same=g==100
            assert (z['activePointer']==a['activePointer'])==same
            assert z['count']==a['count']-int(not same)
            assert z['readIndex']==a['readIndex']+int(not same)
            retired,=r['retirements']
            assert retired['generation']==g and retired.get('sharedSlotRetained',False)==same
            assert a['profile']['flags']&96==(32 if same else 96)
            g,left=g+1,8
            reserve=0 if stop else ceiling
        else:
            assert not r['retirements'] and a['count']==z['count']
            assert a['readIndex']==z['readIndex'] and a['activePointer']==z['activePointer']
        assert z['generation']==g and z['profile']['remaining']==left and z['queuedRate']==entry
        assert z['queuedExitEnergy']==reserve
        assert z['profile']==parent[g,left]['before']['profile']
        publications = r['timerCommit']['periodPublications']
        if not energy:
            assert stop and k==count-1 and z['clock']['epochs']==2 and not publications
            assert z['clock']['ticks']==z['clock']['peak']==0
            epoch,rest=timer(r,layout,epoch,None,up['cycle'])
            break
        target=0 if stop else (761 if k<9 else 1523)
        limit=min(ceiling,reserve+drop*(left-1))
        end=min(limit,energy+drop,max(0,energy-drop,target**2))
        assert abs(end-energy)<=drop
        denom=entry+isqrt(end)
        period=(32000000+denom-1)//denom
        assert z['clock']==dict(ticks=end,steps=6,peak=isqrt(end),epochs=0)
        assert z['stepIntervalTicks']==period
        reuse=not transfer and left>6 and a['queuedRate']==entry==target and energy==target**2
        assert len(publications)==int(not reuse)
        if publications:
            pub,=publications
            assert pub['generation']==g and pub['period']==period and pub['clockTicks']==end
            assert [v['pc'] for v in pub['stores']]==layout['observerBinding']['periodStorePcs']
            assert int.from_bytes(bytes(v['value'] for v in pub['stores']),'little')==period
        epoch,rest=timer(r,layout,epoch,period,up['cycle'])
        energy=end
    if stop:
        assert rates[-1]==0 and all(rates[:-1]) and b['end']>=records[-1]['end'] and j==11 and not rest
        assert b['finalLead']==b['finalPending']==0
        for r in records[j:]:
            epoch,rest=timer(r,layout,epoch,None,None)
            assert not rest
            assert not r['consumedSlots'] and not r['timerCommit']['periodPublications']
            assert r['after']['queuedRate']==0 and r['after']['profile']['remaining']==left
    else:
        assert len(records)==count and min(rates)==761 and rates[-1]==1523
    e,_=electrical(b,records,b['irqs'],advance,interval,initial=checkpoints[start])
    return dict(rates=rates,periods=periods,e=e,firstCycle=start,lastCycle=b['end'],
                steps=count,waits=j-count,finalGeneration=g,remaining=left,drainPc=b['drainPc'])


def phase_depth(row, parent, halves):
    """Count live physical slots at the step boundaries using their lifetimes."""
    # The other check reconstructs the queue by read/write indices and
    # classifies halves from the energy contract. Here, use only adjacent
    # physical slots in command order, their publication and retirement.
    planner = row['actualPlanner']
    pubs = planner['publications']
    retired = {v['generation']:v['cycle'] for v in planner['retirements']}
    assert [v['generation'] for v in pubs] == list(range(1,129))
    assert set(retired) == set(range(1,129)) | {-3,-2,-1}
    lives = [(0,retired[g]) for g in (-3,-2,-1)]
    pairs = [set(),set()]
    for i, pub in enumerate(pubs):
        g = pub['generation']
        if i and pubs[i-1]['slot'] == pub['slot']:
            continue
        paired = i+1 < len(pubs) and pubs[i+1]['slot'] == pub['slot']
        if paired:
            assert i+2 == len(pubs) or pubs[i+2]['slot'] != pub['slot']
            pairs[0].add(g)
            pairs[1].add(g+1)
        end = retired[g+int(paired)]
        assert pub['cycle'] < end
        lives.append((pub['cycle'],end))
    # The 5 mm/s series can pair two more of the early lines before
    # their activation. Keep the 10 mm/s census independently fixed.
    expected = 60 if row['case'] in ('xe-eight-128-flow5-on','xe-eight-128-flow5-off') else 59
    assert len(lives)==3+128-expected and len(pairs[0])==len(pairs[1])==expected
    full = set()
    for (g,_),r in parent.items():
        t = r['start']
        active = sum(lo <= t < hi for lo,hi in lives)
        assert 1 <= active <= 40 and active == r['before']['count']
        if active == 40:
            full.add(g)
    for ids,half in zip(pairs,halves,strict=True):
        assert sorted(ids & full) == half['linesAtFullDepth']
    return [sorted(ids & full) for ids in pairs]


def verify(row, proof, layout):
    data = row['extrusion']
    records = row['newGenerationEnergyBoundaries']['records']
    advance = row['inputs']['advanceMs']==20.
    interval = 40 if row['board']=='RF2000v2' else 36
    e,checkpoints = electrical(data,records,row['irqSpans'],advance,interval)
    assert e['base']==e['net']==512 and e['maxPending']==data['maximumObservedPending']
    assert bool(e['negative'])==bool(e['maxLead'])==advance
    assert (e['positive'],e['negative'])==((525,13) if advance else (512,0))
    assert e['finalLead']==e['finalPending']==0
    assert (100,101) in proof['sharedSlotJoins'] and (101,102) in proof['shortGridJoins']
    parent = {(r['before']['generation'],r['before']['profile']['remaining']):r
              for r in records if r['consumedSlots']}
    assert len(parent)==1024
    cuts = row['xeBranches']
    assert set(cuts)=={'reduce','stop-first','stop-second'}
    checks = {name:branch(name,b,parent,checkpoints,advance,interval,layout)
              for name,b in cuts.items()}
    for name in ('stop-first','stop-second'):
        assert checks[name]['drainPc']==layout['printStopDrainPc']
        stop=checks[name]['e']
        assert stop['base']==4 and stop['net']==(-11 if advance else 4)
    reduced=checks['reduce']['e']
    assert reduced['base']==reduced['net']==8 and reduced['finalPending']==0
    assert reduced['finalLead']==(15 if advance else 0)
    # Count the edges inside each active time window separately from the
    # four base requests. Pressure and debt can outlive a logical line.
    stamps = [v['cycle'] for v in data['pulses']]
    states = {s['generation']:s for s in row['actualPlanner']['generations']}
    # The independent ring reconstruction already matched every count event.
    # Record actual full-depth execution, distinct from publication at depth 40.
    counts = row['actualPlanner']['countEvents']
    times = [c['cycle'] for c in counts]
    full = set()
    for (g,left),r in parent.items():
        actual = counts[bisect_right(times,r['start'])-1]['count']
        assert r['before']['count']==actual
        if actual==40:
            full.add(g)
    assert states[100]['slot']==states[101]['slot']==17 and states[102]['slot']==18
    assert parent[100,7]['before']['count']==parent[101,2]['before']['count']==15
    pubs = [p for p in row['actualPlanner']['publications'] if p['countAfter']==40]
    assert pubs[0]['generation']==68 and 100 in {p['generation'] for p in pubs}
    halves = []
    for side in (0,1):
        ids=[pair[side] for pair in proof['sharedSlotJoins']]
        edges=[]
        for g in ids:
            state=states[g]
            lo=bisect_right(stamps,state['activationCycle'])
            hi=bisect_right(stamps,state['retirementCycle'])
            edges.extend(data['pulses'][lo:hi])
        halves.append(dict(lines=len(ids),linesAtFullDepth=sorted(full.intersection(ids)),
                           x=8*len(ids),base=4*len(ids),
                           rises=len(edges),net=sum(p['sign'] for p in edges)))
    if row['case'] in ('xe-eight-128-on', 'xe-eight-128-off'):
        assert len(halves[1]['linesAtFullDepth'])==21
    else:
        # A different admission phase can move a single line and re-pair
        # several neighbours. Require every first and second half by ID.
        second_1 = [9, 11, 13, 16, 18, 20, 22, 24, 29, 31, 33, 35, 37, 39, 41, 43, 45, 47, 49, 51]
        second_2 = [9, 11, 13, 16, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41, 43, 45, 47, 49, 51]
        expected = {
            ('RF1000', 'xe-eight-128-80000-on'): ([19], second_1),
            ('RF2000-X44', 'xe-eight-128-64000-off'): ([44], second_2),
            ('RF2000', 'xe-eight-128-128000-off'): ([50], second_2),
        }[row['board'], row['case']]
        assert tuple(phase_depth(row, parent, halves)) == expected
    return dict(continuous=e,activeHalfWindows=halves,branches=checks,
                fullPublications=len(pubs),linesAtFullDepth=sorted(full))


def controls(row, proof, layout):
    """Single-field corruptions. Recheck the complete restored E ledger."""
    baseline=verify(row,proof,layout)
    rejected=[]
    def reject(name,obj,key,value):
        original=obj[key]
        assert original!=value
        obj[key]=value
        try:
            try:
                verify(row,proof,layout)
            except (AssertionError,KeyError,ValueError):
                rejected.append(name)
            else:
                raise RuntimeError('invalid XE trace accepted: '+name)
        finally:
            obj[key]=original
    e=row['extrusion']
    for g in (100,101):
        t=next(r for r in row['newGenerationEnergyBoundaries']['records']
               if r['consumedGeneration']==g and r['consumedSlots'])
        base,=[v for v in e['publications'] if v['kind']=='base' and t['start']<v['cycle']<t['end']]
        reject('misplaced base '+str(g),base,'cycle',t['end']+1)
        pulse=next(v for v in e['pulses'] if v['cycle']>t['start'])
        reject('wrong E direction '+str(g),pulse,'sign',-pulse['sign'])
        service=next(v for v in e['timer0'] if v['rise']==pulse['cycle'])
        reject('short E high '+str(g),service,'fall',pulse['cycle']+30)
    reject('lost E service',e,'timer0',e['timer0'][1:])
    reject('residual pending',e,'finalPending',1)
    if row['inputs']['advanceMs']:
        setter=next(v['setters'][0] for v in e['timer1'] if v['setters'] and v['setters'][0][2])
        reject('wrong locked lead',setter,2,setter[2]+1)
    else:
        reject('lead while disabled',e['timer1'][0],'leadAfter',1)
    cuts=row['xeBranches']
    reject('wrong reduction',cuts['reduce']['events'][0],'value',1024)
    reject('stale reduced period',cuts['reduce']['records'][7]['after'],'stepIntervalTicks',10506)
    for name in ('stop-first','stop-second'):
        b=cuts[name]
        reject('skipped armed step '+name,b['records'][0],'consumedSlots',0)
        reject('broken split wait '+name,b['records'][6]['timerCommit'],'stepperWaitAfter',0)
        reject('early drain '+name,b,'end',b['events'][0]['start'])
        reject('residual lead '+name,b,'finalLead',1)
    assert verify(row,proof,layout)==baseline and len(rejected)==19
    return baseline,rejected
