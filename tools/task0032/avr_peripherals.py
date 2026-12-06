"""Restricted ATmega2560 warm normal timers and single-shot ADC.

DS40002211A §§16.5/16.8, 17.3/17.6/17.9, 18 and 26.4/26.8.
https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf

These are explicit event semantics, not an unrestricted silicon emulator.
No timer clock/counter writes, waveform outputs, ADC startup or auto trigger.
Ambiguous OCR retargets and same-bit event/clear collisions are rejected.
An explicit Timer0A sensitivity may retain or cancel an old interior-plateau
equality after retargeting. Neither choice is asserted as silicon behavior.
"""


class NormalTimer:
    """One free-running counter, direct OCRs and independent sticky flags.

    Compare equality during a counter plateau sets its flag at the next
    timer edge. Overflow is set at the wrap edge itself. Masks belong to
    the dispatcher: changing a mask never changes this hardware state.
    """
    def __init__(self, bits, prescale, phase=0, counter=0, ocr=(0, 0), *, old_equality='reject'):
        assert bits in (8, 16) and prescale > 0 and 0 <= phase < prescale
        assert old_equality in ('reject', 'cancel-old-match', 'retain-old-match')
        assert old_equality == 'reject' or (bits, prescale) == (8, 64)
        self.modulus = 1 << bits
        assert 0 <= counter < self.modulus
        assert all(0 <= v < self.modulus for v in ocr)
        self.prescale, self.phase, self.initial = prescale, phase, counter
        self.ocr = list(ocr)
        self.now = self.ticks = self.flags = 0
        self.pending = {}
        self.events = {1 << i: [] for i in range(len(ocr) + 1)}
        self.coalesced = {bit: 0 for bit in self.events}
        self.clears = []
        self.old_equality = old_equality
        self.old_equality_retargets = []
        self.retained_matches = {}

    def counter_at(self, cycle):
        assert cycle >= 0
        return (self.initial + (cycle + self.phase) // self.prescale) % self.modulus

    @property
    def counter(self):
        return self.counter_at(self.now)

    def advance(self, cycle):
        assert cycle >= self.now, (cycle, self.now)
        end = (cycle + self.phase) // self.prescale
        while self.ticks < end:
            old = (self.initial + self.ticks) % self.modulus
            self.ticks += 1
            stamp = self.ticks * self.prescale - self.phase
            bits = int(old == self.modulus - 1)
            for i, value in enumerate(self.ocr):
                if old == value:
                    bits |= 2 << i
            # A retained old equality is a separate possible physical match,
            # never an invented ISR. Its sticky flag follows normal masks,
            # W1C and vector acknowledgement after this edge is reached.
            if self.retained_matches:
                bits |= self.retained_matches.pop(stamp, 0)
            for bit, occurrences in self.events.items():
                if bits & bit:
                    occurrences.append(stamp)
                    if self.flags & bit:
                        self.coalesced[bit] += 1
                    else:
                        self.pending[bit] = stamp
                        self.flags |= bit
        self.now = cycle

    def next_flag(self, bit):
        """Next physical occurrence strictly after the advanced time."""
        assert bit in self.events
        old = self.counter
        target = self.modulus - 1 if bit == 1 else self.ocr[bit.bit_length() - 2]
        distance = (target - old) % self.modulus + 1
        future = (self.ticks + distance) * self.prescale - self.phase
        if self.retained_matches:
            return min([future] + [stamp for stamp, bits in self.retained_matches.items() if bits & bit])
        return future

    def due(self, bit):
        return self.pending[bit] if self.flags & bit else self.next_flag(bit)

    def write_ocr(self, index, value, cycle):
        self.advance(cycle)
        assert 0 <= value < self.modulus
        old = self.ocr[index]
        adjacent = {self.counter, self.counter_at(max(0, cycle - 1))}
        # Within this domain, edge-first/write-first and continuously
        # remembered/edge-sampled equality have identical future flags.
        if old != value and adjacent.intersection((old, value)):
            # Only the old Timer0A value may equal an interior plateau.
            # New equality, timer edges, other channels/timers and offsets
            # below two ticks retain the original strict rejection.
            supported = (self.old_equality != 'reject' and index == 0 and cycle > 0
                         and (cycle + self.phase) % self.prescale != 0
                         and adjacent == {old} and old == self.counter
                         and 2 <= (value-old) % self.modulus <= 255)
            assert supported, (
                'OCR equality-plateau retarget outside model', cycle, old, value, adjacent)
            flag = (self.ticks + 1) * self.prescale - self.phase
            assert flag > cycle
            self.old_equality_retargets.append(dict(cycle=cycle, oldOcr=old,
                newOcr=value, counter=self.counter, possibleOldFlagCycle=flag,
                outcome=self.old_equality))
            if self.old_equality == 'retain-old-match':
                self.retained_matches[flag] = self.retained_matches.get(flag, 0) | 2
        self.ocr[index] = value

    def clear(self, mask, cycle, reason, *, masked_start_order='reject'):
        self.advance(cycle)
        assert not mask & ~sum(self.events)
        assert masked_start_order in ('reject', 'clear-wins', 'event-wins')
        if masked_start_order != 'reject':
            # Only the natural Timer0A match at the first masked-start W1C.
            # The linked adapter must establish nonobservation and convergence
            # before using this local ordering alternative.
            assert (self.modulus, self.prescale, mask, reason) == (256, 64, 2, 'W1C')
            assert cycle > 0 and self.events[2] and self.events[2][-1] == cycle
            assert self.ocr[0] == self.counter_at(cycle - 1)
            assert self.counter == (self.ocr[0] + 1) & 255
        for bit, occurrences in self.events.items():
            if mask & bit:
                tied = bool(occurrences and occurrences[-1] == cycle)
                assert not tied or masked_start_order != 'reject', (
                    'coincident same-bit event/clear outside model', cycle, bit, reason)
                if tied and masked_start_order == 'event-wins':
                    # A clear before the edge removes any older sticky flag;
                    # the newly set flag has this occurrence as its origin.
                    assert bit == 2 and self.flags & bit
                    previous = self.pending[bit]
                    if previous < cycle:
                        self.clears.append(dict(bit=bit, firstPending=previous,
                                                cycle=cycle, reason=reason))
                        assert self.coalesced[bit] > 0
                        self.coalesced[bit] -= 1
                    self.pending[bit] = cycle
                    continue
                if self.flags & bit:
                    self.clears.append(dict(bit=bit, firstPending=self.pending.pop(bit),
                                            cycle=cycle, reason=reason))
                self.flags &= ~bit

    def report(self):
        result = dict(counter=self.counter, ocr=self.ocr[:], flags=self.flags,
                    pending=dict(self.pending),
                    occurrences={str(k): len(v) for k, v in self.events.items()},
                    coalesced={str(k): v for k, v in self.coalesced.items()},
                    clears=self.clears[:])
        if self.old_equality != 'reject':
            result.update(oldEqualityMode=self.old_equality,
                          oldEqualityRetargets=self.old_equality_retargets[:],
                          retainedOldMatches=dict(self.retained_matches))
        return result


class WarmAdc:
    """ADEN=/128, single conversion, after the discarded first result.

    A start write requests the following ADC edge; conversion then takes
    13 complete ADC periods. Timer and ADC prescalers are independent.
    ADCL locks result replacement until ADCH, including across completion.
    """
    def __init__(self, phase=0, inputs=None, start_tie='reject'):
        assert 0 <= phase < 128
        assert start_tie in ('reject', 'write-before-edge', 'edge-before-write')
        self.start_tie = start_tie
        self.start_ties = []
        self.phase = phase
        self.inputs = dict(inputs or {13: 512, 14: 512, 15: 512, 12: 512})
        assert all(0 <= v <= 1023 for v in self.inputs.values())
        self.now = 0
        self.control = 0xc7
        self.mux, self.mux5 = 0x45, 8
        # An explicitly seeded pending warm conversion, not a startup write
        # or a claim about a software-start/ADC-edge coincidence at time zero.
        self.start = 128 - phase
        self.completion = self.channel = self.result_channel = None
        self.result = 0
        self.locked = False
        self.starts, self.completions, self.reads = [], [], []
        self.lost_locked = 0

    @property
    def next_event(self):
        return self.start if self.start is not None else self.completion

    def advance(self, cycle):
        assert cycle >= self.now
        if self.start is not None and self.start <= cycle:
            stamp = self.start
            self.channel = (self.mux & 7) | (8 if self.mux5 & 8 else 0)
            assert self.channel in self.inputs
            self.starts.append(dict(cycle=stamp, channel=self.channel))
            self.start = None
            self.completion = stamp + 13 * 128
        if self.completion is not None and self.completion <= cycle:
            stamp = self.completion
            value = self.inputs[self.channel]
            if self.locked:
                self.lost_locked += 1
            else:
                self.result = value
                self.result_channel = self.channel
            self.completions.append(dict(cycle=stamp, channel=self.channel,
                                         value=value, resultLocked=self.locked))
            self.control = (self.control & ~0x40) | 0x10
            self.completion = None
        self.now = cycle

    def stable_read(self, address, cycle, end):
        """Reject a possible value change over the pinned LDS read interval.

        This lookahead is side-effect free: it never advances hardware or
        consumes an event beyond the actual interpreter access time.
        """
        self.advance(cycle)
        if address in (0x78, 0x79, 0x7a):
            last=self.completions[-1]['cycle'] if self.completions else None
            assert last != cycle, ('ADC completion at read boundary', address, cycle)
            assert self.completion is None or not cycle <= self.completion <= end, (
                'ADC transition inside read interval', address, cycle, end)

    def read(self, address, cycle, end):
        self.stable_read(address, cycle, end)
        if address == 0x7a:
            return self.control
        if address == 0x7b:
            return self.mux5
        if address == 0x7c:
            return self.mux
        if address == 0x78:
            assert not self.locked
            self.locked = True
            self.reads.append(dict(lowCycle=cycle, value=self.result,
                                   channel=self.result_channel, highCycle=None))
            return self.result & 255
        assert address == 0x79 and self.locked
        self.locked = False
        self.reads[-1]['highCycle'] = cycle
        return self.result >> 8

    def write_control(self, value, cycle):
        self.advance(cycle)
        assert value & 0xaf == 0x87, ('ADC configuration outside warm model', value)
        if value & 0x40:
            assert not self.completions or self.completions[-1]['cycle'] != cycle, (
                'coincident ADC completion/start outside model', cycle)
        if value & 0x10:
            assert not self.completions or self.completions[-1]['cycle'] != cycle, (
                'coincident ADC completion/ADIF clear outside model', cycle)
            self.control &= ~0x10
        # A zero ADSC write does not cancel an in-progress conversion.
        if value & 0x40 and not self.control & 0x40:
            self.start = ((cycle + self.phase) // 128 + 1) * 128 - self.phase
            if not (cycle + self.phase) % 128:
                assert self.start_tie != 'reject', ('ADC start at clock edge outside model', cycle)
                if self.start_tie == 'write-before-edge':
                    self.start = cycle
                self.start_ties.append(dict(writeCycle=cycle, startCycle=self.start))
            self.control |= 0x40

    def write(self, address, value, cycle):
        self.advance(cycle)
        if address == 0x7a:
            self.write_control(value, cycle)
        else:
            assert address in (0x7b, 0x7c)
            assert not self.control & 0x40, 'MUX change during conversion outside warm model'
            if address == 0x7b:
                assert not value & ~8
                self.mux5 = value
            else:
                assert value & 0xf8 == 0x40
                self.mux = value

    def report(self):
        return dict(prescalerPhase=self.phase, startTieOrder=self.start_tie,
                    startClockCoincidences=self.start_ties[:], starts=self.starts[:],
                    completions=self.completions[:], resultReads=self.reads[:],
                    lostResultsWhileLocked=self.lost_locked,
                    control=self.control, resultLocked=self.locked,
                    nextEvent=self.next_event)
