"""Passive Timer1 boundary records for a declared XE generation selection.

Reads only SRAM through the existing CPU and generation owner. No instruction,
clock, interrupt, profile, queue or GPIO is supplied or changed here. The old
consumed interval and the new active generation deliberately remain separate.
Numerical expectations are supplied by an independent, scoped report verifier.
"""
from bisect import bisect_left
from copy import deepcopy

import printline_layout as pl

BLOCKS = ((36, 38, 42, 44), (44, 47, 50, 52),
          (52, 54, 58, 60), (60, 62, 66, 68))
SELECTED = tuple(g for _, a, b, e in BLOCKS for g in (a, b, e))
X_SELECTED = frozenset(g for _, a, b, _ in BLOCKS for g in (a, b))


def timer_commit_layout(image):
    """Bind the existing observations to real instruction bytes, without CPU.

    The caller authenticates this Image against its ELF/HEX/disassembly first.
    No report PC, register value or numerical timer summary chooses a site.
    """
    from g1_helper_profile import direct_target
    queue_name='StepExecutor::performQueueMove()'
    correction_name='StepExecutor::correctionDeadline()'
    writer='StepExecutor::armQueuedEnergy(PrintLine&)'
    move_names=[n for n in image.symbols if n.startswith(
        'long StepExecutor::performMove<(unsigned char)1>(') and image.sizes[n]]
    assert len(move_names)==1, ('one linked queue performMove',move_names)
    move_name,=move_names
    names=('__vector_17',queue_name,correction_name,writer,move_name)
    functions={n:dict(symbol=n,address=image.find(n),bytes=image.sizes[n]) for n in names}
    assert all(f['bytes']>0 for f in functions.values())
    def inside(pc,name):
        f=functions[name]
        return f['address']<=pc<f['address']+f['bytes']
    def raw(pc):
        assert pc in image.code, ('linked timer instruction missing',pc)
        size,op,args,_=image.code[pc]
        data=bytes(image.flash[pc:pc+size])
        assert size in (2,4) and len(data)==size
        return size,op,args,data,int.from_bytes(data[:2],'little')
    period=image.addr('StepExecutor::stepIntervalTicks')
    assert image.sizes['StepExecutor::stepIntervalTicks']==image.sizes['stepperWait']==4
    accesses={};period_sites={};calls={}
    for pc,(size,op,args,_) in image.code.items():
        address=None
        if op in ('lds','sts'):
            address=int(args[1 if op=='lds' else 0],0)
        elif op=='sbis':
            address=int(args[0],0)+32
        period_store=op=='sts' and period<=address<period+4
        timer_access=(inside(pc,'__vector_17') and address in (0x84,0x85,0x88,0x89,0x6f,0x36))
        anchor=(op=='lds' and address in (0x84,0x85) and
                (inside(pc,move_name) or inside(pc,queue_name)))
        if period_store or timer_access or anchor:
            size,op,args,data,word=raw(pc)
            operation='write' if op=='sts' else 'read'
            if op in ('lds','sts'):
                assert size==4 and word&0xfe0f==(0x9200 if op=='sts' else 0x9000)
                assert int.from_bytes(data[2:],'little')==address
                register=(word>>4)&31
                assert args[1 if op=='sts' else 0]=='r'+str(register)
            else:
                assert op=='sbis' and size==2 and word&0xff00==0x9b00
                assert ((word>>3)&31)+32==address==0x36 and word&7==int(args[1],0)==1
                register=None
            accesses[pc]=dict(operation=operation,address=address,bytesHex=data.hex(),
                              register=register,opcode=op)
            if period_store:
                assert inside(pc,writer) and address not in period_sites
                period_sites[address]=pc
        if inside(pc,'__vector_17') and op in ('call','rcall'):
            target=direct_target(image,pc)
            targets={functions[n]['address']:n for n in (queue_name,correction_name)}
            if target in targets:
                calls[pc+size]=dict(callPc=pc,function=target,symbol=targets[target],
                                   bytesHex=bytes(image.flash[pc:pc+size]).hex())
    assert set(period_sites)==set(range(period,period+4)), 'four unique linked period stores'
    assert {c['symbol'] for c in calls.values()}=={queue_name,correction_name}
    pairs={};guard_commits={}
    for pc,event in accesses.items():
        if event['operation']!='read' or event['address']!=0x84:
            continue
        high=accesses.get(pc+4)
        assert high and high['address']==0x85 and high['operation']=='read'
        assert high['register']==event['register']+1
        role=('guard' if inside(pc,'__vector_17') else
              'queue-anchor' if inside(pc,move_name) else 'exhausted-anchor')
        pairs[pc]=dict(highPc=pc+4,role=role)
        if role=='guard':
            assert raw(pc-2)[1]=='cli' and raw(pc-2)[3]==bytes.fromhex('f894')
            # Both compiled setTimer paths add128 to the actual counter,
            # select max(counter+128, request), then commit high/low.
            register=event['register']
            for site,op,constant,reg in ((pc+8,'subi',128,register),(pc+10,'sbci',255,register+1)):
                _,actual,args,_,word=raw(site)
                assert actual==op and args[0]=='r'+str(reg) and int(args[1],0)==constant
                assert word&0xf000==(0x5000 if op=='subi' else 0x4000)
                assert ((word>>4)&15)+16==reg and (((word>>4)&0xf0)|(word&15))==constant
            assert [raw(p)[1] for p in (pc+12,pc+14,pc+16,pc+18)]==['cp','cpc','brcc','movw']
            assert raw(pc+16)[3]==bytes.fromhex('08f4')
            assert accesses[pc+20]['address']==0x89 and accesses[pc+20]['register']==register+1
            assert accesses[pc+24]['address']==0x88 and accesses[pc+24]['register']==register
            guard_commits[pc]=dict(highPc=pc+20,lowPc=pc+24)
    assert len(guard_commits)==2 and any(p['role']=='queue-anchor' for p in pairs.values())
    assert {pc for pc,e in accesses.items() if e['operation']=='read' and e['address']==0x85}=={
        p['highPc'] for p in pairs.values()}
    binding=dict(periodAddress=period,periodWriter=functions[writer],
        periodStorePcs=[period_sites[period+i] for i in range(4)],
        stepperWaitAddress=image.addr('stepperWait'),
        functions=[functions[n] for n in (queue_name,correction_name)],
        returnAbi='r22:r25 uint32 little endian',
        timeConvention='Existing CPU callback cycles; return values at actual caller resume after any nested IRQ')
    return dict(observerBinding=binding,vector17=functions['__vector_17'],counterPairs=pairs,
                accesses=accesses,returnCalls=calls,guardCommits=guard_commits)


class QueueEnergyBoundaries:
    def __init__(self, planner, selected=SELECTED):
        self.planner, self.c = planner, planner.c
        self.selected = tuple(selected)
        assert self.selected and self.selected == tuple(sorted(set(self.selected)))
        assert all(type(g) is int and g > 0 for g in self.selected)
        # load_inputs/checked_layout also checks this StepClock against DWARF.
        for name, size in (('stepClocks', 22), ('queuedRate', 2),
                           ('queuedExitEnergy', 4), ('queuedPrimarySteps', 4),
                           ('stepIntervalTicks', 4), ('directionOwner', 1)):
            assert self.c.img.sizes['StepExecutor::'+name] == size, name
        self.pending, self.records = None, []
        self.timer_trace = None

    def observe_timer_commits(self):
        """Attach passive hooks once; no deadline interpretation is made here.

        NestedE calls original_boundary after choosing the actual instruction.
        Wrapping c.boundary before that choice would mislabel a preempted PC.
        Existing read/write operations run exactly once. SRAM snapshots use
        get(), never a second MMIO read. Timestamps retain the existing CPU
        callback convention (LDS read sample, completed STS write).
        """
        from foreground_fixture import same_observed_call
        c, clock = self.c, self.planner.clock
        assert not hasattr(self, 'timer_functions') and self.pending is None
        self.timer_binding = timer_commit_layout(c.img)['observerBinding']
        self.timer_functions = {f['address']:f['symbol'] for f in self.timer_binding['functions']}
        self.timer_period = self.timer_binding['periodAddress']
        self.timer_period_sites = {self.timer_period+i:pc for i,pc in
                                   enumerate(self.timer_binding['periodStorePcs'])}
        self.timer_calls, self.timer_period_bytes = [], []
        self.timer_publication_counts = {}
        self.timer_same_call = same_observed_call
        self.timer_original_boundary = clock.original_boundary
        self.timer_original_read, self.timer_original_write = c.read, c.write
        clock.original_boundary = self._timer_boundary
        c.read, c.write = self._timer_read, self._timer_write

    def begin_timer_vector(self, pending, compare_epoch, prior_top):
        assert pending is self.pending and self.timer_trace is None
        assert not self.timer_calls and not self.timer_period_bytes
        self.timer_trace = dict(observationOnly=True, deadlineValidated=False,
            binding=self.timer_binding, compareEpoch=compare_epoch, priorTop=prior_top,
            stepperWaitBefore=self.c.symget('stepperWait', 4),
            reads=[], writes=[], calls=[], periodPublications=[])
        pending['timerCommit'] = self.timer_trace

    def _timer_outer(self):
        clock = self.planner.clock
        return (clock.vector == 17 and clock.active is None and clock.rx_active is None
                and clock.tx_active is None and clock.peripheral_active is None)

    def _timer_owner(self):
        generation = self.planner.active_generation
        return dict(generation=generation, slot=(self.planner.generations[generation]['slot']
                                                if generation is not None else None))

    def _timer_boundary(self, pc):
        self.timer_original_boundary(pc)
        if self.timer_trace is None:
            return
        c, clock = self.c, self.planner.clock
        assert pc == c.pc, 'observer must receive the selected execution PC'
        if clock.at_return(pc):
            return
        self.timer_instruction = (pc, clock.now())
        if not self._timer_outer():
            return
        while (self.timer_calls and pc == self.timer_calls[-1]['returnPc']
               and len(c.return_stack) == self.timer_calls[-1]['depth']):
            call = self.timer_calls.pop()
            assert c.sp == call.pop('_callerSp') and c.return_stack == call.pop('_callerReturns')
            value = bytes(c.r[22:26])
            call.update(resumeCycle=clock.now(), resumePc=pc, resumeDepth=len(c.return_stack),
                returnAbiHex=value.hex(), returnValue=int.from_bytes(value, 'little'),
                returnOwner=self._timer_owner())
            self.timer_trace['calls'].append(call)
        if pc in self.timer_functions and not self.timer_same_call(self.timer_calls, pc, c.return_stack):
            assert c.return_stack
            self.timer_calls.append(dict(function=pc, symbol=self.timer_functions[pc],
                entryCycle=clock.now(), returnPc=c.return_stack[-1], depth=len(c.return_stack)-1,
                entryOwner=self._timer_owner(), _callerSp=c.sp+3, _callerReturns=c.return_stack[:-1]))

    def _timer_access(self, address, value):
        c, clock = self.c, self.planner.clock
        assert self._timer_outer()
        pc, start = self.timer_instruction
        assert pc == clock.instruction_pc and start <= clock.now()
        return dict(cycle=clock.now(), instructionStartCycle=start,
            relativeCycle=c.cy, pc=pc, address=address, value=value, **self._timer_owner())

    def _timer_read(self, address):
        value = self.timer_original_read(address)
        if self.timer_trace is not None and address in (0x84, 0x85, 0x36):
            self.timer_trace['reads'].append(self._timer_access(address, value))
        return value

    def _timer_write(self, address, value):
        result = self.timer_original_write(address, value)
        if self.timer_trace is None:
            return result
        if address in (0x88, 0x89, 0x6f):
            self.timer_trace['writes'].append(self._timer_access(address, value & 255))
        if self.timer_period <= address < self.timer_period+4:
            event = self._timer_access(address, value & 255)
            assert event['pc'] == self.timer_period_sites[address]
            assert all(e['address'] != address for e in self.timer_period_bytes)
            self.timer_period_bytes.append(event)
            if len(self.timer_period_bytes) == 4:
                stores = self.timer_period_bytes
                generation, slot = stores[0]['generation'], stores[0]['slot']
                assert generation is not None and all((e['generation'], e['slot']) == (generation, slot) for e in stores)
                ordered = sorted(stores, key=lambda e: e['address'])
                value = int.from_bytes(bytes(e['value'] for e in ordered), 'little')
                assert value == self.c.get(self.timer_period, 4)
                number = self.timer_publication_counts.get(generation, 0)+1
                self.timer_publication_counts[generation] = number
                self.timer_trace['periodPublications'].append(dict(generation=generation, slot=slot,
                    publicationNumber=number, cycle=event['cycle'], period=value, stores=stores,
                    clockTicks=self.c.symget('StepExecutor::stepClocks', 4, 11),
                    clockPeak=self.c.symget('StepExecutor::stepClocks', 2, 19)))
                self.timer_period_bytes = []
        return result

    def end_timer_vector(self, pending, next_compare_epoch):
        assert pending is self.pending and pending['timerCommit'] is self.timer_trace
        assert not self.timer_calls and not self.timer_period_bytes
        clock = self.planner.clock
        assert clock.vector == 17 and clock.entry == pending['start']
        # The existing CPU owns these writes. Attach their PCs, without
        # replacing the timer ledger or deriving another timer chronology.
        old = [(stamp, addr, value) for stamp, addr, value in self.c.timer_writes
               if addr in (0x88, 0x89, 0x6f)]
        observed = [(e['relativeCycle'], e['address'], e['value']) for e in self.timer_trace['writes']]
        assert old == observed, 'Timer1 write observation must preserve the original ledger'
        self.timer_trace.update(stepperWaitAfter=self.c.symget('stepperWait', 4),
            finalTop=self.c.get(0x88, 2), nextCompareEpoch=next_compare_epoch)
        self.timer_trace = None

    def snapshot(self):
        p, c = self.planner, self.c
        generation = p.active_generation
        pointer = c.get(p.queue, 2)
        profile = None
        activation = None
        if generation is None:
            assert pointer == 0
        else:
            state = p.generations[generation]
            assert pointer == p.base + state['slot']*pl.SLOT_SIZE
            assert c.get(p.queue+2) == state['slot']
            profile = p.snapshot(state['slot'])
            activation = state['activationCycle']
        # FOR_QUEUE==1; each DWARF-checked StepClock occupies eleven bytes.
        return dict(generation=generation, activePointer=hex(pointer),
            readIndex=c.get(p.queue+2), count=c.get(p.queue+4),
            activationCycle=activation, profile=profile,
            directionOwner=c.symget('StepExecutor::directionOwner', 1, signed=True),
            queuedRate=c.symget('StepExecutor::queuedRate', 2),
            queuedExitEnergy=c.symget('StepExecutor::queuedExitEnergy', 4),
            queuedPrimarySteps=c.symget('StepExecutor::queuedPrimarySteps', 4, signed=True),
            clock=dict(ticks=c.symget('StepExecutor::stepClocks', 4, 11),
                steps=c.symget('StepExecutor::stepClocks', 4, 15),
                peak=c.symget('StepExecutor::stepClocks', 2, 19),
                epochs=c.symget('StepExecutor::stepClocks', 1, 21)),
            stepIntervalTicks=c.symget('StepExecutor::stepIntervalTicks', 4))

    def before_vector(self, before, entry, armed_period):
        assert self.pending is None
        state = self.snapshot()
        assert state['generation'] == before['generation']
        assert state['profile'] == before['snapshot']
        assert state['stepIntervalTicks'] == armed_period
        self.pending = dict(start=entry, before=state,
            activationOffset=len(self.planner.activations),
            selectionOffset=len(self.planner.selections),
            retirementOffset=len(self.planner.retirements))
        return self.pending

    def after_vector(self, pending, step, end):
        assert pending is self.pending and self.planner.clock.vector == 17
        assert self.planner.vector_before is None and pending['start'] < end
        before, after = pending['before'], self.snapshot()
        assert step['generation'] == before['generation']
        assert step['activeGeneration'] == after['generation']
        assert step['primarySlots'] in (0, 1)
        old = before['generation']
        old_after = self.planner.snapshot(self.planner.generations[old]['slot']) if old is not None else None
        activations = self.planner.activations[pending['activationOffset']:]
        selections = self.planner.selections[pending['selectionOffset']:]
        retirements = self.planner.retirements[pending['retirementOffset']:]
        if (old in self.selected or after['generation'] in self.selected or
                any(a['generation'] in self.selected for a in activations+selections)):
            record = dict(start=pending['start'], end=end, before=before,
                after=after, consumedGeneration=old, consumedSlots=step['primarySlots'],
                consumedPeriod=before['stepIntervalTicks'] if step['primarySlots'] else None,
                oldSlotAfter=old_after, activations=deepcopy(activations),
                retirements=deepcopy(retirements))
            if 'timerCommit' in pending:
                record['timerCommit'] = pending['timerCommit']
            self.records.append(record)
        self.pending = None

    def report(self):
        assert self.pending is None
        assert all(g in self.planner.generations for g in self.selected)
        return dict(selectedGenerations=list(self.selected), records=self.records,
            scope='Post-Timer1 SRAM and old pre-vector interval; fixed XE generation subset only',
            armToTimerDeadlineBoundaryObserved=False, fullCaseExactPeriodProof=False)


def boundary_owner(planner):
    owners = sorted([(e['cycle'], e['generation']) for e in planner['pointerSelections']] +
                    [(e['cycle'], None) for e in planner['pointerReleases']])
    assert all(a[0] < b[0] for a, b in zip(owners, owners[1:]))
    stamps = [c for c, _ in owners]
    def owner(t):
        i = bisect_left(stamps, t)-1
        return owners[i][1] if i >= 0 else None
    return owner


def boundary_events(rows, irq):
    return [e for e in rows if irq['start'] <= e['cycle'] < irq['end']]


def selected_boundary_irqs(row, selected, owner):
    planner = row['actualPlanner']
    irqs = [i for i in row['irqSpans'] if i['vector'] == 17 and not i['nested']]
    return [i for i in irqs if owner(i['start']) in selected or owner(i['end']) in selected
            or any(e['generation'] in selected for e in
                   boundary_events(planner['activations'], i)+boundary_events(planner['pointerSelections'], i))]


def project_boundaries(row, selected=SELECTED):
    """Select an old scope by owner/IRQ identity, never by observed numbers.

    The caller first validates the complete parent scope. No record is edited;
    the historical twelve-generation report remains an exact projection of it.
    """
    observations = row['newGenerationEnergyBoundaries']
    assert set(selected) <= set(observations['selectedGenerations'])
    records = observations['records']
    by_irq = {(r['start'], r['end']): r for r in records}
    assert len(by_irq) == len(records), 'duplicate energy boundary'
    wanted = selected_boundary_irqs(row, selected, boundary_owner(row['actualPlanner']))
    keys = [(i['start'], i['end']) for i in wanted]
    assert all(k in by_irq for k in keys), 'missing projected boundary'
    return dict(row, newGenerationEnergyBoundaries=dict(observations,
        selectedGenerations=list(selected), records=[by_irq[k] for k in keys]))


def verify_boundaries(row, expected, *, selected=SELECTED, x_selected=X_SELECTED, blocks=BLOCKS):
    """Check observations against independently supplied boundary expectations.

    The caller must first establish the existing manifest, complete caller-count,
    endpoint-chain, fixed-period and same-vector handoff premises. This checker
    never chooses expectations from observed maxima, roots or periods.
    """
    assert row['case'] == 'xe-quarter-96' and row['newGenerationExactPeriodProof'] is False
    selected = tuple(selected)
    assert selected and selected == tuple(sorted(set(selected)))
    assert set(expected) == set(selected) and set(x_selected) <= set(selected)
    observations = row['newGenerationEnergyBoundaries']
    assert observations['selectedGenerations'] == list(selected)
    assert observations['armToTimerDeadlineBoundaryObserved'] is False
    assert observations['fullCaseExactPeriodProof'] is False
    planner = row['actualPlanner']
    generations = {g['generation']: g for g in planner['generations']}
    owner = boundary_owner(planner)
    events = boundary_events
    counts = planner['countEvents']; count_stamps = [e['cycle'] for e in counts]
    def one(rows):
        assert len(rows) == 1, ('expected one boundary', len(rows))
        return rows[0]
    def profile(snapshot, g):
        for field, value in expected[g]['profile'].items():
            assert snapshot[field] == value, ('numerical endpoint/profile', g, field, snapshot[field], value)
    def state(snapshot, t):
        g = snapshot['generation']
        assert g == owner(t), ('active generation owner', t, g, owner(t))
        count = counts[bisect_left(count_stamps, t)-1]['count']
        assert snapshot['count'] == count
        if g is None:
            assert snapshot['activePointer'] == '0x0' and snapshot['profile'] is None
            assert snapshot['activationCycle'] is None
            return  # directionOwner and clock may legally retain stale values.
        generation = generations[g]
        assert snapshot['readIndex'] == generation['slot']
        assert snapshot['activePointer'] == generation['latest']['address']
        assert snapshot['profile']['slot'] == generation['slot']
        activated = generation['activationCycle']
        assert snapshot['activationCycle'] == (activated if activated < t else None)
        if g not in expected or snapshot['activationCycle'] is None:
            return
        want = expected[g]
        profile(snapshot['profile'], g)
        assert snapshot['directionOwner'] == 1 and snapshot['queuedPrimarySteps'] == 1
        assert snapshot['profile']['remaining'] in (0, 1)
        # queuedRate is the inherited/completed entry root, whereas clock.peak
        # is the already armed end root. They deliberately differ at the join.
        rate = want['entryRate'] if snapshot['profile']['remaining'] else want['clock']['peak']
        assert snapshot['queuedRate'] == rate, ('queued entry/completed rate', g, snapshot['queuedRate'], rate)
        assert snapshot['queuedExitEnergy'] == want['exitEnergy'], ('exit reserve', g)
        assert snapshot['clock'] == want['clock'], ('armed clock', g, snapshot['clock'], want['clock'])
        assert snapshot['stepIntervalTicks'] == want['period'], ('armed period', g)

    relevant = selected_boundary_irqs(row, selected, owner)
    records = observations['records']
    assert [(r['start'], r['end']) for r in records] == [(i['start'], i['end']) for i in relevant], 'missing/extra/reordered Timer1 boundary'
    for record, irq in zip(records, relevant):
        state(record['before'], irq['start']); state(record['after'], irq['end'])
        assert record['activations'] == events(planner['activations'], irq)
        assert record['retirements'] == events(planner['retirements'], irq)
        if record['after']['generation'] is None and any(r['generation'] in selected for r in record['retirements']):
            assert record['after']['queuedRate'] == 0, 'stationary retirement retained rate'
            assert record['after']['queuedExitEnergy'] == 0, 'stationary retirement retained exit reserve'
        old = record['before']['generation']
        assert record['consumedGeneration'] == old and record['consumedSlots'] in (0, 1)
        if old is None:
            assert record['oldSlotAfter'] is None and record['consumedSlots'] == 0
        else:
            old_after = record['oldSlotAfter']
            assert old_after['slot'] == generations[old]['slot']
            assert old_after['remaining'] == record['before']['profile']['remaining']-record['consumedSlots']
            if record['after']['generation'] == old:
                assert old_after == record['after']['profile'], 'same-owner post-vector slot mismatch'
            if old in expected: profile(old_after, old)
        if record['consumedSlots']:
            assert record['consumedPeriod'] == record['before']['stepIntervalTicks']
        else:
            assert record['consumedPeriod'] is None

    starts, consumptions = {}, {}
    for g in selected:
        starts[g] = one([r for r in records if any(a['generation'] == g for a in r['activations'])])
        first = starts[g]['after']
        assert first['generation'] == g and first['profile']['remaining'] == 1
        assert first['queuedRate'] == expected[g]['entryRate']
        consumed = consumptions[g] = one([r for r in records if r['consumedGeneration'] == g and r['consumedSlots'] == 1])
        assert consumed['before']['profile']['remaining'] == 1
        observed = one([p for p in row['armedPrimaryPeriods'] if p['generation'] == g])
        assert consumed['consumedPeriod'] == observed['period'] == expected[g]['period']
        # Bind claimed consumption to the existing independent physical/base
        # event. E retirement need not be in that vector: a suffix may drain.
        if g in x_selected:
            event = one([p for p in planner['physicalXYZEdges']
                         if p['generation'] == g and p['axis'] == 'X' and p['value'] == 1])
            assert event['sign'] == 1
        else:
            event = one([p for p in row['extrusion']['publications']
                         if p['kind'] == 'base' and owner(p['cycle']+1) == g])
            assert event['delta'] == 1
        assert consumed['start'] <= event['cycle'] < consumed['end'], ('consumption event IRQ', g)
        assert starts[g]['end'] <= consumed['start']
    for _, a, b, e in blocks:
        handoff = consumptions[a]
        assert handoff is starts[b]
        assert handoff['before']['generation'] == a and handoff['after']['generation'] == b
        # Independent entry expectations already apply the continuation ratio.
        # An unequal integer pair must not inherit the old integer root verbatim.
        assert handoff['after']['queuedRate'] == expected[b]['entryRate']
        if expected[b]['entryRate'] == expected[a]['clock']['peak']:
            assert handoff['after']['queuedRate'] == handoff['before']['clock']['peak']
        assert consumptions[b]['end'] <= starts[e]['start']
    return dict(energyBoundaryObserved=True, selectedGenerations=list(selected),
        completeSelectedTimer1Boundaries=len(records), initialArmsChecked=len(selected),
        beforeConsumptionStatesChecked=len(selected), actualSameVectorJoinsChecked=len(blocks),
        armToTimerDeadlineBoundaryObserved=False, fullCaseExactPeriodProof=False)


def verify_timer_commits(row, expected, blocks, layout):
    """Finite nominal36 arm/commit proof after the independent energy proof.

    Only the observed no-wrap, no-pending, zero-correction paths are admitted.
    TCNT low/high bytes establish time; OCR bytes establish commits. Saved
    epochs, TOPs and rests are counterchecks, never numerical expectations.
    The caller authenticates layout, producer sources and nominal36 first.
    """
    selected=tuple(sorted(expected))
    assert len(selected)==36 and row['case']=='xe-quarter-96'
    observations=row['newGenerationEnergyBoundaries']
    assert observations['selectedGenerations']==list(selected)
    records=observations['records']
    assert records and all(isinstance(r.get('timerCommit'),dict) for r in records), 'complete timer observations'
    planner=row['actualPlanner'];owner=boundary_owner(planner)
    states={s['generation']:s for s in planner['generations']}
    assert all(g in states and states[g]['expected']['primarySteps']==1 for g in selected)
    xs={g for g in selected if states[g]['expected']['primaryAxis']==0}
    assert len(xs)==24 and all(states[g]['expected']['primaryAxis']==3 for g in set(selected)-xs)
    pairs={(a,b) for a,b in zip(selected,selected[1:]) if a in xs and b in xs}
    joins=[(a,b) for previous,a,b,following in blocks]
    assert len(pairs)==11 and len(joins)==len(set(joins)) and set(joins)<=pairs
    for previous,a,b,following in blocks:
        assert list(selected[selected.index(a)-1:selected.index(a)+3])==[previous,a,b,following]
        assert expected[a]['profile']['endRate']>0 and expected[b]['entryRate']>0
    for a,b in pairs-set(joins):
        assert all(expected[g]['profile']['startRate']==expected[g]['profile']['endRate']==0 for g in (a,b))
    relevant=selected_boundary_irqs(row,selected,owner)
    assert [(r['start'],r['end']) for r in records]==[(i['start'],i['end']) for i in relevant], 'complete selected timer census'
    all_irqs=[i for i in row['irqSpans'] if i['vector']==17 and not i['nested']]
    indices={(i['start'],i['end']):j for j,i in enumerate(all_irqs)}
    assert len(indices)==len(all_irqs)
    masks=row['actualForeground']['observedIclearIntervals']
    nested=[i for i in row['irqSpans'] if i['nested']]
    binding=layout['observerBinding']
    call_names={f['symbol']:f['address'] for f in binding['functions']}
    queue_name='StepExecutor::performQueueMove()';correction_name='StepExecutor::correctionDeadline()'
    def one(values,label):
        assert len(values)==1, (label,len(values))
        return values[0]
    def actual_owner(cycle):
        g=owner(cycle+1)
        return dict(generation=g,slot=states[g]['slot'] if g is not None else None)
    def masked(start,end):
        assert any(a<=start and end<b for a,b in masks), ('timer access must stay I-clear',start,end)
    def outer(cycle,record):
        assert record['start']<cycle<record['end']
        assert not any(i['start']<=cycle<i['end'] for i in nested), ('nested timer observation',cycle)
    def access(event,operation,record):
        assert event['pc'] in layout['accesses'], ('unbound timer access',event['pc'])
        site=layout['accesses'][event['pc']]
        assert site['operation']==operation and site['address']==event['address']
        assert type(event['value']) is int and 0<=event['value']<=255
        assert all(type(event[k]) is int for k in ('cycle','instructionStartCycle','relativeCycle'))
        assert event['cycle']==record['start']+event['relativeCycle']
        assert event['cycle']==event['instructionStartCycle']+(2 if operation=='write' else 1)
        if operation=='write':
            # STS is charged before its write callback. A nested IRQ selected
            # at the next boundary may start exactly at this completed write.
            start,end=event['instructionStartCycle'],event['cycle']
            assert record['start']<start<end<record['end']
            assert not any(i['start']<end and start<i['end'] for i in nested), (
                'nested timer write execution',start,end)
        else:
            outer(event['instructionStartCycle'],record);outer(event['cycle'],record)
        assert {k:event[k] for k in ('generation','slot')}==actual_owner(event['cycle'])
    def store_gap(previous,current,record):
        # These linked STS instructions are adjacent; only actual nested IRQ
        # execution may separate the previous completion and the next start.
        assert current['pc']==previous['pc']+4, 'adjacent linked period stores'
        start,end=previous['cycle'],current['instructionStartCycle']
        assert start<=end, 'overlapping period store instructions'
        spans=sorted((i['start'],i['end']) for i in nested if i['start']<end and start<i['end'])
        covered=start
        for a,b in spans:
            assert record['start']<a<b<record['end'] and start<=a<b<=end, (
                'nested period gap containment',start,end,a,b)
            assert a<=covered, ('unexplained period store gap',covered,a)
            covered=max(covered,b)
        assert covered==end, ('unexplained period store gap',covered,end)
    epoch=previous_top=previous_index=None
    rest=0;active=None
    arms={};consumptions=[];transfers=[];roles={k:0 for k in ('start','transfer','wait','stationary')}
    counters=queue_returns=correction_returns=0
    extensions=[];tails=[];headroom=[]
    for record in records:
        timer=record['timerCommit'];reads=timer['reads'];writes=timer['writes']
        assert timer['observationOnly'] is True and timer['deadlineValidated'] is False
        assert timer['binding']==binding, 'actual timer image binding'
        assert all(a['cycle']<b['cycle'] for rows in (reads,writes) for a,b in zip(rows,rows[1:]))
        for e in reads:access(e,'read',record)
        for e in writes:access(e,'write',record)
        samples=[];used=set()
        for i,low in enumerate(reads):
            if low['address']!=0x84:
                continue
            assert low['pc'] in layout['counterPairs'] and i+1<len(reads)
            high=reads[i+1];pair=layout['counterPairs'][low['pc']]
            assert high['address']==0x85 and high['pc']==pair['highPc']
            assert high['cycle']==low['cycle']+2
            assert (low['generation'],low['slot'])==(high['generation'],high['slot'])
            masked(low['instructionStartCycle'],high['cycle'])
            phase=low['value']+256*high['value']
            assert 0<=phase<61001, 'finite no-wrap counter window'
            samples.append(dict(cycle=low['cycle'],phase=phase,pc=low['pc'],role=pair['role'],
                                generation=low['generation'],slot=low['slot']))
            used.update((i,i+1))
        flags=[e for i,e in enumerate(reads) if i not in used]
        assert len(flags)==3 and all(e['address']==0x36 and not e['value']&2 for e in flags), 'no-pending timer scope'
        assert len(samples)==1+record['consumedSlots']
        guard=one([s for s in samples if s['role']=='guard'],'one actual guard latch')
        epochs={s['cycle']-s['phase'] for s in samples}
        assert len(epochs)==1
        raw_epoch=epochs.pop();index=indices[(record['start'],record['end'])]
        if previous_index is None or index!=previous_index+1:
            assert active is None and rest==0, 'unobserved compare inside an armed chain'
            epoch=raw_epoch
            previous_top=timer['priorTop']  # Explicit observed carry-in only.
            assert type(previous_top) is int and 0<=previous_top<=65535
        assert epoch==raw_epoch, 'raw latch and preceding actual OCR disagree'
        assert 0<=record['start']-epoch<=previous_top
        assert timer['stepperWaitBefore']==rest
        counters+=len(samples)
        calls={}
        for call in timer['calls']:
            name=call['symbol']
            assert name in call_names and name not in calls and call['function']==call_names[name]
            assert call['returnPc'] in layout['returnCalls']
            target=layout['returnCalls'][call['returnPc']]
            assert target['symbol']==name and target['function']==call['function']
            assert call['resumePc']==call['returnPc'] and call['resumeDepth']==call['depth']
            assert type(call['depth']) is int and call['depth']>=0
            outer(call['entryCycle'],record);outer(call['resumeCycle'],record)
            assert call['entryCycle']<call['resumeCycle']
            assert call['entryOwner']==actual_owner(call['entryCycle'])
            assert call['returnOwner']==actual_owner(call['resumeCycle'])
            assert isinstance(call['returnAbiHex'],str) and len(call['returnAbiHex'])==8
            abi=bytes.fromhex(call['returnAbiHex'])
            assert type(call['returnValue']) is int and int.from_bytes(abi,'little')==call['returnValue']
            calls[name]=call
        ordered=sorted(calls.values(),key=lambda c:c['entryCycle'])
        assert all(a['resumeCycle']<b['entryCycle'] for a,b in zip(ordered,ordered[1:]))
        queue=calls.get(queue_name);correction=calls.get(correction_name)
        old,new=record['before']['generation'],record['after']['generation']
        assert old==owner(record['start']) and new==owner(record['end'])
        assert record['consumedGeneration']==old and record['consumedSlots'] in (0,1)
        publications=timer['periodPublications']
        assert len(publications)<=1
        anchor=None
        if record['consumedSlots']:
            assert rest==0 and active is not None and old==active['generation']
            assert epoch==active['nominalTarget'], ('nominal consumption compare shifted',old)
            assert record['consumedPeriod']==expected[old]['period']==active['period']
            anchor=one([s for s in samples if s['role']!='guard'],'one consumed-slot anchor')
            assert anchor['role']=='queue-anchor' and anchor['generation']==old
            if old in xs:
                edge=one([e for e in planner['physicalXYZEdges'] if e['generation']==old and e['axis']=='X' and e['value']==1], 'consumed X edge')
            else:
                edge=one([e for e in row['extrusion']['publications'] if e['kind']=='base' and
                          record['start']<=e['cycle']<record['end'] and owner(e['cycle']+1)==old], 'consumed E base publication')
                assert edge['delta']==1
            assert record['start']<edge['cycle']<anchor['cycle']<record['end']
            consumptions.append(dict(generation=old,compareEpoch=epoch,nominalTarget=active['nominalTarget'],
                                     irqEntry=record['start'],anchorCycle=anchor['cycle']))
            active=None
        else:
            assert record['consumedPeriod'] is None
        if rest:
            assert queue is None and not publications and not record['consumedSlots']
            assert active is not None and old==new==active['generation']
            assert epoch+rest==active['nominalTarget']
            nominal=rest-1;role='wait'
        else:
            assert queue is not None, 'expected queue dispatch, no exhausted-owner/idle inference'
            queue_returns+=1
            assert queue['entryOwner']['generation']==old and queue['returnOwner']['generation']==new
            if anchor:
                assert queue['entryCycle']<anchor['cycle']<queue['resumeCycle']
            if publications:
                publication,=publications;stores=publication['stores'];g=publication['generation']
                assert g==new and g in expected and g not in arms and publication['publicationNumber']==1
                assert publication['slot']==states[g]['slot']
                assert len(stores)==4
                assert [e['address'] for e in stores]==list(range(binding['periodAddress'],binding['periodAddress']+4))
                assert [e['pc'] for e in stores]==binding['periodStorePcs']
                for e in stores:
                    access(e,'write',record)
                    assert (e['generation'],e['slot'])==(g,states[g]['slot'])
                for a,b in zip(stores,stores[1:]):store_gap(a,b,record)
                period=int.from_bytes(bytes(e['value'] for e in stores),'little')
                assert 0<period<1<<24 and period==expected[g]['period']==publication['period']
                assert publication['clockTicks']==expected[g]['clock']['ticks']
                assert publication['clockPeak']==expected[g]['clock']['peak']
                assert publication['cycle']==stores[-1]['cycle']
                assert queue['entryCycle']<stores[0]['cycle']<=stores[-1]['cycle']<queue['resumeCycle']
                assert states[g]['activationCycle']<stores[0]['cycle']
                if record['consumedSlots']:
                    assert (old,g) in joins and anchor['cycle']<stores[0]['cycle']
                    nominal=period+anchor['phase'];role='transfer';transfers.append((old,g))
                else:
                    assert old is None and g not in {b for a,b in joins}
                    nominal=period;role='start'
                active=dict(generation=g,period=period,publicationCycle=publication['cycle'],
                            nominalTarget=epoch+nominal+1,predecessor=old)
                if anchor:
                    assert active['nominalTarget']==anchor['cycle']+period+1
                arms[g]=active
            else:
                assert record['consumedSlots']==1 and new is None and old not in {a for a,b in joins}, 'unsupported exhausted-owner retry'
                assert any(r['generation']==old for r in record['retirements'])
                nominal=1000;role='stationary'
            assert queue['returnValue']==nominal, ('independent queue request',old,new)
        long_path=bool(rest) or nominal>=3000
        if long_path:
            assert correction is not None and correction['returnValue']==0, 'positive correction not measured in this scope'
            assert correction['entryOwner']['generation']==correction['returnOwner']['generation']==new
            assert correction['resumeCycle']<guard['cycle']
            correction_returns+=1
        else:
            assert correction is None
        requested=nominal if not long_path or nominal<65280 else 32768
        assert guard['generation']==new and guard['phase']+128<65536
        expected_top=max(requested,guard['phase']+128)
        expected_rest=max(nominal-expected_top,0)
        assert [e['address'] for e in writes]==[0x6f,0x89,0x88,0x89,0x88,0x6f], 'complete Timer1 stores'
        mask_off,early_high,early_low,final_high,final_low,mask_on=writes
        assert not mask_off['value']&2 and mask_on['value']&2 and mask_off['value']^mask_on['value']==2
        assert (final_high['pc'],final_low['pc'])==(layout['guardCommits'][guard['pc']]['highPc'],layout['guardCommits'][guard['pc']]['lowPc'])
        top=previous_top;commits=[]
        for high,low in ((early_high,early_low),(final_high,final_low)):
            assert high['pc']+4==low['pc'] and high['cycle']+2==low['cycle']
            masked(high['instructionStartCycle'],low['cycle'])
            assert high['cycle']-epoch<top+1 and low['cycle']-epoch<top+1
            top=high['value']*256+low['value']
            assert low['cycle']-epoch<=top
            commits.append(top)
        assert commits==[61000,expected_top]
        assert early_low['cycle']<flags[0]['cycle']<guard['cycle']<final_high['cycle']
        assert final_low['cycle']<flags[1]['cycle']<flags[2]['cycle']<mask_on['cycle']
        next_epoch=epoch+top+1
        assert record['end']<next_epoch, 'actual ISR return missed committed compare'
        if active:
            assert next_epoch+expected_rest==active['nominalTarget'], 'active nominal target shifted by guard'
        assert timer['compareEpoch']==epoch and timer['priorTop']==previous_top
        assert timer['finalTop']==expected_top and timer['nextCompareEpoch']==next_epoch
        assert timer['stepperWaitAfter']==expected_rest
        roles[role]+=1
        extensions.append(expected_top-requested)
        tails.append(record['end']-guard['cycle']);headroom.append(next_epoch-record['end'])
        epoch,rest,previous_top,previous_index=next_epoch,expected_rest,top,index
    assert active is None and rest==0
    assert sorted(arms)==list(selected)==sorted(c['generation'] for c in consumptions)
    assert transfers==joins
    assert roles['transfer']==len(joins) and roles['start']==roles['stationary']==36-len(joins)
    assert queue_returns==72-len(joins)
    return dict(scope='Complete nominal36 one-slot arm/Timer1-commit chain; finite no-wrap, no-pending, zero-correction trace only',
        selectedGenerations=list(selected),timer1BoundariesChecked=len(records),initialPublicationsChecked=len(arms),
        nominalConsumptionsChecked=len(consumptions),initialStartsChecked=roles['start'],
        actualSameVectorTransfersChecked=len(transfers),stationaryPairsChecked=11-len(joins),
        stationaryRetirementsChecked=roles['stationary'],continuationBoundariesChecked=roles['wait'],
        counterPairsChecked=counters,queueReturnsChecked=queue_returns,correctionReturnsChecked=correction_returns,
        nominalTargetsExact=True,allSummariesMatched=True,guardExtensionCount=sum(n>0 for n in extensions),
        maxGuardExtensionCycles=max(extensions),maxGuardReadToReturnCycles=max(tails),
        minCompareHeadroomCycles=min(headroom),arms=list(arms.values()),consumptions=consumptions,
        unsupportedBranches=['positive correction','pending/sticky Timer1 compare','timer wrap','exhausted E retry','generic cruise store reuse'],
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False,releaseProof=False)
