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
import importlib.util
import json
import math
from pathlib import Path
import re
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
    oracle = dict(initial=initial, mm=mm, manifest=manifest, expected=expected,
        periods=periods, ePeriod=e_periods[0], eMaximum=me, eAcceleration=ae, edgeTiming=primary_edge_timing,
        derivation=dict(xIntervalTicks=intervals, xMaximum=MX, xAcceleration=AX,
            join=JOIN, joinFeasibilityBinary32Patterns=hi-lo+1,
            xPeriods=periods, xBoundaryRoots=roots, eMaximum=me,
            eAcceleration=ae, ePeriod=e_periods[0],
            geometryLower=float(lower), geometryUpper=float(upper)))
    oracle['pacing'] = pacing_expectations(oracle)
    return oracle



def review_pacing_source(root):
    """Bind the one-count caller and declared scalar policy, not linked timing.

    The two queue-call fingerprints differ only in the reviewed zero-step
    distance conditional after the unchanged scale guard. Actual-image caller
    ordering/ABI review remains separate; these pins never infer register PCs.
    """
    spans = (
        ('Motion.cpp', 'void PrintLine::setSegmentGeometry', '\n/**',
         ('ce2c58a78dd31f26bc63e424f72296ed4b421186c15c38dc3fd8513428acb934',)),
        ('Motion.cpp', '__attribute__((noinline)) QueueMoveResult PrintLine::prepareQueueMove',
         '\nint32_t PrintLine::guardedAxisPosition',
         ('2b4ee21fa49b688a2e110f38dc7061447bc90af05a48565f9df1ae426864bb83',
          '69642a083b8e78edbac46575b0b06b11c727e74fa4b698cbee96538e3b37de58')),
        ('MotionPlanner.cpp', None, None,
         ('b32f587323d0044fd0a602e184e0b6b055720d0a4f605f17d290222a2f7aeb5e',)),
        ('MoveQueue.h', None, None,
         ('48914ef4fb63a705c709553a4b0ad715972ee6cd2fbc940a943b6e22ad046bad',)),
        ('MotionNumericDomain.h', None, None,
         ('b8d8f17d2c992b0ce4edf670c608b45c73ee8c3fd3a39e630d6343a02dcc5611',)),
        ('FastRoot98.h', None, None,
         ('13a652cc952e0a4de58bd4140bef064d69c7805d0c666875891af480debfffd9',)),
    )
    hashes = {}
    for name, start, end, expected in spans:
        source = re.sub(r'^#line .*\n', '', (root/'Repetier'/name).read_text(), flags=re.M)
        if start is not None:
            assert source.count(start) == 1, (name, start)
            i = source.index(start)
            source = source[i:source.index(end, i+len(start))]
        actual = hashlib.sha256(source.encode()).hexdigest()
        assert actual in expected, ('pacing source contract changed', name, start, actual)
        hashes[name+':'+str(start)] = actual
    defaults = (root/'Repetier/RFx000Defaults.h').read_text()
    for name, value in (('MOVE_CACHE_LOW', 10), ('LOW_TICKS_PER_MOVE', 250000)):
        lines = re.findall(r'^#define '+name+r'[^\n]*$', defaults, re.M)
        assert lines == ['#define '+name+' '+str(value)], (name, lines)
        hashes['RFx000Defaults.h:'+name] = hashlib.sha256(lines[0].encode()).hexdigest()
    spec = importlib.util.spec_from_file_location('g1_prepared_source_owner',
        Path(__file__).with_name('joint-chain-window.py'))
    owner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    return dict(sourceSpanSha256=hashes,
                preparedQueue=owner.review_prepared_queue_source(root/'Repetier'),
                actualImageCallerReviewRequired=True)


def pacing_expectations(oracle):
    """Enumerate the declared geometry envelope, never observed profile values."""
    from g1_stream_linked import f32
    from advance_arrival import fixed_profile_slots
    def ticks(distance, count):
        value = f32(f32(16000000. * distance) / 10.)
        if count < 10 and value < 250000.:
            value = f32(value + f32(f32(f32(250000.-value)*3.) / float(count+1)))
        # One primary step: the host floor and F_CPU cap are inactive.
        assert 512 < value < 16000000
        return int(value)
    raw = lambda f: struct.unpack('<I', struct.pack('<f', f))[0]
    d = oracle['derivation']
    lo, hi = raw(d['geometryLower'])-1, raw(d['geometryUpper'])+1
    geometry = [struct.unpack('<f', struct.pack('<I', b))[0] for b in range(lo, hi+1)]
    assert 0 < min(geometry) <= max(geometry) < 10
    x_axis_limit = int(f32(f32(oracle['mm'][0]*16000000.)/150.))
    x, e = {}, {}
    for count in range(25):
        if count > 10:
            x[count], e[count] = x[10], e[10]  # Pacing branch is identically absent.
            continue
        intervals = [ticks(distance, count) for distance in geometry]
        assert min(intervals) > max(512, x_axis_limit)
        rates = {16000000//t for t in intervals}
        assert len(rates) == 1, ('ambiguous maximum from geometry', count, rates)
        x[count] = dict(interval=[min(intervals), max(intervals)], maximum=rates.pop())
        et = ticks(oracle['mm'][3], count)
        maximum = 16000000//et
        periods, _, _, roots = fixed_profile_slots((1,), maximum, oracle['eAcceleration'], 0)
        assert len(periods) == 1 and roots == [0]
        e[count] = dict(interval=[et, et], maximum=maximum, restPeriod=periods[0])
    assert x[10]['maximum'] == MX and e[10]['maximum'] == oracle['eMaximum']
    assert e[10]['restPeriod'] == oracle['ePeriod']
    return dict(geometryBits=[lo, hi], geometryPatterns=hi-lo+1, x=x, e=e)


def unique_generations(rows, order, label):
    selected = [r for r in rows if r['generation'] > 0]
    ids = [r['generation'] for r in selected]
    assert ids == order and len(set(ids)) == len(ids), ('generation coverage', label, ids)
    return {r['generation']:r for r in selected}


def board_coverage(results):
    boards = [r['board'] for r in results]
    assert boards and len(boards) == len(set(boards)), ('duplicate/missing boards', boards)
    assert set(boards) <= set(BOARDS), ('unsupported board', boards)
    return dict(observedBoards=boards, allFourBoardsVerified=set(boards) == set(BOARDS))


def verify_pacing_and_e_rest(row, oracle):
    """One declared workload: 36 input-derived maxima and 12 E rest periods.

    E-return to geometry-entry encloses the single earlier occupancy read.
    A later planner count is never substituted. Reject an ambiguous window;
    do not pick a favorable count or infer it from an observed maximum.
    """
    expected = {s['line']:s for s in oracle['expected'] if s['primarySteps']}
    order = list(expected)
    assert len(order) == 36
    planner = row['actualPlanner']
    states = unique_generations(planner['generations'], order, 'states')
    publications = unique_generations(planner['publications'], order, 'publications')
    activations = unique_generations(planner['activations'], order, 'activations')
    periods = unique_generations(row['armedPrimaryPeriods'], order, 'consumed periods')
    events = planner['countEvents']
    stamps = [e['cycle'] for e in events]
    assert stamps and stamps == sorted(set(stamps)) and stamps[0] == 0
    assert all(type(e['count']) is int and 0 <= e['count'] <= 24 for e in events)
    def count_range(start, end):
        assert 0 <= start < end
        before = events[bisect_right(stamps, start)-1]['count']
        values = [before]+[e['count'] for e in events if start < e['cycle'] <= end]
        return min(values), max(values)
    def call(g, kind):
        item = one(planner['completedCalls'], lambda c:c['line'] == g and c['kind'] == kind)
        assert item['callerRestored'] is True, ('unrestored caller', g, kind)
        return item
    # Same positive numerator as feed10, larger divisor: E axis ticks cannot
    # exceed the unpaced request, and pacing only lengthens it in this domain.
    e_limit = row['initialPlanner']['maxFeedrate'][3]
    assert math.isfinite(e_limit) and e_limit > 10
    maxima, e_rest = [], []
    for i, g in enumerate(order):
        state, spec = states[g], expected[g]
        assert state['expected'] == spec
        axis = spec['primaryAxis']
        delta = [0, 0, 0, 0]
        delta[axis] = 1
        assert axis in (0, 3) and spec['primarySteps'] == 1 and spec['deltaSigned'] == delta
        prep = call(g, 'PrintLine::prepareQueueMove(')
        extrusion = call(g, 'ExtrusionPlanner::prepareSteps(')
        geometry = call(g, 'PrintLine::setSegmentGeometry(')
        checked = call(g, 'MotionPlanner::prepareCheckedMove(')
        xyz = [c for c in planner['completedCalls']
               if c['line'] == g and c['kind'] == 'Printer::prepareDestinationSteps(']
        assert len(xyz) == 3 and all(prep['start'] < c['start'] < c['end'] < extrusion['start'] for c in xyz)
        assert prep['start'] < extrusion['start'] < extrusion['end'] < geometry['start']
        assert geometry['start'] < geometry['end'] < checked['start'] < checked['end']
        assert checked['end'] < state['publicationCycle'] < prep['end']
        assert count_range(prep['start'], geometry['start'])[0] > 0, ('warmup not excluded', g)
        assert events[bisect_right(stamps, prep['start'])-1]['count'] == prep['countAtEntry']
        low, high = count_range(extrusion['end'], geometry['start'])
        assert low == high and 0 < low < 24, ('ambiguous occupancy window', g, low, high)
        selected = oracle['pacing']['x' if axis == 0 else 'e'][low]
        maximum = selected['maximum']
        snapshots = [state['publication'], state['latest'], publications[g], activations[g]]
        assert all(s['maximumRate'] == maximum for s in snapshots), ('independent maximum', g, maximum)
        assert publications[g]['cycle'] == state['publicationCycle'] < state['activationCycle'] == activations[g]['cycle']
        maxima.append(dict(generation=g, axis=axis, occupancy=low,
            countWindow=[extrusion['end'], geometry['start']],
            independentMaximum=maximum, interval=selected['interval']))
        if axis != 3:
            continue
        assert 0 < i < len(order)-1
        for adjacent in (order[i-1], order[i+1]):
            assert expected[adjacent]['deltaSigned'] == [1, 0, 0, 0], ('E rest barrier', g, adjacent)
        for snapshot in snapshots:
            assert snapshot['acceleration'] == oracle['eAcceleration']
            assert snapshot['startRate'] == snapshot['endRate'] == 0
            assert snapshot['leadGain'] == 0 and snapshot['remaining'] == 1
            assert snapshot['deltaSigned'] == [0, 0, 0, 1]
        latest = state['publication']
        assert all(publications[g][k] == v for k, v in latest.items())
        last_change = state['publicationCycle']
        for transaction in [t for t in planner['oldTailTransactions'] if t['generation'] == g]:
            assert last_change < transaction['start'] < transaction['end'] < state['activationCycle']
            assert transaction['before'] == latest
            after = transaction['after']
            assert after['startRate'] == after['endRate'] == 0
            assert all(after[k] == v for k, v in latest.items() if k not in ('endRate', 'joinFlags'))
            latest, last_change = after, transaction['end']
        assert latest == state['latest']
        assert all(activations[g][k] == v for k, v in latest.items())
        assert state['consumed'] == 1 and state['nominal'] == [0, 0, 0, 1]
        assert periods[g]['period'] == selected['restPeriod'], ('E consumed rest period', g)
        e_rest.append(dict(generation=g, maximum=maximum, acceleration=oracle['eAcceleration'],
            nominalConsumedPeriod=selected['restPeriod'], entry=0, exit=0))
    assert len(maxima) == 36 and len(e_rest) == 12
    return dict(checkedMaxima=maxima, eOnlyRestPeriods=e_rest,
                countSource='constant actual E-return to geometry-entry window; warmup excluded',
                energyBoundaryCoverageUnchanged=True, fullCaseExactPeriodProof=False)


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
    source_review = review_pacing_source(root)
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
    pacing = verify_pacing_and_e_rest(row, oracle)
    period_generations = sorted({g for block in BLOCKS for g in block[1:]} |
                                {r['generation'] for r in pacing['eOnlyRestPeriods']})
    assert len(period_generations) == 20
    result=dict(board=row['board'],testedMerge=document['testedMerge'],
        elfSha256=document['elfSha256'],archiveSha256=document['archiveSha256'],
        inputFrameSha256=row['inputFrameSha256'],observerSourceSha256=document['observerSourceSha256'],
        consumedSlotPeriodComparison='PASS',checkedNewGenerations=20,totalNewGenerations=36,
        fixedJunctionSubsetGenerations=12, checkedNominalPeriodGenerations=period_generations,
        preparationScope=pacing, pacingSourceReview=source_review,
        actualPublicationToActivationEndpointChain='PASS',actualSameTimer1Handoff='PASS',
        sameTimer1HandoffCheckedJoins=4,
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False,blocks=results)
    result['energyBoundaryObserved']=False
    result['energyBoundaryCheckedGenerations']=0
    if 'newGenerationEnergyBoundaries' in row:
        from g1_energy_witness import verify_boundaries
        result['energyBoundary']=verify_boundaries(row,energy_expectations(oracle))
        result['energyBoundaryObserved']=True
        result['energyBoundaryCheckedGenerations']=len(result['energyBoundary']['selectedGenerations'])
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
    coverage = board_coverage(results)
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
        'Repetier/StepExecutor.h','tools/task0032/current-direct-energy-linked.py',
        'Repetier/MoveQueue.h','Repetier/PreparedQueuedProfile.h',
        'tools/task0032/g1_period_scope.py','tools/task0032/joint-chain-window.py']
    output=dict(scope='Offline 36 independent pacing maxima and 20-of-36 nominal consumed periods; optional original12 post-Timer1 energy scope when present. No firmware execution, physical E-gap or arm/deadline observation.',
        **coverage,
        prerequisiteVerifierOriginSha256='ed2594d4d3a2783cab3af316332a10fe039541a105d70718e687a4833628436a',
        energyExpectationSource='energy_expectations in the file bound by verifierSha256',
        requireEnergyBoundaries=args.require_energy_boundaries,
        derivation={b:o['derivation'] for b,o in oracles.items()},sourceSha256={s:digest(args.root/s) for s in sources},
        verifierSha256=digest(__file__),results=results,reportNegativeControls=controls)
    args.output.write_text(json.dumps(output,indent=2)+'\n')
    for r in results:
        print(r['board'],r['consumedSlotPeriodComparison'], 'maxima',len(r['preparationScope']['checkedMaxima']),
              'nominal periods',r['checkedNewGenerations'],[(b['generations'],b['minimumPrepareCounts'],b['physicalExcess']) for b in r['blocks']])
    print('report controls:',len(controls),'rejected; energy boundaries:',
          [r['energyBoundaryObserved'] for r in results],'; arm/deadline and full-case proof remain false')


if __name__=='__main__':
    main()
