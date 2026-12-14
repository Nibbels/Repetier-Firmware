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
            # Require both exact additions in the linked image. The low
            # SUBI immediate is the two's complement of the timer offset.
            # Bind the short and long sites again on every observed arm.
            register=event['register']
            sub=int(raw(pc+8)[2][1],0)
            assert sub in (96,128)
            for site,op,constant,reg in ((pc+8,'subi',sub,register),(pc+10,'sbci',255,register+1)):
                _,actual,args,_,word=raw(site)
                assert actual==op and args[0]=='r'+str(reg) and int(args[1],0)==constant
                assert word&0xf000==(0x5000 if op=='subi' else 0x4000)
                assert ((word>>4)&15)+16==reg and (((word>>4)&0xf0)|(word&15))==constant
            assert [raw(p)[1] for p in (pc+12,pc+14,pc+16,pc+18)]==['cp','cpc','brcc','movw']
            assert raw(pc+16)[3]==bytes.fromhex('08f4')
            assert accesses[pc+20]['address']==0x89 and accesses[pc+20]['register']==register+1
            assert accesses[pc+24]['address']==0x88 and accesses[pc+24]['register']==register
            guard_commits[pc]=dict(highPc=pc+20,lowPc=pc+24,offset=256-sub)
    assert sorted(v['offset'] for v in guard_commits.values())==[128,160]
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


def boundary_owner(planner, *, shared=()):
    owners = sorted([(e['cycle'], e['generation']) for e in planner['pointerSelections']] +
                    [(e['cycle'], None) for e in planner['pointerReleases']])
    # A repeat activation transfers logical ownership without a pointer write.
    # Only an explicitly verified shared-slot contract may add these events.
    for first,second in shared:
        a,=[e for e in planner['activations'] if e['generation']==second]
        r,=[e for e in planner['retirements'] if e['generation']==first]
        assert r['sharedSlotRetained'] is True and r['slot']==a['slot'] and r['cycle']<a['cycle']
        assert not any(e['generation']==second for e in planner['pointerSelections'])
        owners.append((a['cycle'],second))
    owners.sort()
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


def _one_slot_contract(expected, selected, x_selected, joins):
    return dict(case='xe-quarter-96', generations=tuple(selected),
        xGenerations=tuple(sorted(x_selected)), joins=tuple(joins),
        profiles={g:dict(primarySteps=1,profile=w['profile']) for g,w in expected.items()},
        slots={g:(dict(w,ordinal=1,remainingBefore=1,periodStoreExpected=True),)
               for g,w in expected.items()})


def _checked_slot_contract(contract):
    """Structural checks only; all numerical slot expectations come from the caller."""
    selected=tuple(contract['generations']);xs=frozenset(contract['xGenerations'])
    profiles,slots=contract['profiles'],contract['slots'];joins=list(contract['joins'])
    assert selected and selected==tuple(sorted(set(selected)))
    assert all(type(g) is int and g>0 for g in selected)
    assert set(profiles)==set(slots)==set(selected) and xs<=set(selected)
    pairs={(a,b) for a,b in zip(selected,selected[1:]) if a in xs and b in xs}
    assert len(joins)==len(set(joins)) and set(joins)<=pairs
    # Only the independently declared grid contract may substitute a
    # full energy boundary for the squared legacy pair exit rate.
    grid = contract.get('gridExitEnergies', {})
    grid_links = tuple(contract.get('gridJoins', ()))
    assert len(grid_links)==len(set(grid_links)) and set(grid_links)<=set(joins)
    assert set(grid)=={a for a,b in grid_links}
    for a,b in grid_links:
        assert type(grid[a]) is int and 0<grid[a]<=min(
            profiles[a]['profile']['maximumRate'], profiles[b]['profile']['maximumRate'])**2
        assert slots[a][-1]['clock']['ticks']==grid[a]
        assert slots[b][0]['entryRate']==slots[a][-1]['clock']['peak']
    # Short repeated/grid paths can leave a reserved exit below its bound.
    # This additional contract never changes the legacy distinct-grid check.
    shared=tuple(contract.get('sharedSlotJoins',()))
    short_grid=tuple(contract.get('shortGridJoins',()))
    short_reserves=contract.get('shortExitReserves',{})
    links=shared+short_grid
    assert len(links)==len(set(links)) and set(links)<=set(joins)
    assert not (set(links)&set(grid_links)) and set(short_reserves)=={a for a,b in links}
    for a,b in links:
        ceiling=min(profiles[a]['profile']['maximumRate'],profiles[b]['profile']['maximumRate'])**2
        assert type(short_reserves[a]) is int and 0<slots[a][-1]['clock']['ticks']<=short_reserves[a]<=ceiling
        assert slots[b][0]['entryRate']==slots[a][-1]['clock']['peak']
        if (a,b) in shared:
            assert profiles[a]==profiles[b]
    for g in selected:
        n=profiles[g]['primarySteps'];profile=profiles[g]['profile']
        assert type(n) is int and n>0 and len(slots[g])==n
        assert set(profile)=={'startRate','endRate','maximumRate','acceleration'}
        assert all(type(v) is int for v in profile.values())
        assert profile['maximumRate']>0 and profile['acceleration']>0
        for ordinal,want in enumerate(slots[g],1):
            assert want['ordinal']==ordinal and type(want['ordinal']) is int, ('slot ordinal',g,ordinal)
            assert want['remainingBefore']==n-ordinal+1, ('slot remaining contract',g,ordinal)
            assert want['profile']==profile and want['exitEnergy']==short_reserves.get(g,grid.get(g,profile['endRate']**2))
            assert type(want['periodStoreExpected']) is bool
            assert type(want['period']) is int and 0<want['period']<1<<24
            assert 0<=want['entryRate']<=profile['maximumRate']
            assert set(want['clock'])=={'ticks','steps','peak','epochs'}
            assert want['clock']['steps']>0 and want['clock']['epochs']==0
            if ordinal==1:
                assert want['periodStoreExpected'], ('initial slot must publish',g)
            else:
                previous=slots[g][ordinal-2]
                assert want['entryRate']==previous['clock']['peak'], ('slot root continuity',g,ordinal)
                if not want['periodStoreExpected']:
                    maximum=profile['maximumRate']
                    scale=want.get('intervalScale',0)
                    if 'intervalScale' in want:
                        assert contract['case'] in ('xe-eight-128-flow-on','xe-eight-128-flow-off',
                                                    'xe-eight-128-flow5-on','xe-eight-128-flow5-off',
                                                    'xe-eight-128-ratios-on','xe-eight-128-ratios-off',
                                                    'xe-eight-128-bursts-on','xe-eight-128-bursts-off')
                    assert type(scale) is int and (scale==0 or 1024<=scale<=20480)
                    assert previous.get('intervalScale',0)==scale
                    target=maximum if scale==0 else maximum*1024//scale
                    assert target>0 and previous['entryRate']==previous['clock']['peak']==want['entryRate']==target
                    assert previous['clock']['ticks']==target**2
                    assert want['clock']==previous['clock'] and want['period']==previous['period']
                    assert want['remainingBefore']>want['clock']['steps'], ('cruise outside horizon',g,ordinal)
    return selected,xs,profiles,slots,joins


def _slot_boundary_evidence(row, contract):
    """One complete owner/IRQ/energy census for independently declared slots."""
    selected,x_selected,profiles,slots,joins=_checked_slot_contract(contract)
    assert row['case']==contract['case'] and row['newGenerationExactPeriodProof'] is False
    observations=row['newGenerationEnergyBoundaries']
    assert observations['selectedGenerations']==list(selected)
    assert observations['armToTimerDeadlineBoundaryObserved'] is False
    assert observations['fullCaseExactPeriodProof'] is False
    planner=row['actualPlanner'];generations={g['generation']:g for g in planner['generations']}
    shared=tuple(contract.get('sharedSlotJoins',()))
    owner=boundary_owner(planner,shared=shared);events=boundary_events
    counts=planner['countEvents'];count_stamps=[e['cycle'] for e in counts]
    completed={g:0 for g in selected}
    def one(rows):
        assert len(rows)==1, ('expected one boundary',len(rows))
        return rows[0]
    def profile(snapshot,g):
        for field,value in profiles[g]['profile'].items():
            assert snapshot[field]==value, ('numerical endpoint/profile',g,field,snapshot[field],value)
    def state(snapshot,t):
        g=snapshot['generation']
        assert g==owner(t), ('active generation owner',t,g,owner(t))
        count=counts[bisect_left(count_stamps,t)-1]['count']
        assert snapshot['count']==count
        if g is None:
            assert snapshot['activePointer']=='0x0' and snapshot['profile'] is None
            assert snapshot['activationCycle'] is None
            return  # directionOwner and clock may legally retain stale values.
        generation=generations[g]
        assert snapshot['readIndex']==generation['slot']
        assert snapshot['activePointer']==generation['latest']['address']
        assert snapshot['profile']['slot']==generation['slot']
        activated=generation['activationCycle']
        assert snapshot['activationCycle']==(activated if activated<t else None)
        if g not in slots or snapshot['activationCycle'] is None:
            return
        n=profiles[g]['primarySteps'];left=n-completed[g]
        assert 0<=left<=n
        want=slots[g][min(completed[g],n-1)]
        profile(snapshot['profile'],g)
        assert snapshot['directionOwner']==1 and snapshot['queuedPrimarySteps']==n
        assert snapshot['profile']['remaining']==left, ('logical slot remaining',g,completed[g],left)
        # The entry root is retained through arming. Exhausted E owners may
        # hold the completed final root while their physical suffix drains.
        rate=want['entryRate'] if left else want['clock']['peak']
        assert snapshot['queuedRate']==rate, ('queued entry/completed rate',g,snapshot['queuedRate'],rate)
        assert snapshot['queuedExitEnergy']==want['exitEnergy'], ('exit reserve',g)
        assert snapshot['clock']==want['clock'], ('armed clock',g,snapshot['clock'],want['clock'])
        assert snapshot['stepIntervalTicks']==want['period'], ('armed period',g)

    relevant=selected_boundary_irqs(row,selected,owner);records=observations['records']
    assert [(r['start'],r['end']) for r in records]==[(i['start'],i['end']) for i in relevant], 'missing/extra/reordered Timer1 boundary'
    for record,irq in zip(records,relevant):
        state(record['before'],irq['start'])
        assert record['activations']==events(planner['activations'],irq)
        assert record['retirements']==events(planner['retirements'],irq)
        old=record['before']['generation']
        assert record['consumedGeneration']==old and record['consumedSlots'] in (0,1)
        if old is None:
            assert record['oldSlotAfter'] is None and record['consumedSlots']==0
        else:
            old_after=record['oldSlotAfter']
            assert old_after['slot']==generations[old]['slot']
            new=record['after']['generation']
            if (old,new) in shared:
                before,after=record['before'],record['after']
                assert record['consumedSlots']==before['profile']['remaining']==1
                assert before['activePointer']==after['activePointer'] and before['readIndex']==after['readIndex']
                assert before['count']==after['count']
                assert old_after==after['profile'] and old_after['remaining']==profiles[new]['primarySteps']
                assert before['profile']['flags']&96==32 and after['profile']['flags']&96==96
                r=one([r for r in record['retirements'] if r['generation']==old])
                assert r['sharedSlotRetained'] is True and r['countAfter']==before['count']
                assert r['slot']==generations[old]['slot']==generations[new]['slot']
                assert not events(planner['pointerSelections'],irq) and not events(planner['pointerReleases'],irq)
            else:
                assert old_after['remaining']==record['before']['profile']['remaining']-record['consumedSlots']
            if new==old:
                assert old_after==record['after']['profile'], 'same-owner post-vector slot mismatch'
            if old in slots:profile(old_after,old)
        if record['consumedSlots']:
            assert record['consumedPeriod']==record['before']['stepIntervalTicks']
            if old in completed:
                assert completed[old]<profiles[old]['primarySteps'], ('extra logical consumption',old)
                completed[old]+=1
        else:
            assert record['consumedPeriod'] is None
        state(record['after'],irq['end'])
        if record['after']['generation'] is None and any(r['generation'] in selected for r in record['retirements']):
            assert record['after']['queuedRate']==0, 'stationary retirement retained rate'
            assert record['after']['queuedExitEnergy']==0, 'stationary retirement retained exit reserve'

    starts,consumptions={},{}
    for g in selected:
        n=profiles[g]['primarySteps']
        assert completed[g]==n, ('complete logical consumptions',g,completed[g],n)
        starts[g]=one([r for r in records if any(a['generation']==g for a in r['activations'])])
        first=starts[g]['after']
        assert first['generation']==g and first['profile']['remaining']==n
        assert first['queuedRate']==slots[g][0]['entryRate']
        consumed=consumptions[g]=[r for r in records if r['consumedGeneration']==g and r['consumedSlots']==1]
        assert len(consumed)==n
        observed=[p for p in row['armedPrimaryPeriods'] if p['generation']==g]
        assert observed==[dict(generation=g,period=w['period']) for w in slots[g]], ('complete logical periods',g)
        if g in x_selected:
            physical=[p for p in planner['physicalXYZEdges'] if p['generation']==g and p['axis']=='X' and p['value']==1]
            assert all(p['sign']==1 for p in physical)
        else:
            physical=[p for p in row['extrusion']['publications'] if p['kind']=='base' and owner(p['cycle']+1)==g]
            assert all(p['delta']==1 for p in physical)
        assert len(physical)==n, ('complete physical/base consumptions',g,len(physical),n)
        for ordinal,(record,want,event) in enumerate(zip(consumed,slots[g],physical),1):
            assert record['before']['profile']['remaining']==want['remainingBefore']
            assert record['consumedPeriod']==want['period']
            assert record['start']<=event['cycle']<record['end'], ('consumption event IRQ',g,ordinal)
        assert starts[g]['end']<=consumed[0]['start']
    for a,b in joins:
        handoff=consumptions[a][-1]
        assert handoff is starts[b]
        assert handoff['before']['generation']==a and handoff['after']['generation']==b
        assert handoff['after']['queuedRate']==slots[b][0]['entryRate']
        if slots[b][0]['entryRate']==slots[a][-1]['clock']['peak']:
            assert handoff['after']['queuedRate']==handoff['before']['clock']['peak']
    result=dict(energyBoundaryObserved=True,selectedGenerations=list(selected),
        completeSelectedTimer1Boundaries=len(records),initialArmsChecked=len(selected),
        beforeConsumptionStatesChecked=sum(completed.values()),actualSameVectorJoinsChecked=len(joins),
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False)
    return result,starts,consumptions


def _verify_slot_boundaries(row, contract):
    result,_,_=_slot_boundary_evidence(row,contract)
    return dict(result,logicalArmsChecked=sum(p['primarySteps'] for p in contract['profiles'].values()))


def verify_boundaries(row, expected, *, selected=SELECTED, x_selected=X_SELECTED, blocks=BLOCKS):
    """Preserve the historical12/full36 one-slot domain and exact report shape."""
    assert row['case']=='xe-quarter-96' and row['newGenerationExactPeriodProof'] is False
    selected=tuple(selected)
    assert selected and selected==tuple(sorted(set(selected))) and len(selected) in (12,36)
    assert set(expected)==set(selected) and set(x_selected)<=set(selected)
    contract=_one_slot_contract(expected,selected,x_selected,[(a,b) for _,a,b,_ in blocks])
    result,starts,consumptions=_slot_boundary_evidence(row,contract)
    for _,a,b,e in blocks:
        assert consumptions[b][-1]['end']<=starts[e]['start']
    return result


def _verify_slot_timer_commits(row, contract, layout):
    """One raw Timer1 proof for every independently declared logical slot.

    The caller has already proved the manifest, immutable nominal profiles and
    full energy ledger. Stores and logical arms are distinct: a declared cruise
    arm can retain its period while still anchoring a new nominal target.
    """
    selected,xs,profiles,slots,joins=_checked_slot_contract(contract)
    assert row['case']==contract['case']
    observations=row['newGenerationEnergyBoundaries']
    assert observations['selectedGenerations']==list(selected)
    records=observations['records']
    assert records and all(isinstance(r.get('timerCommit'),dict) for r in records), 'complete timer observations'
    planner=row['actualPlanner'];owner=boundary_owner(planner,shared=tuple(contract.get('sharedSlotJoins',())))
    states={s['generation']:s for s in planner['generations']}
    assert all(g in states and states[g]['expected']['primarySteps']==profiles[g]['primarySteps'] for g in selected)
    assert all(states[g]['expected']['primaryAxis']==(0 if g in xs else 3) for g in selected)
    pairs={(a,b) for a,b in zip(selected,selected[1:]) if a in xs and b in xs}
    relevant=selected_boundary_irqs(row,selected,owner)
    assert [(r['start'],r['end']) for r in records]==[(i['start'],i['end']) for i in relevant], 'complete selected timer census'
    all_irqs=[i for i in row['irqSpans'] if i['vector']==17 and not i['nested']]
    indices={(i['start'],i['end']):j for j,i in enumerate(all_irqs)}
    assert len(indices)==len(all_irqs)
    masks=row['actualForeground']['observedIclearIntervals']
    assert all(a<b for a,b in masks) and all(a[1]<=b[0] for a,b in zip(masks,masks[1:]))
    mask_starts=[a for a,b in masks]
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
        i=bisect_left(mask_starts,start+1)-1
        assert i>=0 and end<masks[i][1], ('timer access must stay I-clear',start,end)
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
    arms={};consumptions=[];transfers=[];roles={k:0 for k in ('start','transfer','rearm','wait','stationary')}
    completed={g:0 for g in selected};stored={g:0 for g in selected};last_store={}
    physical={}
    for g in selected:
        if g in xs:
            physical[g]=[e for e in planner['physicalXYZEdges'] if e['generation']==g and e['axis']=='X' and e['value']==1]
        else:
            physical[g]=[e for e in row['extrusion']['publications'] if e['kind']=='base' and owner(e['cycle']+1)==g]
        assert len(physical[g])==profiles[g]['primarySteps'], ('complete physical/base consumptions',g)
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
        anchor=None;completed_arm=None
        if record['consumedSlots']:
            assert rest==0 and active is not None and old==active['generation'], 'logical consumption requires ready arm'
            ordinal=completed[old]+1
            assert active['ordinal']==ordinal and ordinal<=profiles[old]['primarySteps']
            want=slots[old][ordinal-1]
            assert epoch==active['nominalTarget'], ('nominal consumption compare shifted',old)
            assert record['consumedPeriod']==want['period']==active['period']
            anchor=one([s for s in samples if s['role']!='guard'],'one consumed-slot anchor')
            assert anchor['role']=='queue-anchor' and anchor['generation']==old
            edge=physical[old][ordinal-1]
            if old not in xs:assert edge['delta']==1
            assert record['start']<edge['cycle']<anchor['cycle']<record['end']
            consumptions.append(dict(generation=old,compareEpoch=epoch,nominalTarget=active['nominalTarget'],
                                     irqEntry=record['start'],anchorCycle=anchor['cycle'],ordinal=ordinal))
            completed[old]=ordinal;completed_arm=active;active=None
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
            if new is not None:
                g=new
                assert g in slots
                if record['consumedSlots']:
                    assert completed_arm is not None
                    if old==g:
                        assert completed[old]<profiles[old]['primarySteps'], 'unsupported exhausted-owner retry'
                        ordinal=completed[old]+1;role='rearm'
                    else:
                        assert completed[old]==profiles[old]['primarySteps'] and (old,g) in joins
                        assert completed[g]==0
                        ordinal=1;role='transfer';transfers.append((old,g))
                else:
                    assert old is None and completed[g]==0 and g not in {b for a,b in joins}
                    ordinal=1;role='start'
                identity=(g,ordinal)
                assert identity not in arms, ('duplicate logical arm',identity)
                want=slots[g][ordinal-1];period=want['period'];publication_cycle=None
                if want['periodStoreExpected']:
                    publication=one(publications,'one required period publication')
                    stores=publication['stores']
                    assert publication['generation']==g and publication['slot']==states[g]['slot']
                    assert publication['publicationNumber']==stored[g]+1, ('period publication ordinal',g)
                    assert len(stores)==4
                    assert [e['address'] for e in stores]==list(range(binding['periodAddress'],binding['periodAddress']+4))
                    assert [e['pc'] for e in stores]==binding['periodStorePcs']
                    for e in stores:
                        access(e,'write',record)
                        assert (e['generation'],e['slot'])==(g,states[g]['slot'])
                    for a,b in zip(stores,stores[1:]):store_gap(a,b,record)
                    actual_period=int.from_bytes(bytes(e['value'] for e in stores),'little')
                    assert 0<actual_period<1<<24 and actual_period==period==publication['period']
                    assert publication['clockTicks']==want['clock']['ticks']
                    assert publication['clockPeak']==want['clock']['peak']
                    assert publication['cycle']==stores[-1]['cycle']
                    assert queue['entryCycle']<stores[0]['cycle']<=stores[-1]['cycle']<queue['resumeCycle']
                    assert states[g]['activationCycle']<stores[0]['cycle']
                    if anchor:assert anchor['cycle']<stores[0]['cycle']
                    stored[g]+=1;publication_cycle=publication['cycle'];last_store[g]=publication_cycle
                else:
                    assert not publications, ('unexpected cruise period store',g,ordinal)
                    assert role=='rearm' and old==g and ordinal>1 and g in last_store
                    before,after=record['before'],record['after']
                    assert before['clock']==after['clock']==want['clock'], ('cruise held clock',g,ordinal)
                    assert before['stepIntervalTicks']==after['stepIntervalTicks']==period
                    assert before['queuedRate']==after['queuedRate']==want['entryRate']
                    assert before['profile']['remaining']==want['remainingBefore']+1
                    assert after['profile']['remaining']==want['remainingBefore']
                nominal=period+anchor['phase'] if anchor else period
                active=dict(generation=g,period=period,publicationCycle=publication_cycle,
                    nominalTarget=epoch+nominal+1,predecessor=old,ordinal=ordinal,
                    remainingBefore=want['remainingBefore'],periodStoreExpected=want['periodStoreExpected'],
                    retainedPublicationCycle=last_store[g])
                if anchor:
                    assert active['nominalTarget']==anchor['cycle']+period+1
                arms[identity]=active
            else:
                assert not publications
                assert record['consumedSlots']==1 and old not in {a for a,b in joins}, 'unsupported exhausted-owner retry'
                assert completed[old]==profiles[old]['primarySteps'], ('premature stationary retirement',old)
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
        offset=128 if long_path else 160
        assert layout['guardCommits'][guard['pc']]['offset']==offset
        assert guard['generation']==new and guard['phase']+offset<65536
        expected_top=max(requested,guard['phase']+offset)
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
    identities=[(g,w['ordinal']) for g in selected for w in slots[g]]
    assert sorted(arms)==identities==[(c['generation'],c['ordinal']) for c in consumptions], 'complete logical arm/consume identities'
    assert transfers==joins
    generation_count=len(selected);slot_count=len(identities)
    assert roles['transfer']==len(joins) and roles['start']==roles['stationary']==generation_count-len(joins)
    assert roles['rearm']==slot_count-generation_count
    assert queue_returns==slot_count+generation_count-len(joins)
    publications=sum(stored.values())
    assert publications==sum(w['periodStoreExpected'] for g in selected for w in slots[g])
    return dict(scope='Complete declared logical-slot arm/Timer1-commit chain; finite no-wrap, no-pending, zero-correction trace only',
        selectedGenerations=list(selected),timer1BoundariesChecked=len(records),initialPublicationsChecked=generation_count,
        nominalConsumptionsChecked=len(consumptions),initialStartsChecked=roles['start'],
        actualSameVectorTransfersChecked=len(transfers),stationaryPairsChecked=len(pairs)-len(joins),
        stationaryRetirementsChecked=roles['stationary'],continuationBoundariesChecked=roles['wait'],
        counterPairsChecked=counters,queueReturnsChecked=queue_returns,correctionReturnsChecked=correction_returns,
        nominalTargetsExact=True,allSummariesMatched=True,guardExtensionCount=sum(n>0 for n in extensions),
        maxGuardExtensionCycles=max(extensions),maxGuardReadToReturnCycles=max(tails),
        minCompareHeadroomCycles=min(headroom),arms=list(arms.values()),consumptions=consumptions,
        unsupportedBranches=['positive correction','pending/sticky Timer1 compare','timer wrap','exhausted E retry',
                             'cruise outside the fixed declared profile/cache domain'],
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False,releaseProof=False,
        logicalArmsChecked=slot_count,periodPublicationsChecked=publications,
        sameOwnerRearmsChecked=roles['rearm'],reusedPeriodArmsChecked=slot_count-publications)


def verify_timer_commits(row, expected, blocks, layout):
    """Preserve the strict nominal36 one-slot interface and its report bytes."""
    selected=tuple(sorted(expected))
    assert len(selected)==36 and row['case']=='xe-quarter-96'
    observations=row['newGenerationEnergyBoundaries']
    assert observations['selectedGenerations']==list(selected)
    records=observations['records']
    assert records and all(isinstance(r.get('timerCommit'),dict) for r in records), 'complete timer observations'
    states={s['generation']:s for s in row['actualPlanner']['generations']}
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
    # One-slot generation changes are restricted to the approved pairs before
    # entering the common arithmetic, including the historical pair diagnostic.
    for record in records:
        if record['consumedSlots'] and record['timerCommit']['periodPublications']:
            old,new=record['before']['generation'],record['after']['generation']
            assert (old,new) in joins
    contract=_one_slot_contract(expected,selected,xs,joins)
    result=_verify_slot_timer_commits(row,contract,layout)
    for key in ('logicalArmsChecked','periodPublicationsChecked','sameOwnerRearmsChecked','reusedPeriodArmsChecked'):
        result.pop(key)
    result['scope']='Complete nominal36 one-slot arm/Timer1-commit chain; finite no-wrap, no-pending, zero-correction trace only'
    result['unsupportedBranches'][-1]='generic cruise store reuse'
    result['arms']=[{k:arm[k] for k in ('generation','period','publicationCycle','nominalTarget','predecessor')}
                    for arm in result['arms']]
    result['consumptions']=[{k:c[k] for k in ('generation','compareEpoch','nominalTarget','irqEntry','anchorCycle')}
                            for c in result['consumptions']]
    return result
