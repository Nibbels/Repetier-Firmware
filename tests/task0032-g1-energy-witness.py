#!/usr/bin/env python3
"""Synthetic owner/energy rejection controls, not firmware timing evidence."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/task0032'))
import printline_layout as pl
from g1_energy_witness import (BLOCKS, SELECTED, QueueEnergyBoundaries,
    project_boundaries, verify_boundaries)


def expectations(board):
    # Independent fixed one-slot endpoint data. No production profile, root,
    # observed clock or observed period supplies these expectations.
    emax, ea, et = (2560, 1536000, 25828) if board == 'RF2000v2' else (2800, 1680000, 24692)
    out = {}
    for _, a, b, e in BLOCKS:
        for g, start, end, energy, peak, maximum, accel, horizon, period in (
            (a, 0, 676, 456976, 676, 1523, 228570, 6, 47338),
            (b, 676, 0, 0, 0, 1523, 228570, 6, 47338),
            (e, 0, 0, 0, 0, emax, ea, 3, et)):
            out[g] = dict(entryRate=start, exitEnergy=end*end,
                clock=dict(ticks=energy, steps=horizon, peak=peak, epochs=0), period=period,
                profile=dict(startRate=start, endRate=end, maximumRate=maximum, acceleration=accel))
    return out


FULL_BLOCKS = ((4,6,10,12),(12,14,18,20),(20,22,26,28),(28,30,35,36),
               *BLOCKS,(68,70,74,76),(76,78,82,84),(84,86,90,92))
FULL_X = tuple(sorted({2,94} | {g for _,a,b,_ in FULL_BLOCKS for g in (a,b)}))


def full_expectations(board):
    # Independent mixed-count goldens, fixed before the synthetic RAM fixture.
    # Equal676 pairs are the preserved legacy subset; the added pairs exercise
    # both unequal directions and horizons1/6. No measured field is an input.
    xs = {2:(84,0,0,380953), 94:(1523,0,0,66946),
          6:(122,0,122,262296), 10:(122,122,0,262296),
          14:(141,0,140,228572), 18:(159,141,0,226951),
          22:(194,0,194,164949), 26:(1523,193,0,165804),
          70:(1523,0,176,181819), 74:(177,177,0,180791),
          78:(84,0,84,380953), 82:(84,84,0,380953),
          86:(103,0,103,310680), 90:(103,103,0,310680)}
    for _,a,b,_ in ((28,30,35,36),*BLOCKS):
        xs[a],xs[b] = (1523,0,676,47338),(1523,676,0,47338)
    out = {}
    for g,(maximum,start,end,period) in xs.items():
        out[g] = dict(entryRate=start,exitEnergy=end*end,
            clock=dict(ticks=end*end,steps=6 if maximum==1523 else 1,peak=end,epochs=0),period=period,
            profile=dict(startRate=start,endRate=end,maximumRate=maximum,acceleration=228570))
    maximum,acceleration,period = ((2560,1536000,25828) if board=='RF2000v2' else (2800,1680000,24692))
    for g in (4,12,20,28,36,44,52,60,68,76,84,92):
        low = g==4
        mx,pt = ((104,307693) if board=='RF2000v2' else (105,304762)) if low else (maximum,period)
        out[g] = dict(entryRate=0,exitEnergy=0,
            clock=dict(ticks=0,steps=1 if low else 3,peak=0,epochs=0),period=pt,
            profile=dict(startRate=0,endRate=0,maximumRate=mx,acceleration=acceleration))
    assert {g:out[g] for g in SELECTED} == expectations(board)
    return {g:out[g] for g in sorted(out)}


def protected_expectations(board):
    # Independent X44 protection goldens: the earlier pacing reads7/3 set
    # maxima159/84. A later admission read2 forces separate zero endpoints.
    assert board=='RF2000-X44'
    out=full_expectations(board)
    for g,maximum,period in ((86,159,201258),(90,84,380953)):
        out[g]=dict(entryRate=0,exitEnergy=0,
            clock=dict(ticks=0,steps=1,peak=0,epochs=0),period=period,
            profile=dict(startRate=0,endRate=0,maximumRate=maximum,acceleration=228570))
    assert {g:out[g] for g in SELECTED}==expectations(board)
    return out


def nominal_fixture(want, protected=False):
    # An independently declared nominal contract for the isolated validator
    # test, not an actual image/root witness or a firmware qualification.
    chains = [dict(generation=g,maximum=w['profile']['maximumRate'],entry=w['entryRate'],
                   exit=w['profile']['endRate'],nominalConsumedPeriod=w['period'])
              for g,w in want.items() if g in FULL_X]
    e_rest = [dict(generation=g,maximum=w['profile']['maximumRate'],entry=0,exit=0,
                   acceleration=w['profile']['acceleration'],nominalConsumedPeriod=w['period'])
              for g,w in want.items() if g not in FULL_X]
    result=dict(checkedNewGenerations=36,checkedNominalPeriodGenerations=list(want),
        geometryRootWitness=dict(synthetic=True),preparationScope=dict(eOnlyRestPeriods=e_rest),
        xJunctionScope=dict(checkedGenerations=list(FULL_X),chains=chains,
            joins=[dict(generations=[a,b],stationaryBarriers=[previous,following])
                   for previous,a,b,following in FULL_BLOCKS]))
    if protected:
        xscope=result['xJunctionScope']
        xscope['joins']=xscope['joins'][:-1]
        xscope['stationaryPairs']=[dict(generations=[86,90],stationaryBarriers=[84,92],
            exitRate=0,entryRate=0,nominalConsumedPeriods=[201258,380953])]
        xscope['adjacentXPairsChecked']=11
    return result


class Memory:
    def __init__(self):
        names = (('stepClocks',22),('queuedRate',2),('queuedExitEnergy',4),
                 ('queuedPrimarySteps',4),('stepIntervalTicks',4),('directionOwner',1))
        addresses = {'StepExecutor::'+name: 0x1800+i*32 for i,(name,_) in enumerate(names)}
        self.img = SimpleNamespace(sizes={'StepExecutor::'+n:s for n,s in names}, addr=addresses.__getitem__)
        self.mem, self.r = bytearray(0x2200), bytearray(range(32))
        self.cy, self.sreg, self.sp = 123, 128, 0x2100
        self.return_stack, self.events, self.writes = [1234], [(9,17)], []

    def get(self, address, size=1, signed=False):
        return int.from_bytes(self.mem[address:address+size], 'little', signed=signed)

    def symget(self, name, size=1, offset=0, signed=False):
        return self.get(self.img.addr(name)+offset, size, signed)

    def put(self, address, value, size=1):
        self.writes.append((address,value,size))
        self.mem[address:address+size] = (value & ((1<<(8*size))-1)).to_bytes(size,'little')

    def symput(self, name, value, size=1, offset=0):
        self.put(self.img.addr(name)+offset,value,size)

    def fingerprint(self):
        return (bytes(self.mem),bytes(self.r),self.cy,self.sreg,self.sp,
                tuple(self.return_stack),tuple(self.events),tuple(self.writes))


def fixture(board, full=False, protected=False):
    assert not protected or full
    want = protected_expectations(board) if protected else full_expectations(board) if full else expectations(board)
    selected = tuple(want)
    c = Memory(); base = 0x300; queue = base+pl.QUEUE_METADATA
    p = SimpleNamespace(c=c,base=base,queue=queue,clock=SimpleNamespace(vector=17),
        generations={},active_generation=None,activations=[],retirements=[],vector_before=None)
    selections, releases = [], []
    p.selections = selections
    # Preserve 12 subsequent publications in full mode. The 36-owner
    # manifest now crosses the wrap at a nonzero starting slot. Actual
    # full-ring ownership reuse has its own queue witness.
    initial_count = len(selected)-12 if full else len(selected)
    origin = pl.QUEUE_CAPACITY-initial_count if full else 0
    unpublished = len(selected)-initial_count
    counts = [dict(cycle=0,count=initial_count,kind='declared')]
    irqs, consumed, edges, e_publications = [], [], [], []
    c.put(queue+4,initial_count)
    fields = dict(startRate=(pl.V_START,2),endRate=(pl.V_END,2),maximumRate=(pl.V_MAX,2),
                  acceleration=(pl.ACCELERATION,4),remaining=(pl.REMAINING,4))
    def snapshot(slot):
        address=base+slot*pl.SLOT_SIZE
        return dict(slot=slot,address=hex(address),**{k:c.get(address+o,n) for k,(o,n) in fields.items()})
    p.snapshot = snapshot
    def stage(g,slot):
        for k,v in want[g]['profile'].items():
            offset,size=fields[k];c.put(base+slot*pl.SLOT_SIZE+offset,v,size)
        c.put(base+slot*pl.SLOT_SIZE+pl.REMAINING,1,4)
    for index,g in enumerate(selected):
        slot=(origin+index)%pl.QUEUE_CAPACITY
        stage(g,slot)
        p.generations[g]=dict(generation=g,slot=slot,latest=snapshot(slot),activationCycle=None)
    # A queued direction tag can be stale while the actual active pointer is 0.
    c.symput('StepExecutor::directionOwner',1)
    c.symput('StepExecutor::stepIntervalTicks',12345,4)
    c.symput('StepExecutor::stepClocks',9999,4,11)
    observer=QueueEnergyBoundaries(p,selected=selected)
    # Two instances of the same observer on one synthetic action timeline prove
    # that broadening retention leaves the old12 records byte-for-byte equal.
    # Production still attaches exactly one observer.
    observers=[observer]+([QueueEnergyBoundaries(p)] if full else [])
    def passive(fn,*args):
        before=c.fingerprint();result=fn(*args)
        assert c.fingerprint()==before, 'observer changed CPU, memory, IRQ or event state'
        return result
    def initialize(g,at):
        state=p.generations[g];address=base+state['slot']*pl.SLOT_SIZE
        stage(g,state['slot'])
        p.active_generation=g
        c.put(queue,address,2);c.put(queue+2,state['slot'])
        selections.append(dict(cycle=at,generation=g,slot=state['slot']))
        state['activationCycle']=at+10
        p.activations.append(dict(cycle=at+10,generation=g,**snapshot(state['slot'])))
        values=want[g]
        c.symput('StepExecutor::directionOwner',1)
        c.symput('StepExecutor::queuedRate',values['entryRate'],2)
        c.symput('StepExecutor::queuedExitEnergy',values['exitEnergy'],4)
        c.symput('StepExecutor::queuedPrimarySteps',1,4)
        c.symput('StepExecutor::stepIntervalTicks',values['period'],4)
        for key,offset,size in (('ticks',11,4),('steps',15,4),('peak',19,2),('epochs',21,1)):
            c.symput('StepExecutor::stepClocks',values['clock'][key],size,offset)
    def retire(g,at):
        nonlocal unpublished
        state=p.generations[g]
        c.put(queue+4,c.get(queue+4)-1)
        counts.append(dict(cycle=at,count=c.get(queue+4),kind='retire'))
        p.retirements.append(dict(cycle=at,generation=g,slot=state['slot'],countAfter=c.get(queue+4)))
        if unpublished:
            unpublished-=1
            c.put(queue+4,c.get(queue+4)+1)
            counts.append(dict(cycle=at+1,count=c.get(queue+4),kind='publish'))
        releases.append(dict(cycle=at+10,generation=g))
        p.active_generation=None;c.put(queue,0,2)
        c.symput('StepExecutor::queuedRate',0,2);c.symput('StepExecutor::queuedExitEnergy',0,4)
    def transient_selection(g,at):
        slot=p.generations[g]['slot'];address=base+slot*pl.SLOT_SIZE
        stage(g,slot)
        c.put(queue,address,2);c.put(queue+2,slot);p.active_generation=g
        selections.append(dict(cycle=at,generation=g,slot=slot))
        releases.append(dict(cycle=at+10,generation=g))
        c.put(queue,0,2);p.active_generation=None
    time=100
    def vector(action,slots=0):
        nonlocal time
        old=p.active_generation
        before=dict(generation=old,snapshot=snapshot(p.generations[old]['slot']) if old is not None else None)
        p.vector_before=before
        pendings=[passive(o.before_vector,before,time,c.symget('StepExecutor::stepIntervalTicks',4)) for o in observers]
        pending=pendings[0]
        if slots:
            c.put(base+p.generations[old]['slot']*pl.SLOT_SIZE+pl.REMAINING,0,4)
            consumed.append(dict(generation=old,period=pending['before']['stepIntervalTicks']))
            c.symput('StepExecutor::queuedRate',want[old]['clock']['peak'],2)
            if old not in (FULL_X if full else {g for _,a,b,_ in BLOCKS for g in (a,b)}):
                e_publications.append(dict(cycle=time+12,kind='base',delta=1))
            else:
                edges.extend([dict(cycle=time+12,generation=old,axis='X',value=1,sign=1),
                              dict(cycle=time+43,generation=old,axis='X',value=0,sign=1)])
        action(time)
        p.vector_before=None
        step=dict(generation=old,activeGeneration=p.active_generation,primarySlots=slots)
        for o,begin in zip(observers,pendings):
            passive(o.after_vector,begin,step,time+90)
        irqs.append(dict(vector=17,start=time,end=time+90,nested=False))
        # Unrelated real vector identities must not be mistaken for Timer1.
        irqs.append(dict(vector=25,start=time+92,end=time+95,nested=False))
        time+=100
    if full:
        joins={a:b for _,a,b,_ in (FULL_BLOCKS[:-1] if protected else FULL_BLOCKS)}
        for g in selected:
            if g not in joins.values():
                vector(lambda t,g=g:transient_selection(g,t+20))
                vector(lambda t,g=g:initialize(g,t+20))
            vector(lambda t:None)  # include long-period/no-consumption records
            if g in joins:
                vector(lambda t,g=g,n=joins[g]:(retire(g,t+50),initialize(n,t+65)),1)
            elif g in FULL_X:
                vector(lambda t,g=g:retire(g,t+50),1)
            else:
                vector(lambda t:None,1)  # E consumed, physical suffix pending
                vector(lambda t:None)  # another exhausted-owner wait is legal
                vector(lambda t,g=g:retire(g,t+50))
    else:
        for _,a,b,e in BLOCKS:
            vector(lambda t,g=a:transient_selection(g,t+20))
            vector(lambda t,g=a:initialize(g,t+20))
            vector(lambda t:None)  # explicit no-consumption/wait boundary
            vector(lambda t,g=a,n=b:(retire(g,t+50),initialize(n,t+65)),1)
            vector(lambda t:None)  # second X owner wait, distinct from its join
            vector(lambda t,g=b:retire(g,t+50),1)
            vector(lambda t,g=e:initialize(g,t+20))
            vector(lambda t:None,1)  # physical E suffix can retain exhausted owner
            vector(lambda t,g=e:retire(g,t+50))
    row=dict(case='xe-quarter-96',newGenerationExactPeriodProof=False,
        actualPlanner=dict(generations=list(p.generations.values()),pointerSelections=selections,
            pointerReleases=releases,countEvents=counts,activations=p.activations,retirements=p.retirements,
            physicalXYZEdges=edges),extrusion=dict(publications=e_publications),
        irqSpans=irqs,armedPrimaryPeriods=consumed,newGenerationEnergyBoundaries=passive(observer.report))
    if full:
        assert unpublished==0 and max(e['count'] for e in counts)==initial_count <= pl.QUEUE_CAPACITY
        slots = [s['slot'] for s in p.generations.values()]
        assert (pl.QUEUE_CAPACITY-1, 0) in zip(slots, slots[1:])
        return row,want,passive(observers[1].report)
    return row,want


def full_scope_controls():
    import g1_period_scope as scope
    root=Path(__file__).resolve().parents[1]
    positives=[]
    for board in scope.BOARDS:
        row,want,old_observations=fixture(board,full=True)
        nominal=nominal_fixture(want)
        oracle=scope.declared_oracle(root,board)
        expected,blocks=scope.full_energy_expectations(oracle,nominal)
        assert expected==want and blocks==FULL_BLOCKS
        checked=scope.verify_energy_scope(row,oracle,nominal)
        assert checked['initialArmsChecked']==checked['beforeConsumptionStatesChecked']==36
        assert checked['actualSameVectorJoinsChecked']==11
        assert checked['armToTimerDeadlineBoundaryObserved'] is False
        assert checked['fullCaseExactPeriodProof'] is False
        projected=project_boundaries(row)
        assert projected['newGenerationEnergyBoundaries']==old_observations
        legacy=scope.verify_energy_scope(projected,oracle,dict(checkedNewGenerations=20))
        assert legacy==checked['legacySubset']
        assert legacy['initialArmsChecked']==legacy['beforeConsumptionStatesChecked']==12
        assert legacy['actualSameVectorJoinsChecked']==4
        positives.append(dict(board=board,**checked,oldSelectionProjectionExact=True))
    original,want,old_observations=fixture('RF1000',full=True)
    oracle=scope.declared_oracle(root,'RF1000')
    nominal=nominal_fixture(want)
    controls=[]
    def reject(name,mutate):
        changed,prerequisite=deepcopy(original),deepcopy(nominal)
        mutate(changed,prerequisite)
        try: scope.verify_energy_scope(changed,oracle,prerequisite)
        except AssertionError as error: controls.append(dict(name=name,rejected=True,reason=str(error)))
        else: raise AssertionError(('invalid full energy scope accepted',name))
    def records(row):
        return row['newGenerationEnergyBoundaries']['records']
    def initial(row,g):
        return next(r for r in records(row) if any(a['generation']==g for a in r['activations']))
    def consumed(row,g):
        return next(r for r in records(row) if r['consumedGeneration']==g and r['consumedSlots'])
    reject('unequal_handoff_increase_copied_old_root',
           lambda r,n:initial(r,18)['after'].__setitem__('queuedRate',140))
    reject('unequal_handoff_decrease_copied_old_root',
           lambda r,n:initial(r,26)['after'].__setitem__('queuedRate',194))
    reject('low_x_keeps_high_horizon',lambda r,n:initial(r,14)['after']['clock'].__setitem__('steps',6))
    reject('high_x_uses_consumed_count_as_horizon',lambda r,n:initial(r,26)['after']['clock'].__setitem__('steps',1))
    reject('low_e_keeps_high_horizon',lambda r,n:initial(r,4)['after']['clock'].__setitem__('steps',3))
    reject('low_x_wrong_energy_same_root',lambda r,n:initial(r,14)['after']['clock'].__setitem__('ticks',19601))
    def remove_wait(r,n):
        wait=next(q for q in records(r) if q['before']['generation']==q['after']['generation']==2
                  and not q['consumedSlots'])
        records(r).remove(wait)
    reject('first_generation_wait_omitted',remove_wait)
    reject('first_generation_initial_arm_omitted',lambda r,n:records(r).remove(initial(r,2)))
    reject('terminal_generation_consumption_omitted',lambda r,n:records(r).remove(consumed(r,94)))
    reject('terminal_rest_denominator_used_as_clock_root',lambda r,n:initial(r,94)['after']['clock'].__setitem__('peak',478))
    reject('terminal_retirement_retains_reserve',lambda r,n:consumed(r,94)['after'].__setitem__('queuedExitEnergy',1))
    reject('full_scope_without_root_prerequisite',lambda r,n:n.pop('geometryRootWitness'))
    reject('full_scope_with_only_twenty_nominal_proofs',lambda r,n:n.__setitem__('checkedNewGenerations',20))
    reject('unknown_partial_energy_selection',lambda r,n:r['newGenerationEnergyBoundaries']['selectedGenerations'].pop())
    reject('full_selection_with_only_legacy_records',
           lambda r,n:r['newGenerationEnergyBoundaries'].__setitem__('records',deepcopy(old_observations['records'])))
    def remove_transient(r,n):
        transient=records(r)[0]
        assert transient['before']['generation'] is transient['after']['generation'] is None
        assert not transient['activations']
        assert any(transient['start']<=s['cycle']<transient['end'] and s['generation']==2
                   for s in r['actualPlanner']['pointerSelections'])
        records(r).remove(transient)
    reject('full_scope_transient_pointer_selection_omitted',remove_transient)
    return positives,controls


def protected_scope_controls():
    """One protected pair, all36 owners and the unchanged old12 projection."""
    import g1_period_scope as scope
    root=Path(__file__).resolve().parents[1]
    original,want,old_observations=fixture('RF2000-X44',full=True,protected=True)
    nominal=nominal_fixture(want,protected=True)
    oracle=scope.declared_oracle(root,'RF2000-X44')
    expected,blocks=scope.full_energy_expectations(oracle,nominal)
    assert expected==want and blocks==FULL_BLOCKS[:-1]
    checked=scope.verify_energy_scope(original,oracle,nominal)
    assert checked['initialArmsChecked']==checked['beforeConsumptionStatesChecked']==36
    assert checked['actualSameVectorJoinsChecked']==10
    assert checked['armToTimerDeadlineBoundaryObserved'] is False
    assert checked['fullCaseExactPeriodProof'] is False
    projected=project_boundaries(original)
    assert projected['newGenerationEnergyBoundaries']==old_observations
    assert scope.verify_energy_scope(projected,oracle,dict(checkedNewGenerations=20))==checked['legacySubset']
    def records(row):
        return row['newGenerationEnergyBoundaries']['records']
    def initial(row,g):
        return next(r for r in records(row) if any(a['generation']==g for a in r['activations']))
    def consumed(row,g):
        return next(r for r in records(row) if r['consumedGeneration']==g and r['consumedSlots'])
    assert consumed(original,86)['after']['generation'] is None
    assert consumed(original,86)['end']<initial(original,90)['start']
    assert [(want[g]['profile']['maximumRate'],want[g]['period'],want[g]['clock']['peak'])
            for g in (86,90)]==[(159,201258,0),(84,380953,0)]
    controls=[]
    def reject(name,mutate):
        changed,prerequisite=deepcopy(original),deepcopy(nominal)
        mutate(changed,prerequisite)
        try:scope.verify_energy_scope(changed,oracle,prerequisite)
        except AssertionError as error:controls.append(dict(name=name,rejected=True,reason=str(error)))
        else:raise AssertionError(('invalid protected energy scope accepted',name))
    def xscope(n):return n['xJunctionScope']
    reject('protected_pair_missing_from_complete_census',lambda r,n:xscope(n)['stationaryPairs'].clear())
    reject('protected_pair_duplicated',lambda r,n:xscope(n)['stationaryPairs'].append(
        deepcopy(xscope(n)['stationaryPairs'][0])))
    reject('protected_pair_also_claimed_as_join',lambda r,n:xscope(n)['joins'].append(
        dict(generations=[86,90],stationaryBarriers=[84,92])))
    reject('protected_pair_wrong_stationary_barrier',lambda r,n:xscope(n)['stationaryPairs'][0].__setitem__(
        'stationaryBarriers',[76,92]))
    reject('protected_scope_claims_only_ten_pairs',lambda r,n:xscope(n).__setitem__('adjacentXPairsChecked',10))
    def coherent_wrong_nominal_join(r,n):
        for c in xscope(n)['chains']:
            if c['generation']==86:c.update(exit=84,nominalConsumedPeriod=380953)
            if c['generation']==90:c.update(entry=84)
        xscope(n)['stationaryPairs'][0].update(exitRate=84,entryRate=84,
            nominalConsumedPeriods=[380953,380953])
    reject('protected_pair_coherent_nonzero_nominal_endpoints',coherent_wrong_nominal_join)
    reject('protected_pair_nominal_period_copy_disagrees',lambda r,n:xscope(n)['stationaryPairs'][0].__setitem__(
        'nominalConsumedPeriods',[201259,380953]))
    def coherent_wrong_period(r,n):
        for q in records(r):
            for side in ('before','after'):
                if q[side]['generation']==86:q[side]['stepIntervalTicks']=201259
            if q['consumedGeneration']==86 and q['consumedSlots']:q['consumedPeriod']=201259
        next(p for p in r['armedPrimaryPeriods'] if p['generation']==86)['period']=201259
    reject('protected_coherent_consumed_and_armed_period_wrong',coherent_wrong_period)
    def coherent_wrong_positive_end(r,n):
        for q in records(r):
            for side in ('before','after'):
                if q[side]['generation']==86:
                    q[side]['profile']['endRate']=84
                    q[side]['clock'].update(ticks=7056,peak=84)
                    q[side]['queuedExitEnergy']=7056
            if q['consumedGeneration']==86:q['oldSlotAfter']['endRate']=84
            for a in q['activations']:
                if a['generation']==86:a['endRate']=84
        next(s for s in r['actualPlanner']['generations'] if s['generation']==86)['latest']['endRate']=84
        next(a for a in r['actualPlanner']['activations'] if a['generation']==86)['endRate']=84
    reject('protected_coherent_positive_exit_energy_and_profile',coherent_wrong_positive_end)
    reject('protected_second_owner_initial_arm_missing',lambda r,n:records(r).remove(initial(r,90)))
    reject('protected_first_retirement_retains_rate',lambda r,n:consumed(r,86)['after'].__setitem__('queuedRate',84))
    def remove_wait(r,n):
        wait=next(q for q in records(r) if q['before']['generation']==q['after']['generation']==90
                  and not q['consumedSlots'])
        records(r).remove(wait)
    reject('protected_second_owner_wait_missing',remove_wait)
    def remove_transient(r,n):
        transient=next(q for q in records(r) if q['before']['generation'] is q['after']['generation'] is None
            and any(q['start']<=s['cycle']<q['end'] and s['generation']==90
                    for s in r['actualPlanner']['pointerSelections']))
        records(r).remove(transient)
    reject('protected_second_owner_transient_selection_missing',remove_transient)
    return dict(board='RF2000-X44',**checked,oldSelectionProjectionExact=True),controls


def historical_root_import_control():
    # A historical --root names the producer sources, not a replacement for
    # the current validator. Reproduce the former lazy-import collision in a
    # fresh Python process so this test's imports cannot mask the failure.
    row,want=fixture('RF1000')
    oracle=dict(derivation=dict(join=676,xMaximum=1523,xAcceleration=228570,xBoundaryRoots=[676,0]),
                periods=[47338,47338],eMaximum=2800,eAcceleration=1680000,ePeriod=24692)
    program='''import json,sys
sys.dont_write_bytecode=True
sys.path.insert(0,sys.argv[1])
import g1_period_scope as scope
sys.path.insert(0,sys.argv[2])
row,oracle=json.load(sys.stdin)
print(json.dumps(scope.verify_energy_scope(row,oracle,dict(checkedNewGenerations=20))))
'''
    with tempfile.TemporaryDirectory(prefix='task0032-producer-root-') as directory:
        Path(directory,'g1_energy_witness.py').write_text(
            "raise RuntimeError('historical producer replaced current validator')\n")
        result=subprocess.run([sys.executable,'-c',program,
            str(Path(__file__).resolve().parents[1]/'tools/task0032'),directory],
            input=json.dumps([row,oracle]),text=True,capture_output=True,check=True)
    assert json.loads(result.stdout)==verify_boundaries(row,want)


def main():
    positives=[]
    for board in ('RF1000','RF2000','RF2000v2','RF2000-X44'):
        row,want=fixture(board)
        positives.append(dict(board=board,**verify_boundaries(row,want)))
    original,want=fixture('RF1000')
    records=original['newGenerationEnergyBoundaries']['records']
    init=next(i for i,r in enumerate(records) if any(a['generation']==38 for a in r['activations']))
    hand=next(i for i,r in enumerate(records) if r['consumedGeneration']==38 and r['consumedSlots'])
    consume_b=next(i for i,r in enumerate(records) if r['consumedGeneration']==42 and r['consumedSlots'])
    controls=[]
    def reject(name,mutate):
        changed=deepcopy(original);mutate(changed)
        try: verify_boundaries(changed,want)
        except AssertionError as error: controls.append(dict(name=name,rejected=True,reason=str(error)))
        else: raise AssertionError(('invalid boundary accepted',name))
    def item(row,index=init,side='after'):
        return row['newGenerationEnergyBoundaries']['records'][index][side]
    reject('inherited_rate_lost',lambda r:item(r,hand).__setitem__('queuedRate',0))
    reject('exit_reserve_lost',lambda r:item(r).__setitem__('queuedExitEnergy',0))
    # floor(sqrt(457140)) is still 676: the old period-only test misses this.
    reject('non_square_wrong_energy_same_root_period',lambda r:item(r)['clock'].__setitem__('ticks',457140))
    reject('wrong_reserve_same_period',lambda r:item(r).__setitem__('queuedExitEnergy',457140))
    reject('armed_root_wrong',lambda r:item(r)['clock'].__setitem__('peak',675))
    reject('horizon_is_not_consumed_count',lambda r:item(r)['clock'].__setitem__('steps',1))
    reject('suspended_epoch_misclassified_as_armed',lambda r:item(r)['clock'].__setitem__('epochs',2))
    reject('wrong_first_armed_period',lambda r:item(r).__setitem__('stepIntervalTicks',47339))
    reject('old_generation_used_for_new_owner',lambda r:item(r,hand).__setitem__('generation',38))
    reject('new_generation_used_for_old_consumption',lambda r:r['newGenerationEnergyBoundaries']['records'][hand].__setitem__('consumedGeneration',42))
    reject('wrong_active_pointer',lambda r:item(r,hand).__setitem__('activePointer','0x300'))
    reject('wrong_read_index',lambda r:item(r,hand).__setitem__('readIndex',0))
    reject('wrong_primary_total',lambda r:item(r).__setitem__('queuedPrimarySteps',2))
    reject('stationary_retirement_retains_rate',lambda r:item(r,consume_b).__setitem__('queuedRate',676))
    reject('stationary_retirement_retains_exit_reserve',lambda r:item(r,consume_b).__setitem__('queuedExitEnergy',456976))
    reject('numerical_end_rate_changed_after_activation',lambda r:item(r,hand,'before')['profile'].__setitem__('endRate',675))
    reject('old_numeric_endpoint_changed_in_join_vector',lambda r:r['newGenerationEnergyBoundaries']['records'][hand]['oldSlotAfter'].__setitem__('endRate',675))
    reject('old_numeric_endpoint_changed_at_retire',lambda r:r['newGenerationEnergyBoundaries']['records'][consume_b]['oldSlotAfter'].__setitem__('startRate',675))
    reject('preconsumption_energy_changed',lambda r:item(r,hand,'before')['clock'].__setitem__('ticks',457140))
    def inconsistent_same_owner(r):
        q=r['newGenerationEnergyBoundaries']['records'][init+1]
        q['consumedSlots']=1;q['consumedPeriod']=47338;q['oldSlotAfter']['remaining']=0
    reject('same_owner_after_slot_disagrees',inconsistent_same_owner)
    reject('missing_wait_snapshot',lambda r:r['newGenerationEnergyBoundaries']['records'].pop(init+1))
    reject('snapshot_at_marker_not_vector_end',lambda r:r['newGenerationEnergyBoundaries']['records'][init].__setitem__('end',records[init]['activations'][0]['cycle']+1))
    reject('missing_transient_selection_boundary',lambda r:r['newGenerationEnergyBoundaries']['records'].pop(0))
    def coherent_wrong_period(r):
        for q in r['newGenerationEnergyBoundaries']['records']:
            for side in ('before','after'):
                if q[side]['generation']==38:q[side]['stepIntervalTicks']=47339
            if q['consumedGeneration']==38 and q['consumedSlots']:q['consumedPeriod']=47339
        next(p for p in r['armedPrimaryPeriods'] if p['generation']==38)['period']=47339
    reject('coherent_consumed_and_armed_period_wrong',coherent_wrong_period)
    def coherent_wrong_owner(r):
        q=r['newGenerationEnergyBoundaries']['records'][hand]
        q['after']=deepcopy(q['before'])
        q['after']['profile']['remaining']=0
        q['after']['queuedRate']=676
        q['consumedGeneration']=42
        # Both X periods are 47338: matching numbers cannot identify their owner.
        q['consumedPeriod']=q['after']['stepIntervalTicks']=47338
    reject('coherent_equal_period_wrong_generation',coherent_wrong_owner)
    def shifted_consumption(r):
        rs=r['newGenerationEnergyBoundaries']['records']
        earlier=rs[consume_b-1];actual=rs[consume_b]
        assert earlier['before']['generation']==earlier['after']['generation']==42
        earlier['consumedSlots']=1;earlier['consumedPeriod']=47338
        earlier['oldSlotAfter']['remaining']=earlier['after']['profile']['remaining']=0
        earlier['after']['queuedRate']=0
        actual['before']['profile']['remaining']=0;actual['before']['queuedRate']=0
        actual['consumedSlots']=0;actual['consumedPeriod']=None
    reject('coherent_consumption_shifted_to_earlier_wait',shifted_consumption)
    reject('e_base_publication_owner_changed',lambda r:r['extrusion']['publications'][0].__setitem__('cycle',records[hand]['start']+12))
    full_positives,full_controls=full_scope_controls()
    protected_positive,protected_controls=protected_scope_controls()
    historical_root_import_control()
    assert len(controls)==27 and len(full_controls)==16 and len(protected_controls)==13
    print(json.dumps(dict(scope=__doc__,positiveBoards=positives,negativeControls=controls,
                          fullPositiveBoards=full_positives,fullNegativeControls=full_controls,
                          protectedPositive=protected_positive,protectedNegativeControls=protected_controls,
                          historicalProducerRootKeepsCurrentValidator=True,
                          passiveCpuFingerprintsUnchanged=True,firmwareExecuted=False),indent=2))
    print('PASS: four synthetic boards,',len(controls),'retained and',len(full_controls),
          'full-scope controls plus',len(protected_controls),
          'protected-pair controls; exact legacy projection; no CPU/IRQ/event mutation')


if __name__=='__main__':main()
