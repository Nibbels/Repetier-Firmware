"""Restricted, polled AVR TWI and single-shot ADS1100 hardware chronology.

No C++ state, firmware milliseconds, sample publication or service callback is
changed here. Actual TWCR writes release every bus phase. Bus delays and ADC
completion are declared inputs, not silicon/analogue response bounds. Reads
which overlap an unknown register/byte ordering reject instead of guessing.
"""

TWBR, TWSR, TWDR, TWCR = 0xb8, 0xb9, 0xbb, 0xbc
SCL_CYCLES = 16 + 2 * 72  # TWBR=72, prescaler 1, declared unstretched clock


class AdsStatusOverlap(AssertionError):
    """Only a pending conversion strictly inside the first status bit."""
    def __init__(self, key):
        super().__init__('ADS completion overlaps received byte', 2, key[1], key[2])
        self.key=key


class SingleShotAds:
    def __init__(self, *, ready_cycle=2080000, raw=-1234, previous_raw=32767,
                 next_conversion_cycles=2080000, status_order=None):
        self.status_order=status_order
        self.status_seen=False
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
            if (index == 2 and self.pending is conversion and end-start == 9*SCL_CYCLES
                    and start < conversion['readyCycle'] < first_bit_end):
                key=(conversion['id'],start,end,conversion['readyCycle'])
                if self.status_order is None:
                    raise AdsStatusOverlap(key)
                planned,order=self.status_order
                assert not self.status_seen and planned==key and order in ('busy','ready')
                self.status_seen=True
                # Only ST/BSY differs. Never advance the converter early or
                # retroactively replace the two already received data bytes.
                busy=order=='busy'
                return dict(index=index,value=0x9c if busy else 0x1c,
                            resultId=self.result_id if busy else conversion['id'],
                            busyConversionId=conversion['id'] if busy else None,
                            byteStart=start,byteComplete=end,statusSample=order,
                            conversionReadyCycle=conversion['readyCycle'])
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
        assert (self.status_order is not None)==self.status_seen, 'unobserved ADS status order'
        return dict(initialState=self.initial, conversions=self.conversions,
                    completions=self.completions, configurationWrites=self.writes,
                    resultId=self.result_id, heldRaw=self.raw,
                    busyConversionId=self.pending['id'] if self.pending else None)


class PageEeprom:
    """Optional AT24C256C model for the supported explicit-pointer protocol.

    The initial contents and programming duration are scenario inputs. A
    completed write STOP begins programming; only completion changes the
    persistent bytes. An acknowledged write is not evidence of verified
    data. Write protect is a deliberately declared no-program scenario.
    Reject out-of-page writes and ambiguous readiness sampling rather than
    silently model a wrap or a torn program as a successful profile save.
    """
    size = 32768
    page_size = 64
    addresses = (0xa0, 0xa1)

    def __init__(self, initial, *, write_cycles=80000, write_protected=False):
        assert len(initial) == self.size and write_cycles > 0
        self.memory = bytearray(initial)
        self.write_cycles = write_cycles
        self.write_protected = bool(write_protected)
        self.pointer = None  # The firmware sets the word address before reads.
        self.now = 0
        self.pending = None
        self.programs = []

    def advance(self, now):
        assert now >= self.now
        if self.pending and self.pending['readyCycle'] <= now:
            row = self.pending
            address, data = row['address'], row['data']
            self.memory[address:address+len(data)] = bytes(data)
            row['committedCycle'] = row['readyCycle']
            self.pending = None
        self.now = now

    def address_status(self, read, start, end):
        self.advance(start)
        assert end-start == 9*SCL_CYCLES
        # If readiness changes while the address is on the bus, the
        # device's recognition/ACK is not established by this model. Reject
        # the ambiguous interval; do not assume that a late ACK is valid.
        if self.pending:
            ready = self.pending['readyCycle']
            assert ready > end, 'EEPROM readiness overlaps address'
            return 0x48 if read else 0x20
        return 0x40 if read else 0x18

    def stop(self, transaction, now):
        self.advance(now)
        if not transaction['addressAccepted']:
            return
        assert self.pending is None
        if transaction['addressByte'] & 1:
            assert 0 < len(transaction['received']) <= self.page_size
            assert not transaction['transmitted']
            return
        data = [row['value'] for row in transaction['transmitted']]
        if not data:
            return  # ACK poll: never changes pointer or memory.
        assert 2 <= len(data) <= self.page_size+2, 'unsupported EEPROM write length'
        address = (data[0] << 8) | data[1]
        assert address < self.size, 'EEPROM pointer outside capacity'
        if len(data) == 2:
            self.pointer = address
            return
        payload = data[2:]
        assert address % self.page_size + len(payload) <= self.page_size, 'EEPROM page crossing'
        # This firmware always rewrites the pointer before reading; do not
        # assume a specific current-address result after page programming.
        self.pointer = None
        row = dict(address=address, data=payload, stopCycle=now,
                   writeProtected=self.write_protected)
        self.programs.append(row)
        if not self.write_protected:
            row['readyCycle'] = now+self.write_cycles
            self.pending = row

    def byte(self, start, end):
        self.advance(start)
        assert self.pending is None and self.pointer is not None, 'EEPROM read without ready explicit pointer'
        return dict(address=self.pointer, value=self.memory[self.pointer],
                    byteStart=start, byteComplete=end)

    def receive_complete(self, byte):
        assert self.pointer == byte['address'] and self.memory[self.pointer] == byte['value']
        self.pointer = (self.pointer+1) % self.size

    def report(self):
        import hashlib
        return dict(programs=self.programs, pending=self.pending, pointer=self.pointer,
                    finalImageSha256=hashlib.sha256(self.memory).hexdigest(),
                    writeCycles=self.write_cycles, writeProtected=self.write_protected)


class WarmTwi:
    """One polled master, one 0x49 sensor, optional 0x50 page EEPROM.

    TWBR=72, prescaler=1 implies 160 nominal CPU clocks/SCL. A byte occupies
    nine SCL periods. START/STOP delay includes an explicitly hypothetical
    CPU-write-to-bus interval; no general electrical latency bound follows.
    Faults are external injected bus events, never firmware-state edits.
    """
    def __init__(self, *, sensor=None, start_cycles=160, stop_cycles=160,
                 fault=None, eeprom=None, control_read_order='reject'):
        assert start_cycles > 0 and stop_cycles > 0
        assert fault in (None, 'start-stuck', 'address-nack', 'stop-stuck')
        self.sensor = sensor if sensor is not None else SingleShotAds()
        assert eeprom is None or isinstance(eeprom, PageEeprom)
        assert control_read_order in ('reject','early','late')
        assert control_read_order=='reject' or eeprom is not None
        self.control_read_order=control_read_order
        self.control_read_ties=[]
        self.eeprom = eeprom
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
            if self.eeprom is not None:
                self.eeprom.advance(at)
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
                if self._eeprom_transaction():
                    self.eeprom.stop(self.transaction, at)
                self.transaction = None
                self.phase = 'idle'
            else:
                if row['kind'] == 'receive':
                    self.data = row['byte']['value']
                    self.transaction['received'].append(row['byte'])
                    if self._eeprom_transaction():
                        self.eeprom.receive_complete(row['byte'])
                if row['kind'] == 'transmit':
                    if not self._eeprom_transaction():
                        self.sensor.write(row['value'], at)
                    self.transaction['transmitted'].append(dict(cycle=at, value=row['value']))
                self.control |= 0x80
                # DS40002211A 24.5.5: status follows TWINT in next clock.
                self.status_pending = dict(cycle=at+1, value=row['status'])
                self.phase = row['kind']
        self.sensor.advance(now)
        if self.eeprom is not None:
            self.eeprom.advance(now)
        self.now = now

    def _eeprom_transaction(self):
        return (self.eeprom is not None and self.transaction is not None
                and self.transaction.get('addressByte') in self.eeprom.addresses)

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

    def _control_tie(self, now, end):
        # Only a single event changing TWINT or TWSTO may intersect this
        # two-clock LDS. At entry the bus has already advanced through
        # now. Infer the other endpoint without advancing the live bus.
        assert end==now+1
        hits=[r for r in self.events if r['kind']!='status' and now<=r['cycle']<=end]
        if self.pending and now<=self.pending['cycle']<=end:hits.append(self.pending)
        if not hits:return None
        event,=hits
        bit=0x10 if event['kind']=='stop' else 0x80
        if event['cycle']<=now:
            after=self.control;before=after^bit
        else:
            before=self.control;after=before^bit
        assert (bool(before&bit),bool(after&bit))==((True,False) if bit==0x10 else (False,True))
        selected=before if self.control_read_order=='early' else after
        row=dict(firstCycle=now,lastCycle=end,eventCycle=event['cycle'],event=event['kind'],
                 before=before,after=after,selected=selected,order=self.control_read_order)
        self.control_read_ties.append(row)
        return selected

    def read(self, addr, now, end, *, allow_control_tie=False):
        assert addr in (TWBR, TWSR, TWDR, TWCR)
        self.advance(now)
        selected=None
        if allow_control_tie:
            assert self.eeprom is not None and addr==TWCR and self.control_read_order!='reject'
            selected=self._control_tie(now,end)
        if selected is None:self._guard(addr, now, end)
        if addr == TWDR:
            assert self.control & 0x80 and self.phase == 'receive', 'TWDR read without received byte'
        value = {TWBR:72, TWSR:self.status, TWDR:self.data, TWCR:self.control}[addr] if selected is None else selected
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
            if self._eeprom_transaction() and not self.transaction['addressByte'] & 1:
                accepted = len(self.transaction['transmitted'])
                # No invented durable outcome for cancellation once a
                # page data byte could have reached the device.
                assert accepted < 3 and not (accepted >= 2 and self.pending
                    and self.pending['kind'] == 'transmit'), 'EEPROM cancellation after page data'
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
            if self._eeprom_transaction() and self.transaction['addressAccepted'] and self.transaction['addressByte'] & 1:
                assert self.status == 0x58, 'EEPROM read STOP without final NACK'
            self.transaction['stopWrite'] = now
            self._schedule('stop', now, self.stop_cycles)
        elif self.phase == 'start':
            addresses = (0x92, 0x93) + (self.eeprom.addresses if self.eeprom is not None else ())
            assert value == 0x84 and self.data_written and self.data in addresses, 'unsupported TWI address'
            self.transaction['addressByte'] = self.data
            self.data_written = False
            status = (self.eeprom.address_status(self.data & 1, now, now+self.byte_cycles)
                      if self._eeprom_transaction() else (0x40 if self.data & 1 else 0x18))
            if self.fault == 'address-nack' and len(self.transactions) == 1:
                status = 0x48 if self.data & 1 else 0x20
            if self._eeprom_transaction():
                self.transaction['addressStart'] = now
                self.transaction['addressAccepted'] = status in (0x18, 0x40)
            self._schedule('address', now, self.byte_cycles, status=status)
        elif self._eeprom_transaction() and self.transaction['addressByte'] & 1 and self.phase in ('address', 'receive'):
            index = len(self.transaction['received'])
            assert self.status in (0x40, 0x50), 'EEPROM receive after NACK/status'
            assert index < 64 and value in (0xc4, 0x84) and (index < 63 or value == 0x84), 'EEPROM read length/ACK sequence'
            byte = self.eeprom.byte(now, now+self.byte_cycles)
            self._schedule('receive', now, self.byte_cycles, status=0x50 if value & 0x40 else 0x58, byte=byte)
        elif self._eeprom_transaction() and not self.transaction['addressByte'] & 1 and self.phase in ('address', 'transmit'):
            expected = 0x18 if self.phase == 'address' else 0x28
            assert value == 0x84 and self.status == expected and self.data_written, 'EEPROM transmit after NACK/status'
            assert len(self.transaction['transmitted']) < 66, 'EEPROM write length'
            self.data_written = False
            self._schedule('transmit', now, self.byte_cycles, status=0x28, value=self.data)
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
        result = dict(transactions=self.transactions, events=self.events,
                    registerReads=self.reads, registerWrites=self.writes,
                    sensor=self.sensor.report(), finalControl=self.control, finalStatus=self.status,
                    finalData=self.data, phase=self.phase, pending=self.pending,
                    statusPending=self.status_pending,
                    timing=dict(twbr=72, prescaler=1, cpuClocksPerScl=160,
                                byteCycles=self.byte_cycles, startCycles=self.start_cycles,
                                stopCycles=self.stop_cycles, statusAfterTwintCycles=1),
                    injectedFault=self.fault, releaseProof=False,
                    scope='Restricted single-master byte chronology; declared START/STOP and conversion times, strict ambiguous accesses; no electrical/silicon bound')
        if self.eeprom is not None:
            result['eeprom'] = self.eeprom.report()
        if self.control_read_order!='reject':
            result['controlReadOrder']=self.control_read_order
            result['controlReadTies']=self.control_read_ties
        return result
