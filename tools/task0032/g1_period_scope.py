#!/usr/bin/env python3
"""Offline, bounded report review. Never runs firmware or rewrites a report.

The selected generations and all numerical expectations are declared before
reading observed profiles. Existing reports retain consumed-slot scope. New
post-Timer1 observations are always validated; --require-energy-boundaries
rejects their absence. Neither scope observes the arm/Timer1-deadline boundary.
"""
import argparse
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
DEFAULT_ROOT = Path(__file__).resolve().parents[2]
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
# Fixed before observation; no searching for a favorable candidate subset.
BLOCKS = ((36,38,42,44), (44,47,50,52), (52,54,58,60), (60,62,66,68))
CASE = dict(count=96, xQuantum=.25, eQuantum=.125, prefixSlots=144,
            start=65536, finishMs=620, scopeMs=690, thermalPasses=6)
AX = 228570
MX = 1523
JOIN = math.isqrt(2*AX)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def one(rows, predicate):
    matches = [r for r in rows if predicate(r)]
    assert len(matches) == 1, ('expected one row', len(matches))
    return matches[0]


def declared_oracle(root, board):
    sys.path.insert(0, str(root/'tools/task0032'))
    from g1_stream_linked import make_manifest, f32
    from advance_arrival import fixed_profile_slots
    from advance_chain_linked import primary_edge_timing
    # RF2000.h declares 8*32 E steps/mm for v2, 8.75*32 otherwise.
    e_scale = 256. if board == 'RF2000v2' else 280.
    ae,me = int(6000*e_scale),int(10*e_scale)
    scales = [f32(152.38), f32(152.38), 1280., e_scale]
    mm = [f32(1/s) for s in scales]
    initial = dict(stepsPerMm=scales, prefixEndpointXYZ=[1432,1000,1000],
        extrusionPlannerFloats=[0.,0.,0.],
        moveTargetFloats=[f32(n/s) for n,s in zip((1432,1000,1000),scales)]+[0.]*8)
    manifest, expected = make_manifest(initial, CASE)

    # Independent interval argument using the already qualified FastRoot98
    # positive-normal upper-root contract, not an observed geometry value.
    # The loose u=2^-23 safely covers each binary32 relative rounding.
    u = Fraction(1, 2**23)
    mmx = Fraction.from_float(mm[0])
    lower = mmx*(1-u)
    upper = mmx*(1+u)*(1+Fraction(36622,100000000))
    tick_lower = 16000000*lower/10*(1-u)**2
    tick_upper = 16000000*upper/10*(1+u)**2
    intervals = list(range(math.floor(tick_lower),math.floor(tick_upper)+1))
    assert intervals == [10500,10501,10502,10503]
    assert {16000000//t for t in intervals} == {MX}
    assert f32(f32(mm[0]*16000000)/150) < min(intervals)
    assert min(intervals) > 512 and float(upper) < 10
    assert int(f32(1500*scales[0])) == AX
    e_ticks = int(f32(f32(16000000*mm[3])/10))
    assert e_ticks == (6250 if board == 'RF2000v2' else 5714) and 16000000//e_ticks == me
    assert int(f32(6000*scales[3])) == ae
    assert JOIN == 676 and JOIN**2 <= 2*AX < (JOIN+1)**2

    # Existing junction-reference.h specifies the greatest admissible float.
    # For identical geometry the two maps coincide. Exhibit a rate-676 speed
    # throughout the entire independent distance envelope: no copied planner,
    # no production root evaluation, no observed fullSpeed/inverse as input.
    raw = lambda f: struct.unpack('<I',struct.pack('<f',f))[0]
    lo,hi = raw(float(lower))-1,raw(float(upper))+1
    for bits in range(lo,hi+1):
        distance = struct.unpack('<f',struct.pack('<I',bits))[0]
        full = f32(distance*MX)
        inv = f32(1/full)
        admitted = f32(f32(full*(JOIN+.5))/MX)
        assert 0 < admitted < full
        assert int(f32(MX*f32(admitted*inv))) == JOIN
    periods,_,_,roots = fixed_profile_slots((1,1),MX,AX,JOIN)
    e_periods,_,_,e_roots = fixed_profile_slots((1,),me,ae,0)
    assert periods == [47338,47338] and roots == [676,0]
    assert e_periods == ([25828] if board == 'RF2000v2' else [24692]) and e_roots == [0]
    return dict(initial=initial, mm=mm, manifest=manifest, expected=expected,
        periods=periods, ePeriod=e_periods[0], eMaximum=me, eAcceleration=ae, edgeTiming=primary_edge_timing,
        derivation=dict(xIntervalTicks=intervals, xMaximum=MX, xAcceleration=AX,
            join=JOIN, joinFeasibilityBinary32Patterns=hi-lo+1,
            xPeriods=periods, xBoundaryRoots=roots, eMaximum=me,
            eAcceleration=ae, ePeriod=e_periods[0],
            geometryLower=float(lower), geometryUpper=float(upper)))



def energy_expectations(oracle):
    """Fixed one-slot boundaries from the retained independent derivation.

    This is not a second recurrence/period planner. The terminal exit cap fixes
    the first X energy at JOIN**2 and the second at zero. All periods already
    come from declared_oracle, never observed profile or executor state.
    """
    d=oracle['derivation']; join=d['join']; maximum=d['xMaximum']; acceleration=d['xAcceleration']
    assert join==676 and join*join<=2*acceleration<(join+1)**2
    assert d['xBoundaryRoots']==[join,0]
    result={}
    for _,a,b,e in BLOCKS:
        for g,start,end,energy,root,mx,acc,period in (
            (a,0,join,join*join,join,maximum,acceleration,oracle['periods'][0]),
            (b,join,0,0,0,maximum,acceleration,oracle['periods'][1]),
            (e,0,0,0,0,oracle['eMaximum'],oracle['eAcceleration'],oracle['ePeriod'])):
            horizon=(mx*mx+2*acc-1)//(2*acc)
            assert horizon==(3 if g==e else 6)
            result[g]=dict(entryRate=start,exitEnergy=end*end,
                clock=dict(ticks=energy,steps=horizon,peak=root,epochs=0),period=period,
                profile=dict(startRate=start,endRate=end,maximumRate=mx,acceleration=acc))
    return result


def verify(document, oracle, root):
    assert len(document['rows']) == 1
    row = document['rows'][0]
    assert row['case'] == 'xe-quarter-96' and row['board'] in BOARDS
    assert row['inputs'] == CASE
    assert row['newGenerationExactPeriodProof'] is False
    assert document['imageAuthentication']['elfSha256'] == document['elfSha256']
    assert document['imageAuthentication']['elfTextMatchesHex'] is True
    # A changed observer needs explicit review, not a silent report reuse.
    for name,sha in document['observerSourceSha256'].items():
        assert digest(root/'tools/task0032'/name) == sha, ('observer changed', name)
    initial = row['initialPlanner']
    for key,value in oracle['initial'].items():
        assert initial[key] == value, ('declared initialization', key)
    assert initial['mmPerStep'] == oracle['mm']
    assert initial['printAccelerationSteps'] == [AX,AX,128000,oracle['eAcceleration']]
    assert initial['travelAccelerationSteps'] == [AX,AX,128000,oracle['eAcceleration']]
    assert initial['maxFeedrate'][:3] == [150.,150.,9.]
    assert initial['maxFeedrate'][3] > 10
    assert initial['effectiveJerks'][0] == 13.
    assert row['actualCommands']['modalState'] == {
        'Printer::gcodeModes':'0000','Printer::feedrate':'00002041',
        'Printer::feedrateMultiply':'6400'}
    manifest = oracle['manifest']
    expected = {r['line']:r for r in oracle['expected']}
    assert row['inputFrameSha256'] == hashlib.sha256(b''.join(manifest.frames)).hexdigest()
    assert row['actualCommands']['manifest'] == [dict(line=e.line,fields=dict(e.fields),frameHex=e.frame.hex()) for e in manifest.entries]
    planner = row['actualPlanner']
    generations = {g['generation']:g for g in planner['generations']}
    order = [g for g in generations if g>0]
    assert order == [g for g,s in expected.items() if s['primarySteps']]
    assert len(order) == 36
    for g in order:
        assert generations[g]['expected'] == expected[g]
    periods = row['armedPrimaryPeriods']
    assert [p['generation'] for p in periods] == [g['generation'] for g in planner['generations'] for _ in range(g['expected']['primarySteps'])]
    events = planner['countEvents']
    assert all(a['cycle'] < b['cycle'] for a,b in zip(events,events[1:]))
    stamps = [e['cycle'] for e in events]
    irqs = [i for i in row['irqSpans'] if i['vector']==17 and not i['nested']]
    def irq(cycle):
        return one(irqs,lambda i:i['start']<=cycle<i['end'])
    def prepare_count(g):
        call = one(planner['completedCalls'],lambda c:c['line']==g and c['kind']=='PrintLine::prepareQueueMove(')
        checked = one(planner['completedCalls'],lambda c:c['line']==g and c['kind']=='MotionPlanner::prepareCheckedMove(')
        geometry = one(planner['completedCalls'],lambda c:c['line']==g and c['kind']=='PrintLine::setSegmentGeometry(')
        assert call['start'] < geometry['start'] < geometry['end'] < checked['start'] < checked['end'] < generations[g]['publicationCycle'] < call['end']
        before = events[bisect_right(stamps,call['start'])-1]['count']
        assert before == call['countAtEntry']
        counts = [before]+[e['count'] for e in events if call['start']<=e['cycle']<=call['end']]
        assert min(counts)>=10, ('pacing premise',g,counts)
        return min(counts)
    def profile(g,axis,start,end,period):
        state = generations[g]
        spec = expected[g]
        delta = [0,0,0,0];delta[axis]=1
        assert spec['deltaSigned']==delta and spec['primarySteps']==1
        assert spec['primaryAxis']==axis and spec['requestedESteps']>0
        assert state['consumed']==1 and state['nominal']==delta and state['physicalXYZ']==delta[:3]
        maximum,acceleration,gain = (MX,AX,163) if axis==0 else (oracle['eMaximum'],oracle['eAcceleration'],0)
        publication = one(planner['publications'],lambda p:p['generation']==g)
        activation = one(planner['activations'],lambda p:p['generation']==g)
        assert publication['cycle']==state['publicationCycle'] < activation['cycle']==state['activationCycle'] < state['retirementCycle']
        assert all(publication[k]==v for k,v in state['publication'].items())
        latest = deepcopy(state['publication'])
        transactions = [t for t in planner['oldTailTransactions'] if t['generation']==g]
        for transaction in transactions:
            assert state['publicationCycle'] < transaction['start'] < transaction['end'] < state['activationCycle']
            assert transaction['before']==latest
            after = transaction['after']
            assert after['startRate']==latest['startRate']
            assert all(after[k]==v for k,v in latest.items() if k not in ('endRate','joinFlags'))
            latest = after
        assert latest == state['latest']
        assert all(activation[k]==v for k,v in latest.items())
        assert state['publication']['endRate']==0
        for snapshot in (state['publication'],latest,activation):
            assert snapshot['maximumRate']==maximum and snapshot['acceleration']==acceleration
            assert snapshot['startRate']==start, ('independent start rate',g,snapshot['startRate'],start)
            assert snapshot['leadGain']==gain
            assert snapshot['deltaSigned']==delta and snapshot['primaryAxis']==axis
            assert snapshot['remaining']==1 and snapshot['task']==0 and snapshot['flags']==0
            assert snapshot['joinFlags']&8 and not snapshot['joinFlags']&16
        assert latest['endRate']==end, ('independent end rate',g,latest['endRate'],end)
        actual = one(periods,lambda p:p['generation']==g)['period']
        assert actual == period, ('consumed-slot period',g,actual,period)
        return prepare_count(g),transactions
    results=[]
    for previous,a,b,following in BLOCKS:
        i=order.index(a)
        assert order[i-1:i+3] == [previous,a,b,following]
        # Both surrounding E-only inputs are stationary compatibility barriers.
        for barrier in (previous,following):
            assert expected[barrier]['deltaSigned']==[0,0,0,1]
            assert generations[barrier]['latest']['startRate']==generations[barrier]['latest']['endRate']==0
        ca,ta=profile(a,0,0,JOIN,oracle['periods'][0])
        cb,tb=profile(b,0,JOIN,0,oracle['periods'][1])
        ce,te=profile(following,3,0,0,oracle['ePeriod'])
        assert len(ta)==1 and ta[0]['line']==b and ta[0]['after']['endRate']==JOIN
        assert len(tb)==1 and tb[0]['line']==following and tb[0]['after']['endRate']==0
        assert generations[b]['publicationCycle'] < generations[a]['activationCycle']
        assert generations[following]['publicationCycle'] < generations[a]['activationCycle']
        assert irq(generations[previous]['retirementCycle']) != irq(generations[a]['activationCycle'])
        handoff=irq(generations[a]['retirementCycle'])
        assert handoff==irq(generations[b]['activationCycle'])
        selection=one(planner['pointerSelections'],lambda s:s['generation']==b)
        assert generations[a]['retirementCycle'] < selection['cycle'] < generations[b]['activationCycle']
        assert handoff==irq(selection['cycle'])
        assert irq(generations[b]['retirementCycle']) != irq(generations[following]['activationCycle'])
        rises=[]
        for g in (a,b):
            edges=[e for e in planner['physicalXYZEdges'] if e['generation']==g]
            assert [e['axis'] for e in edges]==['X','X'] and [e['value'] for e in edges]==[1,0]
            assert all(e['sign']==1 for e in edges)
            assert irq(edges[0]['cycle'])==irq(generations[g]['retirementCycle'])
            rises.append(edges[0]['cycle'])
        cadence=oracle['edgeTiming'](oracle['periods'],rises,MX)
        results.append(dict(generations=[a,b,following],minimumPrepareCounts=[ca,cb,ce],
            periodTicks=oracle['periods']+[oracle['ePeriod']],
            oldTailEndRateTransition=[0,JOIN],tailUpdateEnds=ta[0]['end'],
            firstActivation=generations[a]['activationCycle'],
            handoffIrq=handoff,xRiseCycles=rises,
            physicalGap=rises[1]-rises[0],physicalExcess=rises[1]-rises[0]-oracle['periods'][1],
            cadence=cadence))
    result=dict(board=row['board'],testedMerge=document['testedMerge'],
        elfSha256=document['elfSha256'],archiveSha256=document['archiveSha256'],
        inputFrameSha256=row['inputFrameSha256'],observerSourceSha256=document['observerSourceSha256'],
        consumedSlotPeriodComparison='PASS',checkedNewGenerations=12,totalNewGenerations=36,
        actualPublicationToActivationEndpointChain='PASS',actualSameTimer1Handoff='PASS',
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False,blocks=results)
    result['energyBoundaryObserved']=False
    if 'newGenerationEnergyBoundaries' in row:
        from g1_energy_witness import verify_boundaries
        result['energyBoundary']=verify_boundaries(row,energy_expectations(oracle))
        result['energyBoundaryObserved']=True
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('reports',nargs='+',type=Path)
    p.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--require-energy-boundaries',action='store_true',
                   help='reject an old report without the additive Timer1 energy observation')
    args=p.parse_args()
    oracles={board:declared_oracle(args.root,board) for board in BOARDS}
    results=[]
    for path in args.reports:
        document=json.loads(path.read_text())
        if args.require_energy_boundaries:
            assert all('newGenerationEnergyBoundaries' in row for row in document['rows']), 'energy boundary observation required'
        result=verify(document,oracles[document['rows'][0]['board']],args.root)
        result.update(reportPath=str(path.resolve()),reportSha256=digest(path))
        results.append(result)
    # Targeted report controls, never CPU mutations. These preserve original
    # reports and demonstrate that comparison premises are not cosmetic.
    baseline=json.loads(args.reports[0].read_text())
    oracle=oracles[baseline['rows'][0]['board']]
    controls=[]
    def reject(name,mutate):
        changed=deepcopy(baseline);mutate(changed['rows'][0])
        try: verify(changed,oracle,args.root)
        except AssertionError as error: controls.append(dict(name=name,rejected=True,reason=str(error)))
        else: raise AssertionError(('negative control accepted',name))
    reject('wrong_consumed_period',lambda r:one(r['armedPrimaryPeriods'],lambda x:x['generation']==38).__setitem__('period',47339))
    def coherent_wrong_junction(r):
        planner=r['actualPlanner']
        for g,field in ((38,'endRate'),(42,'startRate')):
            state=one(planner['generations'],lambda x:x['generation']==g)
            state['latest'][field]=675
            one(planner['activations'],lambda x:x['generation']==g)[field]=675
            if field=='startRate':
                state['publication'][field]=675
                one(planner['publications'],lambda x:x['generation']==g)[field]=675
            for t in planner['oldTailTransactions']:
                if t['generation']==g:
                    t['after'][field]=675
                    if field=='startRate':t['before'][field]=675
    reject('coherent_wrong_junction',coherent_wrong_junction)
    reject('late_tail_mutation',lambda r:one(r['actualPlanner']['oldTailTransactions'],lambda x:x['generation']==38).__setitem__('end',10000000))
    def low_count(r):
        c=one(r['actualPlanner']['completedCalls'],lambda x:x['line']==38 and x['kind']=='PrintLine::prepareQueueMove(')
        r['actualPlanner']['countEvents'].append(dict(cycle=c['start']+1,count=9,kind='control'))
        r['actualPlanner']['countEvents'].sort(key=lambda x:x['cycle'])
    reject('pacing_premise_crossed',low_count)
    sources=['tools/task0032/advance_arrival.py','tools/task0032/advance_chain_linked.py',
        'tools/task0032/junction-reference.h','tests/task0032-queue-junction.py',
        'Repetier/Motion.cpp','Repetier/MotionPlanner.cpp','Repetier/MotionNumericDomain.h',
        'Repetier/FastRoot98.h','Repetier/StepExecutor.cpp','Repetier/HAL.cpp','Repetier/CompareDeadline.h',
        'Repetier/RF1000.h','Repetier/RF2000.h','Repetier/RFx000Defaults.h','Repetier/Configuration.h',
        'Repetier/StepExecutor.h','tools/task0032/current-direct-energy-linked.py']
    output=dict(scope='Offline declared 12-of-36 consumed-slot and optional post-Timer1 energy boundary comparison; no firmware execution or arm/deadline observation',
        prerequisiteVerifierOriginSha256='ed2594d4d3a2783cab3af316332a10fe039541a105d70718e687a4833628436a',
        energyExpectationSource='energy_expectations in the file bound by verifierSha256',
        requireEnergyBoundaries=args.require_energy_boundaries,
        derivation={b:o['derivation'] for b,o in oracles.items()},sourceSha256={s:digest(args.root/s) for s in sources},
        verifierSha256=digest(__file__),results=results,reportNegativeControls=controls)
    args.output.write_text(json.dumps(output,indent=2)+'\n')
    for r in results:
        print(r['board'],r['consumedSlotPeriodComparison'],[(b['generations'],b['minimumPrepareCounts'],b['physicalExcess']) for b in r['blocks']])
    print('report controls:',len(controls),'rejected; energy boundaries:',
          [r['energyBoundaryObserved'] for r in results],'; arm/deadline and full-case proof remain false')


if __name__=='__main__':
    main()
