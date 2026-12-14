#!/usr/bin/env python3
"""Finite real Binary V2 G1 streams on the maintained linked AVR executor.

This is a declared workload driver, not another firmware/interrupt emulator.
It reuses the actual instruction, foreground, peripheral and credit owners.
Acceptance of its finite ledgers is separate from the 20 kB/s objective.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import time
from types import SimpleNamespace
from zipfile import ZipFile

sys.dont_write_bytecode = True

import printline_layout as pl
from advance_chain_linked import (prepare_chain, MotionPathCharge, OUTPUT,
                                 PREPARED_ACCELERATION, primary_edge_timing)
from advance_arrival import fixed_profile_slots, projected_lead
from command_foreground import CommandForeground, required_layout as command_layout
from dms_foreground import required_layout as dms_layout
from foreground_fixture import (Foreground, prepare_image, ui_layout,
                                required_layout as foreground_layout)
from g1_manifest import G1Manifest, ManifestCommandForeground
from g1_heterogeneous import (CASE_NAME as HETEROGENEOUS_CASE_NAME,
                              CASE as HETEROGENEOUS_CASE,
                              make_manifest as make_heterogeneous_manifest)
from g1_helper_profile import authenticate_image, file_digest
from mesh_host_credit import CreditHost
from mesh_lcd_gpio import PanelLcd
from nested_e_linked import (NestedE, initialize_rx, initialize_tx, receiver_bounds,
                             transmitter_bounds, receiver_result)
from peripheral_fixture import WarmPeripherals
from planner_foreground import (initialize_planner, PlannerForeground, fget,
                                required_layout as planner_layout)
from usart_rx import UsartRx
from usart_tx import replay_store_orders

CLOCK = 16_000_000
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
# Drain horizons are fixed before execution. Throughput uses the first wire
# start through the final actual ACK, never a favorable queue subinterval.
SERVICE_CALLS = (
    'GCodeInput::serviceEmergencyInput()', 'UIDisplay::serviceDisplay()',
    'UIDisplay::renderNormalRow(', 'recalculateZCompensation()', 'loopFeatures()',
    'handleScanWorkTasks(', 'PrintLine::waitForFreeLine(',
    'PrintJob::servicePendingOutput(', 'lcdWriteByte(', 'pendingEmergency(',
    'serviceTransportFailure()', 'GCodeInput::keepAlive(',
    'BinaryFrame::validChecksum(', 'BinaryFrame::size(',
)
CASES = {
    'x-quarter-96-slow-prefix-1000': dict(count=96, xQuantum=.25, eQuantum=0.,
        prefixSlots=144, prefixMaximumRate=1000, prefixJoinRate=1000,
        start=65536, finishMs=820, scopeMs=890, thermalPasses=8),
    'x-quarter-96': dict(count=96, xQuantum=.25, eQuantum=0., prefixSlots=144,
                         start=65536, finishMs=520, scopeMs=590, thermalPasses=5),
    'xe-quarter-96': dict(count=96, xQuantum=.25, eQuantum=.125, prefixSlots=144,
                          start=65536, finishMs=620, scopeMs=690, thermalPasses=6),
    'x-eight-128': dict(count=128, xQuantum=8., eQuantum=0., prefixSlots=144,
        start=65536, finishMs=920, scopeMs=990, thermalPasses=9),
    'x-eight-128-slow-prefix-1000': dict(count=128, xQuantum=8., eQuantum=0., prefixSlots=144,
        prefixMaximumRate=1000, prefixJoinRate=1000,
        start=65536, finishMs=1320, scopeMs=1390, thermalPasses=13),
    HETEROGENEOUS_CASE_NAME: dict(HETEROGENEOUS_CASE),
}


XE = {'xe-eight-128-'+mode: dict(CASES['x-eight-128-slow-prefix-1000'],
        eQuantum=4., advanceMs=advance, finishMs=1420, scopeMs=1490, thermalPasses=14)
      for mode,advance in (('on',20.),('off',0.))}
# Finite UART start phases. Use the same stream and Advance settings.
XE['xe-eight-128-64000-off'] = dict(XE['xe-eight-128-off'], start=64000)
XE['xe-eight-128-80000-on'] = dict(XE['xe-eight-128-on'], start=80000)
XE['xe-eight-128-128000-off'] = dict(XE['xe-eight-128-off'], start=128000)
FLOW = {'xe-eight-128-flow-'+mode: dict(XE['xe-eight-128-'+mode],
             finishMs=1620, scopeMs=1690, thermalPasses=16) for mode in ('on','off')}
FLOW.update({'xe-eight-128-flow5-'+mode: dict(XE['xe-eight-128-'+mode],
             feedMmPerSecond=5, finishMs=1912, scopeMs=1990, thermalPasses=19)
             for mode in ('on','off')})
# Per-line signed E steps in the absolute binary G1 stream.
RATIO_STEPS = [e for count,e in ((16,1),(16,3),(12,-2),(12,2),(16,7),
                                (8,0),(8,-5),(8,5),(16,6),(16,1))
               for _ in range(count)]
assert len(RATIO_STEPS)==128 and sum(RATIO_STEPS)==288
RATIOS = {'xe-eight-128-'+timing+'-'+mode: dict(XE['xe-eight-128-'+mode],
             eQuantum=1.,signedE=RATIO_STEPS,bursts=bursts,
             finishMs=1620, scopeMs=1690, thermalPasses=16)
          for mode in ('on','off')
          for timing,bursts in (('ratios',[]),
              ('bursts',[890,943,969,1023,1063,1119,1151]))}
FLOW.update(RATIOS)
XE.update(FLOW)
CASES.update(XE)


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def round_away(value):
    return math.copysign(math.floor(abs(value) + .5), value)


def make_manifest(initial, case):
    """Independent absolute-coordinate and fractional E contract, before run.

No work offset/jog/bed correction or E multiplier change is admitted here.
Every float operation relevant to stored coordinates/carry rounds binary32.
Expected motion is derived from declared inputs, never from publications.
"""
    scale = initial['stepsPerMm']
    origin = list(initial['prefixEndpointXYZ'])
    xyz = origin[:]
    logical_e = initial['extrusionPlannerFloats'][0]
    carry = initial['extrusionPlannerFloats'][2]
    e_origin = logical_e
    target = list(initial['moveTargetFloats'])
    assert len(target) == 11 and target[4:] == [0.] * 7
    rows, expected = [], []
    for line in range(1, case['count'] + 1):
        fields = {'x': f32((origin[0] + line * case['xQuantum']) / scale[0])}
        if case['eQuantum']:
            goal = sum(case['signedE'][:line]) if 'signedE' in case else line*case['eQuantum']
            fields['e'] = f32(e_origin + goal / scale[3])
        for axis, key in enumerate(('x', 'y', 'z', 'e')):
            if key in fields:
                target[axis] = fields[key]
                target[4 + axis] = 0.
        endpoint = [int(round_away(f32(fields['x'] * scale[0]))), *xyz[1:]]
        delta = [a-b for a, b in zip(endpoint, xyz)]
        target_e = fields.get('e', logical_e)
        request = f32(f32(target_e-logical_e) * scale[3])
        e_steps = int(round_away(request))
        residue = f32(f32(request-e_steps) + carry)
        if residue >= .5:
            e_steps += 1
            residue = f32(residue-1.)
        elif residue < -.5:
            e_steps -= 1
            residue = f32(residue+1.)
        assert -.5 <= residue < .5
        delta.append(e_steps)
        primary = max((3, 2, 0, 1), key=lambda axis: abs(delta[axis]))
        steps = abs(delta[primary])
        gain = (int(f32(f32(request / steps) * f32(case.get('advanceMs',20.)*f32(65.536))))
                if steps and any(delta[:3]) and request > 0 else 0)
        rows.append(dict(line=line, fields=fields))
        expected.append(dict(line=line, deltaSigned=delta, endpointXYZ=endpoint,
            primaryAxis=primary, primarySteps=steps, leadGain=gain,
            requestedESteps=request,
            ePlannerHex=struct.pack('<fff', target_e, 0., residue).hex(),
            moveTargetHex=struct.pack('<11f4B', *target, 0, 0, 0, 0).hex(),
            maximumRateUpper=31250))
        xyz, logical_e, carry = endpoint, target_e, residue
    return G1Manifest(rows), expected


def register_calls(fg, tokens):
    for token in tokens:
        found = [(name, address) for name, address in fg.c.img.symbols.items()
                 if address < 0x40000 and fg.c.img.sizes[name] and token in name and '::__c' not in name]
        if not found:
            continue  # Preserve the shared observer's reviewed LTO handling.
        assert len(found) == 1, (token, found)
        name, address = found[0]
        if address not in fg.calls:
            fg.calls[address] = dict(name=name, completed=[])


def own_cycles(slices, start, end):
    return sum(max(0, min(b, end)-max(a, start)) for a, b in slices)


def attribute_window(foreground, commands, irqs, start, end):
    """Disjoint observed CPU time in the entire declared ACK-rate window.

    Command categories retain their nested work. Otherwise choose the
    innermost named service before its enclosing periodic/receive caller.
    Residuals include polling and unattributed work; they are not WCETs.
    """
    assert start < end
    calls = foreground['completedCalls']
    def named(token):
        return [r for name, rows in calls.items() if token in name for r in rows]
    categories = [
        ('g1Execution', commands['executions']),
        ('frameProcessing', commands['frameCalls']),
        ('ackPublication', commands['spanCalls']),
        ('emergencyPreview', named('GCodeInput::serviceEmergencyInput(')),
        ('lcd', named('UIDisplay::serviceDisplay(')),
        ('thermal', named('Extruder::manageTemperatures(')),
        ('dms', named('Commands::serviceStrainGauge(')),
        ('keys', named('UIDisplay::slowAction(')),
        ('features', named('loopFeatures(')),
        ('scan', named('handleScanWorkTasks(')),
        ('diagnostics', named('DiagnosticHistory::service(')),
        ('pendingOutput', named('PrintJob::servicePendingOutput(')),
        ('compensation', named('recalculateZCompensation(')),
        ('fifo', named('GCodeInput::peekCurrentCommand(')),
        ('periodicResidual', named('Commands::checkForPeriodicalActions(')),
        ('receiveResidual', named('GCodeInput::readFromSerial(')),
    ]
    events = {start: Counter(), end: Counter()}
    def span(kind, a, b):
        a, b = max(a, start), min(b, end)
        if a < b:
            events.setdefault(a, Counter())[kind] += 1
            events.setdefault(b, Counter())[kind] -= 1
    for a, b in foreground['foregroundSlices']:
        span('_foreground', a, b)
    for r in irqs:
        if not r['nested']:
            span('irq', r['start'], r['end'])
    for kind, rows in categories:
        for r in rows:
            span(kind, r['start'], r['end'])
    active, costs = Counter(), Counter()
    times = sorted(events)
    for a, b in zip(times, times[1:]):
        active.update(events[a])
        assert all(v >= 0 for v in active.values())
        assert (active['_foreground'], active['irq']) in ((1, 0), (0, 1))
        kind = ('irq' if active['irq'] else
                next((k for k, _ in categories if active[k]), 'foregroundResidual'))
        costs[kind] += b-a
    assert sum(costs.values()) == end-start
    assert sum(v for k, v in costs.items() if k != 'irq') == own_cycles(foreground['foregroundSlices'],start,end)
    return dict(firstWireStart=start, lastAckReceived=end, windowCycles=end-start,
                exclusiveObservedCycles=dict(costs), releaseProof=False,
                scope='Entire first-wire-to-last-ACK interval; command/service residuals include polling; no independent workload or worst-case bound')


def check_e_publication(vector, nominal_delta, active, gain, rate, before_lead, lead, stores,
                        *, pending):
    """Independent Advance target and signed base/lead publication contract.

    Balanced debt alone would accept a wrong lead that is later retracted.
    The ordinary profile owns its target; other vectors cannot change it.
    None denotes a vector without a lead update.
    """
    if vector == 17:
        product = gain * rate if active else 0
        expected_lead = (before_lead if pending is None else
                         projected_lead(product, before_lead, pending))
        assert lead == expected_lead
        lead_delta = lead - before_lead
        expected = ([1 if nominal_delta > 0 else -1] * abs(nominal_delta)
                    + ([lead_delta] if lead_delta else []))
        assert stores == expected
    else:
        assert nominal_delta == 0 and lead == before_lead and not stores


def load_inputs(evidence, archive, board):
    path = Path(__file__).with_name('advance-debt-linked.py')
    spec = importlib.util.spec_from_file_location('stream_debt', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    el = module.load_energy()
    mod = el.load_interpreter(evidence)
    with ZipFile(archive) as z:
        summary = json.loads(z.read('summary.json'))
        assert not summary['failures']
        elf = z.read(board+'/build/Repetier.ino.elf')
        assert (evidence/board/'build/Repetier.ino.elf').read_bytes() == elf
        sha = hashlib.sha256(elf).hexdigest()
        assert sha == summary['targets'][board]['elf_sha256']
        # Canonical a73-input.zip precedes these reports. Bind the actual
        # later reports in the evidence directory to the same image SHA.
        irq = json.loads((evidence/'task0032/irq-cpu.json').read_text())
        transport = json.loads((evidence/'task0032/linked-transport.json').read_text())
        assert irq['testedMerge'] == transport['candidate_sha'] == summary['sha']
        assert irq['boards'][board]['17']['conditionalOwnCpuBudget']['elfSha256'] == sha
        assert transport['boards'][board]['elf_sha256'] == sha
    el.checked_layout(evidence/board/'build/Repetier.ino.elf')
    el.original_layout(evidence/board/'build/Repetier.ino.elf',
        {**foreground_layout(board), **dms_layout(), **command_layout(), **planner_layout()})
    image = mod.Image(archive, board)
    provenance = authenticate_image(archive, board, image, summary, evidence)
    return mod, image, summary, irq['boards'][board], transport['boards'][board], provenance


def trial(mod, image, irq, transport, name, tx, *, credit=127, e_order='cancel-old-match', workload=None):
    from g1_queue_witness import ManifestPlannerForeground
    from g1_energy_witness import QueueEnergyBoundaries
    case = dict(CASES[name] if workload is None else workload.case)
    image = prepare_image(mod, image)
    prefix_slots = case['prefixSlots']
    prefix_rate = case.get('prefixMaximumRate', 5000)
    prefix_join = case.get('prefixJoinRate', 1000)
    segments = ((prefix_slots, 0, 1, 0),)*3
    interval = 40 if image.board == 'RF2000v2' else 36
    advance_ms = case.get('advanceMs',20.)
    c, base, q = prepare_chain(mod, image, segments, prefix_rate, prefix_join, 0, bool(advance_ms), interval)
    initial = initialize_planner(c, mod, prefix_x_steps=3*prefix_slots,
        prefix_e_steps=0, append_e_steps=4 if case['eQuantum'] else 0, advance_ms=advance_ms)
    assert c.symget(OUTPUT,1,15) == int(bool(advance_ms))
    # A fully planned carry-in prefix, with fixed endpoints, is an explicit
    # warm premise. No synthetic stale lookahead fields may be used to
    # replan that prefix when the first real command arrives early.
    for slot in range(3):
        address=base+slot*pl.SLOT_SIZE
        distance=f32(prefix_slots*initial['mmPerStep'][0])
        speed=f32(distance*f32(prefix_rate/prefix_slots))
        c.put(address,7)  # ready, both endpoints fixed; travel, no E request.
        values={20:speed,24:speed,28:0.,32:0.,36:0.,40:f32(1./speed),44:distance}
        for offset,value in values.items():
            c.mem[address+offset:address+offset+4]=struct.pack('<f',value)
    initial['preparedPrefix']=(f'Three X-only travel profiles, maximum {prefix_rate}, '
        f'fixed endpoints 0/{prefix_join}/{prefix_join}/0, {prefix_slots} primary slots each; '
        'declared warm prehistory, no measured host admission')
    initial['preparedPrefixRates']=dict(maximum=prefix_rate, joins=[0,prefix_join,prefix_join,0],
        segmentSlots=[prefix_slots]*3, acceleration=PREPARED_ACCELERATION)
    # A pending normal page is part of the declared carry-in work. Every
    # glyph/address is then formatted and transmitted by real instructions.
    # The unmodified base fixture has no refresh due in this sub-4s epoch.
    _, ui_fields = ui_layout(image.board)
    c.symput('uid',4,1,ui_fields['rowsRemaining_'])
    initial['preparedUi']='Normal main-status page, four rows pending at time zero; no prebuilt rendered text'
    manifest, expected = (workload.manifest(initial,c) if workload is not None else make_heterogeneous_manifest(initial)
                          if name == HETEROGENEOUS_CASE_NAME else make_manifest(initial, case))
    prefixes = [dict(generation=i-3, slot=i, deltaSigned=[prefix_slots,0,0,0],
                    primarySteps=prefix_slots, primaryAxis=0, leadGain=0,
                    maximumRateUpper=prefix_rate) for i in range(3)]
    if name in FLOW and workload is None:
        # The modal X feed is the sole extra input in the second series.
        # Keep the warm travel profiles and the exact host stream.
        assert c.symget('Printer::feedrate',4)==0x41200000
        feed=case.get('feedMmPerSecond',10)
        assert feed in (5,10)
        if feed==5:
            c.symput('Printer::feedrate',0x40a00000,4)
        initial['flowFeed']=struct.unpack('<f',c.symget('Printer::feedrate',4).to_bytes(4,'little'))[0]
        assert initial['flowFeed']==feed
    initialize_rx(c)
    initialize_tx(c, (), tail=0, enabled=False)
    rx = UsartRx([])
    if workload is not None:
        host=workload.host(rx, manifest.frames)
    else:
        size, = {len(frame) for frame in manifest.frames}
        host = CreditHost(rx, manifest.frames, credit=credit, start=case['start'],
                          frame_period=size*800,
                          burst_ms=case.get('bursts',()))
    # Conversion completes before the declared 120ms status poll. Later
    # fixed 100ms conversions likewise precede the 125ms next-start policy.
    per = WarmPeripherals(c, foreground=True, adc_start_tie='write-before-edge',
        timer_read_order='early-before-clock', e_old_equality=e_order,
        twi_options=dict(sensor=dict(ready_cycle=80*16000,next_conversion_cycles=100*16000,
                                     **({'raw':0} if name in FLOW or workload is not None else {}))))
    per.lcd = PanelLcd(c)
    charge = MotionPathCharge(irq)
    clock = NestedE(c, False, charge.cmp_gate, cmp_pre_gate=charge.cmp_pre_gate,
        rx=rx, rx_bounds=receiver_bounds(transport), tx=tx,
        tx_bounds=transmitter_bounds(transport), peripherals=per)
    clock.watch_lead()
    # The base constructor retains its original single-G1 oracle. These
    # observers are attached before the first timed foreground instruction.
    fg = Foreground(c, clock, planner_initial=initial)
    fg.scope_ms = case['scopeMs']
    fg.expected_thermal_passes = case['thermalPasses']
    register_calls(fg, CommandForeground.EXTRA_CALLS + PlannerForeground.EXTRA_CALLS
                   + PlannerForeground.COST_CALLS + SERVICE_CALLS + (ManifestPlannerForeground.GRID_CALL,))
    if case['eQuantum']:
        register_calls(fg, PlannerForeground.calibration_observation(image)[0])
    fg.commands = ManifestCommandForeground(fg, manifest, expected)
    fg.planner = ManifestPlannerForeground(fg, initial, expected, prefixes)
    if name in RATIOS or workload is not None:
        # Bind the actual machine setting explicitly. Advances at a travel
        # transition cannot be inferred from a single line's lead gain.
        fg.planner.ratio_advance = bool(advance_ms)
    energy_boundaries = (QueueEnergyBoundaries(fg.planner,
        selected=tuple(s['line'] for s in expected if s['primarySteps']))
        if workload is not None or name in XE or name in ('x-quarter-96', 'xe-quarter-96', 'x-eight-128',
                    'x-eight-128-slow-prefix-1000', HETEROGENEOUS_CASE_NAME) else None)
    if energy_boundaries is not None:
        energy_boundaries.observe_timer_commits()
    # Reuse the maintained external-wire scheduling hook. It changes only
    # the external host's future RX arrivals, never CPU/queue/ACK state.
    fg.mesh_service = SimpleNamespace(observe_wire=host.observe,store=lambda *args:None)
    now = t1_due = 0
    irq_spans = []
    vectors = Counter()
    nominal_e = physical_e = issued = 0
    e_pulses, e_publications, e_alignments = [], [], []
    e_vectors, e_services = [], []
    armed_periods = []
    branches = None
    if name in XE or workload is not None:
        if name in RATIOS or workload is not None:
            from g1_flow_stops import LiveFlow as Branches
        elif name in FLOW:
            from g1_flow_stops import StopAtDepth as Branches
        else:
            from g1_xe_cuts import Branches
        branches = Branches(c,fg,energy_boundaries,e_vectors,e_services,e_pulses,e_publications,e_alignments,irq_spans)
    if workload is not None:
        workload.setup(fg,irq_spans,e_pulses,e_publications)
    if name in RATIOS or workload is not None:
        # Keep high-byte transients separate from the committed stack
        # pointer. Observe only, including real nested interrupt pushes.
        from g1_ratio_stack import StackTrace
        stack=StackTrace(c,clock)
    pending_peak = 0
    direction_setup = None
    last_e_rise = last_e_fall = None
    progress_wall = time.monotonic()
    def done():
        return (clock.now() >= case['finishMs']*16000 and fg.commands.can_finish()
            and fg.planner.can_finish() and len(host.received)==len(manifest.entries)
            and not rx.unfinished and not tx.unfinished and not c.mem[0xc1]&0x20
            and clock.due is None and per.select() is None and t1_due>clock.now()
            and per.twi.transaction is None
            and not c.symget('uid',1,ui_fields['rowsRemaining_'])
            and not c.symget('uid',1,ui_fields['transmitColumn_']))
    while True:
        vector, now = fg.run_until_interrupt(now, t1_due, done)
        if vector is None:
            break
        before = fg.planner.before_vector()
        armed_period = c.symget('StepExecutor::stepIntervalTicks',4)
        energy_before = (energy_boundaries.before_vector(before, now, armed_period)
                         if vector == 17 and energy_boundaries is not None else None)
        before_pending = c.symget(OUTPUT,2,signed=True)
        before_lead = c.symget(OUTPUT,2,2,signed=True)
        entry = now
        prior_top = c.get(0x88,2)
        elapsed = now-t1_due if vector==17 else 0
        if energy_before is not None:
            if branches:
                branches.before(energy_before)
            energy_boundaries.begin_timer_vector(energy_before, t1_due, prior_top)
        if vector==17:
            assert 0<=elapsed<=prior_top and c.mem[0x6f]&2
            c.mem[0x36]=0
        now = clock.run(vector,entry,elapsed,interrupted=True)
        irq_spans.append(dict(vector=vector,start=entry,end=now,nested=False))
        if vector==17:
            top, high = prior_top, prior_top>>8
            for stamp, addr, value in c.timer_writes:
                if addr not in (0x88,0x89):
                    continue
                assert stamp+elapsed<top+1
                if addr==0x89:
                    high=value
                else:
                    top=high*256+value
                    assert stamp+elapsed<=top
            assert top==c.get(0x88,2) and now-t1_due<top+1
            t1_due+=top+1
            nested=[dict(vector=21,**r) for r in clock.records]
            nested += [dict(vector=25,**r) for r in clock.rx_records]
            nested += [dict(vector=26,**r) for r in clock.tx_records]
            nested += clock.peripheral_records
            own=now-entry-sum(r['end']-r['start'] for r in nested)
            charge.classify(c.timeline,own)
            irq_spans.extend(dict(vector=r['vector'],start=r['start'],end=r['end'],nested=True) for r in nested)
        step = fg.planner.after_vector(before,entry,clock)
        if energy_before is not None:
            energy_boundaries.end_timer_vector(energy_before, t1_due)
            energy_boundaries.after_vector(energy_before, step, now)
        if step['primarySlots']:
            assert step['primarySlots'] == 1 and armed_period > 0
            armed_periods.append(dict(generation=step['generation'], period=armed_period))
        base_delta = step['nominalEDelta']
        nominal_e += base_delta
        lead = c.symget(OUTPUT,2,2,signed=True)
        # A nested Timer0 pulse may have changed the balance after the
        # nominal store. Observe the locked setter, including no-op targets.
        pending_at_lead = None
        if clock.lead_calls:
            (previous, pending_at_lead, target), = clock.lead_calls
            assert vector == 17 and previous == before_lead and target == lead
        else:
            assert lead == before_lead
            if advance_ms:
                assert not step['primarySlots'] and step['activeGeneration'] == step['generation']
            else:
                assert lead == step['activeLeadGain'] == 0
        check_e_publication(vector,base_delta,step['activeGeneration'] is not None,
            step['activeLeadGain'],c.symget('StepExecutor::queuedRate',2),before_lead,
            lead,[delta for _,delta in clock.base_stores],pending=pending_at_lead)
        events=list(clock.base_stores)
        for i,(stamp,delta) in enumerate(clock.base_stores):
            e_publications.append(dict(cycle=stamp,delta=delta,kind='base' if i<abs(base_delta) else 'lead'))
        for row in clock.records:
            assert row['end']-row['start']<=charge.e_own
            if branches:
                e_services.append({k:row[k] for k in (
                    'start','end','pending','lead','direction','directionWrite',
                    'alignment','rise','fall','stores')})
            if row['alignment']:
                direction_setup=row['directionWrite']
                e_alignments.append(dict(cycle=direction_setup,direction=row['alignment']))
            if row['rise'] is not None:
                stamp,delta = row['stores'][0]
                assert len(row['stores'])==1 and delta in (-1,1)
                rise,fall=row['rise'],row['fall']
                assert fall-rise>=31
                if last_e_rise is not None:
                    assert rise-last_e_rise>=interval*64 and rise-last_e_fall>=31
                if direction_setup is not None:
                    assert rise-direction_setup>=40*64
                    direction_setup=None
                last_e_rise,last_e_fall=rise,fall
                physical_e-=delta
                e_pulses.append(dict(cycle=rise,fall=fall,sign=-delta))
                events.append((stamp,delta))
        pending=before_pending
        for stamp,delta in sorted(events):
            pending+=delta
            pending_peak=max(pending_peak,abs(pending))
        issued+=sum(delta for _,delta in clock.base_stores)
        assert pending==c.symget(OUTPUT,2,signed=True)==issued-physical_e
        assert issued==nominal_e+lead
        assert c.symget('Printer::extrusionCompensation',4,signed=True)==0
        assert c.symget('Printer::extrusionCompensation',4,4,signed=True)==0
        if (name in XE or workload is not None) and vector == 17:
            assert c.symget(OUTPUT,1,15) == int(bool(advance_ms))
            e_vectors.append(dict(start=entry, pendingBefore=before_pending, pendingAfter=pending,
                                  setters=clock.lead_calls, setterCycle=branches.setter, leadAfter=lead))
            branches.after(step,now)
        vectors[vector]+=1
        if time.monotonic()-progress_wall>30:
            print('G1 stream progress',image.board,name,'ms',round(now/16000,1),
                  'dispatched',len(fg.commands.executed),'motion',len(fg.planner.publications),flush=True)
            progress_wall=time.monotonic()
    assert nominal_e==sum(row['deltaSigned'][3] for row in expected)
    assert issued==nominal_e==physical_e and not c.symget(OUTPUT,2,signed=True)
    assert not c.symget(OUTPUT,2,2,signed=True)
    prefix_expected = fixed_profile_slots((prefix_slots,)*3,prefix_rate,PREPARED_ACCELERATION,prefix_join)[0]
    assert [row['period'] for row in armed_periods if row['generation'] < 0] == prefix_expected
    x_cadence = None
    if not case['eQuantum'] and name != HETEROGENEOUS_CASE_NAME:
        x_rises = [row['cycle'] for row in fg.planner.physical_edges if row['axis']=='X' and row['value']==1]
        x_cadence = primary_edge_timing([row['period'] for row in armed_periods],x_rises,prefix_rate)
    tx_report=tx.report()
    fg_report=fg.report()
    fg_report['scope']='Actual persistent main in the declared finite G1 stream; complete parser, planner, thermal, DMS and LCD instructions; no global deadline proof'
    commands=fg.commands.report(tx_report)
    planner=fg.planner.report(fg_report)
    peripherals=per.report(now)
    rx_report=receiver_result(c,clock)
    host_report=host.report()
    wire=b''.join(manifest.frames)
    all_bytes=wire+(workload.tail if workload is not None else b'')
    assert bytes(row['value'] for row in fg.rx_reads)==all_bytes
    assert not rx.dropped and rx_report['fifo2Certificate']['sufficient']
    assert rx_report['udrReads']==rx_report['softwareRingConsumedBytes']==len(all_bytes)
    # Partition complete top-level IRQ spans versus actual foreground slices.
    top=[r for r in irq_spans if not r['nested']]
    assert sum(r['end']-r['start'] for r in top)+fg_report['ownCycles']==now
    execution=[dict(line=r['decoded']['line'],start=r['start'],end=r['end'],
                    ownCycles=own_cycles(fg.slices,r['start'],r['end'])) for r in commands['executions']]
    first=host_report['commands'][0]['wireStart']
    last=host_report['acknowledgements'][-1]['receivedAt']
    rate=len(wire)*CLOCK/(last-first)
    cost_partition=attribute_window(fg_report,commands,irq_spans,first,last)
    dispatch_end=max(r['end'] for r in commands['executions'])
    result = dict(case=name,board=image.board,inputs=case,initialPlanner=initial,
        inputFrameSha256=hashlib.sha256(wire).hexdigest(),inputBytes=len(wire),
        plannedOfferedBytesPerSecond=20000,actualCreditPacedBytesPerSecondThroughLastAck=rate,
        targetAttainedThroughLastAck=rate>=20000,hostCredit=host_report,
        lastCommandExecutionCycle=dispatch_end,
        actualBytesPerSecondThroughLastDispatch=len(wire)*CLOCK/(dispatch_end-first),
        observedCostPartition=cost_partition,
        actualCommands=commands,actualPlanner=planner,actualForeground=fg_report,
        actualPeripherals=peripherals,actualRx=rx_report,actualTx=tx_report,
        commandExecutionCosts=execution,irqSpans=irq_spans,vectorCounts=dict(vectors),
        extrusion=dict(nominalSteps=nominal_e,signedPhysicalSteps=physical_e,
            pulses=e_pulses,publications=e_publications,alignments=e_alignments,
            maximumObservedPending=pending_peak,finalPending=0,finalLead=0),
        elapsedCycles=now,eOldEquality=e_order,releaseProof=False,
        armedPrimaryPeriods=armed_periods,preparedPrefixPeriodsExact=True,
        observedXPrimaryCadence=x_cadence,
        newGenerationExactPeriodProof=False,
        scope='Finite declared warm G1 workload; measured accepted/credit-paced throughput, exact motion ownership and service ledgers; no universal arrival, thermal, stack, hardware or release proof')
    if name in RATIOS or workload is not None:
        result['stackTrace']=stack.report()
    if name in XE or workload is not None:
        result['extrusion']['timer1'] = e_vectors
        result['extrusion']['timer0'] = e_services
        result['xeBranches'] = branches.report()
    if energy_boundaries is not None:
        result['newGenerationEnergyBoundaries'] = energy_boundaries.report()
        if workload is not None:
            result['newGenerationEnergyBoundaries']['scope']='Actual Timer1 periods, all declared host moves in this finite workload'
        if name in XE:
            result['newGenerationEnergyBoundaries']['scope'] = (
                'Post-Timer1 states, consumed periods and timer transactions for all 128 XE moves.')
        if name in ('x-eight-128', 'x-eight-128-slow-prefix-1000'):
            result['newGenerationEnergyBoundaries']['scope'] = (
                'Post-Timer1 SRAM, consumed periods and raw Timer1 observations '
                'for all 128 eight-step X movements. Arithmetic checked offline.')
        if name == HETEROGENEOUS_CASE_NAME:
            result['newGenerationEnergyBoundaries']['scope'] = (
                'Post-Timer1 SRAM, consumed periods and raw Timer1 observations; '
                'complete declared heterogeneous X generations, interpreted separately offline')
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--evidence',type=Path,required=True)
    ap.add_argument('--archive',type=Path,required=True)
    ap.add_argument('--archive-sha256',required=True)
    ap.add_argument('--tested-sha',required=True)
    ap.add_argument('--board',choices=BOARDS,default='RF1000')
    ap.add_argument('--case',choices=CASES,default='x-quarter-96')
    ap.add_argument('--e-order',choices=('cancel-old-match','retain-old-match'),default='cancel-old-match')
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    args.out.unlink(missing_ok=True)
    source_paths=[Path(__file__).with_name(name) for name in
                  ('g1_stream_linked.py','g1_manifest.py','g1_queue_witness.py','grid_publication.py','g1_helper_profile.py',
                   'g1_activity_witness.py','foreground_fixture.py','g1_energy_witness.py')]
    if args.case in XE:
        source_paths += [Path(__file__).with_name(name) for name in
                         ('planner_foreground.py','nested_e_linked.py','advance_arrival.py',
                          'advance_chain_linked.py','usart_tx.py','g1_xe_cuts.py')]
    if args.case in FLOW:
        source_paths += [Path(__file__).with_name(k) for k in
                         ('g1_flow_stops.py','peripheral_fixture.py','twi_peripheral.py','mesh_host_credit.py')]
    if args.case in RATIOS:
        source_paths += [Path(__file__).with_name(k) for k in
                         ('g1_ratio_stack.py','command_foreground.py')]
    if args.case == HETEROGENEOUS_CASE_NAME:
        source_paths += [Path(__file__).with_name(name) for name in
                        ('g1_heterogeneous.py', 'command_foreground.py',
                         'advance_arrival.py', 'advance_chain_linked.py',
                         'ecmp_float_linked.py')]
    source_hashes={p.name:file_digest(p) for p in source_paths}
    assert file_digest(args.archive)==args.archive_sha256
    mod,image,summary,irq,transport,provenance=load_inputs(args.evidence,args.archive,args.board)
    assert summary['sha']==args.tested_sha
    rows=replay_store_orders(lambda tx:trial(mod,image,irq,transport,args.case,tx,e_order=args.e_order))
    result=dict(testedMerge=summary['sha'],elfSha256=summary['targets'][args.board]['elf_sha256'],
                archiveSha256=args.archive_sha256,imageAuthentication=provenance,
                observerSourceSha256=source_hashes,
                rows=rows,releaseProof=False)
    assert source_hashes=={p.name:file_digest(p) for p in source_paths}
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print('G1 stream complete',args.board,args.case,
          [(r['inputBytes'],r['actualCreditPacedBytesPerSecondThroughLastAck']) for r in rows],flush=True)


if __name__=='__main__':
    main()
