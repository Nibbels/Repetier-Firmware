#!/usr/bin/env python3
"""Independent edge/register oracles for the restricted warm peripherals.

No linked ISR execution, startup, common-timer phase or hardware proof.
The timer oracle advances a register instead of reusing absolute-time
formulas. ADC cases exercise the declared single-conversion contract.
"""
from itertools import chain
from pathlib import Path
from types import SimpleNamespace
import hashlib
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


def timer_old_equality_sensitivity():
    """Independent edge/flag cases; both outcomes remain explicit hypotheses."""
    cases = 0
    for counter in range(256):
        for phase in range(64):
            first_edge = 64 - phase
            old = (counter + 1) & 255
            new = (counter + 3) & 255
            write = first_edge + 5
            old_flag, new_flag = first_edge + 64, first_edge + 3*64
            strict = NormalTimer(8, 64, phase, counter, (old, 200))
            rejects('OCR equality-plateau retarget',
                    lambda: strict.write_ocr(0, new, write))
            outcomes = []
            for mode in ('cancel-old-match', 'retain-old-match'):
                t = NormalTimer(8, 64, phase, counter, (old, 200), old_equality=mode)
                t.write_ocr(0, new, write)
                # W1C before the old match edge cannot erase a retained
                # future event. Hardware clocks remain live under masking.
                t.clear(2, write+2, 'W1C')
                retained = mode == 'retain-old-match'
                assert t.due(2) == (old_flag if retained else new_flag)
                t.advance(old_flag)
                assert bool(t.flags & 2) == retained
                assert t.events[2] == ([old_flag] if retained else [])
                t.advance(new_flag)
                assert t.flags & 2
                assert t.pending[2] == (old_flag if retained else new_flag)
                assert t.events[2] == ([old_flag, new_flag] if retained else [new_flag])
                assert t.coalesced[2] == int(retained)
                assert len(t.old_equality_retargets) == 1 and not t.retained_matches
                t.clear(2, new_flag+1, 'vector ack')
                outcomes.append((t.counter, t.ocr, t.flags, t.pending, t.next_flag(2)))
                cases += 1
            # Only after explicit acknowledgement do these local live states
            # coincide. Their histories/response origins remain different.
            assert outcomes[0] == outcomes[1]
    for mode in ('cancel-old-match', 'retain-old-match'):
        for index, old, new, cycle in ((0, 20, 10, 1), (0, 11, 12, 64),
                                      (0, 10, 12, 64), (0, 10, 11, 1),
                                      (0, 10, 12, 0), (1, 10, 12, 1)):
            values = [20, 20]
            values[index] = old
            t = NormalTimer(8, 64, counter=10, ocr=tuple(values), old_equality=mode)
            rejects('OCR equality-plateau retarget',
                    lambda: t.write_ocr(index, new, cycle))
    t = NormalTimer(8, 64, counter=10, ocr=(10, 200), old_equality='retain-old-match')
    t.write_ocr(0, 12, 1)
    rejects('coincident same-bit event/clear', lambda: t.clear(2, 64, 'W1C'))
    # Preserve the exact old #1846 exclusions as strict controls. These are
    # register states only; the full linked witnesses stay separately retained.
    for cycle, old, new in ((2794476, 143, 145), (2879414, 190, 192)):
        t = NormalTimer(8, 64, ocr=(old, 64))
        rejects('OCR equality-plateau retarget', lambda: t.write_ocr(0, new, cycle))
    return cases


def masked_start_w1c_convergence():
    """Only unobserved, masked first Timer0A W1C may reach two-order proof."""
    def fixture():
        p = WarmPeripherals.__new__(WarmPeripherals)
        p.t0 = NormalTimer(8, 64, counter=10, ocr=(10, 200))
        p.t3 = NormalTimer(16, 256)
        p.t5 = NormalTimer(16, 256)
        p.adc = WarmAdc()
        p.c = SimpleNamespace(mem={0x6e: 5}, flag=lambda bit: 0,
                              timer_writes=[], cy=0, img=SimpleNamespace(board='host'))
        p.current = None
        p.foreground_active = False
        p.start_clear = 0x100
        p.masked_start_coincidences = []
        return p

    for cycle in (64, 64 + 256*64):
        p = fixture()
        p.write(0x35, 2, cycle, p.start_clear)
        shadow, row = p._masked_start_shadow
        assert p.t0.flags & 2 == 0 and shadow.flags & 2
        assert shadow.pending[2] == cycle and p.t0.counter == shadow.counter == 11
        p.write(0x47, 13, cycle+8, 0x104)
        p.write(0x35, 2, cycle+10, 0x106)
        p.write(0x6e, 7, cycle+12, 0x108)
        assert p._masked_start_shadow is None
        row, = p.masked_start_coincidences
        assert row['cycle'] == cycle and row['nextFlagCycle'] == cycle+192
        assert row['convergedBeforeEnable'] and not row['releaseProof']
        p.advance(cycle+192)
        assert p.t0.pending[2] == cycle+192
    p = fixture()
    rejects('coincident same-bit event/clear', lambda: p.write(0x35, 2, 64, 0x102))
    p = fixture(); p.c.mem[0x6e] = 7
    rejects('', lambda: p.write(0x35, 2, 64, p.start_clear))
    p = fixture(); p.c.flag = lambda bit: 1
    rejects('', lambda: p.write(0x35, 2, 64, p.start_clear))
    for action, error in (
            (lambda p: p.read(0x35, 65, 65), 'possibly differing Timer0 flags'),
            (lambda p: p.write(0x6e, 7, 65, 0x108), 'enable before masked-start convergence'),
            (lambda p: p.write(0x35, 2, 65, 0x106), 'requires the second W1C'),
            (lambda p: p.advance(64 + 256*64), 'another E match before')):
        p = fixture()
        p.write(0x35, 2, 64, p.start_clear)
        rejects(error, lambda: action(p))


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
        p.timer_read_order='reject';p.timer_read_ties=[]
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
    # Independent one-edge oracle for both complete /256 read endpoints,
    # including low-byte and whole-counter rollover. The late preview may
    # return the next value but must not publish future hardware flags.
    for number,low in ((3,0x94),(5,0x124)):
        for phase in range(256):
            for counter in (0x12ff,0xffff):
                edge=256-phase
                for now in (edge-1,edge):
                    for order,expected in (('early-before-clock',counter),
                                           ('late-after-clock',(counter+1)&65535)):
                        p=fixture();p.timer_read_order=order
                        timer=NormalTimer(16,256,phase,counter,(counter,0,0))
                        if number==3:p.t3=timer
                        else:p.t5=timer
                        low_byte=p.read(low,now,now+1,'lds')
                        assert timer.now==now
                        assert bool(timer.flags&2)==(now>=edge)
                        high_byte=p.read(low+1,now+2,now+3,'lds')
                        assert low_byte+256*high_byte==expected
                        assert len(p.timer_read_ties)==1
                        row,=p.timer_read_ties
                        assert (row['beforeClock'],row['afterClock'],row['selected'])==(counter,(counter+1)&65535,expected)
    for op,end in ((None,256),('ld',256),('lds',257)):
        p=fixture();p.timer_read_order='late-after-clock'
        rejects('two-cycle LDS',lambda:p.read(0x94,255,end,op))
    for control in (0x07,0xa7,0x8f,0x86):
        rejects('ADC configuration outside warm model',lambda:WarmAdc().write_control(control,1))


def foreground_renewal_order():
    """The one admitted timestamp delta cannot hide an altered register, event or deadline."""
    import copy
    from nested_e_linked import assert_hardware_order_agreement
    start = 0x100
    owner = 'tryThermalWatchdogFeed(bool, bool)'
    ops = {0: ('lds', ('r20', '0x0124')), 4: ('lds', ('r21', '0x0125')),
           34: ('subi', ('r20', '0x2C')), 36: ('sbci', ('r21', '0xCF')),
           38: ('sts', ('0x0129', 'r21')), 42: ('sts', ('0x0128', 'r20')),
           90: ('wdr', ())}
    img = SimpleNamespace(symbols={owner: start}, sizes={owner: 100},
                          code={start + offset: (0, *op) for offset, op in ops.items()})
    early, late = 6338, 6339
    cases = []
    for before in (True, False):
        timer_order = 'early-before-clock' if before else 'late-after-clock'
        sample = early if before else late
        deadline = sample + 12500
        tie = dict(timer=5, readPc=hex(start), firstCycle=1622783, lastCycle=1622784,
                   beforeClock=early, afterClock=late, selected=sample,
                   logicalAccessBoundary=1622783 if before else 1622784,
                   clockOrder='before' if before else 'after')
        initial = dict(timer16ReadOrder=timer_order, adcStartTieOrder='write-before-edge',
                       watchdogPermissionTicks=12500, sharedTimerPrescalerPhase=0,
                       timer5Counter=0, timer5Ocr=[12500, 0, 0])
        timer = dict(ocr=[deadline, 0, 0], counter=6415, flags=12, occurrences={'2': 0})
        write = dict(cycle=1622805, value=deadline, writePc=hex(start + 42))
        reset = dict(cycle=1622903, counter=late, deadline=deadline, flags=12, pc=hex(start + 90))
        adc = dict(startTieOrder='write-before-edge', startClockCoincidences=[],
                   starts=[dict(cycle=128)], completions=[])
        cases.append(dict(actualPeripherals=dict(initialState=initial, timer16ReadCoincidences=[tie],
            timer5DeadlineWrites=[write], watchdogResetInstructions=[reset], timer5=timer,
            adc=adc, stopCycle=6415*256, finalCpuAndSramSha256='same')))
    assert_hardware_order_agreement(cases, img)
    for case in cases:
        p = case['actualPeripherals']
        assert p['timer5RenewalOutcomes'] == dict(earlyCompareFlagCycle=4822784, lateCompareFlagCycle=4823040)
        assert p['timer5']['ocr'][0] == p['timer16ReadCoincidences'][0]['selected'] + 12500
    def changed(path, value):
        rows = copy.deepcopy(cases)
        item = rows[1]['actualPeripherals']
        for field in path[:-1]:
            item = item[field]
        item[path[-1]] = value
        assert_hardware_order_agreement(rows, img)
    for path, value in ((('timer16ReadCoincidences', 0, 'selected'), early),
                        (('timer16ReadCoincidences', 0, 'readPc'), '0xff'),
                        (('timer5DeadlineWrites', 0, 'cycle'), 1622904),
                        (('timer5DeadlineWrites', 0, 'value'), 18838),
                        (('watchdogResetInstructions', 0, 'deadline'), 18838),
                        (('timer5', 'ocr', 0), 18838), (('timer5', 'ocr', 1), 1),
                        (('timer5', 'occurrences', '2'), 1), (('timer5', 'flags'), 14),
                        (('finalCpuAndSramSha256',), 'different'), (('adc', 'starts', 0, 'cycle'), 129)):
        rejects('', lambda: changed(path, value))
    rows = copy.deepcopy(cases)
    for row in rows:
        p = row['actualPeripherals']
        p['stopCycle'] = 4822784
        p['timer5']['counter'] = 4822784 // 256
    rejects('renewal horizon', lambda: assert_hardware_order_agreement(rows, img))
    img.code[start + 38] = (4, 'sts', ('0x0129', 'r17'))
    rejects('', lambda: assert_hardware_order_agreement(cases, img))


def foreground_progress_read_order():
    """Both guard samples must be live; actual renewal must not be normalized."""
    import copy
    from nested_e_linked import assert_hardware_order_agreement
    start, guard = 0x100, 0x200
    owner = 'tryThermalWatchdogFeed(bool, bool)'
    guard_owner = '(anonymous namespace)::watchdogProgressLive()'
    machine = bytes.fromhex(
        '809128019091290120912401309125010597821b930b803d904330f4'
        '8ab38695817091e08927089580e00895')
    img = SimpleNamespace(board='RF2000-X44', symbols={owner: start, guard_owner: guard},
                          sizes={owner: 100, guard_owner: len(machine)},
                          flash=bytes(guard) + machine)
    early, late = 6338, 6339
    for before_renewal in (True, False):
        # Same ambiguous guard read; the single real renewal is on a
        # different, non-coincident plateau in each fixture.
        stamp = 1622805 if before_renewal else 1622500
        deadline = 12500 + stamp // 256
        fed = 1623300
        cases = []
        for before in (True, False):
            order = 'early-before-clock' if before else 'late-after-clock'
            sample = early if before else late
            tie = dict(timer=5, readPc=hex(guard+8), firstCycle=1622783, lastCycle=1622784,
                       beforeClock=early, afterClock=late, selected=sample,
                       logicalAccessBoundary=1622783 if before else 1622784,
                       clockOrder='before' if before else 'after')
            initial = dict(timer16ReadOrder=order, adcStartTieOrder='write-before-edge',
                           watchdogPermissionTicks=12500, sharedTimerPrescalerPhase=0,
                           timer5Counter=0, timer5Ocr=[12500, 0, 0], timerFlags=[0,0,0])
            timer = dict(ocr=[deadline,0,0], counter=6415, flags=12, occurrences={'2':0})
            write = dict(cycle=stamp, value=deadline, writePc=hex(start+42))
            reset = dict(cycle=fed, counter=fed//256, deadline=deadline, flags=12, pc=hex(start+90))
            adc = dict(startTieOrder='write-before-edge', startClockCoincidences=[],
                       starts=[dict(cycle=128)], completions=[])
            cases.append(dict(actualPeripherals=dict(initialState=initial, timer16ReadCoincidences=[tie],
                timer5DeadlineWrites=[write], watchdogResetInstructions=[reset], timer5=timer,
                adc=adc, stopCycle=6415*256, finalCpuAndSramSha256='same')))
        assert_hardware_order_agreement(cases, img)
        checked_deadline = 12500 if before_renewal else deadline
        for case in cases:
            p = case['actualPeripherals']
            assert 'timer5RenewalOutcomes' not in p
            assert p['timer5ProgressReadOutcomes'] == dict(
                readPc=hex(guard+8), permissionDeadline=checked_deadline,
                earlyRemainingTicks=checked_deadline-early, lateRemainingTicks=checked_deadline-late,
                bothLive=True, noDeadlineNormalization=True)
            assert p['timer5']['ocr'][0] == deadline
        def changed(path, value):
            rows = copy.deepcopy(cases)
            item = rows[1]['actualPeripherals']
            for field in path[:-1]:
                item = item[field]
            item[path[-1]] = value
            assert_hardware_order_agreement(rows, img)
        for path, value in ((('timer16ReadCoincidences',0,'readPc'), hex(guard+4)),
                            (('timer16ReadCoincidences',0,'selected'), early),
                            (('timer5DeadlineWrites',0,'value'), deadline+1),
                            (('watchdogResetInstructions',0,'deadline'), deadline+1),
                            (('timer5','ocr',0), deadline+1),
                            (('timer5','flags'), 14),
                            (('timer5','occurrences','2'), 1),
                            (('initialState','timerFlags',2), 2),
                            (('finalCpuAndSramSha256',), 'different')):
            rejects('', lambda: changed(path, value))
        absent = copy.copy(img)
        absent.symbols = {owner: start}
        rejects('progress read owner', lambda: assert_hardware_order_agreement(cases, absent))
        altered = copy.copy(img)
        altered.flash = bytes(guard) + bytes([machine[0]^1]) + machine[1:]
        rejects('review progress-read helper', lambda: assert_hardware_order_agreement(cases, altered))
        if before_renewal:
            # One latch value would return false at the real guard boundary.
            rejects('progress guard changed', lambda: changed(('initialState','timer5Ocr',0), late+4))
            # RF1000 phase 63 exposed two independent timer reads. The
            # heater stamp is overwritten before the final comparison.
            cases = copy.deepcopy(cases)
            for case in cases:
                p = case['actualPeripherals']
                p.pop('timer5ProgressReadOutcomes')
                p['initialState'].update(timer3Counter=0xfc00, timer3Ocr=[0,0,0])
                before = p['initialState']['timer16ReadOrder'] == 'early-before-clock'
                edge = 4609 * 256
                p['timer16ReadCoincidences'].insert(0, dict(
                    timer=3, firstCycle=edge-1, lastCycle=edge, beforeClock=3584, afterClock=3585,
                    selected=3584 if before else 3585, logicalAccessBoundary=edge-1 if before else edge,
                    clockOrder='before' if before else 'after'))
            assert_hardware_order_agreement(cases, img)
            for case in cases:
                p = case['actualPeripherals']
                assert p['timer5ProgressReadOutcomes']['noDeadlineNormalization']
                assert p['timer5DeadlineWrites'][0]['value'] == deadline
            ties = cases[1]['actualPeripherals']['timer16ReadCoincidences']
            for path, value in ((('timer16ReadCoincidences',), ties[::-1]),
                                (('timer16ReadCoincidences',), ties + ties[1:]),
                                (('timer16ReadCoincidences',0,'selected'), 3584),
                                (('timer16ReadCoincidences',0,'logicalAccessBoundary'), edge-1),
                                (('timer16ReadCoincidences',0,'clockOrder'), 'before'),
                                (('timer16ReadCoincidences',1,'selected'), early),
                                (('timer16ReadCoincidences',1,'readPc'), hex(start+8)),
                                (('timer5DeadlineWrites',0,'value'), deadline+1),
                                (('finalCpuAndSramSha256',), 'different')):
                rejects('', lambda: changed(path, value))
            # Even a consistent change of all three real deadline witnesses
            # must fail the cross-order comparison.
            rows = copy.deepcopy(cases)
            p = rows[1]['actualPeripherals']
            p['timer5DeadlineWrites'][0]['value'] = p['timer5']['ocr'][0] = deadline+1
            p['watchdogResetInstructions'][0]['deadline'] = deadline+1
            rejects('hardware-order sensitivity', lambda: assert_hardware_order_agreement(rows, img))


def batch_stamp_comparison():
    p=WarmPeripherals.__new__(WarmPeripherals)
    p.channels=[13,4]
    reads=[dict(channel=pin,highCycle=i+1) for i,pin in enumerate([13]*32+[4]*32)]
    p.adc=SimpleNamespace(reads=reads)
    image=SimpleNamespace(symbols={'heaterSampleStamp':0x800202},sizes={'heaterSampleStamp':4},
                          addr=lambda name:0x202)
    state=bytearray(range(16))
    p.c=SimpleNamespace(img=image,get=lambda addr,n:int.from_bytes(state[addr-0x200:addr-0x200+n],'little'))
    tie=dict(timer=3,batchIsrStart=30,firstCycle=33,batchIsrReturn=35,
             sampleStampPublished=68,sampleStampIndex=1,beforeClock=0x12ff)
    p.timer_read_ties=[tie]
    initial=state.copy()
    initial[4:6]=(0x12ff).to_bytes(2,'little')
    expected=hashlib.sha256(initial).hexdigest()
    # Both bytes change on the late read. Only the proven stamp can be
    # normalized; unrelated state must still fail the full-state comparison.
    for selected in (0x12ff,0x1300):
        state[4:6]=selected.to_bytes(2,'little')
        tie['selected']=selected
        assert p.compare_batch_stamp(state.copy())==expected
    state[0]^=1
    assert p.compare_batch_stamp(state.copy())!=expected
    state[4]^=1
    rejects('',lambda:p.compare_batch_stamp(state.copy()))

    # A later real publication to the same channel retires the tied stamp.
    # Require the final replacement witness and compare every final byte.
    reads.extend(dict(channel=pin,highCycle=i+65) for i,pin in enumerate([13]*32+[4]*32))
    state[:]=initial
    replacement=dict(adcHighCycle=128,isrReturn=132,stamp=0x1412)
    tie['sampleStampReplacement']=replacement
    state[4:6]=replacement['stamp'].to_bytes(2,'little')
    raw_digest=hashlib.sha256(state).hexdigest()
    for selected in (0x12ff,0x1300):
        tie['selected']=selected
        assert p.compare_batch_stamp(state.copy())==raw_digest
    state[0]^=1
    assert p.compare_batch_stamp(state.copy())==hashlib.sha256(state).hexdigest()!=raw_digest
    state[0]^=1
    state[4]^=1
    rejects('',lambda:p.compare_batch_stamp(state.copy()))
    state[4]^=1
    replacement['adcHighCycle']=127
    rejects('',lambda:p.compare_batch_stamp(state.copy()))
    replacement['adcHighCycle']=128
    replacement['isrReturn']=128
    rejects('',lambda:p.compare_batch_stamp(state.copy()))
    replacement['isrReturn']=132
    del tie['sampleStampReplacement']
    rejects('',lambda:p.compare_batch_stamp(state.copy()))
    tie['sampleStampReplacement']=replacement
    tie['sampleStampIndex']=0
    rejects('',lambda:p.compare_batch_stamp(state.copy()))
    tie['sampleStampIndex']=1
    assert p.compare_batch_stamp(state.copy())==raw_digest

    # A validated Timer5 guard tie is not an ADC timestamp. Preserve all
    # bytes in this case, and reject a guard without its return witness.
    guard=dict(timer=5,guardIsrReturn=40,beforeClock=992,selected=993)
    p.timer_read_ties=[guard]
    assert p.compare_batch_stamp(state.copy())==hashlib.sha256(state).hexdigest()
    del guard['guardIsrReturn']
    rejects('',lambda:p.compare_batch_stamp(state.copy()))

    # The all-off lease frame guard also leaves every compared byte intact.
    lease=dict(timer=3,zeroDutyLeaseReadPc='0x100',leaseCheckIsrReturn=42)
    p.timer_read_ties=[lease]
    assert p.compare_batch_stamp(state.copy())==hashlib.sha256(state).hexdigest()
    del lease['leaseCheckIsrReturn']
    rejects('',lambda:p.compare_batch_stamp(state.copy()))


def zero_duty_lease_guard_path():
    # Verify the linked off-duty path classifier, including negative shapes.
    import copy
    from peripheral_fixture import linked_zero_duty_lease_guard
    for channels in (2,3):
        start=0x100
        # Match the actual layout: size 100 or 134, RET at +98/+132.
        ret=start+30+34*channels
        owner='(anonymous namespace)::checkHeaterLeases()'
        symbols={owner:start,'heaterLeaseReady':0x800202,'heaterLeaseFailed':0x800203,'requestedDuty':0x800204}
        sizes={owner:ret-start+2,'heaterLeaseReady':1,'heaterLeaseFailed':1,'requestedDuty':channels+2}
        code={}
        def put(pc,size,op,*args):code[pc]=(size,op,tuple(args),'')
        def lds(pc,reg,addr):put(pc,4,'lds',reg,'0x%04X'%addr)
        def branch(pc,target):put(pc,2,'breq','.%+d'%(target-pc-2))
        lds(start,'r24',0x202);put(start+4,2,'and','r24','r24');branch(start+6,ret)
        lds(start+8,'r25',0x203);put(start+12,2,'cpse','r25','r1');put(start+14,2,'rjmp','.+80')
        read_pc=start+16
        lds(read_pc,'r20',0x94);lds(read_pc+4,'r21',0x95)
        for channel in range(channels):
            pc=start+24+34*channel
            lds(pc,'r25',0x204+channel);put(pc+4,2,'and','r25','r25');branch(pc+6,ret if channel+1==channels else pc+34)
        put(ret,2,'ret')
        img=SimpleNamespace(symbols=symbols,sizes=sizes,code=code,addr=lambda name:symbols[name]-0x800000)
        assert linked_zero_duty_lease_guard(img,read_pc)==channels
        assert linked_zero_duty_lease_guard(img,start-2) is None
        rejects('',lambda:linked_zero_duty_lease_guard(img,read_pc+4))
        for pc,wrong in ((start+24,(4,'lds',('r25','0x0205'),'')),
                         (start+30,(2,'breq',('.+0',),'')),
                         (start+28,(2,'and',('r24','r25'),'')),
                         (read_pc+4,(4,'sts',('0x0095','r21'),'')),
                         (ret,(2,'reti',(),''))):
            bad=copy.copy(img);bad.code=dict(code);bad.code[pc]=wrong
            rejects('',lambda:linked_zero_duty_lease_guard(bad,read_pc))



def foreground_ownership():
    # Hardware-access adversarial controls, not emulated firmware functions.
    def fixture():
        p=WarmPeripherals.__new__(WarmPeripherals)
        p.c=SimpleNamespace(mem=bytearray(0x2200),flag=lambda bit:0,cy=0,timer_writes=[])
        p.t0=NormalTimer(8,64);p.t3=NormalTimer(16,256,ocr=(0,0,0))
        p.t5=NormalTimer(16,256,ocr=(12500,0,0));p.adc=WarmAdc()
        p.temp={3:0,5:0};p.current=None;p.foreground=p.foreground_active=True
        p.outputs=[(0x23,4),(0x20,5),(0x2c,2),(0x26,5)]
        p.off_outputs=p.outputs[:-1];p.wdi=(0x20,7)
        p.deadline_writes=[];p.watchdog_resets=[];p.gpio_writes=[]
        p.get=lambda name:1
        return p
    for addr,value in ((0x22,32),(0x25,16),(0x2e,4)):
        p=fixture()
        rejects('heater/part-fan-off',lambda:p.write(addr,value,1))
    p=fixture()
    assert p.write(0x28,32,1) is False # Delegate only the real GPIO store.
    assert p.gpio_writes==[(1,0x28,0,32)]
    for addr in (0x36,0x3a,0x35,0x47,0x48,0x6e,0x6f,0x88,0x89,0x21,0x7a):
        p=fixture()
        rejects('foreground changed another MMIO owner',lambda:p.write(addr,2,1))
    p=fixture()
    rejects('foreground changed unrelated GPIO',lambda:p.write(0x22,128,1))
    p=fixture()
    p.write(0x129,0x12,1)
    assert p.t5.ocr[0]==12500 and p.temp[5]==0x12
    assert p.read(0x128,2,3)==(12500&255) and p.temp[5]==0x12
    p.write(0x128,0x34,4)
    assert p.t5.ocr[0]==0x1234 and p.deadline_writes==[dict(cycle=4,value=0x1234)]
    p.watchdog_reset(5,0x100)
    assert p.watchdog_resets==[dict(cycle=5,pc='0x100',counter=0,deadline=0x1234,flags=0)]
    # A low counter read, unlike an OCR read, overwrites the shared TEMP.
    p=fixture();p.t5=NormalTimer(16,256,counter=0x1234,ocr=(12500,0,0))
    p.write(0x129,0x56,1)
    assert p.read(0x124,2,3)==0x34 and p.temp[5]==0x12
    p.write(0x128,0x78,4)
    assert p.t5.ocr[0]==0x1278
    # Changing OCR after expiry cannot erase the sticky witness.
    p=fixture();p.t5=NormalTimer(16,256,ocr=(0,0,0))
    p.write(0x129,0x12,257);p.write(0x128,0x34,258)
    assert p.t5.flags&2
    rejects('sticky progress expiry',lambda:p.watchdog_reset(259,0x100))
    p=fixture();p.foreground_active=False
    rejects('',lambda:p.write(0x129,0x12,1))
    p=fixture();p.c.flag=lambda bit:1
    rejects('',lambda:p.write(0x129,0x12,1))


def pwm_boot_phases(first_target):
    """Fixed OCR0B before Timer0 runs; no retarget at foreground release.

    Model only the compare hardware. The first flag may coincide with W1C
    or arrive while still masked. CPU response to that flag is a separate
    obligation. timer_oracle steps registers independently of next_flag().
    """
    assert first_target in (64, 159)
    period = 256 * 64
    next_target = first_target + 64
    flags_after_clear = []
    for counter in range(256):
        # Independent register progression at divider phase zero. Shifting
        # the divider moves every register edge by the same 0..63 clocks.
        _, events, _ = timer_oracle(8, 64, 0, counter,
                                    (first_target, next_target), 320)
        for phase in range(64):
            first = events[2][0] - phase
            following = next(t - phase for t in events[4] if t - phase > first)
            timer = NormalTimer(8, 64, phase, counter, (0, first_target))
            assert timer.next_flag(4) == first
            assert following - first == 4096
            assert following - 64 - first == 4032  # first flag to next equality
            flags_after_clear.append(first)
    assert sorted(flags_after_clear) == list(range(1, period + 1))

    # With masks held, first accumulate genuine sticky A/B/overflow flags.
    # Only B is cleared. The next occurrence may fall inside the arm;
    # enabling that bit leaves the freshly pending flag visible.
    timer = NormalTimer(8, 64, ocr=(17, first_target))
    flag = (2 * 256 + first_target + 1) * 64
    timer.advance(flag - 1)
    assert timer.flags == 7 and timer.pending[4] < flag - 1
    old_a, old_overflow = timer.pending[2], timer.pending[1]
    timer.clear(4, flag - 1, 'PWM admission')
    assert timer.pending == {1: old_overflow, 2: old_a}
    timer.advance(flag + 4)
    assert timer.pending == {1: old_overflow, 2: old_a, 4: flag}

    # If the clear coincides with the B event, model both orderings locally.
    # NormalTimer intentionally rejects same-cycle W1C/event collisions.
    # Event survives => a fresh match right now; clear wins => next wrap.
    rejects('coincident same-bit event/clear',
            lambda: timer.clear(4, flag + period, 'W1C collision'))
    coincident = flag + period
    assert timer.events[4][-1] == coincident
    assert timer.next_flag(4) == coincident + period
    assert timer.counter_at(coincident) == (first_target + 1) & 255
    for accepted in (coincident, coincident + period):
        assert timer.counter_at(accepted - 64) == first_target
        assert timer.counter_at(accepted + 4032) == next_target

    return len(flags_after_clear)


def pwm_overflow_spacing():
    # Exact normal-mode register phases. Compare becomes visible one
    # tick after equality. Test the actual 159, 223, 31, 95 sequence
    # and the maximum possible separation over all fixed offsets.
    period = 256 * 64
    def visible(target):
        _, flags, _ = timer_oracle(8, 64, 0, 0, (0, target), 256)
        assert flags[1] == [period]
        flag, = flags[4]
        assert flag == 64 * (target + 1)
        return flag % period
    points = [visible(k) for k in range(256)]
    def separation(seed):
        flags = [points[(seed + 64*i) % 256] for i in range(4)]
        assert all((b-a) % period == 4096 for a,b in zip(flags, flags[1:]+flags[:1]))
        return min(min(flag, period-flag) for flag in flags)
    assert [points[k] for k in (159,223,31,95)] == [10240,14336,2048,6144]
    margins = [separation(k) for k in range(256)]
    assert margins[64] == 64 and margins[159] == max(margins) == 2048
    assert [i for i,v in enumerate(margins) if v == 2048] == [31,95,159,223]


def pwm_stale_boot_counterexample():
    first_target, next_target = 64, 128
    period = 256 * 64
    # Previous boot wrote OCR0B=64 while a masked historical flag was
    # sticky and then enabled it. With this legal register phase the old
    # event triggers an immediate vector. The write of 128 subsequently
    # waits most of a wrap, invalidating a 4096-clock induction from enable.
    timer = NormalTimer(8, 64, counter=200, ocr=(0, 0))
    boot = 10 * period + 7
    timer.write_ocr(1, first_target, boot)
    stale = timer.pending[4]
    assert stale < boot and timer.due(4) == stale
    timer.clear(4, boot + 12, 'first vector ack')
    timer.write_ocr(1, next_target, boot + 82)
    assert timer.next_flag(4) - boot == 11833


if __name__ == '__main__':
    assert pwm_boot_phases(64) == 16384
    boot_phases = pwm_boot_phases(159)
    pwm_overflow_spacing()
    pwm_stale_boot_counterexample()
    timers = timer_phases()
    timer_registers()
    equalities = timer_old_equality_sensitivity()
    masked_start_w1c_convergence()
    phases = adc_phases()
    adc_orders_and_guards()
    timer_read_adapter()
    batch_stamp_comparison()
    zero_duty_lease_guard_path()
    foreground_renewal_order()
    foreground_progress_read_order()
    foreground_ownership()
    print(f'{boot_phases} PWM start phases. Warm peripherals: {timers} timer cases, {equalities} explicit old-equality outcomes, {phases} ADC phases, '
          '4096 TCNT endpoint/latch cases, foreground ownership and W1C/OCR/lock/channel/start-order guards PASS')
