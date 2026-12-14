#!/usr/bin/env python3
"""Synthetic raw-event rejection controls; no firmware or timer simulation."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
from types import MethodType

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/task0032'))
from printline_layout import QUEUE_CAPACITY
from g1_energy_witness import QueueEnergyBoundaries,timer_commit_layout,verify_timer_commits

D162_CAPACITY = 24


def load_fixture(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tests'/('task0032-g1-'+name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


energy_fixture=load_fixture('energy-witness')
queue_fixture=load_fixture('queue-witness')


class Image:
    """Instruction/byte fixture only. No execute, dispatch or timer methods."""
    def __init__(self):
        self.symbols={};self.sizes={};self.code={};self.flash=bytearray(0x21000)
        add_timer_image(self)

    def addr(self,name):return self.symbols[name]&0xffff

    def find(self,part):
        names=[n for n in self.symbols if part in n and self.sizes[n] and self.symbols[n]<0x40000]
        assert len(names)==1
        return self.symbols[names[0]]


def add_timer_image(image):
    names={'__vector_17':(0x3000,0x300),'StepExecutor::performQueueMove()':(0x4000,0x100),
           'StepExecutor::correctionDeadline()':(0x4200,0x80),
           'StepExecutor::armQueuedEnergy(PrintLine&)':(0x4400,0x100),
           'long StepExecutor::performMove<(unsigned char)1>(PrintLine*)':(0x4800,0x200),
           'StepExecutor::stepIntervalTicks':(0x1800,4),'stepperWait':(0x1840,4),
           'StepExecutor::stepClocks':(0x1880,22),'StepExecutor::queuedRate':(0x18c0,2),
           'StepExecutor::queuedExitEnergy':(0x18d0,4),'StepExecutor::queuedPrimarySteps':(0x18e0,4)}
    names.setdefault('StepExecutor::directionOwner',(0x18f0,1))
    for name,(address,size) in names.items():
        if name not in image.symbols:image.symbols[name]=address;image.sizes[name]=size
    image.find=MethodType(Image.find,image)
    def emit(pc,op,args,raw):
        data=bytes.fromhex(raw) if isinstance(raw,str) else raw
        image.code[pc]=(len(data),op,args,'')
        image.flash[pc:pc+len(data)]=data
    def memory(pc,op,address,reg):
        word=(0x9200 if op=='sts' else 0x9000)|(reg<<4)
        operands=(hex(address),'r'+str(reg)) if op=='sts' else ('r'+str(reg),hex(address))
        emit(pc,op,operands,word.to_bytes(2,'little')+address.to_bytes(2,'little'))
    def flag(pc):emit(pc,'sbis',('0x16','1'),'b19b')
    for name,(pc,_) in names.items():
        if name.endswith(')') or name=='__vector_17':emit(pc,'nop',(),'0000')
    for low in (0x3040,0x3090):
        emit(low-2,'cli',(),'f894')
        memory(low,'lds',0x84,24);memory(low+4,'lds',0x85,25)
        sub,raw=('0x80','8058') if low==0x3040 else ('0x60','8056')
        emit(low+8,'subi',('r24',sub),raw);emit(low+10,'sbci',('r25','0xff'),'9f4f')
        emit(low+12,'cp',('r24','r18'),'8217');emit(low+14,'cpc',('r25','r19'),'9307')
        emit(low+16,'brcc',('.+2',),'08f4');emit(low+18,'movw',('r24','r18'),'c901')
        memory(low+20,'sts',0x89,25);memory(low+24,'sts',0x88,24)
        flag(low+28);flag(low+38)
    memory(0x3008,'sts',0x6f,24);memory(0x3010,'sts',0x89,25);memory(0x3014,'sts',0x88,24)
    flag(0x3018);memory(0x31e0,'sts',0x6f,24)
    for pc,target in ((0x3140,0x4000),(0x3148,0x4200)):
        emit(pc,'call',(hex(target),),bytes.fromhex('0e94')+(target//2).to_bytes(2,'little'))
    for low in (0x4020,0x4820):
        memory(low,'lds',0x84,16);memory(low+4,'lds',0x85,17)
    for i in range(4):memory(0x4420+4*i,'sts',image.addr('StepExecutor::stepIntervalTicks')+i,22+i)


def fixture(protected=False,late_arm=None,wrong_last_continuation=False,invent_protected_transfer=False,
            g70_equal_pair=False):
    """Declare complete raw events from fixed goldens and absolute targets.

    Period/energy goldens are reused from the existing independent host test.
    Long targets are partitioned algebraically into32769-tick intervals and
    a last interval, never by running HAL, an AVR or the verifier's recurrence.
    Sparse instruction bytes bind access identity; they are not executed.
    """
    image=Image();layout=timer_commit_layout(image)
    want=(energy_fixture.protected_expectations('RF2000-X44') if protected else
          energy_fixture.full_expectations('RF1000'))
    if g70_equal_pair:
        assert not protected
        # Reuse the independently fixed legacy676 pair for the actual G70
        # regression; the default mixed-count/asymmetric fixture is unchanged.
        want[70]=deepcopy(want[38]);want[74]=deepcopy(want[42])
    blocks=energy_fixture.FULL_BLOCKS[:-1] if protected else energy_fixture.FULL_BLOCKS
    joins={a:b for _,a,b,_ in blocks};selected=list(want)
    if invent_protected_transfer:
        assert protected
        joins[86]=90  # Corrupt only observed behavior; keep the ten approved blocks/goldens.
    # Exercise wrap with the 36-owner manifest. The d162 observation below
    # retains its exact historical 24-slot positions and G70 slot 5.
    origin = 0 if g70_equal_pair else QUEUE_CAPACITY-2
    capacity = D162_CAPACITY if g70_equal_pair else QUEUE_CAPACITY
    states={g:dict(generation=g,slot=(origin+i)%capacity,expected=dict(primarySteps=1,
        primaryAxis=0 if g in energy_fixture.FULL_X else 3),activationCycle=None) for i,g in enumerate(selected)}
    planner=dict(generations=list(states.values()),pointerSelections=[],pointerReleases=[],
        activations=[],retirements=[],physicalXYZEdges=[])
    row=dict(case='xe-quarter-96',actualPlanner=planner,irqSpans=[],extrusion=dict(publications=[]),
        actualForeground=dict(observedIclearIntervals=[]),newGenerationEnergyBoundaries=dict(
        selectedGenerations=selected,records=[]))
    binding=layout['observerBinding'];period_address=binding['periodAddress']
    epoch=1000;prior=1500;rest=0;active=None;remaining_tops=[];target=None
    def snapshot(g):return dict(generation=g,stepIntervalTicks=want[g]['period'] if g is not None else 0)
    def record(new=None,consume=False,next_top=None,last=False):
        nonlocal epoch,prior,rest,active,remaining_tops,target
        old=active;start=epoch+10
        role='wait' if rest else 'transfer' if consume and new is not None else 'start' if new is not None else 'stationary'
        if new is not None:
            nominal=want[new]['period']+(80 if consume else 0)
            target=epoch+nominal+1
            chunks=max(0,1+(nominal-65280)//32769)
            remaining_tops=[32768]*chunks+[nominal-chunks*32769]
            requested=remaining_tops.pop(0)
        elif role=='wait':
            nominal=target-epoch-1;requested=next_top
            if wrong_last_continuation and last:requested+=1
        else:
            nominal=1000;requested=1000
        long=role!='stationary';guard_pc=0x3040 if long else 0x3090
        guard_phase=(nominal+10 if new==late_arm and new is not None else 200 if long else 1000)
        top=max(requested,guard_phase+(128 if long else 160));after=new if new is not None else old if role=='wait' else None
        end=epoch+guard_phase+80
        r=dict(start=start,end=end,before=snapshot(old),after=snapshot(after),
            consumedGeneration=old,consumedSlots=int(consume),consumedPeriod=want[old]['period'] if consume else None,
            activations=[],retirements=[])
        if consume:
            event=dict(cycle=epoch+70,generation=old,axis='X',value=1,sign=1)
            if old in energy_fixture.FULL_X:planner['physicalXYZEdges'].append(event)
            else:row['extrusion']['publications'].append(dict(cycle=epoch+70,kind='base',delta=1))
            retired=dict(cycle=epoch+85,generation=old);r['retirements'].append(retired)
            planner['retirements'].append(retired);planner['pointerReleases'].append(dict(cycle=epoch+86,generation=old))
        if new is not None:
            planner['pointerSelections'].append(dict(cycle=epoch+90,generation=new,slot=states[new]['slot']))
            activated=dict(cycle=epoch+92,generation=new)
            planner['activations'].append(activated);r['activations'].append(activated)
            states[new]['activationCycle']=epoch+92
        def owned(phase):return old if phase<86 or not consume and new is None else new if new is not None and phase>=90 else None
        def event(pc,address,value,phase,write=False,g=None):
            if g is None:g=owned(phase)
            return dict(cycle=epoch+phase,instructionStartCycle=epoch+phase-(2 if write else 1),
                relativeCycle=phase-10,pc=pc,address=address,value=value,generation=g,
                slot=states[g]['slot'] if g is not None else None)
        reads=[event(0x3018,0x36,0,43)]
        if consume:
            reads += [event(0x4820,0x84,80,80,g=old),event(0x4824,0x85,0,82,g=old)]
        reads += [event(guard_pc,0x84,guard_phase&255,guard_phase),
                  event(guard_pc+4,0x85,guard_phase>>8,guard_phase+2),
                  event(guard_pc+28,0x36,0,guard_phase+14),
                  event(guard_pc+38,0x36,0,guard_phase+17)]
        writes=[event(0x3008,0x6f,0,20,True),event(0x3010,0x89,61000>>8,40,True),
                event(0x3014,0x88,61000&255,42,True),event(guard_pc+20,0x89,top>>8,guard_phase+11,True),
                event(guard_pc+24,0x88,top&255,guard_phase+13,True),event(0x31e0,0x6f,2,guard_phase+40,True)]
        def call(symbol,function,return_pc,value,entry,resume,entry_owner,return_owner):
            def owner(g):return dict(generation=g,slot=states[g]['slot'] if g is not None else None)
            return dict(symbol=symbol,function=function,returnPc=return_pc,depth=6,resumePc=return_pc,
                resumeDepth=6,entryCycle=epoch+entry,resumeCycle=epoch+resume,
                entryOwner=owner(entry_owner),returnOwner=owner(return_owner),
                returnAbiHex=value.to_bytes(4,'little').hex(),returnValue=value)
        calls=[]
        if role!='wait':calls.append(call('StepExecutor::performQueueMove()',0x4000,0x3144,nominal,60,130,old,after))
        if long:calls.append(call('StepExecutor::correctionDeadline()',0x4200,0x314c,0,150,180,after,after))
        publications=[]
        if new is not None:
            period=want[new]['period'];data=period.to_bytes(4,'little')
            stores=[event(0x4420+4*i,period_address+i,data[i],100+2*i,True,g=new) for i in range(4)]
            publications=[dict(generation=new,slot=states[new]['slot'],publicationNumber=1,
                cycle=stores[-1]['cycle'],period=period,stores=stores,
                clockTicks=want[new]['clock']['ticks'],clockPeak=want[new]['clock']['peak'])]
        following=epoch+top+1
        next_rest=max(target-following,0) if after is not None else 0
        r['timerCommit']=dict(observationOnly=True,deadlineValidated=False,binding=deepcopy(binding),
            compareEpoch=epoch,priorTop=prior,stepperWaitBefore=rest,reads=reads,writes=writes,calls=calls,
            periodPublications=publications,stepperWaitAfter=next_rest,finalTop=top,nextCompareEpoch=following)
        row['newGenerationEnergyBoundaries']['records'].append(r)
        row['irqSpans'].append(dict(vector=17,nested=False,start=start,end=end))
        row['actualForeground']['observedIclearIntervals'].append([start,end])
        epoch,prior,rest,active=following,top,next_rest,after
    for g in selected:
        if active is None:record(new=g)
        assert active==g
        while remaining_tops:
            t=remaining_tops.pop(0);record(next_top=t,last=not remaining_tops)
        record(new=joins.get(g),consume=True)
    assert active is None and rest==0
    return row,want,blocks,layout


def interrupted_g70_fixture():
    """Embed the actual d162/RF1000 G70 store/IRQ boundary in the full fixture.

    Original report SHA256:
    a108407b8f759d166e1a589aaf7545b8691e049c22f9ee5f26ffad63f73d4612.
    Only its four STS PCs/bytes/times, owner and RX interval are reproduced;
    other events retain the synthetic chain's fixed numerical expectations.
    No observed clock/TOP summary supplies an expected period or deadline.
    """
    row,want,blocks,layout=fixture(g70_equal_pair=True)
    def arm(value):
        return next(r for r in value['newGenerationEnergyBoundaries']['records']
                    if any(p['generation']==70 for p in r['timerCommit']['periodPublications']))
    offset=5411880-arm(row)['timerCommit']['periodPublications'][0]['stores'][0]['cycle']
    time_keys={'cycle','instructionStartCycle','start','end','activationCycle',
               'entryCycle','resumeCycle','compareEpoch','nextCompareEpoch'}
    def translate(value,key=None):
        if isinstance(value,dict):return {k:translate(v,k) for k,v in value.items()}
        if key=='observedIclearIntervals':return [[a+offset,b+offset] for a,b in value]
        if isinstance(value,list):return [translate(v) for v in value]
        return value+offset if key in time_keys and type(value) is int else value
    row=translate(row)
    # Use the real period-store addresses/bytes in the sparse static image.
    # All other instruction sites remain the existing nonexecuted fixture.
    image=Image();writer='StepExecutor::armQueuedEnergy(PrintLine&)'
    image.symbols[writer]=150994;image.sizes[writer]=522
    image.symbols['StepExecutor::stepIntervalTicks']=513
    image.flash.extend(bytes(151312-len(image.flash)))
    for i,pc in enumerate(layout['observerBinding']['periodStorePcs']):
        image.code.pop(pc)
        actual=151296+4*i;address=513+i;register=22+i
        data=(0x9200|(register<<4)).to_bytes(2,'little')+address.to_bytes(2,'little')
        image.code[actual]=(4,'sts',(hex(address),'r'+str(register)),'')
        image.flash[actual:actual+4]=data
    layout=timer_commit_layout(image)
    slots={s['generation']:(s['slot']+3)%D162_CAPACITY for s in row['actualPlanner']['generations']}
    def rebind_slots(value):
        if isinstance(value,dict):
            if 'slot' in value and value.get('generation') in slots:
                value['slot']=slots[value['generation']]
            for v in value.values():rebind_slots(v)
        elif isinstance(value,list):
            for v in value:rebind_slots(v)
    rebind_slots(row)
    for r in row['newGenerationEnergyBoundaries']['records']:
        r['timerCommit']['binding']=deepcopy(layout['observerBinding'])
        for p in r['timerCommit']['periodPublications']:
            for i,e in enumerate(p['stores']):e.update(pc=151296+4*i,address=513+i)
    r=arm(row);timer=r['timerCommit'];publication,=timer['periodPublications']
    original_end=r['end'];epoch=timer['compareEpoch']
    for e in publication['stores'][2:]:
        for key in ('cycle','instructionStartCycle','relativeCycle'):e[key]+=83
    publication['cycle']+=83
    for e in timer['reads']+timer['writes']:
        if e['cycle']>=5411882:
            for key in ('cycle','instructionStartCycle','relativeCycle'):e[key]+=83
    low,high=[e for e in timer['reads'] if e['address'] in (0x84,0x85)]
    phase=low['cycle']-epoch;low['value']=phase&255;high['value']=phase>>8
    timer['calls'][0]['resumeCycle']+=83
    for call in timer['calls'][1:]:
        call['entryCycle']+=83;call['resumeCycle']+=83
    r['end']+=83
    irq=next(i for i in row['irqSpans'] if (i['start'],i['end'])==(r['start'],original_end))
    irq['end']=r['end']
    row['irqSpans'].append(dict(vector=25,start=5411882,end=5411965,nested=True))
    masks=row['actualForeground']['observedIclearIntervals']
    index=masks.index([r['start'],original_end])
    masks[index:index+1]=[[r['start'],epoch+50],[5411882,5411965],
                          [low['instructionStartCycle']-1,r['end']]]
    assert (publication['generation'],publication['slot'],publication['period'])==(70,5,47338)
    assert [(e['pc'],e['address'],e['value'],e['instructionStartCycle'],e['cycle'])
            for e in publication['stores']]==[
        (0x24f00,0x201,0xea,5411878,5411880),
        (0x24f04,0x202,0xb8,5411880,5411882),
        (0x24f08,0x203,0x00,5411965,5411967),
        (0x24f0c,0x204,0x00,5411967,5411969)]
    return row,want,blocks,layout


def reader_composition():
    planner,c,clock,write=queue_fixture.fixture()
    add_timer_image(c.img)
    clock.active=clock.rx_active=clock.tx_active=clock.peripheral_active=None
    clock.entry=0;clock.at_return=lambda pc:False
    boundaries=[];clock.original_boundary=lambda pc:boundaries.append(pc)
    writes=[]
    def original_write(address,value):writes.append((address,value));c.put(address,value);return 'forwarded'
    c.write=original_write
    original_reader=c.read
    observer=QueueEnergyBoundaries(planner,selected=(1,))
    observer.observe_timer_commits()
    assert observer.timer_original_read==original_reader
    assert observer.timer_original_read.__self__ is planner
    c.return_stack=[0x20200]
    call=dict(function=queue_fixture.LOOKAHEAD_START,start=10,returnPc=c.return_stack[-1],depth=0)
    planner.fg.active=[planner.fg.active[0],call]
    clock.cycle=10;planner.enter(call)
    clock.instruction_pc=queue_fixture.LOOKAHEAD_READ;clock.cycle=12
    before=c.fingerprint();assert c.read(planner.queue+4)==3
    assert c.read_calls==[planner.queue+4] and c.fingerprint()==before
    assert call['planner']['lookahead']['selection']['value']==3
    # The two real wrapper implementations forward the sampled byte, without
    # adding a timer model to this memory-only callback fixture.
    pending=dict(start=100);observer.pending=pending
    clock.vector=17;clock.entry=100;clock.cycle=110;c.cy=10;c.pc=0x3040
    observer.begin_timer_vector(pending,90,1000)
    clock.original_boundary(c.pc)  # selected PC, before instruction_pc update
    clock.instruction_pc=c.pc;clock.cycle=111;c.cy=11;c.put(0x84,0x55)
    before=c.fingerprint();assert c.read(0x84)==0x55
    assert c.fingerprint()==before and c.read_calls==[planner.queue+4,0x84]
    assert pending['timerCommit']['reads'][0]['pc']==0x3040
    assert pending['timerCommit']['reads'][0]['value']==0x55 and boundaries==[0x3040]
    rejected=[]
    for name,action in (('duplicate_timer_hook',observer.observe_timer_commits),
                        ('preempted_pc_is_not_executed',lambda:clock.original_boundary(queue_fixture.LOOKAHEAD_READ))):
        before=c.fingerprint()
        try:action()
        except AssertionError:rejected.append(name)
        else:raise AssertionError(('invalid composed hook accepted',name))
        assert c.fingerprint()==before
    assert c.read_calls==[planner.queue+4,0x84]
    observer.timer_trace=None
    assert c.write(0x777,23)=='forwarded' and writes==[(0x777,23)]
    return dict(originalReadInvocations=2,lookaheadRecords=1,timerRecords=1,
                originalBoundaryInvocations=2,validBoundaryInvocations=1,originalWriteInvocations=1,
                passiveFingerprintsEqual=True,rejectedControls=rejected)


def main():
    positives=[]
    for protected in (False,True):
        row,want,blocks,layout=fixture(protected)
        checked=verify_timer_commits(row,want,blocks,layout)
        assert checked['initialPublicationsChecked']==checked['nominalConsumptionsChecked']==36
        assert checked['actualSameVectorTransfersChecked']==(10 if protected else 11)
        assert checked['initialStartsChecked']==checked['stationaryRetirementsChecked']==(26 if protected else 25)
        positives.append({k:v for k,v in checked.items() if k not in ('arms','consumptions')})
    original,want,blocks,layout=fixture()
    controls=[]
    def reject(name,mutate=None,source=None,reference=None,reason=None,at_pair=None,image_layout=None):
        changed=deepcopy(original if source is None else source)
        if mutate:mutate(changed)
        w,b=reference if reference is not None else (want,blocks)
        try:verify_timer_commits(changed,w,b,layout if image_layout is None else image_layout)
        except AssertionError as error:
            if reason is not None:assert reason in str(error),(name,str(error))
            if at_pair is not None:
                # Keep the consumer's frozen hash: identify the rejected real
                # handoff, so an earlier fixture/binding failure cannot count.
                trace=error.__traceback__
                while trace.tb_next:trace=trace.tb_next
                context=trace.tb_frame.f_locals
                assert trace.tb_frame.f_code.co_name=='verify_timer_commits'
                assert (context['old'],context['new'])==at_pair and at_pair not in context['joins']
            controls.append(dict(name=name,reason=str(error),rejected=True))
        else:raise AssertionError(('invalid timer record accepted',name))
    def records(row):return row['newGenerationEnergyBoundaries']['records']
    def arm(row,g=38):return next(r for r in records(row) if any(p['generation']==g for p in r['timerCommit']['periodPublications']))
    def consume(row,g=38):return next(r for r in records(row) if r['consumedGeneration']==g and r['consumedSlots'])
    def queue(row):return arm(row)['timerCommit']['calls'][0]
    reject('missing_one_timer_record',lambda r:records(r)[0].pop('timerCommit'))
    reject('missing_wait_boundary',lambda r:records(r).remove(next(q for q in records(r) if q['timerCommit']['stepperWaitBefore'])))
    reject('wrong_caller_return_pc',lambda r:queue(r).__setitem__('returnPc',queue(r)['returnPc']+2))
    reject('wrong_return_depth',lambda r:queue(r).__setitem__('resumeDepth',7))
    def wrong_return(r):
        c=queue(r);v=c['returnValue']+1;c.update(returnValue=v,returnAbiHex=v.to_bytes(4,'little').hex())
    reject('coherent_wrong_abi_and_return',wrong_return)
    reject('missing_period_byte',lambda r:arm(r)['timerCommit']['periodPublications'][0]['stores'].pop())
    reject('duplicate_period_byte',lambda r:arm(r)['timerCommit']['periodPublications'][0]['stores'].__setitem__(
        1,deepcopy(arm(r)['timerCommit']['periodPublications'][0]['stores'][0])))
    reject('mixed_publication_owner',lambda r:arm(r)['timerCommit']['periodPublications'][0]['stores'][1].__setitem__('generation',42))
    reject('coherent_summary_epoch_shift',lambda r:[q['timerCommit'].__setitem__(k,q['timerCommit'][k]+1)
        for q in records(r) for k in ('compareEpoch','nextCompareEpoch')])
    reject('coherent_final_top_summary_shift',lambda r:[arm(r)['timerCommit'].__setitem__(k,arm(r)['timerCommit'][k]+1)
        for k in ('finalTop','nextCompareEpoch')])
    reject('wrong_high_latch_byte',lambda r:records(r)[0]['timerCommit']['reads'][2].__setitem__('value',1))
    def late_high(r):
        e=records(r)[0]['timerCommit']['reads'][2]
        for k in ('cycle','instructionStartCycle','relativeCycle'):e[k]+=1
    reject('wrong_latch_spacing',late_high)
    reject('missing_i_clear_evidence',lambda r:r['actualForeground'].__setitem__('observedIclearIntervals',[]))
    def nested_sample(r):
        c=records(r)[0]['timerCommit']['reads'][1]['cycle']
        r['irqSpans'].append(dict(vector=21,nested=True,start=c-1,end=c+3))
    reject('nested_irq_cannot_supply_timer_sample',nested_sample)
    reject('equal_period_new_owner_for_old_consumption',lambda r:consume(r).__setitem__('consumedGeneration',42))
    def bad_request_period(r):
        p=arm(r)['timerCommit']['periodPublications'][0];p['period']+=1
        data=p['period'].to_bytes(4,'little')
        for e,v in zip(p['stores'],data):e['value']=v
        wrong_return(r)
    reject('coherent_wrong_period_store_and_abi',bad_request_period)
    reject('pending_compare_outside_scope',lambda r:arm(r)['timerCommit']['reads'][-1].__setitem__('value',2))
    def positive_correction(r):
        c=arm(r)['timerCommit']['calls'][1];c.update(returnValue=1,returnAbiHex='01000000')
    reject('positive_correction_outside_scope',positive_correction)
    reject('wrapped_counter_outside_scope',lambda r:records(r)[0]['timerCommit']['reads'][2].__setitem__('value',255))
    def missed_return(r):
        q=records(r)[0]
        irq=next(i for i in r['irqSpans'] if i['start']==q['start'] and i['end']==q['end'])
        q['end']=irq['end']=q['timerCommit']['nextCompareEpoch']
    reject('missed_compare_return',missed_return,reason='actual ISR return missed committed compare')
    reject('nominal_guard_shift_not_excused_by_coherent_summaries',source=fixture(late_arm=38)[0])
    reject('continuation_extra_tick',source=fixture(wrong_last_continuation=True)[0])
    def wrong_anchor(r):
        q=arm(r,42);call=q['timerCommit']['calls'][0];publication=q['timerCommit']['periodPublications'][0]
        # Tempting but wrong: base the requested interval on the new store.
        value=publication['period']+publication['cycle']-q['timerCommit']['compareEpoch']
        call.update(returnValue=value,returnAbiHex=value.to_bytes(4,'little').hex())
    reject('publication_time_cannot_replace_old_anchor',wrong_anchor)
    protected,pwant,pblocks,_=fixture(protected=True)
    def false_protected_anchor(r):
        c=arm(r,90)['timerCommit']['calls'][0]
        value=pwant[90]['period']+80
        c.update(returnValue=value,returnAbiHex=value.to_bytes(4,'little').hex())
    reject('protected_standalone_cannot_borrow_predecessor_anchor',false_protected_anchor,
           source=protected,reference=(pwant,pblocks))
    invented,iwant,iblocks,_=fixture(protected=True,invent_protected_transfer=True)
    assert iwant==pwant and iblocks==pblocks and len(iblocks)==10
    assert sum(r['consumedSlots'] and bool(r['timerCommit']['periodPublications'])
               for r in records(invented))==11
    reject('protected_pair_invents_eleventh_actual_transfer',source=invented,
           reference=(iwant,iblocks),at_pair=(86,90))
    def exhausted_e_retained(r):
        q=consume(r,4);p=r['actualPlanner'];slot=next(s['slot'] for s in p['generations'] if s['generation']==4)
        p['pointerReleases']=[e for e in p['pointerReleases'] if e['generation']!=4]
        p['retirements']=[e for e in p['retirements'] if e['generation']!=4]
        q['after'].update(generation=4,stepIntervalTicks=want[4]['period']);q['retirements']=[]
        for e in q['timerCommit']['reads']+q['timerCommit']['writes']:
            if e['generation'] is None:e.update(generation=4,slot=slot)
        q['timerCommit']['calls'][0]['returnOwner']=dict(generation=4,slot=slot)
    reject('exhausted_e_retry_outside_measured_scope',exhausted_e_retained)
    def bad_layout(name,mutate):
        img=Image();mutate(img)
        try:timer_commit_layout(img)
        except AssertionError as error:controls.append(dict(name=name,reason=str(error),rejected=True))
        else:raise AssertionError(('invalid linked layout accepted',name))
    bad_layout('missing_linked_period_store',lambda i:i.code.pop(0x4420))
    bad_layout('wrong_linked_guard_constant',lambda i:i.flash.__setitem__(0x3048,0x81))
    bad_layout('wrong_linked_count_latch_address',lambda i:i.flash.__setitem__(0x3042,0x85))
    bad_layout('wrong_linked_helper_call_bytes',lambda i:i.flash.__setitem__(0x3142,0x01))
    composed=reader_composition()
    assert len(controls)==30 and len(composed['rejectedControls'])==2
    interrupted,iwant,iblocks,ilayout=interrupted_g70_fixture()
    checked=verify_timer_commits(interrupted,iwant,iblocks,ilayout)
    assert checked['initialPublicationsChecked']==checked['nominalConsumptionsChecked']==36
    assert checked['actualSameVectorTransfersChecked']==11
    published=next(a for a in checked['arms'] if a['generation']==70)
    assert (published['period'],published['publicationCycle'])==(47338,5411969)
    def rx_span(r):return next(i for i in r['irqSpans'] if i['nested'])
    def reject_interrupted(name,mutate,reason=None):
        reject(name,mutate,source=interrupted,reference=(iwant,iblocks),
               image_layout=ilayout,reason=reason)
    reject_interrupted('period_sts_one_cycle_inside_rx',
        lambda r:rx_span(r).__setitem__('start',5411881),reason='nested timer write execution')
    def unknown_gap(r):
        p=arm(r,70)['timerCommit']['periodPublications'][0]
        for e in p['stores'][2:]:
            for key in ('cycle','instructionStartCycle','relativeCycle'):e[key]+=1
        p['cycle']+=1
    reject_interrupted('period_sts_unexplained_one_cycle_gap',unknown_gap,
                       reason='unexplained period store gap')
    reject_interrupted('period_sts_missing_irq',lambda r:r['irqSpans'].remove(rx_span(r)),
                       reason='unexplained period store gap')
    reject_interrupted('interrupted_period_missing_byte',
        lambda r:arm(r,70)['timerCommit']['periodPublications'][0]['stores'].pop(2))
    separated_image=Image()
    separated_image.code[0x4430]=separated_image.code.pop(0x442c)
    separated_image.flash[0x4430:0x4434]=separated_image.flash[0x442c:0x4430]
    separated_layout=timer_commit_layout(separated_image)
    separated=deepcopy(original)
    for r in records(separated):
        r['timerCommit']['binding']=deepcopy(separated_layout['observerBinding'])
        for p in r['timerCommit']['periodPublications']:p['stores'][-1]['pc']=0x4430
    reject('nonadjacent_linked_period_store',source=separated,image_layout=separated_layout,
           reason='adjacent linked period stores')
    assert len(controls)==35
    def copy_guard(i,dst,src):
        i.code[dst]=i.code[src]
        i.flash[dst:dst+2]=i.flash[src:src+2]
    bad_layout('short_guard_missing',lambda i:copy_guard(i,0x3098,0x3048))
    bad_layout('long_guard_extended',lambda i:copy_guard(i,0x3048,0x3098))
    assert len(controls)==37
    print(json.dumps(dict(scope=__doc__,positiveScopes=positives,negativeControls=controls,
        composedReaders=composed,interruptedPublicationRegression=dict(
            board='RF1000',generation=70,period=47338,publicationCycle=5411969,
            nestedRx=[5411882,5411965],complete36=True,
            originalReportSha256='a108407b8f759d166e1a589aaf7545b8691e049c22f9ee5f26ffad63f73d4612'),
        firmwareExecuted=False),indent=2))
    print('PASS: complete36, dynamic11/10 transfers,30 original +5 interrupted-store +2 timer-offset controls and2 composed-hook controls; exact RF1000 G70 boundary; no CPU execution')


if __name__=='__main__':main()
