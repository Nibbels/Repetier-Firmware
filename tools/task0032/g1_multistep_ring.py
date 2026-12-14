#!/usr/bin/env python3
"""Independent physical-ring census for a declared 128 x eight-step G1 trace.

This scope checks distinct logical lifetimes, reuse, shared retirement and
physical edge ownership. The slow prefix requires actual saturation.
Check all continuous energy/period transactions. The XE cases additionally
check bounded variants at the interval-scale and PrintJob boundaries.
FLOW uses regular pressure updates and forks only the PrintJob state.
No general admission, stop or deadline proof.
"""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import printline_layout as pl
from g1_manifest import G1Manifest
from g1_stream_linked import f32
from g1_period_scope import load_timer_image, digest, review_pacing_source
from g1_eight_step import CASES, FULL, XE, RATIOS, RATIO_E
import g1_shared_energy as energy
from g1_heterogeneous_scope import bind_declared_sources

CONSUMERS = ('g1_xe_energy.py','g1_eight_step.py','g1_shared_energy.py','advance_arrival.py','linked-fastroot98.py',
             'g1_period_scope.py','g1_heterogeneous_scope.py','printline_layout.py')
PRODUCERS = ('g1_stream_linked.py','g1_manifest.py','g1_queue_witness.py','grid_publication.py',
             'g1_helper_profile.py','g1_activity_witness.py','foreground_fixture.py','g1_energy_witness.py')


def verify(row):
    assert row['case'] in CASES and row['inputs']==CASES[row['case']]
    xe = row['case'] in XE
    mixed = row['case'] in RATIOS
    values = RATIO_E if mixed else [4 if xe else 0]*128
    full = row['case'] == FULL or xe
    assert row['preparedPrefixPeriodsExact'] is True
    assert row['initialPlanner']['preparedPrefixRates'] == dict(
        maximum=1000 if full else 5000, joins=[0,1000,1000,0],
        segmentSlots=[144]*3, acceleration=228570)
    assert row['board'] in ('RF1000','RF2000','RF2000v2','RF2000-X44')
    initial=row['initialPlanner']; scale=f32(152.38)
    assert initial['stepsPerMm'][:3]==[scale,scale,1280.]
    assert initial['prefixEndpointXYZ']==[1432,1000,1000]
    e_scale = 256 if row['board']=='RF2000v2' else 280
    advance = row['inputs'].get('advanceMs',0.)
    if xe:
        host=row['hostCredit']
        assert host['limit']==127 and host['peakReservedBytes']<=127
        assert host['minimumFrameStartPeriodCycles']==14400 and host['hostReceiveDelayCycles']==640
        assert host['commands'][0]['wireStart']==CASES[row['case']]['start'] and len(host['acknowledgements'])==128
        assert row['eOldEquality']=='cancel-old-match'
        assert initial['extrusionIntervalTicks']==(40 if row['board']=='RF2000v2' else 36)
        assert initial['stepsPerMm'][3]==e_scale
        assert initial['appendExtrusion']['advanceMilliseconds']==advance
        assert initial['appendExtrusion']['leadGainQ16']==(655 if advance else 0)
    def fields(g):
        result = dict(x=f32((1432+8*g)/scale))
        if xe:
            result['e']=f32(sum(values[:g])/e_scale)
        return result
    manifest=G1Manifest([dict(line=g,fields=fields(g)) for g in range(1,129)])
    wire=b''.join(manifest.frames)
    assert row['inputBytes']==len(wire) and row['inputFrameSha256']==hashlib.sha256(wire).hexdigest()
    p=row['actualPlanner'];order=[-3,-2,-1]+list(range(1,129))
    states={s['generation']:s for s in p['generations']}
    acts={a['generation']:a for a in p['activations']}
    ends={a['generation']:a for a in p['retirements']}
    pubs={a['generation']:a for a in p['publications']}
    assert list(states)==list(acts)==list(ends)==order
    assert len(states)==len(p['generations'])==len(acts)==len(p['activations'])==len(ends)==len(p['retirements'])
    assert list(pubs)==list(range(1,129)) and len(pubs)==len(p['publications'])
    assert [r['line'] for r in p['logicalCommits']]==list(pubs)
    for r in p['logicalCommits']:
        assert r['published'] is True and r['endpointXYZ']==[1432+8*r['line'],1000,1000]
    repeats={r['line']:r for r in p['repeatTransactions']}
    firsts={r['generation']:g for g,r in repeats.items()}
    assert len(repeats)==len(firsts)==len(p['repeatTransactions']) and repeats
    assert not set(repeats)&set(firsts)
    assert all(g==r['generation']+1 for g,r in repeats.items())
    assert all(g in pubs for g in repeats) and all(g in pubs for g in firsts)
    bases=set()
    for g in order:
        n=144 if g<0 else 8
        delta=[n,0,0,values[g-1] if g>0 else 0]
        s=states[g];a=acts[g];r=ends[g]
        assert a['slot']==r['slot']==s['slot'] and 0<=s['slot']<pl.QUEUE_CAPACITY
        assert s['publicationCycle']<s['activationCycle']==a['cycle']<s['retirementCycle']==r['cycle']
        assert s['consumed']==n and s['nominal']==delta and s['physicalXYZ']==[n,0,0]
        assert s['expected']['deltaSigned']==delta and s['expected']['primarySteps']==n
        for snap in (s['publication'],s['latest'],a):
            assert snap['primaryAxis']==0 and snap['deltaSigned']==delta and snap['remaining']==n
            assert snap['leadGain']==(max(delta[3],0)*4096//25 if advance else 0) and snap['slot']==s['slot']
            bases.add(int(snap['address'],16)-s['slot']*pl.SLOT_SIZE)
        assert r.get('sharedSlotRetained',False)==(g in firsts)
        if g>0:
            assert s['publicationCycle']==pubs[g]['cycle']
            assert all(pubs[g][k]==v for k,v in s['publication'].items())
        else:
            assert s['slot']==g+3 and s['publicationCycle']==0
    assert len(bases)==1
    # Reconstruct the physical queue without consulting recorded occupancy.
    # A repeat attaches a second logical owner; first completion only pops
    # that owner from the physical descriptor, not the descriptor itself.
    ring=deque([(0,deque([-3])),(1,deque([-2])),(2,deque([-1]))]);read=0;write=3
    occupied={0,1,2};seen={0,1,2};new_seen=set();reuse=0;new_reuse=0;wraps=0
    changes=[(v['cycle'],'publish',g) for g,v in pubs.items()]
    changes += [(v['cycle'],'activate',g) for g,v in acts.items()]
    changes += [(v['cycle'],'retire',g) for g,v in ends.items()]
    changes.sort();assert len({x[0] for x in changes})==len(changes)
    ledger=[dict(cycle=0,count=3,kind='declared-prefix')];active=None
    for t,kind,g in changes:
        slot=states[g]['slot'];count=len(ring)
        assert (read+count)%pl.QUEUE_CAPACITY==write and occupied=={(read+i)%pl.QUEUE_CAPACITY for i in range(count)}
        if kind=='publish':
            v=pubs[g];assert v['countBefore']==count and v['readIndex']==read
            if g in repeats:
                rec=repeats[g];prev=rec['generation']
                assert count>=3 and ring[-1][0]==slot and list(ring[-1][1])==[prev]
                assert rec['count']==count and rec['readIndex']==read and rec['writeIndex']==write
                assert rec['slot']==slot and rec['end']==t and v['repeatOf']==prev
                assert v['countAfter']==count and v['writeIndex']==write
                assert states[prev]['activationCycle']>t
                assert rec['before']['remaining']==rec['draft']['remaining']==rec['after']['remaining']==8
                ring[-1][1].append(g)
            else:
                assert slot==write and slot not in occupied and count<pl.QUEUE_CAPACITY
                assert 'repeatOf' not in v and v['countAfter']==count+1
                reuse+=slot in seen;new_reuse+=slot in new_seen;seen.add(slot);new_seen.add(slot)
                ring.append((slot,deque([g])));occupied.add(slot)
                write=(write+1)%pl.QUEUE_CAPACITY;wraps+=write==0
                assert v['writeIndex']==write
                ledger.append(dict(cycle=t,count=count+1,kind='publish'))
        elif kind=='activate':
            assert active is None and ring and ring[0][0]==slot and ring[0][1][0]==g
            active=g
        else:
            assert active==g and ring and ring[0][0]==slot and ring[0][1].popleft()==g
            active=None
            if g in firsts:
                assert list(ring[0][1])==[firsts[g]] and ends[g]['countAfter']==count
            else:
                assert not ring[0][1] and ends[g]['countAfter']==count-1
                ring.popleft();occupied.remove(slot);read=(read+1)%pl.QUEUE_CAPACITY
                ledger.append(dict(cycle=t,count=count-1,kind='retire'))
    assert not ring and not occupied and active is None and read==write
    assert ledger==p['countEvents'] and wraps>0 and new_reuse>0
    coverage=p['coverage'];peak=max(r['count'] for r in ledger)
    assert coverage['sawWrap'] is True and coverage['reusedSlots']==new_reuse and coverage['maximumCount']==peak
    assert coverage['sawFull'] is full and full == (peak == pl.QUEUE_CAPACITY)
    # Independent chronological edge/period ledger, including carry-in.
    edges=p['physicalXYZEdges'];periods=row['armedPrimaryPeriods']
    expected=[g for g in order for _ in range(144 if g<0 else 8)]
    assert [r['generation'] for r in periods]==expected
    assert len(edges)==2*len(expected)
    last=None;minimum=None;high=[]
    for i,g in enumerate(expected):
        up,down=edges[2*i:2*i+2];u,d=up['cycle'],down['cycle']
        assert (up['value'],down['value'])==(1,0)
        assert all(e['axis']=='X' and e['sign']==1 and e['generation']==g for e in (up,down))
        assert acts[g]['cycle']<u<d<ends[g]['cycle']
        high.append(d-u)
        assert d-u>=31
        assert type(periods[i]['period']) is int and periods[i]['period']>0
        if last is not None:
            assert u-last[1]>=31
            excess=u-last[0]-periods[i]['period'];assert excess>=0
            minimum=excess if minimum is None else min(minimum,excess)
        last=(u,d)
    assert p['signedNominalXYZ']==p['signedPhysicalXYZ']==[len(expected),0,0]
    assert p['nominalESteps']==row['extrusion']['nominalSteps']==row['extrusion']['signedPhysicalSteps']==sum(values)
    assert row['extrusion']['finalLead']==row['extrusion']['finalPending']==0
    return dict(logicalG1=len(pubs),sharedHandoffs=len(repeats),physicalPublications=len(pubs)-len(repeats),
                slotReusesIncludingPrefix=reuse,newSlotReuses=new_reuse,writeWraps=wraps,maximumCount=peak,
                physicalXSteps=len(expected),minimumXHigh=min(high),consumedPeriods=len(periods),minimumObservedGapExcess=minimum,
                gridTransactions=len(p['gridTransactions']),releaseProof=False)


def negative_controls(row):
    p=row['actualPlanner'];names=[]
    def change(name,obj,key,value):
        old=obj[key];obj[key]=value
        try:
            try:verify(row)
            except (AssertionError,ValueError,KeyError):names.append(name)
            else:raise RuntimeError('accepted invalid trace: '+name)
        finally:obj[key]=old
    repeat=p['repeatTransactions'][0];g=repeat['generation'];end=next(r for r in p['retirements'] if r['generation']==g)
    change('premature physical retirement',end,'sharedSlotRetained',False)
    change('wrong retained count',end,'countAfter',end['countAfter']-1)
    change('wrong repeat predecessor',repeat,'generation',g-1)
    change('wrong repeat write index',repeat,'writeIndex',(repeat['writeIndex']+1)%pl.QUEUE_CAPACITY)
    change('stale reused slot',p['publications'][-1],'slot',p['publications'][0]['slot'])
    change('false occupancy',p['countEvents'][10],'count',0)
    change('wrong pulse generation',p['physicalXYZEdges'][-1],'generation',-3)
    change('premature armed period',row['armedPrimaryPeriods'][-1],'period',1<<30)
    return names


def energy_controls(row, proof, layout):
    """Corrupt the first shared transfer and raw inputs independently."""
    from g1_energy_witness import _verify_slot_boundaries, _verify_slot_timer_commits
    a,b = proof['sharedSlotJoins'][0]
    records = row['newGenerationEnergyBoundaries']['records']
    event, = [e for e in records if e['before']['generation']==a and e['after']['generation']==b]
    assert event['consumedSlots']==1 and event['after']['profile']['remaining']==8
    tests = []
    def reject(name, obj, key, value, consumer):
        old = obj[key]
        assert value != old
        obj[key] = value
        try:
            try:
                consumer()
            except (AssertionError, KeyError, ValueError):
                tests.append(name)
            else:
                raise RuntimeError('accepted invalid trace: '+name)
        finally:
            obj[key] = old

    def boundary():
        _verify_slot_boundaries(row, proof)
    def timer():
        _verify_slot_timer_commits(row, proof, layout)
    after = event['after']
    reject('second length', after['profile'], 'remaining', 7, boundary)
    reject('wrong attained entry', after, 'queuedRate', after['queuedRate']+1, boundary)
    reject('exit reserve', after, 'queuedExitEnergy', after['queuedExitEnergy']^1, boundary)
    reject('next energy', after['clock'], 'ticks', after['clock']['ticks']^1, boundary)
    reject('wrong armed interval', after, 'stepIntervalTicks', after['stepIntervalTicks']+1, boundary)
    publication, = event['timerCommit']['periodPublications']
    reject('wrong publication owner', publication, 'generation', a, timer)
    reject('missing period write', event['timerCommit'], 'periodPublications', [], timer)
    reuse = next(e for e in records if e['before']['generation']==e['after']['generation']
                 and e['consumedSlots']==1 and not e['timerCommit']['periodPublications'])
    reject('fabricated cruise write', reuse['timerCommit'], 'periodPublications', [publication], timer)
    return tests


def verify_orders(rows):
    """The UART model may require both orderings of a coincident empty store."""
    assert len(rows) in (1, 2)
    reference = rows[0]
    for row in rows:
        assert row['releaseProof'] is False
        for key in ('board', 'case', 'inputs', 'inputBytes', 'inputFrameSha256'):
            assert row[key] == reference[key]
    if len(rows) == 1:
        tx = reference['actualTx']
        assert 'emptyCompletionStore' not in tx and tx['mmioEventTies'] == 'rejected'
        return
    orders = ('complete-before-store', 'store-before-complete')
    first = reference['actualTx']['emptyCompletionStore']
    for row, order in zip(rows, orders):
        tx = row['actualTx']
        event = tx['emptyCompletionStore']
        assert event == dict(first, order=order)
        k = event['completedFrameId']
        assert k >= 0
        frame = tx['completedFrames'][k]
        assert frame['id'] == k and frame['complete'] == event['cycle']
        assert tx['udrWrites'][k+1] == dict(id=k+1, accepted=event['cycle'], value=event['value'])


def check_execution(row, root, layout):
    from g1_eight_step import FLOW
    if row['case'] in RATIOS:
        from g1_ratios import check
        return check(row,root,layout)
    if row['case'] in FLOW:
        from g1_flow_reference import check
        return check(row,root,layout)
    result = verify(row)
    negatives = negative_controls(row)
    assert verify(row) == result
    verified = energy.verify(row, root, layout)
    proof = verified['contract']
    assert len(proof['sharedSlotJoins']) == result['sharedHandoffs']
    assert len(proof['joins']) == 127 and verified['timer']['logicalArmsChecked'] == 1024
    negatives += energy_controls(row, proof, layout)
    if row['case'] in XE:
        from g1_xe_energy import controls
        result['extrusion'], extra = controls(row,proof,layout)
        negatives += extra
    print(row['board'],row['case'],result['maximumCount'],result['sharedHandoffs'],
          'rejected',len(negatives),flush=True)
    return dict(board=row['board'], case=row['case'], inputBytes=row['inputBytes'],
                inputFrameSha256=row['inputFrameSha256'],
                bytesPerSecondThroughLastAck=row['actualCreditPacedBytesPerSecondThroughLastAck'],
                emptyCompletionStore=row['actualTx'].get('emptyCompletionStore'),
                verification=result, negativeControls=negatives, numerical=verified)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report',type=Path,required=True);ap.add_argument('--evidence',type=Path,required=True)
    ap.add_argument('--archive',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();args.output.unlink(missing_ok=True)
    root=Path(__file__).resolve().parents[2]
    doc=json.loads(args.report.read_text())
    verify_orders(doc['rows'])
    row = doc['rows'][0]
    assert doc['releaseProof'] is row['releaseProof'] is False
    ties = {
        ('b35d9670f62ee85cba0bc2ef5faef3aa59ed20bb','RF2000-X44',FULL):(316096,19,32),
        ('f1895773b9d61255afc4535dc4945d5165905d59','RF2000v2','xe-eight-128-off'):(10593024,752,56),
    }
    tie=ties.get((doc['testedMerge'],row['board'],row['case']))
    if tie:
        assert len(doc['rows'])==2
        event=row['actualTx']['emptyCompletionStore']
        assert (event['cycle'],event['completedFrameId'],event['value'])==tie
        second=doc['rows'][1]
        assert row['armedPrimaryPeriods']==second['armedPrimaryPeriods']
        if row['case']==FULL:
            for key in ('actualPlanner','newGenerationEnergyBoundaries','extrusion'):
                assert row[key]==second[key]
        else:
            # RF2000v2: the tied TX store shifts two X pulses. Check each
            # timer path below, and do not collapse them into one trace.
            a,b=row['actualPlanner'],second['actualPlanner']
            assert a.keys()==b.keys()
            assert all(a[k]==b[k] for k in a if k!='physicalXYZEdges')
            diff=[(x['generation'],x['value'],x['cycle'],y['cycle'])
                  for x,y in zip(a['physicalXYZEdges'],b['physicalXYZEdges'],strict=True) if x!=y]
            assert diff==[(30,1,10603300,10603382),(30,0,10603557,10603556),
                          (30,1,10614838,10614837),(30,0,10615012,10615011)]
            assert row['extrusion']['pulses']==second['extrusion']['pulses']
            assert row['xeBranches']==second['xeBranches']
    def sources(files):
        return {name:digest(root/'tools/task0032'/name) for name in files}
    extra = ('planner_foreground.py','nested_e_linked.py','advance_arrival.py',
             'advance_chain_linked.py','usart_tx.py','g1_xe_cuts.py') if row['case'] in XE else ()
    from g1_eight_step import FLOW
    readers=CONSUMERS
    if row['case'] in FLOW:
        extra+=('g1_flow_stops.py','peripheral_fixture.py','twi_peripheral.py','mesh_host_credit.py')
        readers+=('g1_flow_reference.py',)
    if row['case'] in RATIOS:
        extra+=('g1_ratio_stack.py','command_foreground.py')
        readers+=('g1_ratios.py',)
    hashes=sources(PRODUCERS+extra)
    consumers=sources(readers)
    assert hashes==doc['observerSourceSha256']
    image=load_timer_image(doc,root,args.evidence,args.archive,grid=True,shared=True,clock=True)
    staged=bind_declared_sources(root,args.archive,row['board'],grid=True)
    from zipfile import ZipFile
    source_review=review_pacing_source(root)
    with ZipFile(args.archive) as z:
        clock=z.read(row['board']+'/build/sketch/AvrClock.cpp').split(b'\n',1)[1]
    assert clock==(root/'Repetier/AvrClock.cpp').read_bytes()
    staged['AvrClock.cpp']=hashlib.sha256(clock).hexdigest()
    assert staged['AvrClock.cpp']=='dbfeb9b4d3b4648bc751fc06bf75b4490c594df1d17bcb7b3614ac3cbe1ee44a'
    executions = [check_execution(r, root, image['layout']) for r in doc['rows']]
    assert hashes==sources(PRODUCERS+extra) and consumers==sources(readers)
    args.output.write_text(json.dumps(dict(testedMerge=doc['testedMerge'],archiveSha256=doc['archiveSha256'],
        captureSha256=digest(args.report),consumerSha256=digest(__file__),producerSourceSha256=hashes,
        image=image['binding'],staged=staged,executions=executions,
        consumerSources=consumers,sourceReview=source_review,millis=image['layout']['millis'],
        scope=__doc__,releaseProof=False),indent=2)+'\n')


if __name__=='__main__':
    main()
