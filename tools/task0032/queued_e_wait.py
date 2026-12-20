#!/usr/bin/env python3
"""Replay the last X/nominal E wait, PWM+ADC, OVF and four RX bytes.

Use the checkout's existing linked interpreter, interrupt dispatcher, timers,
ADC, E bookkeeping and USART. This is a finite warm-state regression only.
--expect-overrun requires the old failure; the default requires its absence.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import runpy
import sys
import tempfile
import zipfile

BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
PHASE = 2480
FIRST = 262100
PERIOD = 640
DETECT_TO_RXC = 616
KNOWN = dict(zip(BOARDS, (1418, 1572, 1572, 1498)))


def replay(mod, image, charge, bounds, phase, first, ratio, deferred, peripheral_first,
           join=950, previous_pwm=0, timer3=0):
    from advance_chain_linked import OUTPUT, prepare_chain
    from nested_e_linked import NestedE, initialize_rx, receiver_result
    from peripheral_fixture import WarmPeripherals
    from usart_rx import UsartRx

    interval = 40 if image.board == 'RF2000v2' else 36
    c, _, queue = prepare_chain(mod, image, ((6, 6, 1, 0),) * 2, 5000, join, ratio, False, interval)
    # Example: shape -5 at relief 8 and fade multiplier 20 admits 5/160.
    # Twenty preceding nominal E steps leave 20/32 of an extra step.
    initial = 20*(1 << 18) if ratio else 0
    assert c.symget('Printer::extrusionCompensation', 4) == round(ratio*(1 << 23))
    c.symput('Printer::extrusionCompensation', initial, 4, 4)
    initialize_rx(c)
    frames = [(t-DETECT_TO_RXC, t, 65+i) for i in range(4) for t in (first+i*PERIOD,)]
    rx = UsartRx(frames, peripheral_first=peripheral_first)
    periph = WarmPeripherals(c, timer3_counter=timer3, adc_start_tie='write-before-edge',
                             timer_read_order='late-after-clock', e_old_equality='cancel-old-match')
    if previous_pwm:
        # Keep the same heater and ADC phases. The alternate 62/63
        # service falls on PWM 1 and 64 in this warm-state window.
        assert previous_pwm % 256 == previous_pwm % 96 == 0
        assert previous_pwm % 125 == 61
        for name, value, size in (('counter10Periodical', previous_pwm % 39, 1),
                                  ('counter100Periodical', previous_pwm % 391, 2),
                                  ('compensationCountdown', 1, 1),
                                  ('longCompensationPeriod', 0, 1)):
            c.symput('__vector_22::'+name, value, size)
    clock = NestedE(c, deferred, charge.cmp_gate, entry_gate=charge.entry_gate,
                    cmp_pre_gate=charge.cmp_pre_gate, rx=rx, rx_bounds=bounds, peripherals=periph)
    clock.watch_lead()

    # Declare the phase of the first compare inside a 3001-clock period.
    now = 0
    periph.advance(now)
    assert periph.select() is None and 0 < phase-now <= 3001
    assert c.get(0x88, 2) == 3000
    c.put(0x84, 3001-(phase-now), 2)
    c.mem[0x6f] = 2
    t1_due = phase
    x_edges, e_pulses, events = [], [], []
    idle = None
    waited = 0
    for dispatch in range(500):
        # Same top-level priority and one NOP after RETI as nested_e_linked.
        if dispatch:
            now += 1
        while True:
            rx.advance(now)
            periph.advance(now)
            if t1_due <= now:
                vector = 17
            elif clock.due is not None and clock.due <= now:
                vector = 21
            elif periph.select() is not None:
                vector = periph.select()
            elif rx.pending:
                vector = 25
            else:
                now = min(t for t in (t1_due, clock.due, rx.next_event, periph.next_interrupt)
                          if t is not None)
                continue
            break
        entry = now
        previous = c.get(queue+4)
        elapsed = 0
        if vector == 17:
            elapsed = entry-t1_due
            top = c.get(0x88, 2)
            high = top >> 8
            assert elapsed <= top and c.mem[0x6f] & 2
            c.mem[0x36] = 0
        now = clock.run(vector, entry, elapsed)
        if vector == 17:
            assert c.mem[0x6f] & 2
            for t, addr, value in c.timer_writes:
                if addr in (0x88, 0x89):
                    assert t+elapsed <= top, ('late T1 TOP write', entry, t, top)
                    if addr == 0x89:
                        high = value
                    else:
                        top = high*256+value
                        assert t+elapsed <= top
            assert top == c.get(0x88, 2) and elapsed+c.cy <= top
            t1_due += top+1
            nested = clock.records+clock.rx_records+clock.peripheral_records
            charge.classify(c.timeline, c.cy-sum(row['end']-row['start'] for row in nested))
            if previous == 1 and len(x_edges) == 24:
                waited += 1
            if previous and not c.get(queue+4):
                assert not c.symget(OUTPUT, 2, signed=True), 'retired with E debt'
            if previous == 0 and idle is None:
                idle = entry
        x_edges.extend((entry+t, v) for pin, v, t in c.edges if pin == 'X')
        e_pulses.extend(row['rise'] for row in clock.records if row['rise'] is not None)
        if now >= frames[0][0]:
            events.append([vector, entry, now, previous, c.symget(OUTPUT, 2, signed=True)])
        if idle is not None and clock.due is None and not rx.unfinished:
            break
    else:
        raise AssertionError('queue or USART did not drain')

    assert [v for _, v in x_edges] == [1, 0]*12
    assert len(e_pulses) == 12+(initial+12*round(ratio*(1 << 23)))//(1 << 23) and not c.symget(OUTPUT, 2, signed=True)
    assert not c.symget('Printer::extrusionCompensation', 4, 4)
    if ratio:
        assert waited and e_pulses[-1] > x_edges[-1][0]
    assert frames[0][0] > x_edges[-1][0], 'RX burst must start after the last X fall'
    result = receiver_result(c, clock)
    return dict(board=image.board, interval=interval, t1=phase, first=first, ratio=ratio,
                join=join, previousPwm=previous_pwm, timer3=timer3,
                deferSreg=deferred, peripheralFirst=peripheral_first,
                lastXFall=x_edges[-1][0], lastERise=e_pulses[-1], eWaitVisits=waited, idleEntry=idle,
                readCycles=[row['readComplete'] for row in rx.reads],
                response=rx.reads[0]['readComplete']-first,
                maximum=result['maximumFrameCompleteToUdrCycles'],
                dropped=rx.dropped, ids=[row['id'] for row in rx.reads],
                flags=result['firmwareLossFlags'], ring=result['softwareRingNewBytes'],
                fifo2=result['fifo2Certificate']['sufficient'], events=events)


def check(row, loss):
    if loss:
        assert row['response'] == KNOWN[row['board']] and row['response'] > 2*PERIOD, row
        assert row['lastERise'] > row['first'], row
        assert row['dropped'] == [(FIRST+3*PERIOD-DETECT_TO_RXC, 2)], row
        assert row['ids'] == [0, 1, 3] and row['flags'] == 8 and row['ring'] == 2, row
        assert not row['fifo2'], row
    else:
        assert row['ids'] == [0, 1, 2, 3] and not row['dropped'], row
        assert not row['flags'] and row['ring'] == 4 and row['fifo2'], row
        assert row['maximum'] < 2*PERIOD, row


def cases():
    yield from ((PHASE, FIRST, 1/32, d, p)
                for d, p in itertools.product((False, True), repeat=2))
    yield PHASE, FIRST-180, 1/32, False, True
    yield PHASE, FIRST, 0, False, True
    # Poll after the opening, including overlap with ADC, compensation
    # and Timer3 overflow. Cover the two edges of the sensitive interval.
    for t, counter in itertools.product((262048, 262112), (0, 64512)):
        yield 2646, t, 1/32, False, True, 958, 39936, counter


def replay_queued_e_wait(mod, image, board_irq, transport):
    from advance_chain_linked import MotionPathCharge
    from nested_e_linked import receiver_bounds
    inputs = (mod, image, MotionPathCharge(board_irq), receiver_bounds(transport))
    rows = []
    for case in cases():
        row = replay(*inputs, *case)
        check(row, False)
        rows.append(row)
    return rows


def main():
    if not __debug__:
        raise RuntimeError('Python assertions must be enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--checkout', type=Path, default=Path.cwd())
    parser.add_argument('--board', choices=BOARDS)
    parser.add_argument('--expect-overrun', action='store_true')
    parser.add_argument('--sweep', action='store_true', help='extra candidate phases')
    parser.add_argument('--trace', action='store_true')
    args = parser.parse_args()
    if args.expect_overrun and args.sweep:
        parser.error('the sweep tests candidates only')
    tools = args.checkout.resolve()/'tools/task0032'
    sys.path.insert(0, str(tools))
    from advance_chain_linked import MotionPathCharge
    from nested_e_linked import receiver_bounds
    energy = runpy.run_path(str(tools/'advance-debt-linked.py'))['load_energy']()
    with zipfile.ZipFile(args.archive) as z, tempfile.TemporaryDirectory() as work:
        summary = json.loads(z.read('summary.json'))
        irq = json.loads(z.read('task0032/irq-cpu.json'))
        transport = json.loads(z.read('task0032/linked-transport.json'))
        assert summary['sha'] == irq['testedMerge'] == transport['candidate_sha']
        assert transport['character_cycles'] == PERIOD and transport['clock_hz'] == 16000000
        assert set(summary['targets']) == set(BOARDS) == set(irq['boards']) == set(transport['boards'])
        for board in BOARDS:
            info = transport['boards'][board]
            assert summary['targets'][board]['elf_sha256'] == info['elf_sha256']
            for member, key in [('build/Repetier.ino.elf', 'elf_sha256'), ('disassembly.txt', 'disassembly_sha256')]:
                assert hashlib.sha256(z.read(f'{board}/{member}')).hexdigest() == info[key]
            for header in ['ExtrusionCompensation.h', 'PreparedDirectProfile.h']:
                z.extract(f'{board}/build/sketch/{header}', work)
        mod = energy.load_interpreter(Path(work))
    print('tested', summary['sha'], 'expected', 'overrun' if args.expect_overrun else 'clean')
    for board in ([args.board] if args.board else BOARDS):
        inputs = (mod, mod.Image(args.archive, board), MotionPathCharge(irq['boards'][board]),
                  receiver_bounds(transport['boards'][board]))
        tests = list(cases())
        if args.expect_overrun:
            tests = tests[:6]
        if args.sweep:
            tests += [(phase, t, 1/32, False, True) for phase in range(2160, 2801, 80)
                      for t in range(FIRST-160, FIRST+121, 20) if (phase, t) != (PHASE, FIRST)]
        results = []
        for i, case in enumerate(tests):
            row = replay(*inputs, *case)
            if args.trace:
                print(json.dumps(row), flush=True)
            check(row, i < 4 and args.expect_overrun)
            results.append(row)
        print(board, 'cases', len(results), 'first', results[0]['response'],
              'loss', results[0]['dropped'], 'early', results[4]['response'],
              'ratio0', results[5]['response'], 'max', max(r['maximum'] for r in results), flush=True)


if __name__ == '__main__':
    main()
