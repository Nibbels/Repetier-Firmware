#!/usr/bin/env python3
"""Synthetic owner/energy rejection controls, not firmware timing evidence."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/task0032'))
import printline_layout as pl
from g1_energy_witness import BLOCKS, SELECTED, QueueEnergyBoundaries, verify_boundaries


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


def fixture(board):
    want = expectations(board)
    c = Memory(); base = 0x300; queue = base+pl.QUEUE_METADATA
    p = SimpleNamespace(c=c,base=base,queue=queue,clock=SimpleNamespace(vector=17),
        generations={},active_generation=None,activations=[],retirements=[],vector_before=None)
    selections, releases = [], []
    p.selections = selections
    counts = [dict(cycle=0,count=12,kind='declared')]
    irqs, consumed, edges, e_publications = [], [], [], []
    c.put(queue+4,12)
    fields = dict(startRate=(pl.V_START,2),endRate=(pl.V_END,2),maximumRate=(pl.V_MAX,2),
                  acceleration=(pl.ACCELERATION,4),remaining=(pl.REMAINING,4))
    def snapshot(slot):
        address=base+slot*pl.SLOT_SIZE
        return dict(slot=slot,address=hex(address),**{k:c.get(address+o,n) for k,(o,n) in fields.items()})
    p.snapshot = snapshot
    for slot,g in enumerate(SELECTED):
        for k,v in want[g]['profile'].items():
            offset,size=fields[k];c.put(base+slot*pl.SLOT_SIZE+offset,v,size)
        c.put(base+slot*pl.SLOT_SIZE+pl.REMAINING,1,4)
        p.generations[g]=dict(generation=g,slot=slot,latest=snapshot(slot),activationCycle=None)
    # A queued direction tag can be stale while the actual active pointer is 0.
    c.symput('StepExecutor::directionOwner',1)
    c.symput('StepExecutor::stepIntervalTicks',12345,4)
    c.symput('StepExecutor::stepClocks',9999,4,11)
    observer=QueueEnergyBoundaries(p)
    def passive(fn,*args):
        before=c.fingerprint();result=fn(*args)
        assert c.fingerprint()==before, 'observer changed CPU, memory, IRQ or event state'
        return result
    def initialize(g,at):
        state=p.generations[g];address=base+state['slot']*pl.SLOT_SIZE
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
        state=p.generations[g]
        c.put(queue+4,c.get(queue+4)-1)
        counts.append(dict(cycle=at,count=c.get(queue+4),kind='retire'))
        p.retirements.append(dict(cycle=at,generation=g,slot=state['slot'],countAfter=c.get(queue+4)))
        releases.append(dict(cycle=at+10,generation=g))
        p.active_generation=None;c.put(queue,0,2)
        c.symput('StepExecutor::queuedRate',0,2);c.symput('StepExecutor::queuedExitEnergy',0,4)
    def transient_selection(g,at):
        slot=p.generations[g]['slot'];address=base+slot*pl.SLOT_SIZE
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
        pending=passive(observer.before_vector,before,time,c.symget('StepExecutor::stepIntervalTicks',4))
        if slots:
            c.put(base+p.generations[old]['slot']*pl.SLOT_SIZE+pl.REMAINING,0,4)
            consumed.append(dict(generation=old,period=pending['before']['stepIntervalTicks']))
            c.symput('StepExecutor::queuedRate',want[old]['clock']['peak'],2)
            if old in (e for _,a,b,e in BLOCKS):
                e_publications.append(dict(cycle=time+12,kind='base',delta=1))
            else:
                edges.extend([dict(cycle=time+12,generation=old,axis='X',value=1,sign=1),
                              dict(cycle=time+43,generation=old,axis='X',value=0,sign=1)])
        action(time)
        p.vector_before=None
        step=dict(generation=old,activeGeneration=p.active_generation,primarySlots=slots)
        passive(observer.after_vector,pending,step,time+90)
        irqs.append(dict(vector=17,start=time,end=time+90,nested=False))
        # Unrelated real vector identities must not be mistaken for Timer1.
        irqs.append(dict(vector=25,start=time+92,end=time+95,nested=False))
        time+=100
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
    return row,want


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
    print(json.dumps(dict(scope=__doc__,positiveBoards=positives,negativeControls=controls,
                          passiveCpuFingerprintsUnchanged=True,firmwareExecuted=False),indent=2))
    print('PASS: four synthetic boards,',len(controls),'targeted controls; no CPU/IRQ/event mutation')


if __name__=='__main__':main()
