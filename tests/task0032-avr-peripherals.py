#!/usr/bin/env python3
"""Independent edge/register oracles for the restricted warm peripherals.

No linked ISR execution, startup, common-timer phase or hardware proof.
The timer oracle advances a register instead of reusing absolute-time
formulas. ADC cases exercise the declared single-conversion contract.
"""
from itertools import chain
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools/task0032'))
from avr_peripherals import NormalTimer, WarmAdc
from peripheral_fixture import WarmPeripherals


def rejects(message, action):
    try:
        action()
    except AssertionError as error:
        assert message in str(error), (message, str(error))
    else:
        raise AssertionError(('unsupported case accepted', message))


def timer_oracle(bits, prescale, phase, counter, ocr, edges):
    maximum = (1 << bits) - 1
    clock = prescale - phase
    events = {1: [], 2: [], 4: []}
    for _ in range(edges):
        prior = counter
        counter = 0 if counter == maximum else counter + 1
        if counter == 0:
            events[1].append(clock)
        for index, value in enumerate(ocr):
            if prior == value:
                events[2 << index].append(clock)
        clock += prescale
    return counter, events, clock - prescale


def timer_phases():
    cases = 0
    eight = ((8, 64, p, c) for p in range(64) for c in range(256))
    sixteen = ((16, 256, p, c) for p in (0, 1, 63, 64, 127, 255)
               for c in (0, 1, 32767, 65534, 65535))
    for bits, prescale, phase, counter in chain(eight, sixteen):
        maximum = (1 << bits) - 1
        ocr = ((counter + 2) & maximum, (counter + 127) & maximum)
        last, events, end = timer_oracle(bits, prescale, phase, counter,
                                         ocr, maximum + 2)
        timer = NormalTimer(bits, prescale, phase, counter, ocr)
        first = {bit: times[0] for bit, times in events.items()}
        assert {bit: timer.next_flag(bit) for bit in events} == first
        timer.advance(prescale - phase - 1)
        assert timer.flags == 0 and timer.counter == counter
        timer.advance(end)
        assert timer.counter == last and timer.events == events
        assert timer.flags == 7 and timer.pending == first
        assert timer.coalesced == {bit: len(times) - 1 for bit, times in events.items()}
        timer.clear(2, end + 1, 'W1C')
        assert timer.flags == 5 and set(timer.pending) == {1, 4}
        assert timer.due(1) == first[1] and timer.due(4) == first[4]
        assert timer.due(2) > end + 1
        timer.clear(4, end + 2, 'vector ack')
        assert timer.flags == 1 and timer.pending == {1: first[1]}
        assert timer.clears[-1] == dict(bit=4, firstPending=first[4],
                                        cycle=end + 2, reason='vector ack')
        cases += 1
    return cases


def timer_registers():
    timer = NormalTimer(8, 64, ocr=(0, 0))
    timer.advance(3 * 256 * 64 + 1)
    assert timer.pending == {1: 256 * 64, 2: 64, 4: 64}
    assert timer.coalesced == {1: 2, 2: 2, 4: 2}
    timer.clear(2, timer.now, 'vector ack')
    timer.advance(769 * 64)
    assert timer.pending[2] == 769 * 64 and timer.pending[4] == 64
    assert timer.coalesced[2] == 2 and timer.coalesced[4] == 3
    # Late PWM-style retarget: next occurrence is after wrap, not an
    # ideal periodic invocation recovered by the test scheduler.
    timer = NormalTimer(8, 64, ocr=(64, 0))
    timer.advance(130 * 64 + 1)
    timer.clear(2, timer.now, 'vector ack')
    timer.write_ocr(0, 128, timer.now)
    assert timer.next_flag(2) == 385 * 64
    timer.advance(385 * 64)
    assert timer.pending[2] == 385 * 64
    for mask in (1, 2, 3):
        timer = NormalTimer(8, 64, counter=255, ocr=(255, 0))
        rejects('coincident same-bit event/clear',
                lambda: timer.clear(mask, 64, 'W1C'))
    timer = NormalTimer(8, 64, counter=255, ocr=(255, 0))
    timer.clear(4, 64, 'unrelated W1C')
    assert timer.flags == 3 and timer.pending == {1: 64, 2: 64}
    for old, new, cycle in ((10, 20, 1), (20, 10, 1), (20, 10, 64)):
        timer = NormalTimer(8, 64, counter=10, ocr=(old, 200))
        rejects('OCR equality-plateau retarget',
                lambda: timer.write_ocr(0, new, cycle))
    timer = NormalTimer(8, 64, counter=10, ocr=(10, 200))
    timer.write_ocr(0, 10, 1)  # An unchanged equality is unambiguous.
    assert timer.next_flag(2) == 64


def adc_phases():
    for phase in range(128):
        adc = WarmAdc(phase, inputs={13: 0x155, 14: 0x2aa})
        start = 128 - phase
        done = start + 13 * 128
        adc.advance(start - 1)
        assert not adc.starts and adc.control & 0x40
        adc.advance(start)
        assert adc.starts == [dict(cycle=start, channel=13)]
        adc.write_control(0x87, start + 1)  # ADSC=0 does not cancel.
        adc.write_control(0xc7, start + 2)  # BUSY ADSC=1 does not restart.
        assert adc.completion == done
        adc.advance(done - 1)
        assert adc.control & 0x40 and not adc.control & 0x10
        adc.advance(done)
        assert not adc.control & 0x40 and adc.control & 0x10
        assert adc.result == 0x155 and adc.result_channel == 13
        adc.write(0x7c, 0x46, done + 1)
        adc.write_control(0xd7, done + 2)
        assert not adc.control & 0x10 and adc.control & 0x40
        next_start = start + 14 * 128
        assert adc.next_event == next_start  # ADSC does not reset prescaler.
        adc.advance(next_start)
        second_done = next_start + 13 * 128
        low = adc.read(0x78, next_start + 2, next_start + 3)
        adc.advance(second_done)
        assert adc.result == 0x155 and adc.lost_locked == 1
        high = adc.read(0x79, second_done + 2, second_done + 3)
        assert (low | high << 8) == 0x155 and not adc.locked
        # A later channel's lost conversion cannot relabel the old result.
        assert adc.reads[-1]['channel'] == adc.result_channel == 13
        assert adc.completions[-1]['channel'] == 14
        assert adc.completions[-1]['resultLocked']
        # Once unlocked, a genuinely new completed result replaces both.
        adc.write_control(0xd7, second_done + 4)
        adc.advance(next_start + 27 * 128)
        assert adc.result == 0x2aa and adc.result_channel == 14
    return 128


def adc_orders_and_guards():
    for phase in (0, 37, 127):
        done = 128 - phase + 13 * 128
        edge = done + 128
        adc = WarmAdc(phase)
        rejects('ADC start at clock edge', lambda: adc.write_control(0xd7, edge))
        for order, delay in (('write-before-edge', 0), ('edge-before-write', 128)):
            adc = WarmAdc(phase, start_tie=order)
            adc.advance(done)
            adc.write_control(0xd7, edge)
            assert adc.next_event == edge + delay
            assert adc.report()['startClockCoincidences'] == [
                dict(writeCycle=edge, startCycle=edge + delay)]
            adc.advance(edge + delay)
            assert adc.starts[-1]['cycle'] == edge + delay
            assert adc.completion == edge + delay + 13 * 128

    # The restricted model rejects every busy MUX write, including the
    # initial pending start and exact channel-latch boundary.
    for address, value in ((0x7b, 0), (0x7c, 0x46)):
        for cycle in (1, 128, 129):
            adc = WarmAdc()
            rejects('MUX change during conversion',
                    lambda: adc.write(address, value, cycle))

    # ADCH unlock is a side effect: completion inside that read interval
    # is as unsupported as a changing ADCL or ADCSRA value.
    done = 14 * 128
    for address in (0x78, 0x79, 0x7a):
        for offset, message in ((-1, 'ADC transition inside read interval'),
                                (0, 'ADC completion at read boundary')):
            adc = WarmAdc()
            if address == 0x79:
                adc.read(0x78, done - 10, done - 9)
            rejects(message, lambda: adc.read(address, done + offset,
                                               done + offset + 1))
            if offset == -1:
                assert adc.now == done - 1 and not adc.completions
                assert adc.completion == done  # Lookahead consumed no event.
                assert adc.locked == (address == 0x79)
    adc = WarmAdc()
    rejects('coincident ADC completion/ADIF clear',
            lambda: adc.write_control(0x97, done))
    for order in ('reject','write-before-edge','edge-before-write'):
        adc=WarmAdc(start_tie=order)
        rejects('coincident ADC completion/start',lambda:adc.write_control(0xc7,done))
    adc = WarmAdc()
    adc.write_control(0x87, done + 1)
    assert adc.control & 0x10  # ADIF=0 never acknowledges completion.
    adc.write_control(0x97, done + 2)
    assert not adc.control & 0x10


def timer_read_adapter():
    # Exercise the actual MMIO adapter's latch and closed read interval,
    # independent of a particular linked board's instruction scheduling.
    def fixture():
        p=WarmPeripherals.__new__(WarmPeripherals)
        p.t0=NormalTimer(8,64)
        p.t3=NormalTimer(16,256,counter=0x12ff,ocr=(0,0,0))
        p.t5=NormalTimer(16,256,counter=0xabff,ocr=(12500,0,0))
        p.adc=WarmAdc()
        p.temp={3:0,5:0}
        return p
    p=fixture()
    assert p.read(0x94,254,255)==255
    assert p.read(0x124,254,255)==255
    assert p.read(0x128,255,256)==(12500&255) # OCR reads preserve TEMP.
    assert p.read(0x129,256,257)==12500>>8
    assert p.read(0x95,257,258)==0x12 and p.read(0x125,258,259)==0xab
    assert p.t3.counter==0x1300 and p.t5.counter==0xac00
    for low in (0x94,0x124):
        for cycle in (255,256):
            p=fixture()
            rejects('TCNT transition inside read interval',lambda:p.read(low,cycle,cycle+1))
            assert p.t3.now==cycle and p.temp=={3:0,5:0}
    for control in (0x07,0xa7,0x8f,0x86):
        rejects('ADC configuration outside warm model',lambda:WarmAdc().write_control(control,1))


if __name__ == '__main__':
    timers = timer_phases()
    timer_registers()
    phases = adc_phases()
    adc_orders_and_guards()
    timer_read_adapter()
    print(f'Warm peripherals: {timers} timer cases, {phases} ADC phases, '
          'W1C/OCR/lock/channel/start-order guards PASS')
