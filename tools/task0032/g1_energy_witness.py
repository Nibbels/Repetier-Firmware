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
            self.records.append(dict(start=pending['start'], end=end, before=before,
                after=after, consumedGeneration=old, consumedSlots=step['primarySlots'],
                consumedPeriod=before['stepIntervalTicks'] if step['primarySlots'] else None,
                oldSlotAfter=old_after, activations=deepcopy(activations),
                retirements=deepcopy(retirements)))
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
