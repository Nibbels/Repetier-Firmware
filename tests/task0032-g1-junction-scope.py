#!/usr/bin/env python3
"""Offline junction/chain regression controls, never synthetic firmware proof."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools/task0032'))
import printline_layout as pl
from g1_period_scope import (AX, BOARDS, X_GENERATIONS, continuation_rate, declared_oracle,
    digest, review_geometry_root_witness, verify_x_junctions, x_pair_expectation,
    HISTORICAL_CAPACITY, LEGACY_NO_READ_SCHEMA, LEGACY_SINGLE_READ_SCHEMA)
from g1_queue_witness import LOOKAHEAD_SCHEMA

# Fixed numerical goldens, selected to include both asymmetric directions,
# the low/upper geometry boundary, equal maxima, and the energy-limited pair.
PAIRS = (
    (6,10,5,5,122,122,262296,262296),
    (14,18,6,7,140,141,228572,226951),
    (22,26,9,10,194,193,164949,165804),
    (30,35,10,10,676,676,47338,47338),
    (38,42,10,10,676,676,47338,47338),
    (47,50,10,10,676,676,47338,47338),
    (54,58,10,10,676,676,47338,47338),
    (62,66,10,10,676,676,47338,47338),
    (70,74,10,8,176,177,181819,180791),
    (78,82,3,3,84,84,380953,380953),
    (86,90,4,4,103,103,310680,310680),
)
MAXIMA = {3:84,4:103,5:122,6:141,7:159,8:177,9:194,10:1523}


def fixture(oracle, capacity=HISTORICAL_CAPACITY):
    """Isolate the state checker after its independently checked count premise.

    These synthetic publications are deliberately not a UART/queue replay.
    No production rates or captures are used to manufacture expectations.
    """
    specs = {s['line']:s for s in oracle['expected'] if s['primarySteps']}
    order = list(specs)
    endpoints = {g:(0,0) for g in order}
    counts = {g:10 for g in order}
    nominal = {g:oracle['ePeriod'] for g in order if g not in X_GENERATIONS}
    counts[2], nominal[2], nominal[94] = 3, 380953, 66946
    for a,b,qa,qb,end,start,pa,pb in PAIRS:
        counts[a], counts[b] = qa,qb
        endpoints[a], endpoints[b] = (0,end),(start,0)
        nominal[a], nominal[b] = pa,pb
    planner = {k:[] for k in ('generations','publications','activations','retirements',
        'pointerSelections','oldTailTransactions','physicalXYZEdges','countEvents')}
    planner['lookaheadSchema'] = LEGACY_NO_READ_SCHEMA
    row = dict(actualPlanner=planner, armedPrimaryPeriods=[], irqSpans=[], preparedPrefixPeriodsExact=True,
        initialPlanner=dict(preparedPrefixRates=dict(maximum=5000, joins=[0,1000,1000,0],
                                                    segmentSlots=[144]*3, acceleration=AX)))
    maxima=[]; previous_retirement=8000
    second={b for _,b,*_ in PAIRS}
    for i,g in enumerate([-3,-2,-1]+order):
        prefix=g<0; axis=0 if prefix else specs[g]['primaryAxis']
        maximum=5000 if prefix else MAXIMA[counts[g]] if axis==0 else oracle['eMaximum']
        start=0 if g==-3 else 1000 if prefix else endpoints[g][0]
        after_end=1000 if g in (-3,-2) else 0 if prefix else endpoints[g][1]
        direction=0x11 if axis==0 else 0x88
        delta=[144,0,0,0] if prefix else deepcopy(specs[g]['deltaSigned'])
        # The current two-guard fixture publishes into the final slot, then slot 0.
        slot=(i+(capacity-4 if capacity==pl.QUEUE_CAPACITY else 0))%capacity
        snapshot=dict(slot=slot,address=hex(0x100+pl.SLOT_SIZE*slot),maximumRate=maximum,
            acceleration=AX if axis==0 else oracle['eAcceleration'],startRate=start,
            endRate=after_end if prefix else 0,joinFlags=7 if prefix else 13,
            flags=2 if prefix else 0,primaryAxis=axis,remaining=144 if prefix else 1,
            direction=direction,delta=deepcopy(delta),deltaSigned=delta,
            task=0,leadGain=0 if prefix or axis==3 else 163,
            immutableHex=(bytes((axis,direction))+bytes(53)).hex())
        activation=previous_retirement+(10 if g in second else 500)
        retirement=activation+200
        publication=0 if prefix else (i-2)*100
        state=dict(generation=g,slot=snapshot['slot'],publication=deepcopy(snapshot),latest=deepcopy(snapshot),
            publicationCycle=publication,activationCycle=activation,retirementCycle=retirement,
            consumed=144 if prefix else 1,nominal=deepcopy(snapshot['deltaSigned']),
            physicalXYZ=deepcopy(snapshot['deltaSigned'][:3]))
        planner['generations'].append(state)
        planner['activations'].append(dict(generation=g,cycle=activation,**snapshot))
        planner['retirements'].append(dict(generation=g,cycle=retirement,countAfter=0 if g==94 else 3))
        planner['pointerSelections'].append(dict(generation=g,cycle=activation-5))
        if g not in second:
            row['irqSpans'].append(dict(vector=17,nested=False,start=activation-10,end=activation+1))
        row['irqSpans'].append(dict(vector=17,nested=False,start=retirement-20,end=retirement+100))
        previous_retirement=retirement
        if prefix:
            continue
        planner['publications'].append(dict(generation=g,cycle=publication,**snapshot))
        row['armedPrimaryPeriods'].append(dict(generation=g,period=nominal[g]))
        maxima.append(dict(generation=g,axis=axis,occupancy=counts[g],independentMaximum=maximum))
        if axis==0:
            planner['physicalXYZEdges'].extend(dict(generation=g,axis='X',value=v,sign=1,cycle=retirement-t)
                                               for v,t in ((1,12),(0,6)))
    states={s['generation']:s for s in planner['generations']}
    acts={s['generation']:s for s in planner['activations']}
    for a,b in zip(order,order[1:]):
        before=deepcopy(states[a]['publication']); after=deepcopy(before)
        after['endRate']=endpoints[a][1]
        if after['endRate']:
            after['joinFlags']|=2
        planner['oldTailTransactions'].append(dict(generation=a,line=b,start=states[b]['publicationCycle']-30,
            end=states[b]['publicationCycle']-10,before=before,after=after,countAtAcquire=3,
            countAtRelease=3,becameFollowing=False))
        states[a]['latest']=deepcopy(after)
        acts[a].update(after)
    planner['countEvents']=[dict(cycle=0,count=3,kind='declared-prefix'),
        dict(cycle=states[94]['retirementCycle'],count=0,kind='retire')]
    return row,dict(checkedMaxima=maxima)


def witness_fixture():
    # Synthetic metadata only. Real-image evidence is tested offline against
    # the actual artifact, never supplied by this host regression fixture.
    document=dict(testedMerge='a'*40,archiveSha256='b'*64,elfSha256='c'*64,rows=[dict(board='RF1000')])
    document['imageAuthentication']=dict(elfSha256=document['elfSha256'],elfTextMatchesHex=True,authenticatedInstructionCount=1)
    witness=dict(testedMerge=document['testedMerge'],archiveSha256=document['archiveSha256'],releaseProof=False,
        lowCountGeometrySqrtWitnessSourceSha256=digest(ROOT/'tools/task0032/linked-fastroot98.py'),
        boards=dict(RF1000=dict(elfSha256=document['elfSha256'],
            imageAuthentication=dict(elfSha256=document['elfSha256'],elfTextMatchesHex=True,authenticatedInstructionCount=1),
            lowCountGeometrySqrt=dict(argumentBits='0x3834a2c7',expectedBits='0x3bd70a95',actualBits='0x3bd70a95',
                strictSquaredMidpoint=True,midpointSquaredBounds=dict(
                    lower='794444789694609/18446744073709551616',argument='11838151/274877906944',
                    upper='794444902438201/18446744073709551616'),sqrtSymbol='sqrt',sqrtfAliasSameAddress=True,
                sqrtAddress='0x200',sqrtFunctionBytes=2,sqrtFunctionSha256='d'*64,
                geometrySymbol='PrintLine::setSegmentGeometry(float const*, bool)',geometryAddress='0x100',
                geometryCallAddress='0x150',geometryCallBytes='0e940001',
                abiInputRegisters='r22:r25 binary32 little endian',abiChecksPassed=True,
                ownCycles=1,stackIncludingEntryPc=3,releaseProof=False))))
    return document,witness


def set_fixture_profile(row,g,**values):
    """Keep every synthetic copy coherent when testing a wrong numerical claim."""
    planner=row['actualPlanner']
    state=next(s for s in planner['generations'] if s['generation']==g)
    snapshots=[state['publication'],state['latest']]
    snapshots += [s for kind in ('publications','activations') for s in planner[kind] if s['generation']==g]
    snapshots += [t[side] for t in planner['oldTailTransactions'] if t['generation']==g for side in ('before','after')]
    for call in lookahead_calls(row):
        record=call['lookahead']
        if call['line']==g:
            snapshots.extend((record['newestBefore'],record['newestAfter']))
        candidate=record['candidate']
        if candidate is not None and candidate['generation']==g:
            snapshots.extend((candidate['snapshot'],record['tailAfter']))
        transaction=record['publication']
        if transaction is not None and transaction['generation']==g:
            snapshots.extend((transaction['before'],transaction['after']))
    for snapshot in snapshots:
        snapshot.update(values)
    sync_publication_stores(row)


def lookahead_calls(row,g=None):
    calls=[c for c in row['actualPlanner'].get('completedCalls',[])
           if c['kind']=='MotionPlanner::updateLookahead(' and (g is None or c['line']==g)]
    calls += [c['planner'] for name,group in row.get('actualForeground',{}).get('completedCalls',{}).items()
              if name.startswith('MotionPlanner::updateLookahead(') for c in group
              if g is None or c['planner']['line']==g]
    return calls


def sync_publication_stores(row):
    transactions=list(row['actualPlanner']['oldTailTransactions'])
    transactions += [c['lookahead']['publication'] for c in lookahead_calls(row)
                     if c['lookahead']['publication'] is not None]
    for transaction in transactions:
        if transaction.get('schema')!=LOOKAHEAD_SCHEMA:
            continue
        for store in transaction['stores']:
            offset=store['offset']
            for key,side in (('old','before'),('value','after')):
                snapshot=transaction[side]
                store[key]=snapshot['joinFlags'] if offset==0 else (
                    snapshot['endRate'] >> (8*(offset-pl.V_END))) & 255


def admission_fixture(oracle,protected=False,lost=False):
    """Add actual-read-shaped inputs; keep the retained11-join fixture intact."""
    assert not (protected and lost)
    row,pacing=fixture(oracle,pl.QUEUE_CAPACITY)
    planner=row['actualPlanner'];states={s['generation']:s for s in planner['generations']}
    order=[s['line'] for s in oracle['expected'] if s['primarySteps']]
    pairs={(a,b) for a,b,*_ in PAIRS}
    planner['lookaheadSchema']=LOOKAHEAD_SCHEMA
    planner['oldTailTransactions']=[]
    if protected or lost:
        # Both outcomes preserve the earlier pacing samples. The retirement
        # is before selection in the original regression, between the two
        # actual protected reads in the new commit-admission regression.
        for g,occupancy,maximum,period in ((86,7,159,201258),(90,3,84,380953)):
            set_fixture_profile(row,g,maximumRate=maximum,startRate=0,endRate=0,joinFlags=13)
            next(p for p in row['armedPrimaryPeriods'] if p['generation']==g)['period']=period
            next(p for p in pacing['checkedMaxima'] if p['generation']==g).update(
                occupancy=occupancy,independentMaximum=maximum)
        publication=states[90]['publicationCycle']
        planner['countEvents'][1:1]=[dict(cycle=publication-(45 if lost else 70),count=2,kind='retire'),
                                     dict(cycle=publication,count=3,kind='publish')]
        activation=states[86]['retirementCycle']+120
        states[90]['activationCycle']=activation
        next(a for a in planner['activations'] if a['generation']==90)['cycle']=activation
        next(a for a in planner['pointerSelections'] if a['generation']==90)['cycle']=activation-5
        row['irqSpans'].append(dict(vector=17,nested=False,start=activation-10,end=activation+1))
        row['irqSpans'].sort(key=lambda i:i['start'])
    name='MotionPlanner::updateLookahead(MoveQueue&) [clone .constprop.synthetic]'
    address=0x100+pl.QUEUE_METADATA+4
    bindings={phase:dict(schema=LOOKAHEAD_SCHEMA,phase=phase,function=name,start=0x20000,
        bytes=128,readPc=pc,countAddress=address,
        gateBytes=(bytes.fromhex('f8948091')+address.to_bytes(2,'little')+bytes.fromhex('833008f402c0')).hex())
        for phase,pc in (('selection',0x20002),('commit',0x20042))}
    planner['completedCalls']=[]
    row['actualForeground']=dict(completedCalls={name:[]},foregroundSlices=[],observedIclearIntervals=[])
    for index,g in enumerate(order):
        publication=states[g]['publicationCycle']
        previous=-1 if index==0 else order[index-1]
        selection=dict(cycle=publication-60,pc=bindings['selection']['readPc'],address=address,
            value=2 if protected and g==90 else 3,interruptsEnabled=False,binding=deepcopy(bindings['selection']))
        candidate=None if selection['value']<3 else dict(generation=previous,snapshot=deepcopy(states[previous]['publication']))
        newest=deepcopy(states[g]['publication'])
        record=dict(schema=LOOKAHEAD_SCHEMA,bindings=deepcopy(bindings),selection=selection,commit=None,
            candidate=candidate,newestBefore=dict(deepcopy(newest),startRate=0,endRate=0,joinFlags=8),
            newestAfter=newest,tailAfter=deepcopy(candidate['snapshot']) if candidate is not None else None,
            tailActivatedDuringCall=False,tailActivatedBeforeCommit=False,publication=None,
            outcome=dict(admitted=False,reason='protected-count' if candidate is None else
                         'ineligible-tail' if previous<0 else 'incompatible-pair'))
        if candidate is not None and (previous,g) in pairs:
            commit=dict(cycle=publication-30,pc=bindings['commit']['readPc'],address=address,
                value=2 if lost and g==90 else 3,interruptsEnabled=False,binding=deepcopy(bindings['commit']))
            record['commit']=commit
            row['actualForeground']['observedIclearIntervals'].append([publication-31,publication-25])
            if commit['value']>=3:
                before,after=candidate['snapshot'],deepcopy(states[previous]['latest'])
                after['joinFlags']=before['joinFlags']|2
                stores=[]
                for n,offset in enumerate((pl.V_END,pl.V_END+1,0)):
                    shift=8*(offset-pl.V_END)
                    old=before['joinFlags'] if offset==0 else (before['endRate'] >> shift)&255
                    value=after['joinFlags'] if offset==0 else (after['endRate'] >> shift)&255
                    stores.append(dict(cycle=publication-29+n,pc=0x20050+2*n,
                        address=int(before['address'],16)+offset,offset=offset,old=old,value=value,interruptsEnabled=False))
                transaction=dict(schema=LOOKAHEAD_SCHEMA,generation=previous,slot=before['slot'],line=g,
                    start=commit['cycle'],end=stores[-1]['cycle'],countAtSelection=selection['value'],
                    countAtCommit=commit['value'],before=deepcopy(before),after=after,stores=stores)
                planner['oldTailTransactions'].append(transaction)
                record.update(tailAfter=deepcopy(after),publication=deepcopy(transaction),
                    outcome=dict(admitted=True,reason='committed'))
            else:
                record['outcome']=dict(admitted=False,reason='lost-admission')
        item=dict(kind='MotionPlanner::updateLookahead(',line=g,countAtEntry=3,
                  activeAtEntry='0x0',readAtEntry=0,writeAtEntry=states[g]['publication']['slot'],
                  lookahead=record)
        planner['completedCalls'].append(dict(start=publication-80,end=publication-5,
                                              callerRestored=True,**deepcopy(item)))
        row['actualForeground']['completedCalls'][name].append(dict(start=publication-80,
            end=publication-5,returnPc=0x21000,depth=1,planner=deepcopy(item)))
        row['actualForeground']['foregroundSlices'].append([publication-80,publication-5])
        row['actualForeground']['observedIclearIntervals'].append([publication-61,publication-55])
    row['actualForeground']['observedIclearIntervals'].sort()
    return row,pacing


def admission_controls(oracle):
    joined,pacing=admission_fixture(oracle)
    checked=verify_x_junctions(joined,oracle,pacing,require_admission=True)
    assert checked['sameTimer1HandoffCheckedJoins']==11
    assert checked['stationaryPairs']==[] and checked['adjacentXPairsChecked']==11
    protected,protected_pacing=admission_fixture(oracle,protected=True)
    checked=verify_x_junctions(protected,oracle,protected_pacing,require_admission=True)
    assert checked['sameTimer1HandoffCheckedJoins']==10 and checked['adjacentXPairsChecked']==11
    stationary,=checked['stationaryPairs']
    assert stationary['generations']==[86,90] and stationary['stationaryBarriers']==[84,92]
    chains={c['generation']:c for c in checked['chains']}
    assert [(chains[g]['maximum'],chains[g]['entry'],chains[g]['exit'],chains[g]['nominalConsumedPeriod'])
            for g in (86,90)]==[(159,0,0,201258),(84,0,0,380953)]
    assert next(m for m in protected_pacing['checkedMaxima'] if m['generation']==90)['occupancy']==3
    lost,lost_pacing=admission_fixture(oracle,lost=True)
    checked=verify_x_junctions(lost,oracle,lost_pacing,require_admission=True)
    assert checked['sameTimer1HandoffCheckedJoins']==10 and len(checked['stationaryPairs'])==1
    admission=checked['stationaryPairs'][0]['lookaheadAdmission']
    assert admission['selection']['value']==3 and admission['commit']['value']==2
    assert admission['admitted'] is False and admission['reason']=='lost-admission'
    assert admission['record']['newestAfter']['startRate']==0 and admission['record']['publication'] is None
    assert checked['lookaheadCountReadsChecked']==47
    rejected=[]
    def calls(row,g):
        planner=next(c for c in row['actualPlanner']['completedCalls'] if c['line']==g)
        foreground=next(c['planner'] for rs in row['actualForeground']['completedCalls'].values()
                        for c in rs if c['planner']['line']==g)
        return planner,foreground
    def edit_read(row,g,change,phase='selection'):
        for c in calls(row,g):change(c['lookahead'][phase])
    def edit_record(row,g,change):
        for c in calls(row,g):change(c['lookahead'])
    def edit_publication(row,g,change):
        for transaction in row['actualPlanner']['oldTailTransactions']:
            if transaction['line']==g:change(transaction)
        for c in calls(row,g):change(c['lookahead']['publication'])
    def reject(name,change,*,stationary=True,required=True,lost_admission=False):
        row=deepcopy(lost if lost_admission else protected if stationary else joined)
        p=lost_pacing if lost_admission else protected_pacing if stationary else pacing
        change(row)
        try:verify_x_junctions(row,oracle,p,require_admission=required)
        except AssertionError:rejected.append(name)
        else:raise AssertionError(('invalid admission accepted',name))
    reject('guard_entry3_cannot_replace_later_read2',lambda r:edit_read(r,90,lambda x:x.__setitem__('value',3)))
    reject('guard_wrong_pc',lambda r:edit_read(r,90,lambda x:x.__setitem__('pc',x['pc']+2)))
    reject('guard_wrong_address',lambda r:edit_read(r,90,lambda x:x.__setitem__('address',x['address']+1)))
    reject('guard_interrupts_enabled',lambda r:edit_read(r,90,lambda x:x.__setitem__('interruptsEnabled',True)))
    reject('guard_wrong_threshold_bytes',lambda r:edit_read(r,90,
        lambda x:x['binding'].__setitem__('gateBytes',x['binding']['gateBytes'].replace('8330','8230'))))
    reject('guard_sample_outside_call',lambda r:edit_read(r,90,lambda x:x.__setitem__('cycle',1)))
    reject('guard_record_missing',lambda r:[c.pop('lookahead') for c in calls(r,90)])
    reject('guard_duplicate_call',lambda r:r['actualPlanner']['completedCalls'].append(deepcopy(calls(r,90)[0])))
    reject('guard_mirrored_call_disagrees',lambda r:calls(r,90)[1]['lookahead']['selection'].__setitem__('value',3))
    # A present malformed record never silently falls back to the old scope.
    reject('optional_present_guard_still_checked',lambda r:edit_read(r,90,lambda x:x.__setitem__('value',3)),required=False)
    reject('gate3_missing_required_tail',lambda r:r['actualPlanner']['oldTailTransactions'].__setitem__(
        slice(None),[t for t in r['actualPlanner']['oldTailTransactions'] if t['generation']!=86]),stationary=False)
    def illegal_tail(r):
        transaction=deepcopy(next(t for t in joined['actualPlanner']['oldTailTransactions'] if t['generation']==86))
        transaction['countAtSelection']=transaction['countAtCommit']=2
        r['actualPlanner']['oldTailTransactions'].append(transaction)
        r['actualPlanner']['oldTailTransactions'].sort(key=lambda t:t['start'])
    reject('gate2_cannot_acquire_even_unchanged_tail',illegal_tail)
    def coherent_zero_join(r):
        # Equal103 rest and join periods happen to match; matching periods
        # cannot excuse inventing stationary endpoints at an admitted join.
        # A computed zero still publishes END_FIXED. Preserve the legal
        # three-store transaction while making only its numerical answer wrong.
        set_fixture_profile(r,86,endRate=0)
        set_fixture_profile(r,90,startRate=0)
    reject('gate3_coherent_wrong_zero_endpoints',coherent_zero_join,stationary=False)
    def coherent_positive_protected(r):
        set_fixture_profile(r,86,endRate=84,joinFlags=15)
        set_fixture_profile(r,90,startRate=84)
        for p in r['armedPrimaryPeriods']:
            if p['generation'] in (86,90):p['period']=380953
    reject('gate2_coherent_wrong_join_endpoints_and_period',coherent_positive_protected)
    reject('protected_rest_period_changed',lambda r:next(
        p for p in r['armedPrimaryPeriods'] if p['generation']==86).__setitem__('period',201259))
    def gate_used_as_pacing(r):
        set_fixture_profile(r,90,maximumRate=64)
        next(p for p in r['armedPrimaryPeriods'] if p['generation']==90)['period']=500000
    reject('later_gate2_cannot_replace_earlier_pacing3',gate_used_as_pacing)
    reject('selection3_cannot_replace_commit2',lambda r:edit_read(r,90,
        lambda x:x.__setitem__('value',3),phase='commit'),lost_admission=True)
    reject('missing_second_read_after_selection3',lambda r:edit_record(r,90,
        lambda x:x.__setitem__('commit',None)),lost_admission=True)
    reject('commit_wrong_pc',lambda r:edit_read(r,90,
        lambda x:x.__setitem__('pc',x['pc']+2),phase='commit'),lost_admission=True)
    reject('commit_unmasked',lambda r:edit_read(r,90,
        lambda x:x.__setitem__('interruptsEnabled',True),phase='commit'),lost_admission=True)
    reject('lost_admission_keeps_positive_start',lambda r:set_fixture_profile(r,90,startRate=84),lost_admission=True)
    reject('missing_endpoint_high_byte',lambda r:edit_publication(r,90,
        lambda x:x['stores'].__setitem__(slice(None),[s for s in x['stores'] if s['offset']!=pl.V_END+1])),stationary=False)
    reject('missing_fixed_store',lambda r:edit_publication(r,90,
        lambda x:x['stores'].__setitem__(slice(None),[s for s in x['stores'] if s['offset']!=0])),stationary=False)
    reject('unmasked_endpoint_byte',lambda r:edit_publication(r,90,
        lambda x:x['stores'][0].__setitem__('interruptsEnabled',True)),stationary=False)
    def split_mask(r):
        start=calls(r,90)[0]['lookahead']['commit']['cycle']
        intervals=r['actualForeground']['observedIclearIntervals']
        mask=next(i for i in intervals if i[0]<=start<i[1])
        intervals.remove(mask)
        intervals.extend(([start-1,start+2],[start+2,start+5]))
        intervals.sort()
    reject('endpoint_bytes_in_separate_masks',split_mask,stationary=False)
    absent,_=fixture(oracle)
    try:verify_x_junctions(absent,oracle,pacing,require_admission=True)
    except AssertionError:rejected.append('required_guard_cannot_use_legacy_without_reads')
    else:raise AssertionError('required admission silently accepted legacy fixture')
    # Explicit historical input still exercises its original block protocol;
    # it cannot satisfy the current two-guard qualification contract.
    legacy,legacy_pacing=fixture(oracle)
    legacy['actualPlanner']['lookaheadSchema']=LEGACY_SINGLE_READ_SCHEMA
    legacy['actualPlanner']['completedCalls']=deepcopy(joined['actualPlanner']['completedCalls'])
    legacy['actualForeground']=deepcopy(joined['actualForeground'])
    legacy_slots={s['generation']:s['slot'] for s in legacy['actualPlanner']['generations']}
    for call in lookahead_calls(legacy):
        call['writeAtEntry']=legacy_slots[call['line']]
        sample=call.pop('lookahead')['selection']
        sample['address']=sample['binding']['countAddress']=0x100+HISTORICAL_CAPACITY*pl.SLOT_SIZE+4
        raw=bytearray.fromhex(sample['binding']['gateBytes'])
        raw[4:6]=sample['address'].to_bytes(2,'little')
        sample['binding']['gateBytes']=raw.hex()
        sample['binding'].pop('schema');sample['binding'].pop('phase')
        call['lookaheadCountRead']=sample
    checked=verify_x_junctions(legacy,oracle,legacy_pacing)
    assert checked['sameTimer1HandoffCheckedJoins']==11 and checked['lookaheadCountReadsChecked']==36
    try:verify_x_junctions(legacy,oracle,legacy_pacing,require_admission=True)
    except AssertionError:rejected.append('required_guard_cannot_use_historical_single_read')
    else:raise AssertionError('current qualification accepted the historical single-read schema')
    print('Lookahead admission: retained11 joins, selection2 and selection3/commit2 rejection; rejected:',', '.join(rejected))
    return rejected


def main():
    oracles={board:declared_oracle(ROOT,board) for board in BOARDS}
    for oracle in oracles.values():
        for _,_,qa,qb,end,start,pa,pb in PAIRS:
            result=x_pair_expectation(oracle,qa,qb)
            assert (result['exitRate'],result['entryRate'])==(end,start)
            assert result['nominalConsumedPeriods']==[pa,pb]
        row,pacing=fixture(oracle)
        result=verify_x_junctions(row,oracle,pacing)
        assert result['checkedGenerations']==list(X_GENERATIONS) and len(result['joins'])==11
        assert not result['fullCaseExactPeriodProof'] and not result['armToTimerDeadlineBoundaryObserved']
    for args,expected in (((141,140,140),141),((193,194,194),193),((177,176,175),175),
                          ((177,159,158),175),((193,194,193),192),((141,140,141),141),
                          ((141,0,1),0),((141,140,0),0)):
        assert continuation_rate(*args)==expected
    oracle=oracles['RF1000']; baseline,pacing=fixture(oracle)
    rejected=[]
    def reject(name,operation):
        try:
            operation()
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError(('junction scope mutant accepted',name))
    def mutate(name,change):
        row=deepcopy(baseline);change(row)
        reject(name,lambda:verify_x_junctions(row,oracle,pacing))
    def state(row,g):return next(s for s in row['actualPlanner']['generations'] if s['generation']==g)
    def tail(row,g):return next(t for t in row['actualPlanner']['oldTailTransactions'] if t['generation']==g)
    def consistent(row,g,field,value,publication=True):
        planner=row['actualPlanner'];s=state(row,g)
        s['latest'][field]=value
        next(a for a in planner['activations'] if a['generation']==g)[field]=value
        if publication:
            s['publication'][field]=value
            for p in planner['publications']:
                if p['generation']==g:p[field]=value
        for t in planner['oldTailTransactions']:
            if t['generation']==g:
                t['after'][field]=value
                if publication:t['before'][field]=value
    mutate('coherent_wrong_asymmetric_exit',lambda r:consistent(r,14,'endRate',141,False))
    mutate('wrong_continuation_consumed_period',lambda r:next(
        p for p in r['armedPrimaryPeriods'] if p['generation']==18).__setitem__('period',228572))
    mutate('late_added_X_tail',lambda r:tail(r,14).__setitem__('end',state(r,14)['activationCycle']+1))
    mutate('tail_changes_immutable_maximum',lambda r:consistent(r,14,'maximumRate',142,False))
    mutate('prefix_end_is_not_zero',lambda r:consistent(r,-1,'endRate',1))
    mutate('prefix_end_is_not_fixed',lambda r:consistent(r,-1,'joinFlags',5))
    mutate('missing_terminal_generation',lambda r:r['actualPlanner']['generations'].pop())
    mutate('same_length_duplicate_generation',lambda r:r['actualPlanner']['generations'].__setitem__(
        -1,deepcopy(r['actualPlanner']['generations'][-2])))
    mutate('premature_queue_empty',lambda r:r['actualPlanner']['countEvents'].insert(1,dict(cycle=1,count=0,kind='retire')))
    mutate('unprotected_tail_acquire',lambda r:tail(r,14).__setitem__('countAtAcquire',2))
    mutate('terminal_tail_mutation',lambda r:r['actualPlanner']['oldTailTransactions'].append(
        dict(generation=94,line=96)))
    mutate('separate_Timer1_handoff',lambda r:state(r,18).__setitem__('activationCycle',state(r,18)['activationCycle']+101))

    document,witness=witness_fixture()
    review_geometry_root_witness(document,oracle,ROOT,witness)
    other_package=deepcopy(witness);other_package['archiveSha256']='e'*64
    reviewed=review_geometry_root_witness(document,oracle,ROOT,other_package)
    assert reviewed['sourceArchiveSha256']=='e'*64 and reviewed['g1ArchiveSha256']=='b'*64
    def change_witness(name,change):
        mutated=deepcopy(witness);change(mutated)
        reject(name,lambda:review_geometry_root_witness(document,oracle,ROOT,mutated))
    change_witness('wrong_root_ELF',lambda w:w['boards']['RF1000'].__setitem__('elfSha256','e'*64))
    change_witness('wrong_root_tested_commit',lambda w:w.__setitem__('testedMerge','e'*40))
    change_witness('wrong_root_source',lambda w:w.__setitem__('lowCountGeometrySqrtWitnessSourceSha256','e'*64))
    change_witness('missing_libc_witness',lambda w:w['boards']['RF1000'].pop('lowCountGeometrySqrt'))
    change_witness('missing_image_authentication',lambda w:w['boards']['RF1000'].pop('imageAuthentication'))
    change_witness('wrong_sqrt_result',lambda w:w['boards']['RF1000']['lowCountGeometrySqrt'].__setitem__('actualBits','0x3bd70a96'))
    change_witness('wrong_squared_midpoint',lambda w:w['boards']['RF1000']['lowCountGeometrySqrt']['midpointSquaredBounds'].__setitem__('upper','1'))
    change_witness('wrong_geometry_CALL_target',lambda w:w['boards']['RF1000']['lowCountGeometrySqrt'].__setitem__('geometryCallBytes','0e940101'))
    with tempfile.TemporaryDirectory() as directory:
        folder=Path(directory);null=folder/'null.json';null.write_text('null\n')
        run=subprocess.run([sys.executable,str(ROOT/'tools/task0032/g1_period_scope.py'),str(folder/'unused.json'),
            '--geometry-root-witness',str(null),'--output',str(folder/'unused-output.json')],capture_output=True,text=True)
        assert run.returncode and 'explicit geometry root witness must be an object' in run.stderr
        rejected.append('explicit_null_cannot_fall_back_to20')
    assert len(rejected)==21
    guarded=admission_controls(oracles['RF2000-X44'])
    assert len(guarded)==27
    print('Junction scope: four synthetic24-X chains/11 joins, asymmetric independent goldens, '
          'eight continuation cases; 21 focused controls rejected. No firmware/energy/deadline proof.')
    for name in rejected:
        print('rejected:',name)


if __name__=='__main__':
    main()
