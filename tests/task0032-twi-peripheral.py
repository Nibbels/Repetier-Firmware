#!/usr/bin/env python3
"""Directed independent bus/register histories; no firmware service emulator."""
from pathlib import Path
from types import SimpleNamespace
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/task0032'))
from dms_foreground import DmsForeground
from twi_peripheral import WarmTwi, SingleShotAds, TWBR, TWSR, TWDR, TWCR


def rejects(message, action):
    try:
        action()
    except AssertionError as error:
        assert message in str(error), (message, str(error))
    else:
        raise AssertionError(('unsupported case accepted', message))


def status(m, at, expected):
    # Independent prescribed timeline, including the distinct status clock.
    m.advance(at)
    assert m.control & 0x80 and m.status == 0xf8
    rejects('overlaps MMIO', lambda:m.read(TWCR, at, at+1))
    m.advance(at+1)
    assert m.status == expected
    rejects('overlaps MMIO', lambda:m.read(TWSR, at+1, at+2))
    assert m.read(TWSR, at+2, at+3) == expected
    return at+4


def start(m, at, address=0x93, expected=0x40):
    m.write(TWCR, 0xa4, at)
    assert m.control == 0x24
    at = status(m, at+160, 0x08)
    m.write(TWDR, address, at)
    m.write(TWCR, 0x84, at+1)
    return status(m, at+1+1440, expected)


def read_frame(m, at):
    at = start(m, at)
    values = []
    for ack, expected in ((0xc4,0x50),(0xc4,0x50),(0x84,0x58)):
        m.write(TWCR, ack, at)
        at = status(m, at+1440, expected)
        values.append(m.read(TWDR, at, at+1))
        at += 2
    m.write(TWCR, 0x94, at)
    m.advance(at+160)
    assert m.control == 4 and m.status == 0xf8 and m.phase == 'idle'
    assert m.transactions[-1]['stopComplete'] == at+160
    assert not m.status_pending
    return at+162, values


def ordinary_and_held():
    m = WarmTwi(sensor=SingleShotAds(ready_cycle=20000))
    at, busy = read_frame(m, 10)
    assert busy == [0x7f,0xff,0x9c]
    at, ready = read_frame(m, 21000)
    assert ready == [0xfb,0x2e,0x1c]
    assert [r['resultId'] for r in m.transactions[1]['received']] == [1,1,1]
    at = start(m, at, address=0x92, expected=0x18)
    m.write(TWDR, 0x9c, at)
    m.write(TWCR, 0x84, at+1)
    at = status(m, at+1+1440, 0x28)
    assert m.sensor.pending['acceptedCycle'] == at-4
    assert m.sensor.pending['id'] == 2
    m.write(TWCR, 0x94, at)
    m.advance(at+162)
    assert m.control == 4 and len(m.transactions) == 3

    # TWINT=0 preserves a completed flag and cannot start another byte.
    m = WarmTwi(sensor=SingleShotAds(ready_cycle=20000))
    m.write(TWCR, 0xa4, 10)
    at = status(m, 170, 0x08)
    m.write(TWCR, 0x24, at)  # Keep software-owned TWSTA; do not clear TWINT.
    m.advance(10000)
    assert m.control == 0xa4 and m.status == 8 and m.pending is None
    m.write(TWDR, 0x93, 10001)
    m.write(TWCR, 0x84, 10002)
    at = status(m, 11442, 0x40)
    m.write(TWCR, 0xc4, at)
    at = status(m, at+1440, 0x50)
    held = m.read(TWDR, at, at+1)
    m.write(TWCR, 0x04, at+2)
    m.advance(30000)  # ADC finishes, but the AVR data latch cannot change.
    assert m.read(TWDR, 30001, 30002) == held == 0x7f
    assert len(m.transactions[0]['received']) == 1 and m.pending is None
    assert m.control == 0x84 and m.status == 0x50
    rejects('disable with pending TWINT', lambda:m.write(TWCR, 0, 30003))


def status_frame_race():
    # Completion falls strictly between the second data byte and config
    # request. This is the independent reason not to publish status data.
    m = WarmTwi(sensor=SingleShotAds(ready_cycle=6000))
    at = start(m, 10)
    values = []
    for _ in range(2):
        m.write(TWCR, 0xc4, at)
        at = status(m, at+1440, 0x50)
        values.append(m.read(TWDR, at, at+1));at += 2
    m.advance(7000)
    m.write(TWCR, 0x84, 7001)
    at = status(m, 8441, 0x58)
    values.append(m.read(TWDR, at, at+1))
    m.write(TWCR, 0x94, at+2);m.advance(at+164)
    assert values == [0x7f,0xff,0x1c]
    assert [r['resultId'] for r in m.transactions[0]['received']] == [0,0,1]
    _, final = read_frame(m, 9000)
    assert final == [0xfb,0x2e,0x1c]
    rejects('ADS completion overlaps', lambda:SingleShotAds(ready_cycle=100).byte(0, 50, 150))
    rejects('ADS completion overlaps', lambda:SingleShotAds(ready_cycle=100).byte(1, 100, 150))
    # A data-discard observer can never admit an ambiguous status bit.
    def forbidden_observer(*args):
        raise AssertionError('status byte passed to data observer')
    rejects('ADS completion overlaps',
            lambda:SingleShotAds(ready_cycle=100).byte(2, 50, 150, forbidden_observer))


def data_discard_requires_status_read():
    # Exercise the actual observer's admission checks before it installs
    # register and SRAM liveness hooks. A result byte must retain its value.
    for gauge_phase, frame_phase, transaction, address, reason in (
            (5, 5, 1, 0x93, 'only status-frame data'),
            (5, 4, 1, 0x93, 'only status-frame data'),
            (4, 5, 1, 0x93, 'only status-frame data'),
            (4, 4, 2, 0x93, 'status read transaction mismatch'),
            (4, 4, 1, 0x92, 'status read transaction mismatch')):
        observer = SimpleNamespace(c=None, frames=[dict(id=1, phase=frame_phase)],
            gauge_state=lambda:dict(phase=gauge_phase),
            twi=SimpleNamespace(transaction=dict(id=transaction, addressByte=address)))
        def witness(*args):
            return DmsForeground.discarded_status_byte(observer, *args)
        for index in (0, 1):
            rejects(reason, lambda:SingleShotAds(ready_cycle=100).byte(index, 50, 150, witness))


def status_bit_boundaries():
    start, end = 1000, 2440
    # Completion at the first bit or either transfer endpoint stays strict.
    for ready in (start, start+1, start+159, start+160, end):
        rejects('ADS completion overlaps', lambda:SingleShotAds(ready_cycle=ready).byte(2, start, end))
    for ready in (start+161, start+704, end-1):
        sensor = SingleShotAds(ready_cycle=ready)
        status = sensor.byte(2, start, end)
        assert status == dict(index=2, value=0x9c, resultId=0, busyConversionId=1,
                              byteStart=start, byteComplete=end, busyBitCompleteBy=start+160,
                              conversionReadyCycle=ready)
        assert sensor.byte(2, end+1, end+1441)['value'] == 0x1c


def faults_and_cancellation():
    m = WarmTwi(fault='start-stuck')
    m.write(TWCR, 0xa4, 1);m.advance(50000)
    assert not m.control & 0x80 and m.pending is None and not m.events
    m.write(TWCR, 0, 50001);m.write(TWCR, 4, 50002)
    assert m.transactions[0]['cancelledCycle'] == 50001
    # Cancellation does not cancel the independently clocked sensor.
    m.advance(2100000)
    assert m.sensor.result_id == 1 and len(m.sensor.completions) == 1
    read_frame(m, 2100100)
    assert len(m.transactions) == 2
    m = WarmTwi(fault='address-nack')
    at = start(m, 1, expected=0x48)
    rejects('unsupported', lambda:m.write(TWCR, 0xc4, at))
    # A rejected API operation is not a supported execution; use a fresh
    # owner for the accepted error STOP history.
    m = WarmTwi(fault='address-nack');at = start(m, 1, expected=0x48)
    m.write(TWCR, 0x94, at);m.advance(at+161)
    assert not m.transactions[0]['received'] and m.control == 4
    for cancel_at in (20, 2000, 3500):
        m = WarmTwi()
        m.write(TWCR, 0xa4, 1)
        if cancel_at >= 2000:
            at = status(m, 161, 8)
            m.write(TWDR, 0x93, at);m.write(TWCR, 0x84, at+1)
            if cancel_at >= 3500:
                at = status(m, at+1+1440, 0x40)
                m.write(TWCR, 0xc4, at)
        # Pick an in-flight interval, never a pending TWINT reset.
        cancel_at = 20 if cancel_at == 20 else 1000 if cancel_at == 2000 else 2000
        m.write(TWCR, 0, cancel_at);m.write(TWCR, 4, cancel_at+1)
        before = len(m.events);m.advance(10000)
        assert len(m.events) == before and m.control == 4 and m.status == 0xf8
        read_frame(m, 11000)
    m = WarmTwi(fault='stop-stuck')
    at = start(m, 1, address=0x92, expected=0x18)
    m.write(TWDR, 0x9c, at);m.write(TWCR, 0x84, at+1)
    at = status(m, at+1+1440, 0x28)
    m.write(TWCR, 0x94, at);m.advance(at+50000)
    assert m.control == 0x14 and m.status == 0xf8
    m.write(TWCR, 0, at+50001);m.write(TWCR, 4, at+50002)
    assert 'stopComplete' not in m.transactions[0]
    read_frame(m, at+51000)


def boundaries_and_partition():
    for at in (159,160,161):
        m = WarmTwi();m.write(TWCR, 0xa4, 1)
        if at <= 161 <= at+1:
            rejects('overlaps MMIO', lambda:m.read(TWCR, at, at+1))
        else:
            assert not m.read(TWCR, at, at+1) & 0x80
    one, many = WarmTwi(), WarmTwi()
    for m in (one, many):m.write(TWCR, 0xa4, 1)
    one.advance(10000)
    for at in (2,50,160,161,162,1000,10000):many.advance(at)
    assert one.report(10000) == many.report(10000)
    rejects('without ready TWINT', lambda:WarmTwi().write(TWDR, 0x93, 1))
    rejects('unsupported TWI register', lambda:WarmTwi().write(TWBR, 10, 1))
    rejects('unsupported TWI interrupt', lambda:WarmTwi().write(TWCR, 5, 1))
    assert WarmTwi().read(TWBR, 1, 2) == 72
    sensor = SingleShotAds(ready_cycle=1000)
    sensor.write(0x9c, 100)
    assert len(sensor.conversions) == 1 and not sensor.writes[-1]['startsConversion']
    sensor.write(0x1c, 200)
    assert sensor.pending['readyCycle'] == 1000
    rejects('ADS trigger/completion coincidence', lambda:sensor.write(0x9c, 1000))
    sensor.advance(1000)
    rejects('ADS trigger/completion coincidence', lambda:sensor.write(0x9c, 1000))
    m = WarmTwi();at = start(m, 1)
    m.write(TWCR, 0xc4, at)
    rejects('in-flight TWI control change', lambda:m.write(TWCR, 0x04, at+1))


if __name__ == '__main__':
    for test in (ordinary_and_held, status_frame_race, data_discard_requires_status_read, status_bit_boundaries, faults_and_cancellation, boundaries_and_partition):
        test()
    print('PASS: TWI W1C/held bytes, status chronology, separate result provenance, STOP, injected faults, cancellation and strict event guards; no hardware timing proof')
