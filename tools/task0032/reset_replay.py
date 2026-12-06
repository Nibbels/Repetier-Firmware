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


def one_reset_case(mod, img, old_equality, old_ocr=237):
    """Run the same warm motion input with one explicit old-match outcome."""
    assert img.board == 'RF2000v2'
    assert 0 <= old_ocr < 256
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
            writes.append(dict(cycle=clock.now(), pc=hex(clock.instruction_pc),
                               address=hex(address), value=value,
                               counter=hardware.t0.counter_at(clock.now()), oldOcr=hardware.t0.ocr[0],
                               pending=cpu.symget(OUTPUT, 2, signed=True),
                               remaining=cpu.symget(OUTPUT, 4, 9), inE=clock.active is not None))
        return write(address, value)

    cpu.write = observe
    now = t1_due = 0
    publications = []
    services = []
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


def checked_reset_start(mod, img, mode, old_ocr):
    row = one_reset_case(mod, img, mode, old_ocr)
    assert not row['retargets'], row['retargets']
    assert min(row['gaps']) >= row['calibratedMinimumCycles'] == 320, row['gaps']
    assert min(row['gaps']) * row['feedStepsPerSecond'] >= 16000000
    enable = next(w for w in row['writes'] if w['address'] == '0x6e' and w['value'] & 2)
    assert enable['remaining'] == row['intervalTicks'] and enable['oldOcr'] == row['oldOcr'], enable
    assert enable['pending'] == 1, enable
    # Keeping the old target must never deliver a pulse before servicing
    # the complete reset cooldown, even in the alignment probe.
    assert row['eServices'][0]['rise'] is None, row['eServices'][0]
    return row, enable


def replay_reset_start(mod, img):
    """Require the original equality witness on each linked timing epoch."""
    # The initial OCR is only a warm-state seed. Shorter unrelated ISR
    # paths can move the enable point to the preceding timer plateau.
    # Derive the new seed solely from the observed first enable, never
    # from a later pulse-gap success. OCIE0A remains masked before it.
    # Both the probe and the final runs retain the cooldown and pulse
    # conservation checks. Do not waive the equality/second-debt witness.
    old_ocr = 237
    probe, enable = checked_reset_start(mod, img, 'cancel-old-match', old_ocr)
    if enable['counter'] != old_ocr:
        assert (old_ocr - enable['counter']) % 256 == 1, enable
        old_ocr = enable['counter']
        print('Reset-start equality seed:', probe['oldOcr'], '->', old_ocr,
              'first enable', enable, flush=True)
        cancel, enable = checked_reset_start(mod, img, 'cancel-old-match', old_ocr)
    else:
        cancel = probe
    assert enable['counter'] == old_ocr, enable
    retain, retain_enable = checked_reset_start(mod, img, 'retain-old-match', old_ocr)
    assert retain_enable['counter'] == old_ocr, retain_enable
    for row in (cancel, retain):
        first = row['eServices'][0]
        assert first['pending'] == 2 and first['rise'] is None, first
    assert all(cancel[key] == retain[key] for key in cancel if key != 'mode')
    return [cancel, retain]
