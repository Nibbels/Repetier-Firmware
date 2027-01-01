#!/usr/bin/env python3
"""Directed independent bus/register histories; no firmware service emulator."""
from pathlib import Path
from types import SimpleNamespace
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/task0032'))
from dms_foreground import DmsForeground
from twi_peripheral import WarmTwi, SingleShotAds, PageEeprom, TWBR, TWSR, TWDR, TWCR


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


def status_bit_overlap(at_start, edge, poll_busy):
    from twi_peripheral import AdsStatusOverlap
    start, ready, end = edge
    try:
        read_frame(WarmTwi(), at_start)
    except AdsStatusOverlap as collision:
        assert collision.args[1] == edge
    else:
        raise AssertionError('missing ambiguous ADS status')

    for order, value, identity in (('busy', 0x9c, 0), ('ready', 0x1c, 1)):
        sensor = SingleShotAds(status_bit=(edge, order))
        m = WarmTwi(sensor=sensor)
        at, status_bytes = read_frame(m, at_start)
        assert status_bytes == [0x7f, 0xff, value]
        data = m.transactions[0]['received']
        assert [b['resultId'] for b in data] == [0, 0, identity]
        assert data[2]['statusBitOrder'] == order
        assert (data[2]['byteStart'], data[2]['conversionReadyCycle'], data[2]['byteComplete']) == edge
        if poll_busy and order == 'busy':
            at, poll = read_frame(m, at+80000)
            assert poll == [0xfb, 0x2e, 0x1c]
            assert [b['resultId'] for b in m.transactions[-1]['received']] == [1,1,1]
        _, fresh = read_frame(m, at)
        assert fresh == [0xfb, 0x2e, 0x1c]
        assert [b['resultId'] for b in m.transactions[-1]['received']] == [1,1,1]
        assert len(sensor.completions) == 1
        assert sensor.completions[0]['readyCycle'] == ready

        # Choosing the returned status must not advance conversion time
        # or permit a data-byte overlap without a discard witness.
        def probe():
            return SingleShotAds(status_bit=(edge, order))
        sample = probe()
        sample.byte(2, start, end)
        assert sample.pending and sample.result_id == 0 and sample.raw == 32767
        sample.advance(ready)
        assert sample.pending is None and sample.result_id == 1 and sample.raw == -1234
        for index in (0,1):
            rejects('ADS completion overlaps', lambda:probe().byte(index, start, end))
        rejects('', lambda:probe().byte(2, start+1, end+1))
    for bad in ((edge,'wrong'), ((edge[0]+1,*edge[1:]),'busy')):
        rejects('', lambda:read_frame(WarmTwi(sensor=SingleShotAds(status_bit=bad)),at_start))


def staggered_status_orders():
    # RF1000, 63-byte credit. The three received bytes are not contiguous.
    # Replay the peripheral ambiguity, without claiming a mesh publication.
    from usart_tx import replay_store_orders
    edge = (2079854, 2080000, 2081294)

    def replay(tx):
        sensor = SingleShotAds(status_bit=(edge, order))
        data = [sensor.byte(i, start, start+1440) for i, start in
                enumerate((2064611, 2072307, edge[0]))]
        sensor.advance(edge[2])
        assert [b['value'] for b in data] == [0x7f, 0xff, value]
        assert [b['resultId'] for b in data] == [0, 0, identity]
        assert data[-1]['statusBitOrder'] == order
        assert [c['readyCycle'] for c in sensor.completions] == [edge[1]]
        # Only the busy branch exercises the separate empty-buffer TX tie.
        if data[-1]['value'] == 0x9c:
            tx.write(1, 17)
            tx.write(704, 23)
            tx.advance(2000)
        return tx.report()

    for order, value, identity in (('busy', 0x9c, 0), ('ready', 0x1c, 1)):
        rows = replay_store_orders(replay)
        if order == 'busy':
            assert len(rows) == 2 and all(r['wireBytes'] == [17,23] for r in rows)
            assert {(r['emptyCompletionStore']['cycle'], r['emptyCompletionStore']['order'])
                    for r in rows} == {(704, 'complete-before-store'), (704, 'store-before-complete')}
        else:
            assert len(rows) == 1 and not rows[0]['wireBytes'] and 'emptyCompletionStore' not in rows[0]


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


def eeprom_write(m, at, data, expected=0x18):
    at = start(m, at, address=0xa0, expected=expected)
    assert expected == 0x18 or not data
    for byte in data:
        m.write(TWDR, byte, at)
        m.write(TWCR, 0x84, at+1)
        at = status(m, at+1+1440, 0x28)
    m.write(TWCR, 0x94, at)
    m.advance(at+160)
    assert m.control == 4 and m.phase == 'idle'
    return at+162


def eeprom_read(m, at, length):
    at = start(m, at, address=0xa1, expected=0x40)
    values = []
    for index in range(length):
        last = index+1 == length
        m.write(TWCR, 0x84 if last else 0xc4, at)
        at = status(m, at+1440, 0x58 if last else 0x50)
        values.append(m.read(TWDR, at, at+1))
        at += 2
    m.write(TWCR, 0x94, at)
    m.advance(at+160)
    assert m.control == 4 and m.phase == 'idle'
    return at+162, bytes(values)


def eeprom_header_write_and_poll():
    initial = bytes((i*17+3) & 255 for i in range(PageEeprom.size))
    address = 0x4000
    payload = bytes(range(18))  # Format-10 header length, not a CRC oracle.
    m = WarmTwi(eeprom=PageEeprom(initial), sensor=SingleShotAds(ready_cycle=2000000))
    at = eeprom_write(m, 10, [address >> 8, address & 255, *payload])
    program, = m.eeprom.programs
    assert program['stopCycle'] == at-2
    assert program['readyCycle']-program['stopCycle'] == 80000
    assert m.eeprom.pending is program and bytes(m.eeprom.memory) == initial
    at = eeprom_write(m, at, [], expected=0x20)
    assert m.eeprom.pending is program and not m.transactions[-1]['addressAccepted']
    at, ads = read_frame(m, at)
    assert ads == [0x7f,0xff,0x9c] and bytes(m.eeprom.memory) == initial
    at = eeprom_write(m, at, [], expected=0x20)
    assert bytes(m.eeprom.memory) == initial
    m.advance(program['readyCycle']-1)
    assert bytes(m.eeprom.memory) == initial
    m.advance(program['readyCycle'])
    expected = initial[:address]+payload+initial[address+len(payload):]
    assert bytes(m.eeprom.memory) == expected
    assert m.eeprom.pending is None and program['committedCycle'] == program['readyCycle']
    at = eeprom_write(m, program['readyCycle']+2, [])
    assert m.eeprom.pointer is None and len(m.eeprom.programs) == 1
    at = eeprom_write(m, at, [address >> 8, address & 255])
    at, actual = eeprom_read(m, at, len(payload))
    assert actual == payload and bytes(m.eeprom.memory) == expected
    assert [b['address'] for b in m.transactions[-1]['received']] == list(range(address,address+18))
    assert len(m.eeprom.programs) == 1 and m.report(at)['eeprom']['pending'] is None


def eeprom_boundaries_and_negative_controls():
    initial = bytes((i*13+1) & 255 for i in range(PageEeprom.size))
    for address,length in ((0,1),(63,1),(0x7fc0,64),(0x7fff,1)):
        m = WarmTwi(eeprom=PageEeprom(initial,write_cycles=1600))
        data = bytes((i+7)&255 for i in range(length))
        at = eeprom_write(m,10,[address >> 8,address & 255,*data])
        ready = m.eeprom.pending['readyCycle']
        at = eeprom_write(m,ready+2,[])
        at = eeprom_write(m,at,[address >> 8,address & 255])
        at,actual = eeprom_read(m,at,length)
        assert actual == data
        assert bytes(m.eeprom.memory) == initial[:address]+data+initial[address+length:]
    m = WarmTwi(eeprom=PageEeprom(initial))
    at = eeprom_write(m,10,[0x7f,0xfe])
    at,actual = eeprom_read(m,at,4)
    assert actual == initial[-2:]+initial[:2]
    m = WarmTwi(eeprom=PageEeprom(initial,write_protected=True))
    at = eeprom_write(m,10,[0x40,0,0x55])
    assert m.eeprom.pending is None and bytes(m.eeprom.memory) == initial
    at = eeprom_write(m,at,[])
    at = eeprom_write(m,at,[0x40,0])
    at,actual = eeprom_read(m,at,1)
    assert actual != b'\x55' and actual == initial[0x4000:0x4001]
    rejects('EEPROM page crossing',lambda:eeprom_write(WarmTwi(eeprom=PageEeprom(initial)),10,[0,63,1,2]))
    rejects('EEPROM pointer outside capacity',lambda:eeprom_write(WarmTwi(eeprom=PageEeprom(initial)),10,[0x80,0]))
    rejects('EEPROM read without ready explicit pointer',lambda:eeprom_read(WarmTwi(eeprom=PageEeprom(initial)),10,1))
    # No optional EEPROM means the old strict address gate stays intact.
    rejects('unsupported TWI address',lambda:eeprom_write(WarmTwi(),10,[]))
    # A readiness transition anywhere during the address byte is not
    # silently assigned an ACK/NACK, including the final clock boundary.
    for delta in (1, 160, 1280, 1360, 1440):
        m = WarmTwi(eeprom=PageEeprom(initial))
        at = eeprom_write(m,10,[0,0,1])
        ready = m.eeprom.pending['readyCycle']
        # START plus the status helper's 4 clocks and TWCR write add 165.
        rejects('EEPROM readiness overlaps address',lambda:eeprom_write(m,ready-165-delta,[]))
    # Cancellation before any page data can arrive has no program effect.
    # Once data could be accepted, the fixture must not invent a rollback.
    for data_bytes in (0, 2, 3):
        m = WarmTwi(eeprom=PageEeprom(initial))
        at = start(m,10,address=0xa0,expected=0x18)
        for byte in (0,0,0x55)[:data_bytes]:
            m.write(TWDR,byte,at);m.write(TWCR,0x84,at+1)
            at = status(m,at+1+1440,0x28)
        m.write(TWDR,0x55,at);m.write(TWCR,0x84,at+1)
        if data_bytes >= 2:
            rejects('EEPROM cancellation after page data',lambda:m.write(TWCR,0,at+2))
        else:
            m.write(TWCR,0,at+2);m.write(TWCR,4,at+3)
            m.advance(at+100000)
            assert not m.eeprom.programs and bytes(m.eeprom.memory)==initial
    # No success after an unacknowledged final read byte.
    m = WarmTwi(eeprom=PageEeprom(initial))
    at = eeprom_write(m,10,[0,0])
    at = start(m,at,address=0xa1,expected=0x40)
    m.write(TWCR,0xc4,at)
    at = status(m,at+1440,0x50)
    rejects('EEPROM read STOP without final NACK',lambda:m.write(TWCR,0x94,at))


def eeprom_control_read_endpoints():
    # The same frozen event at either LDS boundary, both recognition
    # endpoints. Do not advance to the late boundary during the read.
    for first_cycle in (169,170):
        for order,expected in (('early',0x24),('late',0xa4)):
            m=WarmTwi(eeprom=PageEeprom(bytes(PageEeprom.size)),control_read_order=order)
            m.write(TWCR,0xa4,10)
            rejects('overlaps MMIO',lambda:m.read(TWCR,first_cycle,first_cycle+1))
            assert m.read(TWCR,first_cycle,first_cycle+1,allow_control_tie=True)==expected
            assert m.now==first_cycle
            row,=m.control_read_ties
            assert (row['eventCycle'],row['before'],row['after'],row['selected'])==(170,0x24,0xa4,expected)
            m.advance(171)
            assert m.control==0xa4 and m.status==8
    for order,expected in (('early',0x14),('late',4)):
        m=WarmTwi(eeprom=PageEeprom(bytes(PageEeprom.size)),control_read_order=order)
        at=start(m,10,address=0xa0,expected=0x18)
        m.write(TWCR,0x94,at)
        rejects('overlaps MMIO',lambda:m.read(TWCR,at+159,at+160))
        assert m.read(TWCR,at+159,at+160,allow_control_tie=True)==expected
        assert m.phase=='stop-moving'
        m.advance(at+160)
        assert m.phase=='idle' and m.control==4
    m=WarmTwi(eeprom=PageEeprom(bytes(PageEeprom.size)),control_read_order='early')
    m.write(TWCR,0xa4,10)
    rejects('overlaps MMIO',lambda:m.read(TWDR,169,170))
    rejects('',lambda:m.read(TWSR,171,172,allow_control_tie=True))
    rejects('',lambda:WarmTwi(control_read_order='late'))


if __name__ == '__main__':
    # X44 #2946 and the earlier #2921 case. Completion is 43 or 51 clocks
    # into the first status bit. Only the latter models a delayed poll.
    status_bit_overlap(2075456, (2079957, 2080000, 2081397), False)
    status_bit_overlap(2075448, (2079949, 2080000, 2081389), True)
    status_bit_overlap(2075380, (2079881, 2080000, 2081321), True)
    staggered_status_orders()
    print('PASS: ADS first status bit at +43, +51, +119 and +146, both orders and branch-specific TX ties')
    for test in (eeprom_control_read_endpoints,ordinary_and_held, status_frame_race, data_discard_requires_status_read, status_bit_boundaries, faults_and_cancellation, boundaries_and_partition, eeprom_header_write_and_poll, eeprom_boundaries_and_negative_controls):
        test()
    print('PASS: TWI W1C/held bytes, status chronology, separate result provenance, STOP, injected faults, cancellation and strict event guards; optional EEPROM page programming, busy ACK polling and readback; no hardware timing proof')
