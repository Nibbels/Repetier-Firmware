"""Restricted, polled AVR TWI and single-shot ADS1100 hardware chronology.

No C++ state, firmware milliseconds, sample publication or service callback is
changed here. Actual TWCR writes release every bus phase. Bus delays and ADC
completion are declared inputs, not silicon/analogue response bounds. Reads
which overlap an unknown register/byte ordering reject instead of guessing.
"""

TWBR, TWSR, TWDR, TWCR = 0xb8, 0xb9, 0xbb, 0xbc
SCL_CYCLES = 16 + 2 * 72  # TWBR=72, prescaler 1, declared unstretched clock


class SingleShotAds:
    def __init__(self, *, ready_cycle=2080000, raw=-1234, previous_raw=32767,
                 next_conversion_cycles=2080000):
        assert ready_cycle > 0 and next_conversion_cycles > 0
        assert -32768 <= raw <= 32767 and -32768 <= previous_raw <= 32767
        self.now = 0
        self.raw = previous_raw
        self.result_id = 0
        self.next_raw = raw
        self.duration = next_conversion_cycles
        # Conditional prehistory: a trigger was accepted/completed at zero.
        self.conversions = [dict(id=1, acceptedCycle=0, readyCycle=ready_cycle,
                                 raw=raw, prehistory=True)]
        self.pending = self.conversions[0]
        self.completions = []
        self.writes = []
        self.initial = dict(readyCycle=ready_cycle, raw=raw, previousRaw=previous_raw,
                            nextConversionCycles=next_conversion_cycles,
                            trigger='declared completed warm trigger at cycle zero')

    def advance(self, now):
        assert now >= self.now
        if self.pending is not None and self.pending['readyCycle'] <= now:
            self.raw = self.pending['raw']
            self.result_id = self.pending['id']
            self.completions.append(dict(self.pending))
            self.pending = None
        self.now = now

    def byte(self, index, start, end, discarded_status_data=None):
        """An overlapping conversion requires a stable bit or discarded-data witness."""
        assert 0 <= index < 3 and end > start
        self.advance(start)
        overlaps = [r for r in self.conversions if start <= r['readyCycle'] <= end]
        if overlaps:
            conversion, = overlaps
            # TI ADS1100 SBAS239B, Figure 2: ST/BSY is the first and
            # only changing bit of the third byte. In this unstretched
            # nine-clock model the entire first SCL period bounds sampling.
            first_bit_end = start + SCL_CYCLES
            if (index == 2 and self.pending is conversion and end-start == 9*SCL_CYCLES
                    and first_bit_end < conversion['readyCycle'] < end):
                return dict(index=index, value=0x9c, resultId=self.result_id,
                            busyConversionId=conversion['id'], byteStart=start, byteComplete=end,
                            busyBitCompleteBy=first_bit_end, conversionReadyCycle=conversion['readyCycle'])
            assert index < 2 and discarded_status_data is not None, (
                'ADS completion overlaps received byte', index, start, end)
            witness = discarded_status_data(index, start, end, conversion)
            # The returned byte is an unobserved representative. It carries
            # no conversion identity. The config and result frame stay strict.
            return dict(index=index, value=0, resultId=None, busyConversionId=None,
                        byteStart=start, byteComplete=end, discardedStatusData=witness)
        value = ((self.raw & 65535) >> (8 if index == 0 else 0)) & 255
        if index == 2:
            value = 0x9c if self.pending is not None else 0x1c
        return dict(index=index, value=value, resultId=self.result_id,
                    busyConversionId=self.pending['id'] if self.pending else None,
                    byteStart=start, byteComplete=end)

    def write(self, value, now):
        if value == 0x9c:
            assert not (self.pending is not None and self.pending['readyCycle'] == now), 'ADS trigger/completion coincidence'
            assert not any(row['readyCycle'] == now for row in self.completions), 'ADS trigger/completion coincidence'
        self.advance(now)
        assert value in (0x1c, 0x9c), ('unsupported ADS configuration', value)
        accepted = value == 0x9c and self.pending is None
        self.writes.append(dict(cycle=now, value=value, startsConversion=accepted))
        if accepted:
            self.pending = dict(id=len(self.conversions)+1, acceptedCycle=now,
                                readyCycle=now+self.duration, raw=self.next_raw,
                                prehistory=False)
            self.conversions.append(self.pending)

    def report(self):
        return dict(initialState=self.initial, conversions=self.conversions,
                    completions=self.completions, configurationWrites=self.writes,
                    resultId=self.result_id, heldRaw=self.raw,
                    busyConversionId=self.pending['id'] if self.pending else None)


class WarmTwi:
    """One master, one 0x49 sensor, polling, three-byte reads/one-byte writes.

    TWBR=72, prescaler=1 implies 160 nominal CPU clocks/SCL. A byte occupies
    nine SCL periods. START/STOP delay includes an explicitly hypothetical
    CPU-write-to-bus interval; no general electrical latency bound follows.
    Faults are external injected bus events, never firmware-state edits.
    """
    def __init__(self, *, sensor=None, start_cycles=160, stop_cycles=160,
                 fault=None):
        assert start_cycles > 0 and stop_cycles > 0
        assert fault in (None, 'start-stuck', 'address-nack', 'stop-stuck')
        self.sensor = sensor if sensor is not None else SingleShotAds()
        self.discarded_status_data = None
        self.start_cycles, self.stop_cycles = start_cycles, stop_cycles
        self.byte_cycles = 9 * SCL_CYCLES
        self.fault = fault
        self.now = 0
        self.control, self.status, self.data = 4, 0xf8, 0x9c
        self.phase = 'idle'
        self.pending = self.status_pending = None
        self.transaction = None
        self.transactions, self.events, self.reads, self.writes = [], [], [], []
        self.data_written = False

    def advance(self, now):
        assert now >= self.now, ('TWI time reversed', self.now, now)
        while True:
            due = [row['cycle'] for row in (self.pending, self.status_pending) if row]
            if not due or min(due) > now:
                break
            at = min(due)
            self.sensor.advance(at)
            if self.status_pending and self.status_pending['cycle'] == at:
                row = self.status_pending
                self.status = row['value']
                self.events.append(dict(kind='status', cycle=at, value=self.status))
                self.status_pending = None
                continue
            row = self.pending
            self.pending = None
            assert row['cycle'] == at
            self.events.append(dict(row))
            if row['kind'] == 'stop':
                self.control &= ~0x10  # STOP never sets TWINT.
                self.transaction['stopComplete'] = at
                self.transaction = None
                self.phase = 'idle'
            else:
                if row['kind'] == 'receive':
                    self.data = row['byte']['value']
                    self.transaction['received'].append(row['byte'])
                if row['kind'] == 'transmit':
                    self.sensor.write(row['value'], at)
                    self.transaction['transmitted'].append(dict(cycle=at, value=row['value']))
                self.control |= 0x80
                # DS40002211A 24.5.5: status follows TWINT in next clock.
                self.status_pending = dict(cycle=at+1, value=row['status'])
                self.phase = row['kind']
        self.sensor.advance(now)
        self.now = now

    def _guard(self, addr, start, end):
        assert start <= end
        changes = []
        for row in self.events:
            registers = (TWSR,) if row['kind'] == 'status' else (TWCR, TWDR)
            if addr in registers:
                changes.append(row['cycle'])
        if self.status_pending and addr == TWSR:
            changes.append(self.status_pending['cycle'])
        if self.pending:
            if addr in (TWCR, TWDR):
                changes.append(self.pending['cycle'])
            if addr == TWSR and self.pending['kind'] != 'stop':
                changes.append(self.pending['cycle']+1)
        assert not any(start <= at <= end for at in changes), (
            'TWI event overlaps MMIO access', hex(addr), start, end)

    def read(self, addr, now, end):
        assert addr in (TWBR, TWSR, TWDR, TWCR)
        self.advance(now)
        self._guard(addr, now, end)
        if addr == TWDR:
            assert self.control & 0x80 and self.phase == 'receive', 'TWDR read without received byte'
        value = {TWBR:72, TWSR:self.status, TWDR:self.data, TWCR:self.control}[addr]
        self.reads.append(dict(cycle=now, lastCycle=end, register=hex(addr), value=value))
        return value

    def _schedule(self, kind, now, delay, **fields):
        assert self.pending is None and self.status_pending is None
        self.status = 0xf8
        self.phase = kind+'-moving'
        row = dict(kind=kind, started=now, cycle=now+delay, **fields)
        stuck = ((self.fault == 'start-stuck' and kind == 'start') or
                 (self.fault == 'stop-stuck' and kind == 'stop'))
        if stuck and len(self.transactions) == 1:
            self.transaction['stalled'] = row
        else:
            self.pending = row

    def write(self, addr, value, now):
        assert addr in (TWDR, TWCR), ('unsupported TWI register write', hex(addr))
        assert 0 <= value <= 255
        self.advance(now)
        self._guard(addr, now, now)
        self.writes.append(dict(cycle=now, register=hex(addr), value=value))
        if addr == TWDR:
            assert self.control & 0x80 and self.status_pending is None, 'TWDR write without ready TWINT'
            assert self.phase in ('start', 'address', 'transmit') and not self.data_written
            self.data = value
            self.data_written = True
            return
        assert not value & 0x0b, 'unsupported TWI interrupt/reserved/control mode'
        if not value & 4:
            assert value == 0, 'unsupported disabled TWI control'
            assert not self.control & 0x80 and self.status_pending is None, 'disable with pending TWINT outside model'
            self.pending = self.status_pending = None
            self.control, self.status, self.phase = 0, 0xf8, 'idle'
            if self.transaction:
                self.transaction['cancelledCycle'] = now
                self.transaction = None
            self.data_written = False
            return
        old = self.control
        self.control = (value & 0x74) | (old & 0x80)
        if not value & 0x80:
            # Zero at TWINT preserves the flag and never releases a byte.
            if self.phase.endswith('-moving'):
                assert value & 0x74 == old & 0x74, 'in-flight TWI control change'
            assert value & 0x30 == old & 0x30, 'unsupported START/STOP without TWINT clear'
            return
        assert self.pending is None and self.status_pending is None, 'TWINT clear during active bus phase'
        self.control &= ~0x80
        if value & 0x20:
            assert value == 0xa4 and self.phase == 'idle' and self.transaction is None
            self.transaction = dict(id=len(self.transactions)+1, startWrite=now,
                                    received=[], transmitted=[])
            self.transactions.append(self.transaction)
            self._schedule('start', now, self.start_cycles, status=0x08)
        elif value & 0x10:
            assert value == 0x94 and old & 0x80 and self.transaction is not None
            self.transaction['stopWrite'] = now
            self._schedule('stop', now, self.stop_cycles)
        elif self.phase == 'start':
            assert value == 0x84 and self.data_written and self.data in (0x92, 0x93), 'unsupported TWI address'
            self.transaction['addressByte'] = self.data
            self.data_written = False
            status = 0x40 if self.data & 1 else 0x18
            if self.fault == 'address-nack' and len(self.transactions) == 1:
                status += 8
            self._schedule('address', now, self.byte_cycles, status=status)
        elif self.phase in ('address', 'receive') and self.transaction['addressByte'] == 0x93:
            index = len(self.transaction['received'])
            assert index < 3 and value == (0xc4 if index < 2 else 0x84), 'unsupported read length/ACK sequence'
            assert self.status in (0x40, 0x50), 'unsupported receive after NACK/status'
            byte = self.sensor.byte(index, now, now+self.byte_cycles, self.discarded_status_data)
            self._schedule('receive', now, self.byte_cycles, status=0x50 if value & 0x40 else 0x58, byte=byte)
        elif self.phase == 'address' and self.transaction['addressByte'] == 0x92:
            assert value == 0x84 and self.status == 0x18 and self.data_written
            self.data_written = False
            self._schedule('transmit', now, self.byte_cycles, status=0x28, value=self.data)
        else:
            raise AssertionError(('unsupported TWI continuation', self.phase, value, self.status))

    def report(self, now):
        self.advance(now)
        return dict(transactions=self.transactions, events=self.events,
                    registerReads=self.reads, registerWrites=self.writes,
                    sensor=self.sensor.report(), finalControl=self.control, finalStatus=self.status,
                    finalData=self.data, phase=self.phase, pending=self.pending,
                    statusPending=self.status_pending,
                    timing=dict(twbr=72, prescaler=1, cpuClocksPerScl=160,
                                byteCycles=self.byte_cycles, startCycles=self.start_cycles,
                                stopCycles=self.stop_cycles, statusAfterTwintCycles=1),
                    injectedFault=self.fault, releaseProof=False,
                    scope='Restricted single-master byte chronology; declared START/STOP and conversion times, strict ambiguous accesses; no electrical/silicon bound')
