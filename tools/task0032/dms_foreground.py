"""Passive witnesses for DMS executed by the existing linked main/IRQ CPU.

No service calls, firmware writes, clock increments or bus events originate
here. Entry/return arguments and completed stores connect independent TWI
bytes to the actual publication and subsequent pressure-feature consumer.
"""
import printline_layout as pl
import struct


def required_layout():
    return {
        'StrainGauge::Sample':(12,{'startedAtMs':0,'readAtMs':4,'sequence':8,'rawDigits':10}),
        'PressureProtection':(26,{'pauseLimits_':0,'stopLimits_':4,'pauseWindow_':8,'stopWindow_':17}),
        'PressureProtection::Window':(9,{'sampledAt':0,'sum':4,'count':8}),
        'DigitCompensation':(24,{'profile_':0,'forceSum_':6,'filteredDigits_':10,'sampleCount_':12,
            'digitZEnabled_':13,'extrusionFactor_':14,'feedrateFactor_':18,'intervalScale_':22}),
        # Reviewed AVR byte layout of the installed fresh owner. The linked
        # verifier must authenticate every offset against the candidate DWARF;
        # the retired cached-sample timestamp is no longer an object member.
        'SenseOffsetControl':(26,{'thresholdDigits_':0,'maxMicrometers_':2,'storedDigits_':4,
            'observation_':6,'evidence_':7,'positiveSteps_':8,'inLearningRange_':9,'zStage_':10,
            'expectedOffset_':11,'settledAt_':15,'sum_':19,'previousAverage_':23,'count_':25})}


def discarded_data_path(c, pc, gauge, index):
    """Exact linked path from TWDR load through the first unconditional kill."""
    code = c.img.code
    size, op, args, _ = code[pc]
    assert op == 'lds' and int(args[1], 0) == 0xbb
    data = args[0]
    pc += size
    if data == 'r25':
        # Original inline-buffer driver, kept for archived linked evidence.
        sequence = (('add', ('r26', 'r30')), ('mov', ('r27', 'r31')),
                    ('adc', ('r27', 'r1')), ('adiw', ('r26', '0x04')),
                    ('st', ('X', data)), ('rjmp', None), ('ldi', (data, '0x00')))
    else:
        assert data == 'r24'
        # Borrowed buffer is independently resolved, never an address
        # derived from the discarded byte. Z retains the actual DMS owner.
        assert c.img.sizes['TwiTransfer::activeBuffer_'] == 2
        assert c.symget('TwiTransfer::active_', 2) == gauge
        base = c.symget('TwiTransfer::activeBuffer_', 2)
        assert base == gauge + 4
        r = c.r
        assert r[30] + 256*r[31] == gauge and r[1] == 0
        assert c.mem[gauge+8] == 3 and c.mem[gauge+9] == index+1
        after_add = pc + code[pc][0]
        if code[pc][1] == 'lds':
            # Inlined borrowed-buffer service may load the base *after*
            # TWDR. Authenticate both absolute SRAM operands, then the
            # data-independent index/add/store and unconditional register kill.
            addr = c.img.addr('TwiTransfer::activeBuffer_')
            assert r[26] == index
            loads = []
            scan = pc
            for reg, address in (('r18', addr), ('r19', addr+1)):
                width, opcode, operands, _ = code[scan]
                assert width == 4 and opcode == 'lds'
                assert operands[0] == reg and int(operands[1], 0) == address
                loads.append((opcode, operands))
                scan += width
            tail = (('add', ('r26', 'r18')), ('mov', ('r27', 'r19')),
                    ('adc', ('r27', 'r1')), ('st', ('X', data)))
            for opcode, operands in tail:
                assert code[scan][:3] == (2, opcode, operands)
                scan += 2
            # ACK advances the receive policy; NACK prepares Stopping.
            kill = code[scan][:3]
            assert kill in ((2, 'ldd', (data, 'Z+9')),
                            (2, 'ldi', (data, '0x02')))
            sequence = (*loads, *tail, kill[1:])
        elif code[after_add][1:3] == ('adc', ('r27', 'r19')):
            # ACK: X is the borrowed base, r19:r18 the zero-extended index.
            assert r[26] + 256*r[27] == base and r[18] == index and r[19] == 0
            sequence = (('add', ('r26', 'r18')), ('adc', ('r27', 'r19')),
                        ('st', ('X', data)), ('ldd', (data, 'Z+9')))
        else:
            # NACK: r19:r18 is the base, r26 the index. Length kills r24.
            assert r[18] + 256*r[19] == base and r[26] == index
            sequence = (('add', ('r26', 'r18')), ('mov', ('r27', 'r19')),
                        ('adc', ('r27', 'r1')), ('st', ('X', data)),
                        ('ldd', ('r25', 'Z+9')), ('ldd', (data, 'Z+8')))
    path = []
    store = None
    for expected_op, expected_args in sequence:
        size, op, args, comment = code[pc]
        assert op == expected_op and (expected_args is None or args == expected_args)
        path.append(pc)
        if op == 'st':
            assert store is None
            store = pc
        pc = int(comment.split()[0], 16) if op == 'rjmp' else pc + size
    assert store is not None
    return data, path, store


class DmsForeground:
    EXTRA_CALLS=('TwiTransfer::service(', 'StrainGauge::latest(',
                 'updateDigitCompensation(', 'servicePrintFeatures(')

    def __init__(self, foreground):
        self.fg=foreground;self.c=foreground.c;self.clock=foreground.clock
        self.twi=foreground.peripherals.twi
        assert self.twi is not None
        self.gauge=self.c.img.addr('Printer::strainGauge')
        self.pressure=self.c.img.addr('Printer::pressureProtection')
        self.digit=self.c.img.addr('Printer::digitCompensation')
        self.sense=self.c.img.addr('Printer::senseOffsetControl')
        self.queue=self.c.img.addr('PrintLine::queue')+pl.QUEUE_METADATA
        self.kinds={self.c.img.find(token):kind for token,kind in (
            ('Commands::serviceStrainGauge()', 'gauge'),('TwiTransfer::service(', 'transfer'),
            ('StrainGauge::latest(', 'latest'),('updateDigitCompensation(', 'digit'),
            ('servicePrintFeatures(', 'feature'))}
        assert set(self.kinds)<=set(foreground.calls)
        img=self.c.img
        owner='Commands::serviceStrainGauge()'
        start=img.symbols[owner]
        # This owner samples the clock itself. Observe the actual returned
        # unsigned long, including any preemption inside or after millis().
        self.gauge_clock_return,=(pc+size for pc,(size,op,args,_) in img.code.items()
            if start<=pc<start+img.sizes[owner] and op=='call' and int(args[0],0)==img.symbols['millis'])
        self.frames=[];self.publications=[];self.faults=[];self.resets=[]
        self.external_frames=[]
        self.external_services=[]
        self.external_resets=[]
        self.delayed_progress=[]
        self.latest=[];self.digit_calls=[];self.feature_calls=[]
        self.window_stores=[]
        self.discarded_bytes=[]
        self.discarded_guard_checks=[]
        self.twi.discarded_status_data = self.discarded_status_byte
        assert self.c.get(self.gauge+135,2,signed=True)==0
        assert self.c.get(self.gauge+133,2)==125
        self.initial_pressure=self.pressure_state()

    def discarded_status_byte(self, index, start, end, conversion):
        """Prove that all 256 possible values die before their first use."""
        c = self.c
        frame = self.frames[-1]
        assert index in (0, 1) and self.gauge_state()['phase'] == frame['phase'] == 4, (
            'only status-frame data may be discarded', index, frame['id'])
        assert frame['id'] == self.twi.transaction['id'] and self.twi.transaction['addressByte'] == 0x93, (
            'status read transaction mismatch', frame['id'], self.twi.transaction)
        assert all('overwritten' in row for row in self.discarded_bytes)
        slot = self.gauge + 4 + index
        assert 0x200 <= slot < c.sp
        witness = dict(statusFrame=frame['id'], conversion=conversion['id'],
                       readyCycle=conversion['readyCycle'], byteStart=start, byteComplete=end,
                       bufferAddress=hex(slot), possibleValues=256)
        self.discarded_bytes.append(witness)
        original_read, original_write, original_boundary = c.read, c.write, c.boundary
        next_pcs = []

        def boundary(pc):
            if not next_pcs:
                # This boundary precedes IRQ selection and follows execution
                # of the authenticated, data-independent register overwrite.
                assert pc==witness.pop('_overwriteNextPc')
                assert c.r[int(witness['dataRegister'][1:])]==witness.pop('_overwriteValue')
                witness['registerOverwriteCompleted']=self.clock.now()
                c.boundary=original_boundary
                original_boundary(pc)
                return
            original_boundary(pc)
            # Any preemption or unexpected instruction before the discarded
            # data register is unconditionally overwritten requires a fresh proof.
            assert self.clock.vector is None and self.clock.instruction_pc == next_pcs.pop(0)
            if not next_pcs:
                assert 'stored' in witness
                width,op,args,_=c.img.code[pc]
                if op=='ldi':value=int(args[1],0)
                else:
                    assert op=='ldd' and args[1] in ('Z+8','Z+9')
                    value=c.mem[c.r[30]+256*c.r[31]+int(args[1][2:])]
                witness.update(_overwriteNextPc=pc+width,_overwriteValue=value)

        def read(addr):
            assert addr != slot or 'stored' not in witness, 'discarded status data was read'
            value = original_read(addr)
            if addr == 0xbb:
                byte = self.twi.transaction['received'][-1]
                if byte.get('discardedStatusData') is not witness:
                    assert 'loaded' in witness
                    return value
                assert 'loaded' not in witness and value == byte['value']
                assert self.clock.vector is None
                data, path, store = discarded_data_path(c, self.clock.instruction_pc, self.gauge, index)
                witness.update(loaded=self.clock.now(), dataRegister=data,
                               storeInstruction=hex(store), overwriteInstruction=hex(path[-1]))
                next_pcs.extend(path)
                c.boundary = boundary
            return value

        def write(addr, value):
            if addr == slot:
                assert self.clock.vector is None
                assert self.clock.instruction[1:3] == ('st', ('X', witness['dataRegister']))
                if 'stored' not in witness:
                    assert next_pcs and 'loaded' in witness and value == 0
                    assert self.clock.instruction_pc == int(witness['storeInstruction'], 16)
                    witness['stored'] = self.clock.now()
                else:
                    result = self.twi.transaction['received'][-1]
                    assert self.gauge_state()['phase'] == self.frames[-1]['phase'] == 5
                    assert result['index'] == index and result['value'] == value
                    assert result['resultId'] == conversion['id'] and 'discardedStatusData' not in result
                    assert not next_pcs
                    witness.update(overwritten=self.clock.now(), resultFrame=self.frames[-1]['id'])
                    c.read, c.write = original_read, original_write
            return original_write(addr, value)

        c.read, c.write = read, write
        self.discarded_guard_checks.append((witness,lambda:c.read is read and c.write is write))
        return witness

    def registers(self, low, size=4, signed=False):
        return int.from_bytes(bytes(self.c.r[low:low+size]),'little',signed=signed)

    def observe_gauge_time(self):
        data=self.current('gauge')
        assert 'nowMs' not in data
        data['nowMs']=self.registers(22)
        assert data['nowMs']<=self.fg.peripherals.get('elapsedMs',4)<self.fg.scope_ms

    def gauge_state(self):
        c=self.c;a=self.gauge
        return dict(phase=c.mem[a+140],awaiting=bool(c.mem[a+141]),
            nextAt=c.get(a+119,4),startedAt=c.get(a+123,4),busyUntil=c.get(a+127,4),
            sequence=c.get(a+131,2),historyNext=c.mem[a+137],historySize=c.mem[a+138],
            availability=c.mem[a+139])

    def transfer_state(self):
        c=self.c;a=self.gauge
        return dict(lastEventAt=c.get(a,4),bytes=list(c.mem[a+4:a+7]),
            addressByte=c.mem[a+7],length=c.mem[a+8],position=c.mem[a+9],state=c.mem[a+10],
            active=c.symget('TwiTransfer::active_',2))

    def sample(self, address):
        c=self.c
        return dict(startedAtMs=c.get(address,4),readAtMs=c.get(address+4,4),
            sequence=c.get(address+8,2),rawDigits=c.get(address+10,2,signed=True))

    def pressure_state(self):
        c=self.c;a=self.pressure
        return {name:dict(sampledAt=c.get(a+off,4),sum=c.get(a+off+4,4,signed=True),count=c.mem[a+off+8])
                for name,off in (('pause',8),('stop',17))}

    def sense_state(self):
        c=self.c;a=self.sense
        return dict(observation=c.mem[a+6],evidence=c.mem[a+7],positiveSteps=c.mem[a+8],
            inLearningRange=bool(c.mem[a+9]),zStage=c.mem[a+10],
            expectedOffset=c.get(a+11,4,signed=True),settledAt=c.get(a+15,4),
            sum=c.get(a+19,4,signed=True),previousAverage=c.get(a+23,2,signed=True),count=c.mem[a+25])

    def queue_state(self):
        return dict(active=self.c.get(self.queue,2),count=self.c.mem[self.queue+4])

    def current(self, kind, *, optional=False):
        rows=[row for row in self.fg.active if self.kinds.get(row['function'])==kind]
        if optional and not rows:return None
        assert len(rows)==1,(kind,rows)
        return rows[0]['dms']

    def external_owner(self, owner):
        # The synchronous EEPROM object is on the actual foreground stack.
        # Neither an arbitrary SRAM owner nor an ADS owner can enter this path.
        assert self.twi.eeprom is not None
        assert self.c.sp < owner and owner+11 <= self.fg.main_sp
        assert self.c.mem[owner+7] in self.twi.eeprom.addresses
        return owner

    def frame_hardware(self, frame):
        hardware=self.twi.transactions[frame['id']-1]
        assert hardware['id']==frame['id']
        if 'addressByte' not in hardware:
            assert self.twi.fault=='start-stuck' and 'cancelledCycle' in hardware
            assert not hardware['transmitted'] and not hardware['received']
        else:
            assert hardware['addressByte'] in (0x92,0x93)
        return hardware

    def complete_gauge_frame(self, data, now):
        frame=self.frames[-1];hardware=self.frame_hardware(frame)
        assert 'completion' not in frame and data['after']['state'] in (0,4)
        if data['after']['state']==4:assert hardware['stopComplete']<now
        else:assert 'stopComplete' in hardware or 'cancelledCycle' in hardware
        frame['completion']=dict(cycle=now,serviceNowMs=data['nowMs'],state=data['after']['state'],
            transfer=data['after'],externalFinish=data['externalFinish'])

    def enter(self, row):
        kind=self.kinds.get(row['function'])
        if kind is None:return
        c=self.c
        row['_dmsContext']=(c.return_stack[:-1],c.sp+3)
        data=row['dms']=dict(kind=kind)
        if kind=='latest':
            data['nowMs']=self.registers(22)
            assert data['nowMs']<=self.fg.peripherals.get('elapsedMs',4)<self.fg.scope_ms
        if kind=='gauge':
            data['before']=self.gauge_state()
        elif kind=='transfer':
            owner=self.registers(24,2)
            active=c.symget('TwiTransfer::active_',2)
            if owner!=self.gauge:
                self.external_owner(owner)
                assert active==owner
                frame=self.external_frames[-1]
                assert frame['owner']==owner and frame['id']==self.twi.transactions[-1]['id']
                data.update(externalOwner=owner,frameId=frame['id'],nowMs=self.registers(20))
                return
            gauge=self.current('gauge',optional=self.twi.eeprom is not None)
            assert gauge is not None or active==self.gauge
            data.update(nowMs=self.registers(20),before=self.transfer_state(),
                        hardwareReadBegin=len(self.twi.reads),hardwareWriteBegin=len(self.twi.writes),
                        externalFinish=gauge is None)
            if gauge is not None:assert data['nowMs']==gauge['nowMs']
            if active!=self.gauge:
                # finishActive already completed this ADS transfer. The
                # later gauge call must observe its immutable completion.
                assert self.twi.eeprom is not None and gauge is not None
                assert self.frames and 'completion' in self.frames[-1]
                assert self.frames[-1]['completion']['externalFinish']
                data['alreadyCompleted']=True
        elif kind=='latest':
            ptr=self.registers(20,2)
            assert 0x200<=ptr and ptr+12<=0x2200
            data.update(destination=ptr,availabilityBefore=self.c.mem[self.gauge+139])
        elif kind=='digit':
            data.update(digits=self.registers(24,2,signed=True))
        elif kind=='feature':
            data.update(before=self.pressure_state(),queueBefore=self.queue_state())

    def returned(self, row):
        if '_dmsContext' not in row:return
        frames,sp=row.pop('_dmsContext')
        assert self.c.return_stack==frames and self.c.sp==sp, 'DMS call did not restore its actual caller'
        d=row['dms'];kind=d['kind'];now=row['end']
        d['callerRestored']=True
        if kind=='transfer':
            if 'externalOwner' in d:
                owner=d['externalOwner']
                active=self.c.symget('TwiTransfer::active_',2)
                assert active in (0,owner)
                frame=self.external_frames[-1]
                assert frame['id']==d['frameId']
                hardware=self.twi.transactions[frame['id']-1]
                if not active:
                    assert 'stopComplete' in hardware or 'cancelledCycle' in hardware
                    assert 'completion' not in frame
                    frame['completion']=now
                self.external_services.append(dict(start=row['start'],end=now,**d))
                return
            d.update(after=self.transfer_state(),hardwareReadEnd=len(self.twi.reads),
                     hardwareWriteEnd=len(self.twi.writes))
            if d.get('alreadyCompleted'):
                assert d['after']==d['before']
                assert d['hardwareReadBegin']==d['hardwareReadEnd']
                assert d['hardwareWriteBegin']==d['hardwareWriteEnd']
                return
            reads=self.twi.reads[d['hardwareReadBegin']:d['hardwareReadEnd']]
            control,=[r['value'] for r in reads if r['register']=='0xbc']
            state=d['before']['state']
            moving=state in (0x08,0x18,0x28,0x40,0x50)
            stopping=state in (2,3)
            assert moving or stopping, ('unexpected active DMS transfer state', state)
            progress=(moving and control&0x80) or (stopping and not control&0x10)
            if progress and d['nowMs']-d['before']['lastEventAt']>=3:
                writes=self.twi.writes[d['hardwareWriteBegin']:d['hardwareWriteEnd']]
                assert not any(w['register']=='0xbc' and w['value']==0 for w in writes)
                if moving:assert d['after']['lastEventAt']==d['nowMs']
                else:assert d['after']['state']==(4 if d['before']['state']==2 else 0)
                self.delayed_progress.append(dict(start=row['start'],end=now,serviceNowMs=d['nowMs'],
                    lastObservedEventMs=d['before']['lastEventAt'],control=control,
                    stateBefore=d['before']['state'],stateAfter=d['after']['state']))
            if not d['after']['active']:
                self.complete_gauge_frame(d,now)
        elif kind=='gauge':
            d['after']=self.gauge_state()
            for frame in self.frames:
                if 'completion' not in frame or 'gaugeReturn' in frame:continue
                completion=frame['completion']
                if completion['externalFinish']:
                    assert completion['cycle']<row['start']<now
                    assert completion['serviceNowMs']<=d['nowMs']
                else:
                    assert row['start']<completion['cycle']<now
                    assert d['nowMs']==completion['serviceNowMs']
                frame['gaugeReturn']=dict(cycle=now,state=d['after'],queue=self.queue_state())
                state=d['after'];when=d['nowMs']
                if frame['completion']['state']==0:
                    assert state['availability']==2 and state['phase']==1
                    assert state['nextAt']==when+100 and not state['awaiting']
                    assert state['sequence']==state['historySize']==0
                elif frame['phase']==4:
                    assert state['sequence']==state['historySize']==0
                    config=frame['completion']['transfer']['bytes'][2]
                    assert when<200
                    if config==0x9c:assert state['phase']==4 and state['nextAt']==when+5
                    else:assert config==0x1c and state['phase']==5 and state['nextAt']==when
                elif frame['phase']==3:
                    assert state['phase']==4 and not state['awaiting']
                    assert state['nextAt']==when+120 and state['busyUntil']==when+200
                else:
                    assert frame['phase']==5 and state['sequence']==state['historySize']==1
        elif kind=='latest':
            d['availabilityReturned']=self.c.r[24]
            if self.c.r[24]==1:
                d['sample']=self.sample(d['destination'])
                assert len(self.publications)==1 and d['sample']==self.publications[0]['sample']
            self.latest.append(dict(start=row['start'],end=now,**d))
        elif kind=='digit':
            assert self.latest and self.latest[-1]['availabilityReturned']==1
            assert d['digits']==self.latest[-1]['sample']['rawDigits']
            self.digit_calls.append(dict(start=row['start'],end=now,**d))
        elif kind=='feature':
            d['after']=self.pressure_state();d['queueAfter']=self.queue_state()
            d['latestReturns']=[item for item in self.latest if row['start']<item['start']<item['end']<now]
            d['digitCalls']=[item for item in self.digit_calls if row['start']<item['start']<item['end']<now]
            assert len(d['latestReturns'])==1
            latest=d['latestReturns'][0]
            if latest['availabilityReturned']==1:
                assert len(d['digitCalls'])==1
                assert d['after']['stop']['count']==1
                assert d['after']['stop']['sum']==latest['sample']['rawDigits']
            else:
                assert not d['digitCalls'] and d['after']['stop']['count']==d['after']['stop']['sum']==0
            self.feature_calls.append(dict(start=row['start'],end=now,**d))

    def store(self, addr, value):
        c=self.c;now=self.clock.now()
        if addr==0xbc and value==0xa4:
            owner=c.symget('TwiTransfer::active_',2)
            hardware=self.twi.transactions[-1]
            assert hardware['startWrite']==now
            if owner!=self.gauge:
                self.external_owner(owner)
                assert c.mem[owner+10]==0x08 and c.mem[owner+8]<=66
                assert all('completion' in f for f in self.external_frames)
                self.external_frames.append(dict(id=hardware['id'],owner=owner,startWrite=now,
                    addressByte=c.mem[owner+7],length=c.mem[owner+8]))
                return
            g=self.current('gauge');state=self.gauge_state();transfer=self.transfer_state()
            assert transfer['active']==self.gauge
            assert transfer['lastEventAt']==g['nowMs'] and transfer['state']==0x08
            assert not state['sequence'] or state['phase']==3
            if not self.frames:
                assert state['phase']==4 and state['nextAt']==120 and g['nowMs']>=120
            self.frames.append(dict(id=hardware['id'],startWrite=now,phase=state['phase'],
                serviceNowMs=g['nowMs'],sequenceAtStart=state['sequence'],historyAtStart=state['historySize'],
                queueAtStart=self.queue_state()))
        elif addr==0xbc and value==0:
            owner=c.symget('TwiTransfer::active_',2)
            if owner!=self.gauge:
                self.external_owner(owner)
                frame=self.external_frames[-1]
                hardware=self.twi.transactions[-1]
                assert frame['owner']==owner and frame['id']==hardware['id']
                assert hardware['cancelledCycle']==now
                self.external_resets.append(dict(cycle=now,frameId=frame['id'],pc=hex(self.clock.instruction_pc)))
                # Explicit cancel can occur outside service; a subsequent
                # START still requires the preceding hardware cancellation.
                if self.current('transfer',optional=True) is None:frame['completion']=now
                return
            call=self.current('transfer');before=self.transfer_state()
            assert call['nowMs']-before['lastEventAt']>=3
            assert self.twi.transactions[-1]['cancelledCycle']==now
            self.resets.append(dict(cycle=now,pc=hex(self.clock.instruction_pc),
                serviceNowMs=call['nowMs'],lastObservedEventMs=before['lastEventAt'],state=before['state']))
        elif addr==self.gauge+139:
            assert value in (1,2)
            if value==2:
                self.faults.append(dict(cycle=now,pc=hex(self.clock.instruction_pc),
                    serviceNowMs=self.current('gauge')['nowMs']))
                return
            assert not self.publications and not c.flag(7)
            state=self.gauge_state();frame=self.frames[-1]
            assert state['phase']==frame['phase']==5 and not state['awaiting']
            assert state['historyNext']==state['historySize']==state['sequence']==1
            assert self.transfer_state()['active']==0 and frame['completion']['state']==4
            hardware=self.frame_hardware(frame)
            assert hardware['stopComplete']<frame['completion']['cycle']<now
            assert [b['resultId'] for b in hardware['received']]==[1,1,1]
            assert hardware['received'][2]['value']==0x1c
            sample=self.sample(self.gauge+11)
            assert sample==dict(startedAtMs=0,readAtMs=self.current('gauge')['nowMs'],
                                sequence=1,rawDigits=self.twi.sensor.next_raw)
            assert sample['readAtMs']<200
            self.publications.append(dict(cycle=now,pc=hex(self.clock.instruction_pc),
                interruptEnabled=False,frameId=frame['id'],sample=sample))
        elif addr==self.pressure+25:
            self.window_stores.append(dict(cycle=now,pc=hex(self.clock.instruction_pc),
                                           value=value,state=self.pressure_state()['stop']))

    def can_finish(self):
        if not self.frames or not self.feature_calls:return False
        state=self.gauge_state();last=self.feature_calls[-1]
        if last['after']['stop']['sampledAt']<145:return False
        if self.transfer_state()['active'] or 'gaugeReturn' not in self.frames[-1]:return False
        if self.twi.fault:
            return bool(self.faults and state['availability']==2 and state['phase']==1)
        return bool(self.publications and self.digit_calls and self.frames[-1]['phase']==3 and state['phase']==4)

    def report(self, x_rises, e_rises):
        assert self.can_finish()
        c=self.c;state=self.gauge_state();last=self.feature_calls[-1]
        assert self.twi.phase=='idle' and self.twi.pending is self.twi.status_pending is None
        assert self.twi.control==4 and not state['awaiting']
        assert state['nextAt']>self.fg.peripherals.get('elapsedMs',4)
        assert len(self.twi.sensor.completions)==1
        assert all('completion' in f and 'gaugeReturn' in f for f in self.frames)
        def motion(begin,end):
            result={}
            for name,rises in (('x',x_rises),('e',e_rises)):
                before=max((t for t in rises if t<begin),default=None)
                after=min((t for t in rises if t>end),default=None)
                assert before is not None and after is not None, 'DMS interval outside actual motion span'
                result[name]=dict(previousRise=before,risesDuring=[t for t in rises if begin<=t<=end],nextRise=after)
            return result
        overlap=[]
        for frame in self.frames:
            hardware=self.frame_hardware(frame)
            begin=frame['startWrite'];end=hardware.get('stopComplete',hardware.get('cancelledCycle'))
            assert end is not None and end<frame['gaugeReturn']['cycle']
            assert all(q['active'] and q['count'] for q in (frame['queueAtStart'],frame['gaugeReturn']['queue']))
            overlap.append(dict(frameId=frame['id'],start=begin,hardwareEnd=end,
                firmwareCompletion=frame['gaugeReturn']['cycle'],motion=motion(begin,end),
                foregroundRxReads=[r for r in self.fg.rx_reads if begin<=r['cycle']<=end]))
        assert any(r['motion']['x']['risesDuring'] and r['motion']['e']['risesDuring'] for r in overlap)
        if not overlap[0]['foregroundRxReads']:
            # Keep the original assertion; export the actual missed interval
            # and all committed RX cycles before selecting any new schedule.
            print('DMS/RX overlap failure', self.c.img.board,
                  dict(first=overlap[0], rxCycles=[r['cycle'] for r in self.fg.rx_reads]), flush=True)
        assert overlap[0]['foregroundRxReads'], 'first DMS transaction did not overlap actual RX consumption'
        assert all(q['active'] and q['count'] for q in (last['queueBefore'],last['queueAfter']))
        feature_motion=motion(last['start'],last['end'])
        digit=self.digit
        neutral=dict(forceSum=c.get(digit+6,4,signed=True),filteredDigits=c.get(digit+10,2,signed=True),
            count=c.mem[digit+12],extrusionFactor=struct.unpack('<f',bytes(c.mem[digit+14:digit+18]))[0],
            feedrateFactor=struct.unpack('<f',bytes(c.mem[digit+18:digit+22]))[0],intervalScale=c.get(digit+22,2))
        if getattr(getattr(self.fg,'mesh_service',None),'dynamic_cmp',False):
            # With CMP active the existing pressure feature must also run
            # the real digit filter. Exactly one available sample in this
            # finite trace, disabled Digit-Z and neutral flow percentages.
            assert c.symget('Printer::zMotion',1,42)==1 and c.mem[digit+13]==0
            sample,=self.digit_calls
            raw=sample['digits']
            assert raw==self.twi.sensor.next_raw
            assert neutral==dict(forceSum=raw,filteredDigits=raw,count=1,extrusionFactor=1.,feedrateFactor=1.,intervalScale=0)
        else:
            assert neutral==dict(forceSum=0,filteredDigits=0,count=0,extrusionFactor=1.,feedrateFactor=1.,intervalScale=0)
        # Zero heater targets make these original finite DMS schedules
        # ineligible for fresh learning. Positive stored P is not an off gate.
        # Check the installed observation/numeric owner, not the removed
        # pause-sample marker or cached-service field addresses.
        sense=self.sense_state()
        assert sense['sum']==sense['previousAverage']==sense['count']==0
        assert sense['observation']==sense['positiveSteps']==0 and not sense['inLearningRange']
        if self.twi.fault:
            assert len(self.frames)==len(self.faults)==1 and not self.publications and not self.digit_calls
            assert state['availability']==2 and state['sequence']==state['historySize']==state['historyNext']==0
            assert last['latestReturns'][0]['availabilityReturned']==2
            assert len(self.resets)==(0 if self.twi.fault=='address-nack' else 1)
            assert len(self.twi.sensor.conversions)==1
        else:
            assert len(self.publications)==len(self.digit_calls)==1 and not self.faults and not self.resets
            result,=[f for f in self.frames if f['phase']==5]
            # Transaction ids are global to the bus, not positions in
            # this ADS-only ledger. An EEPROM transfer may intervene.
            idx=self.frames.index(result)
            assert idx>0
            idle=self.frames[idx-1]
            assert idle['id']<result['id']
            assert idle['phase']==4 and idle['completion']['transfer']['bytes'][2]==0x1c
            assert idle['completion']['cycle']<result['startWrite']<self.publications[0]['cycle']
            trigger=self.frames[-1]
            assert trigger['phase']==3 and trigger['serviceNowMs']>=125
            assert state['startedAt']==trigger['serviceNowMs']
            assert len(self.twi.sensor.conversions)==2 and self.twi.sensor.pending['id']==2
            assert self.twi.sensor.pending['acceptedCycle']>trigger['startWrite']>self.publications[0]['cycle']
        for witness,guard_active in self.discarded_guard_checks:
            assert 'registerOverwriteCompleted' in witness
            if 'overwritten' in witness:
                continue
            # STOP can time out after an ambiguous status byte, before a
            # result transfer exists. Authenticate terminal disposal instead
            # of requiring an impossible future result overwrite. The fault
            # branch above has already proved zero publication/history,
            # inactive transfer and an actual Fault consumer return.
            assert self.twi.fault=='stop-stuck' and state['phase']==1
            assert guard_active(), 'discarded status buffer lost its no-read guard'
            frame,=[f for f in self.frames if f['id']==witness['statusFrame']]
            assert frame['phase']==4
            hardware=self.frame_hardware(frame)
            cancelled=hardware['cancelledCycle']
            fault,=self.faults
            assert witness['stored']<witness['registerOverwriteCompleted']<=cancelled
            assert cancelled<fault['cycle']<frame['gaugeReturn']['cycle']<=self.clock.now()
            assert state['historyNext']==0 and not state['awaiting']
            assert self.transfer_state()['active']==self.transfer_state()['state']==0
            witness['terminalDiscarded']=dict(cancelledCycle=cancelled,faultCycle=fault['cycle'],
                noReadGuardThrough=self.clock.now(),noPublicationOrHistory=True)
        assert all('overwritten' in row or 'terminalDiscarded' in row for row in self.discarded_bytes)
        external={}
        if self.twi.eeprom is not None:
            all_ids=[f['id'] for f in self.frames]+[f['id'] for f in self.external_frames]
            assert sorted(all_ids)==[t['id'] for t in self.twi.transactions]
            for f in self.external_frames:
                t=self.twi.transactions[f['id']-1]
                assert t['id']==f['id'] and t.get('addressByte',f['addressByte'])==f['addressByte']
                assert 'completion' in f
            external=dict(externalFrames=self.external_frames,externalServices=self.external_services,
                          externalResets=self.external_resets)
        return dict(**external,frames=self.frames,publications=self.publications,faultStores=self.faults,
            timeoutResets=self.resets,hardwareProgressPrecedesElapsedTimeout=self.delayed_progress,
            latestCalls=self.latest,digitCalls=self.digit_calls,
            pressureFeatureCalls=self.feature_calls,stopWindowStores=self.window_stores,
            initialPressure=self.initial_pressure,finalPressure=self.pressure_state(),
            finalGauge=state,finalTransfer=self.transfer_state(),neutralDigitControl=neutral,neutralSenseControl=sense,
            transactionMotionAndRxOverlap=overlap,finalPressureFeatureMotion=feature_motion,
            releaseProof=False,scope='Actual same-CPU polled DMS, publication and neutral pressure consumption; conditional warm state, no full protection window or global response bound')
