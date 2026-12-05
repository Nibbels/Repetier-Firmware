"""Bounded RF2000v2 replay of a reset E clock and an old Timer0 compare.

Uses the actual linked calibration owner, main and vectors. The warm phase,
old OCR, settled direction, prepared queue and normalized ECMP residue are
inputs. No prehistory of those seeds or silicon event ordering is implied.
"""
import struct
from advance_chain_linked import OUTPUT, prepare_chain
from avr_peripherals import NormalTimer
from foreground_fixture import Foreground, prepare_image
from nested_e_linked import NestedE, initialize_rx
from peripheral_fixture import WarmPeripherals
from planner_foreground import floats, run_call, tx_state
from usart_rx import UsartRx


class ArmAlignment(Exception):
    """Stop a disposable input-alignment probe before the first arm write."""
    def __init__(self, sample):
        self.sample = sample


def one_reset_case(mod, img, old_equality, old_ocr=237, *, probe=False):
    """Run one warm input; the probe observes the linked TCNT0 read only."""
    assert img.board == 'RF2000v2'
    steps_per_mm, max_feedrate = 1250, 41
    interval = 5
    phase = 32
    img = prepare_image(mod, img)
    cpu, _, queue = prepare_chain(mod, img, ((144, 144, 1, 1310),) * 3,
                                  5000, 1000, 1/32, True, 40)
    # Settle the old configuration, then run the real changed calibration.
    # Publish the declared prepared queue snapshot only after this setup.
    count = cpu.get(queue + 4)
    cpu.put(queue + 4, 0)
    cpu.put(queue + 3, 0)
    cpu.symput(OUTPUT, 0, 4, 9)
    cpu.symput(OUTPUT, 1, 1, 13)
    cpu.mem[0x22] |= 64
    cpu.mem[0x47] = old_ocr
    cpu.mem[0x6e] = 5
    tool = cpu.symget('Extruder::current', 2)
    assert tool == img.addr('extruder')
    for offset, value in ((9, steps_per_mm), (13, max_feedrate), (17, 200.), (21, 1.), (25, 20.)):
        cpu.mem[tool+offset:tool+offset+4] = struct.pack('<f', value)
    before = tx_state(cpu)
    assert cpu.symget(OUTPUT, 4, 5) == 40 and cpu.symget(OUTPUT, 4, 9) == 0
    applied = run_call(cpu, 'Extruder::applyCurrentSettings()')
    assert tx_state(cpu) == before and not cpu.edges
    assert all(int(w['address'], 16) in (0x5d, 0x5e, 0x5f, 0x6e) for w in applied['mmioWrites'])
    assert cpu.symget(OUTPUT, 4, 5) == cpu.symget(OUTPUT, 4, 9) == interval
    assert floats(cpu, 'Printer::axisStepsPerMM_', 4)[3] == steps_per_mm
    effective_feedrate = floats(cpu, 'Printer::maxFeedrate_', 4)[3]
    assert effective_feedrate == 40.
    assert cpu.mem[0x47] == old_ocr and cpu.mem[0x6e] == 5
    assert cpu.symget(OUTPUT, 2) == cpu.symget(OUTPUT, 2, 2) == 0
    cpu.put(queue + 3, count)
    cpu.put(queue + 4, count)
    # This normalized residue follows 31 forward nominal steps at 1/32.
    cpu.symput('Printer::extrusionCompensation', 31*(1<<18), 4, 4)
    cpu.cy = 0
    initialize_rx(cpu)
    hardware = WarmPeripherals(cpu, timer_phase=phase, foreground=True,
                               adc_start_tie='write-before-edge',
                               timer_read_order='early-before-clock', e_old_equality=old_equality)
    hardware.t0 = NormalTimer(8, 64, phase, 0, (old_ocr, 64), old_equality=old_equality)
    hardware.initial['timer0Ocr'][0] = old_ocr
    cpu.mem[0x47] = old_ocr
    clock = NestedE(cpu, False, peripherals=hardware, rx=UsartRx(()), rx_bounds={})
    main = Foreground(cpu, clock)
    writes = []
    write = cpu.write

    def observe(address, value):
        if address in (0x47, 0x35, 0x6e) and clock.peripheral_active is None:
            row = dict(cycle=clock.now(), pc=hex(clock.instruction_pc),
                       address=hex(address), value=value,
                       counter=hardware.t0.counter_at(clock.now()), oldOcr=hardware.t0.ocr[0],
                       pending=cpu.symget(OUTPUT, 2, signed=True),
                       remaining=cpu.symget(OUTPUT, 4, 9), inE=clock.active is not None)
            if clock.sample is not None and (address == 0x47 or address == 0x6e and value & 2):
                stamp, counter = clock.sample
                row.update(sampleCycle=stamp, sampleCounter=counter)
                if probe and clock.masked_start is not None:
                    assert not cpu.mem[0x6e] & 2 and not row['inE']
                    assert row['pending'] == 1 and row['remaining'] in (0, interval)
                    raise ArmAlignment(dict(cycle=stamp, counter=counter))
            writes.append(row)
        return write(address, value)

    cpu.write = observe
    now = t1_due = 0
    publications = []
    services = []
    try:
        while len(services) < 5:
            assert now < 170000
            vector, start = main.run_until_interrupt(now, t1_due, lambda: False)
            assert vector in (17, 21, 22, 23)
            elapsed = 0
            if vector == 17:
                assert cpu.mem[0x6f] & 2
                elapsed = start - t1_due
                assert elapsed <= cpu.get(0x88, 2)
                cpu.mem[0x36] = 0
            now = clock.run(vector, start, elapsed, interrupted=True)
            if vector == 17:
                t1_due += cpu.get(0x88, 2) + 1
            publications.extend(clock.base_stores)
            services.extend(clock.records)
    except ArmAlignment as aligned:
        assert probe
        return aligned.sample
    assert not probe, 'missing initial arm sample'

    edges = [(v['rise'], v['fall']) for v in services if v['rise'] is not None]
    assert len(edges) >= 2 and all(end - start >= 31 for start, end in edges)
    assert all(v['direction'] == 1 for v in services)
    final_pending = cpu.symget(OUTPUT, 2, signed=True)
    signed_sum = sum(delta for _, delta in publications)
    assert signed_sum - len(edges) == final_pending
    gaps = [b[0] - a[0] for a, b in zip(edges, edges[1:])]
    return dict(mode=old_equality, intervalTicks=interval, calibratedMinimumCycles=64*interval,
                feedStepsPerSecond=max_feedrate*steps_per_mm,
                effectiveStepsPerSecond=int(effective_feedrate*steps_per_mm),
                oldOcr=old_ocr, phase=phase,
                applyCycles=applied['cycles'], mainInstructions=main.executed,
                publications=publications, nonServiceSignedPublications=signed_sum,
                signedPulses=len(edges), finalPending=final_pending, gaps=gaps,
                eServices=[{k:v[k] for k in ('start','end','due','pending','direction','rise','fall')}
                           for v in services], writes=writes, retargets=hardware.t0.old_equality_retargets,
                releaseProof=False)


def check_reset_wake(row, sample, distance):
    """Independent chronology and pulse ledger for the unchanged OCR arm."""
    assert not row['retargets']
    assert min(row['gaps']) >= row['calibratedMinimumCycles'] == 320, row['gaps']
    assert min(row['gaps']) * row['feedStepsPerSecond'] >= 16000000
    enable_index = next(i for i, w in enumerate(row['writes'])
                        if w['address'] == '0x6e' and w['value'] & 2)
    enable = row['writes'][enable_index]
    # The disposable probe supplies only the initial OCR alignment.
    # Require the actual run to reach the identical sampled counter/cycle.
    assert (enable['sampleCycle'], enable['sampleCounter']) == (sample['cycle'], sample['counter']), row
    assert (row['oldOcr'] - sample['counter']) % 256 == distance
    assert distance in (0, 1)
    assert enable['remaining'] == row['intervalTicks'] and enable['oldOcr'] == row['oldOcr'], row
    assert enable['pending'] == 1 and not enable['inE'], row
    assert not any(w['address'] == '0x47' for w in row['writes'][:enable_index]), row
    clear, = [w for w in row['writes'][:enable_index] if w['address'] == '0x35' and w['value'] & 2]
    assert clear['cycle'] < sample['cycle'] <= enable['cycle'] < sample['cycle'] + 64, row
    first = row['eServices'][0]
    due = ((sample['cycle'] + row['phase']) // 64 + distance + 1) * 64 - row['phase']
    assert first['due'] == due and first['start'] >= max(due, enable['cycle']), row
    assert first['pending'] == sum(delta for stamp, delta in row['publications'] if stamp < first['start']), row
    assert first['pending'] > 0 and first['rise'] is None and first['fall'] is None, row
    # The first wake is service-only. Its real TCNT0 sample must schedule
    # the entire calibrated chunk plus the existing one-tick phase guard.
    arm = next(w for w in row['writes'][enable_index+1:] if w['address'] == '0x47')
    assert first['start'] <= arm['sampleCycle'] <= arm['cycle'] < first['end'], row
    assert arm['remaining'] == 0 and arm['inE'], row
    assert arm['value'] == (arm['sampleCounter'] + row['intervalTicks'] + 1) % 256, row
    return enable['counter'] == row['oldOcr']


def replay_reset_start(mod, img):
    """Retain old-equality coverage across changes in linked timing.

    The original fixture (phase 32 / OCR 237) depended on the old binary
    arriving at startTimer on a particular counter plateau. Observe that
    first real arm sample on a disposable run. Then seed fresh independent
    runs for both supported unchanged-target distances. No mutation of the
    running clock, debt or output; no selection by pulse-test success.
    """
    modes = ('cancel-old-match', 'retain-old-match')
    sample = one_reset_case(mod, img, modes[0], probe=True)
    cases = []
    equality = set()
    for distance in (0, 1):
        old_ocr = (sample['counter'] + distance) % 256
        pair = [one_reset_case(mod, img, mode, old_ocr) for mode in modes]
        for row in pair:
            row['initialArmSample'] = sample
            row['initialArmDistance'] = distance
            if check_reset_wake(row, sample, distance):
                equality.add(row['mode'])
        cancel, retain = pair
        assert all(cancel[key] == retain[key] for key in cancel if key != 'mode')
        cases.extend(pair)
    # Preserve the specific old regression: at least one of the two
    # unchanged-target distances must still put enable on old equality.
    assert equality == set(modes), cases
    print('RF2000v2 reset-start: sample=%d at %d, old OCR=%d/%d; both old-match modes PASS' %
          (sample['counter'], sample['cycle'], cases[0]['oldOcr'], cases[2]['oldOcr']), flush=True)
    return cases
