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
    digest, review_geometry_root_witness, verify_x_junctions, x_pair_expectation)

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


def fixture(oracle):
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
        snapshot=dict(slot=i%24,address=hex(0x100+65*(i%24)),maximumRate=maximum,
            acceleration=AX if axis==0 else oracle['eAcceleration'],startRate=start,
            endRate=after_end if prefix else 0,joinFlags=7 if prefix else 13,
            flags=2 if prefix else 0,primaryAxis=axis,remaining=144 if prefix else 1,
            deltaSigned=[144,0,0,0] if prefix else deepcopy(specs[g]['deltaSigned']),
            task=0,leadGain=0 if prefix or axis==3 else 163,immutableHex='synthetic-'+str(g))
        activation=previous_retirement+(10 if g in second else 500)
        retirement=activation+200
        publication=0 if prefix else (i-2)*100
        state=dict(generation=g,publication=deepcopy(snapshot),latest=deepcopy(snapshot),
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
    for snapshot in snapshots:
        snapshot.update(values)


def admission_fixture(oracle,protected=False):
    """Add actual-read-shaped inputs; keep the retained11-join fixture intact."""
    row,pacing=fixture(oracle)
    planner=row['actualPlanner'];states={s['generation']:s for s in planner['generations']}
    order=[s['line'] for s in oracle['expected'] if s['primarySteps']]
    name='MotionPlanner::updateLookahead(MoveQueue&) [clone .constprop.synthetic]'
    address=0x100+pl.QUEUE_METADATA+4
    binding=dict(function=name,start=0x20000,bytes=32,readPc=0x20002,countAddress=address,
        gateBytes=(bytes.fromhex('f8948091')+address.to_bytes(2,'little')+bytes.fromhex('833008f402c0')).hex())
    planner['completedCalls']=[]
    row['actualForeground']=dict(completedCalls={name:[]},foregroundSlices=[],observedIclearIntervals=[])
    for state in planner['generations']:
        state['slot']=state['publication']['slot']
    for g in order:
        publication=states[g]['publicationCycle']
        sample=dict(cycle=publication-60,pc=binding['readPc'],address=address,value=3,
                    interruptsEnabled=False,binding=deepcopy(binding))
        item=dict(kind='MotionPlanner::updateLookahead(',line=g,countAtEntry=3,
                  activeAtEntry='0x0',readAtEntry=0,writeAtEntry=states[g]['publication']['slot'],
                  lookaheadCountRead=sample)
        planner['completedCalls'].append(dict(start=publication-80,end=publication-5,
                                              callerRestored=True,**deepcopy(item)))
        row['actualForeground']['completedCalls'][name].append(dict(start=publication-80,
            end=publication-5,returnPc=0x21000,depth=1,planner=deepcopy(item)))
        row['actualForeground']['foregroundSlices'].append([publication-80,publication-5])
        row['actualForeground']['observedIclearIntervals'].append([publication-61,publication-55])
    if protected:
        # Fixed X44 guard regression: geometry sampled3 for G90, but the
        # later protected lookahead read sampled2. The old entry read stays3.
        for g,occupancy,maximum,period in ((86,7,159,201258),(90,3,84,380953)):
            set_fixture_profile(row,g,maximumRate=maximum,startRate=0,endRate=0,joinFlags=13)
            next(p for p in row['armedPrimaryPeriods'] if p['generation']==g)['period']=period
            next(p for p in pacing['checkedMaxima'] if p['generation']==g).update(
                occupancy=occupancy,independentMaximum=maximum)
        planner['oldTailTransactions']=[t for t in planner['oldTailTransactions'] if t['generation']!=86]
        for call in planner['completedCalls']:
            if call['line']==90:call['lookaheadCountRead']['value']=2
        for call in row['actualForeground']['completedCalls'][name]:
            if call['planner']['line']==90:call['planner']['lookaheadCountRead']['value']=2
        publication=states[90]['publicationCycle']
        planner['countEvents'][1:1]=[dict(cycle=publication-70,count=2,kind='retire'),
                                     dict(cycle=publication,count=3,kind='publish')]
        activation=states[86]['retirementCycle']+120
        states[90]['activationCycle']=activation
        next(a for a in planner['activations'] if a['generation']==90)['cycle']=activation
        next(a for a in planner['pointerSelections'] if a['generation']==90)['cycle']=activation-5
        row['irqSpans'].append(dict(vector=17,nested=False,start=activation-10,end=activation+1))
        row['irqSpans'].sort(key=lambda i:i['start'])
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
    rejected=[]
    def calls(row,g):
        planner=next(c for c in row['actualPlanner']['completedCalls'] if c['line']==g)
        foreground=next(c['planner'] for rs in row['actualForeground']['completedCalls'].values()
                        for c in rs if c['planner']['line']==g)
        return planner,foreground
    def edit_read(row,g,change):
        for c in calls(row,g):change(c['lookaheadCountRead'])
    def reject(name,change,*,stationary=True,required=True):
        row=deepcopy(protected if stationary else joined)
        p=protected_pacing if stationary else pacing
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
    reject('guard_record_missing',lambda r:[c.pop('lookaheadCountRead') for c in calls(r,90)])
    reject('guard_duplicate_call',lambda r:r['actualPlanner']['completedCalls'].append(deepcopy(calls(r,90)[0])))
    reject('guard_mirrored_call_disagrees',lambda r:calls(r,90)[1]['lookaheadCountRead'].__setitem__('value',3))
    # A present malformed record never silently falls back to the old scope.
    reject('optional_present_guard_still_checked',lambda r:edit_read(r,90,lambda x:x.__setitem__('value',3)),required=False)
    reject('gate3_missing_required_tail',lambda r:r['actualPlanner']['oldTailTransactions'].__setitem__(
        slice(None),[t for t in r['actualPlanner']['oldTailTransactions'] if t['generation']!=86]),stationary=False)
    def illegal_tail(r):
        state=next(s for s in r['actualPlanner']['generations'] if s['generation']==86)
        pub=next(s['publicationCycle'] for s in r['actualPlanner']['generations'] if s['generation']==90)
        r['actualPlanner']['oldTailTransactions'].append(dict(generation=86,line=90,start=pub-30,end=pub-10,
            before=deepcopy(state['publication']),after=deepcopy(state['publication']),
            countAtAcquire=2,countAtRelease=2,becameFollowing=False))
        r['actualPlanner']['oldTailTransactions'].sort(key=lambda t:t['start'])
    reject('gate2_cannot_acquire_even_unchanged_tail',illegal_tail)
    def coherent_zero_join(r):
        # Equal103 rest and join periods happen to match; matching periods
        # cannot excuse inventing stationary endpoints at an admitted join.
        set_fixture_profile(r,86,endRate=0,joinFlags=13)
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
    absent,_=fixture(oracle)
    try:verify_x_junctions(absent,oracle,pacing,require_admission=True)
    except AssertionError:rejected.append('required_guard_cannot_use_legacy_without_reads')
    else:raise AssertionError('required admission silently accepted legacy fixture')
    print('Lookahead admission: retained11 joins and protected10+1 pair, pacing3/read2; rejected:',', '.join(rejected))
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
    assert len(guarded)==17
    print('Junction scope: four synthetic24-X chains/11 joins, asymmetric independent goldens, '
          'eight continuation cases; 21 focused controls rejected. No firmware/energy/deadline proof.')
    for name in rejected:
        print('rejected:',name)


if __name__=='__main__':
    main()
