"""DMS witnesses and finite fresh-service probes on the existing linked AVR CPU.

DmsForeground is passive: no service calls, firmware writes, clock increments
or bus events originate in that observer. Entry/return arguments and stores
connect independent TWI bytes to the actual publication and feature consumer.
The separate fresh-service probe declares warm preconditions and executes the
real linked wrapper and IRQs; its conditional costs are reported separately.
"""
import printline_layout as pl
import re
import struct


def required_layout():
    return {
        'StrainGauge::Sample':(12,{'startedAtMs':0,'readAtMs':4,'sequence':8,'rawDigits':10}),
        'PressureProtection':(26,{'pauseLimits_':0,'stopLimits_':4,'pauseWindow_':8,'stopWindow_':17}),
        'PressureProtection::Window':(9,{'sampledAt':0,'sum':4,'count':8}),
        'DigitCompensation':(23,{'profile_':0,'forceSum_':6,'filteredDigits_':10,'sampleCount_':12,
            'extrusionFactor_':13,'feedrateFactor_':17,'intervalScale_':21}),
        # Reviewed AVR byte layout of the installed fresh owner. The linked
        # verifier must authenticate every offset against the candidate DWARF;
        # the retired cached-sample timestamp is no longer an object member.
        'SenseOffsetControl':(26,{'thresholdDigits_':0,'maxMicrometers_':2,'storedDigits_':4,
            'observation_':6,'evidence_':7,'positiveSteps_':8,'inLearningRange_':9,'zStage_':10,
            'expectedOffset_':11,'settledAt_':15,'sum_':19,'previousAverage_':23,'count_':25}),
        'FirstModelLayer':(10,{'minimum_':0,'oneMillimeter_':4,'resetPending_':8,'unused_':9})}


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
        clock_calls=sorted((pc,size) for pc,(size,op,args,_) in img.code.items()
            if start<=pc<start+img.sizes[owner] and op=='call' and int(args[0],0)==img.symbols['millis'])
        assert clock_calls
        first,size=clock_calls[0]
        # Begin/finish now recheck millis independently. Only the original
        # entry snapshot is the driver's argument. Authenticate its straight
        # prologue; do not silently select one of several reachable clocks.
        assert all(op in ('push','in','sbiw','cli','out')
                   for pc,(_,op,_,_) in img.code.items() if start<=pc<first)
        self.gauge_clock_return=first+size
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
                # A faster panel can expose publication 1 to both the
                # 150 and 200 ms feature calls in a 250 ms mesh trace.
                # This is a second timed use, never a second measurement.
                uses=len(self.digit_calls)
                before=d['before']['stop']
                after=d['after']['stop']
                raw=latest['sample']['rawDigits']
                if uses!=1:
                    assert uses==2 and self.fg.scope_ms==250 and self.fg.mesh_service is not None
                    # The fourth feature tick is the second 391st COMPB.
                    # Check actual cycles. The AVR millis snapshot can still
                    # read 199 at this boundary due to overflow quantization.
                    assert len(self.feature_calls)==3
                    prior=self.feature_calls[-1]
                    assert 149*16000<=prior['start']<199*16000<=row['start']<250*16000
                    assert prior['after']['stop']==before
                    assert prior['latestReturns'][0]['sample']==latest['sample']
                assert after['sampledAt']-before['sampledAt']>10
                assert (before['count'],before['sum'])==(uses-1,raw*(uses-1))
                assert (after['count'],after['sum'])==(uses,raw*uses)
                assert len(self.publications)==1 and self.publications[0]['sample']==latest['sample']
                stores=[v for v in self.window_stores if row['start']<v['cycle']<now]
                assert [v['value'] for v in stores]==[uses]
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
        if not overlap[0]['foregroundRxReads'] and getattr(
                getattr(self.fg,'mesh_service',None),'dms_prefix_control',False):
            # Only the RF1000/X44 mesh prefix, always accompanied by a longer
            # positive run. Require all 200 actual commits before START.
            host=self.fg.mesh_service.host
            assert c.img.board in ('RF1000','RF2000-X44') and host.frame_period==16000
            if host.credit!=127:
                assert c.img.board=='RF1000' and host.credit==63 and not self.fg.mesh_service.profile.slot
            assert host.scheduled[0]['wireStart']==85*16000 and host.tail_release is None
            assert len(host.frames)==20 and len(self.fg.rx_reads)==200
            assert bytes(r['value'] for r in self.fg.rx_reads)==b''.join(host.frames)
            assert all(r['cycle']<overlap[0]['start'] for r in self.fg.rx_reads)
            overlap[0]['allInputBeforeStart']=True
        elif not overlap[0]['foregroundRxReads']:
            # Keep the original assertion; export the actual missed interval
            # and all committed RX cycles before selecting any new schedule.
            print('DMS/RX overlap failure', self.c.img.board,
                  dict(first=overlap[0], rxCycles=[r['cycle'] for r in self.fg.rx_reads]), flush=True)
            raise AssertionError('first DMS transaction did not overlap actual RX consumption')
        assert all(q['active'] and q['count'] for q in (last['queueBefore'],last['queueAfter']))
        feature_motion=motion(last['start'],last['end'])
        digit=self.digit
        neutral=dict(forceSum=c.get(digit+6,4,signed=True),filteredDigits=c.get(digit+10,2,signed=True),
            count=c.mem[digit+12],extrusionFactor=struct.unpack('<f',bytes(c.mem[digit+13:digit+17]))[0],
            feedrateFactor=struct.unpack('<f',bytes(c.mem[digit+17:digit+21]))[0],intervalScale=c.get(digit+21,2))
        if getattr(getattr(self.fg,'mesh_service',None),'dynamic_cmp',False):
            # With CMP active the existing pressure feature must also run
            # the real digit filter. Verify every use of the sole publication
            # while retaining neutral flow and the retired force-following Z.
            assert c.symget('Printer::zMotion',1,42)==1
            raw=self.twi.sensor.next_raw
            uses=len(self.digit_calls)
            assert [v['digits'] for v in self.digit_calls]==[raw]*uses
            assert neutral==dict(forceSum=raw*uses,filteredDigits=raw,count=uses,extrusionFactor=1.,feedrateFactor=1.,intervalScale=0)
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
            assert len(self.publications)==1 and not self.faults and not self.resets
            assert len(self.digit_calls) in (1,2)
            assert len(self.digit_calls)==last['after']['stop']['count']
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


def _branch_target(ins):
    return int(re.search(r'0x[0-9a-f]+',ins[3])[0],16)


def driver_event_contract(img, owner):
    """Bind the four event bits, including a split Failed test after LTO."""
    instructions=sorted((pc,ins) for pc,ins in img.code.items()
        if owner<=pc<owner+img.sizes['Commands::serviceStrainGauge()'])
    groups={}
    for i,(pc,(_,op,args,_)) in enumerate(instructions):
        if op not in ('sbrs','sbrc'):continue
        storage=('register',args[0]);load_pc=None
        if i:
            prior_pc,(_,prior_op,prior_args,_)=instructions[i-1]
            if prior_op=='ldd' and prior_args[0]==args[0] and re.fullmatch(r'Y\+\d+',prior_args[1]):
                storage=('frame',prior_args[1]);load_pc=prior_pc
        groups.setdefault(storage,[]).append((pc,op,int(args[1]),args[0],load_pc))
    signature=[('sbrc',2),('sbrs',0),('sbrs',1),('sbrs',3)]
    matches=[]
    for key,uses in groups.items():
        bits=sorted((op,bit) for _,op,bit,_,_ in uses)
        if bits==signature:
            matches.append((key,uses))
        elif key[0]=='frame' and bits==[('sbrc',2),('sbrc',2),('sbrs',1),('sbrs',3)]:
            # One Failed test protects publication, the other protects the
            # footer. The latter keeps the same callee-saved event register
            # across senseContextLocked for Started. Prove the exact path
            # and check the whole byte against its stack slot at both uses.
            extra=[]
            for pc,op,bit,reg,load_pc in uses:
                if bit!=2:continue
                i=next(i for i,v in enumerate(instructions) if v[0]==pc)
                path=instructions[i:i+8]
                if [ins[1] for _,ins in path]!=['sbrc','rjmp','ldi','call','and','brne','rjmp','sbrs']:
                    continue
                (_,skip,zero,context,test,valid,deny,start)=[ins for _,ins in path]
                assert 2<=int(reg[1:])<=17 and start[2]==(reg,'0')
                assert zero[2]==('r22','0x00') and 'senseContextLocked(' in context[3]
                assert test[2]==('r24','r24') and _branch_target(valid)==path[-1][0]
                assert _branch_target(skip)==_branch_target(deny)==dirty_footer_revoke(img,owner)
                extra.append((path[-1][0],'sbrs',0,reg,load_pc))
            assert len(extra)==1,extra
            matches.append((key,uses+extra))
    assert len(matches)==1,(hex(owner),groups)
    storage,uses=matches[0]
    sites={pc:dict(register=reg,testedBit=bit,loadPc=load_pc)
           for pc,_,bit,reg,load_pc in uses}
    assert len(sites)==len(uses)
    return storage,sites


def observe_driver_event(c,pc,cycle,storage,sites):
    site=sites[pc];reg=site['register'];value=c.r[int(reg[1:])]
    row=dict(cycle=cycle,pc=hex(pc),testedBit=site['testedBit'],register=reg,value=value)
    if storage[0]=='frame':
        address=c.r[28]+256*c.r[29]+int(storage[1][2:])
        assert value==c.mem[address],(pc,reg,address,value,c.mem[address])
        row.update(stackByte=hex(address),loadPc=hex(site['loadPc']))
    return row


def dirty_footer_revoke(img,owner):
    """Recognize the reviewed dirty-byte branch into revoke and real return."""
    code=sorted((pc,ins) for pc,ins in img.code.items()
        if owner<=pc<owner+img.sizes['Commands::serviceStrainGauge()'])
    matches=[]
    for i,(pc,(_,op,_,comment)) in enumerate(code):
        if i<4 or op!='call' or 'SenseOffsetControl::revokeObservationLocked()' not in comment:continue
        # Either BRNE selects the call directly or BREQ skips an RJMP
        # to a distant shared revoke. Require the same actual dirty load.
        def dirty_edge(j):
            load,mask,branch,jump=[ins for _,ins in code[j:j+4]]
            if load[1]!='lds' or mask[1]!='andi' or jump[1]!='rjmp':return False
            if int(load[2][1],0)!=img.addr('Printer::senseOffsetControl')+7:return False
            if mask[2]!=(load[2][0],'0x03'):return False
            if branch[1]=='brne':return j+4==i and _branch_target(branch)==pc
            return (branch[1]=='breq' and _branch_target(branch)==code[j+4][0]
                    and _branch_target(jump)==pc)
        if not any(dirty_edge(j) for j in range(i-3)):continue
        tail=[]
        for _,ins in code[i+1:]:
            tail.append(ins)
            if ins[1]=='ret':break
        if not (tail and tail[0][1]=='out' and tail[0][2][0]=='0x3f'):continue
        if not (tail[-1][1]=='ret' and all(ins[1] in ('out','adiw','in','cli','pop','ret') for ins in tail)):continue
        matches.append(pc)
    assert len(matches)<=1,matches
    return matches[0] if matches else None


def observe_dirty_footer(c,pc,cycle,failed_event=None):
    sense=c.img.addr('Printer::senseOffsetControl')
    evidence=c.mem[sense+7]
    assert not c.flag(7)
    row=dict(cycle=cycle,pc=hex(pc),evidenceBefore=evidence,stageBefore=c.mem[sense+10])
    if failed_event is None:
        assert evidence&3
    else:
        # With the split tests a failed transfer reaches the shared revoke
        # directly from Failed, before the observation becomes dirty.
        assert evidence==0x18 and failed_event['value']==4 and failed_event['testedBit']==2
        bit_pc=int(failed_event['pc'],16)
        assert [step[1] for step in c.timeline[-3:]]==[bit_pc,bit_pc+2,pc]
        assert c.img.code[bit_pc][1:3]==('sbrc',(failed_event['register'],'2'))
        jump=c.img.code[bit_pc+2]
        assert jump[1]=='rjmp' and _branch_target(jump)==pc
        row['failedBranchPc']=hex(bit_pc+2)
    return row


def final_budget_contract(img,offset,stores,masks):
    """Bind the TTL spill and elapsed comparison to an executed S commit."""
    published=[s for s in stores if offset+8<=int(s['address'],16)<offset+10]
    assert len(published)==2
    mask,=[m for m in masks if all(m['start']<=s['cycle']<m['end'] for s in published)]
    pcs=sorted(img.code);i=pcs.index(int(mask['startPc'],16))
    def ins(index):return img.code[pcs[index]]
    assert ins(i)[1:3]==('call',(hex(img.symbols['millis']),))
    assert ins(i-1)[1]=='cli' and ins(i-2)[1]=='in' and ins(i-2)[2][1]=='0x3f'
    low,high=ins(i+1),ins(i+2)
    assert low[1]==high[1]=='ldd'
    displacement=int(re.fullmatch(r'Y\+(\d+)',low[2][1])[1])
    assert high[2][1]=='Y+'+str(displacement+1)
    assert ins(i-3)[1]=='std' and ins(i-3)[2][0]==low[2][1]
    assert ins(i-4)[1]=='std' and ins(i-4)[2][0]==high[2][1]
    end=pcs.index(int(mask['endPc'],16))
    subtract,=[j for j in range(i,end-4)
        if [ins(k)[1] for k in range(j,j+4)]==['sub','sbc','sbc','sbc']]
    elapsed_reg=int(ins(subtract)[2][0][1:]);checked_reg=int(ins(subtract)[2][1][1:])
    assert all(ins(subtract+k)[2]==('r'+str(elapsed_reg+k),'r'+str(checked_reg+k)) for k in range(4))
    assert ins(subtract-2)[1:3]==('movw',('r'+str(elapsed_reg),'r22'))
    assert ins(subtract-1)[1:3]==('movw',('r'+str(elapsed_reg+2),'r24'))
    move=ins(subtract+4)
    assert move[1]=='movw' and move[2][1]==low[2][0]
    limit_reg=int(move[2][0][1:])
    assert int(high[2][0][1:])==int(low[2][0][1:])+1
    assert {ins(subtract+k)[1:3] for k in (5,6)}=={
        ('ldi',('r'+str(limit_reg+2),'0x00')),('ldi',('r'+str(limit_reg+3),'0x00'))}
    comparison=subtract+7
    assert [ins(comparison+k)[1] for k in range(4)]==['cp','cpc','cpc','cpc']
    assert all(ins(comparison+k)[2]==('r'+str(elapsed_reg+k),'r'+str(limit_reg+k)) for k in range(4))
    assert ins(comparison+4)[1]=='brcc'
    return dict(sourceCase='positive',commitMask=mask,entryPc=hex(pcs[i-2]),cliPc=hex(pcs[i-1]),
        budgetStackOffset=displacement,budgetStorePcs=[hex(pcs[i-4]),hex(pcs[i-3])],
        budgetLoadPcs=[hex(pcs[i+1]),hex(pcs[i+2])],checkedAtRegister=checked_reg,
        elapsedRegister=elapsed_reg,limitRegister=limit_reg,comparisonPc=hex(pcs[comparison]),
        rejectionPc=hex(pcs[comparison+4]),rejectionTarget=hex(int(re.search(r'0x[0-9a-f]+',ins(comparison+4)[3])[0],16)))


def replay_fresh_sense_services(mod, img, *, prepared=None):
    """Finite actual service costs, separate from the unchanged main/TWI cases.

    Nine accepted predecessors, a completed transfer and a warm calibrated
    first-layer context are declared inputs. They were not executed here.
    One real Timer1/E pair supplies the current observation's demand; the
    actual wrapper publishes the completed ADC frame and decides the offset.
    No controller arithmetic or eligibility predicate is reimplemented.
    """
    from advance_chain_linked import prepare_chain, OUTPUT
    from foreground_fixture import prepare_image
    from peripheral_fixture import ram_symbol
    from thermal_layout import HEATER, TUNE_START, TUNE_END
    from timer0_compare import serial_e_deadline

    owner=img.symbols['Commands::serviceStrainGauge()']
    event_storage,event_sites=driver_event_contract(img,owner)
    footer_revoke=dirty_footer_revoke(img,owner)
    rows=[];budget_contract=None
    cases=('positive','zero','final-age','final-context','failed-transfer','confirmed','stale-confirmed',
           'offset-publish','offset-unsettled','offset-fresh-equal','offset-fresh-later')
    for case in cases:
        seeded=prepare_image(mod,img)
        c,move,queue=prepare_chain(mod,seeded,((64,64,1,0),)*2,5000,1000,0,False,40)
        gauge=c.img.addr('Printer::strainGauge')
        sense=c.img.addr('Printer::senseOffsetControl')
        minimum=c.img.addr('Printer::senseOffsetMinimum')
        offset=c.img.addr('Printer::zOffset')
        z=c.img.addr('Printer::zMotion')
        assert c.img.sizes['Printer::senseOffsetControl']==26
        assert c.img.sizes['Printer::senseOffsetMinimum']==10
        scale=struct.unpack('<f',bytes(c.mem[c.img.addr('Printer::axisStepsPerMM_')+8:
                                             c.img.addr('Printer::axisStepsPerMM_')+12]))[0]
        nominal=c.get(z+4,4,True)
        assert 0<nominal<scale and c.get(z,4,True)==nominal
        c.put(queue,move,2);c.put(move+pl.REMAINING,1 if case=='final-context' else 63,4)
        for i in range(2):c.mem[move+i*pl.SLOT_SIZE]|=32
        if case=='final-context':c.mem[move+pl.SLOT_SIZE]&=~32
        c.symput('StepExecutor::directionOwner',1)
        c.symput('StepExecutor::queuedRate',5000,2)
        c.symput('Printer::xyReferenceFlags',3)
        c.put(minimum,nominal,4);c.put(minimum+4,int(scale),4)
        c.put(minimum+8,0);c.put(minimum+9,0)
        c.put(z+42,1)
        ptr=c.get(c.img.addr('tempController'),2)
        assert ptr==c.symget('Extruder::current',2)+29
        for field in ('currentTemperatureC','targetTemperatureC'):
            c.mem[ptr+HEATER[field]:ptr+HEATER[field]+4]=struct.pack('<f',200)
        c.mem[ptr+TUNE_START:ptr+TUNE_END]=bytes((c.mem[ptr+HEATER['sensorType']],c.mem[ptr+HEATER['pidMax']]))
        now=326 if case=='stale-confirmed' else 325 if case=='final-age' else 130
        clock=ram_symbol(c.img,'elapsedMs')
        c.symput(clock,now,4)
        readings=ram_symbol(c.img,'controllerReadings')
        c.symput(readings,now,4);c.symput(readings,2,1,4)
        c.put(sense,7500 if case=='zero' else 1500,2)
        c.put(sense+2,100,2)
        c.put(sense+6,1);c.put(sense+7,28);c.put(sense+8,0)
        c.put(sense+10,4);c.put(sense+15,0xffffffff,4)
        c.put(sense+19,27000,4);c.put(sense+23,0,2);c.put(sense+25,9)
        # A full retained driver ring agrees with the declared nine numeric
        # predecessors. All are older than this already completed conversion.
        for i in range(8):
            sample=gauge+11+12*i
            start=(i-8)*130
            c.put(sample,start,4);c.put(sample+4,start+120,4)
            c.put(sample+8,i+2,2);c.put(sample+10,3000,2)
        c.put(gauge+119,0,4);c.put(gauge+123,0,4);c.put(gauge+127,200,4)
        if case=='final-age':
            # Conditional delayed confirmation opened the driver's timeout
            # at126ms. The completed frame is still valid at325, while a
            # real overflow after the positive budget makes age326 invalid.
            c.put(gauge+127,326,4)
        c.put(gauge+131,9,2);c.put(gauge+137,8);c.put(gauge+138,8)
        c.put(gauge+139,1);c.put(gauge+140,5);c.put(gauge+141,1)
        c.mem[gauge+4:gauge+7]=bytes((0x0b,0xb8,0x1c))
        c.put(gauge+7,0x93);c.put(gauge+8,3);c.put(gauge+9,3)
        c.put(gauge+10,4)
        c.symput(ram_symbol(c.img,'submittedAt'),0,4)
        c.symput(ram_symbol(c.img,'lastSequence'),9,2)
        c.symput(ram_symbol(c.img,'sequenceKnown'),1)
        c.symput(ram_symbol(c.img,'demandStartBalance'),0,4)
        c.mem[0xbc]=4
        confirmation=case in ('confirmed','stale-confirmed') or case.startswith('offset-')
        if confirmation:
            c.put(sense+6,0);c.put(sense+7,8)
            c.put(gauge+140,3);c.put(gauge+123,now,4)
            c.symput(ram_symbol(c.img,'submittedAt'),now,4)
            c.mem[gauge+4:gauge+7]=bytes((0x9c,0,0))
            c.put(gauge+7,0x92);c.put(gauge+8,1);c.put(gauge+9,1)
        if case=='failed-transfer':c.put(gauge+10,0)
        if case=='stale-confirmed':
            # Last accepted conversion at zero; a later trigger transfer is
            # already complete but the owner resumes after the cached age limit.
            c.put(gauge+11+7*12,0,4);c.put(gauge+11+7*12+4,130,4)
            c.put(gauge+123,130,4);c.symput(ram_symbol(c.img,'submittedAt'),130,4)
            c.put(sense+19,15000,4);c.put(sense+25,5)
        if case.startswith('offset-'):
            c.put(sense+19,0,4);c.put(sense+25,0)
            stages={'offset-publish':1,'offset-unsettled':2,'offset-fresh-equal':3,'offset-fresh-later':3}
            c.put(sense+10,stages[case])
            c.put(sense+15,now-(case=='offset-fresh-later'),4)
            if case=='offset-unsettled':c.put(z+12,1,4)

        def state():
            return dict(observation=c.mem[sense+6],evidence=c.mem[sense+7],positive=c.mem[sense+8],
                stage=c.mem[sense+10],sum=c.get(sense+19,4,True),count=c.mem[sense+25],
                senseMicrometers=c.get(offset+8,2,True),effectiveSteps=c.get(offset+10,4,True),
                target=c.get(z+12,4,True),applied=c.get(z+16,4,True),physical=c.get(z,4,True),
                nominalBalance=c.symget(OUTPUT,2,0,True)-c.symget(OUTPUT,2,2,True))

        motion=[]
        if not confirmation:
            # Execute the existing actual Timer1/E owners, including the
            # physical pin pair. Neither the positive byte nor Q is supplied.
            epoch=0;due=None
            for vector in (17,21,21,21,21,21,21):
                if vector==21:
                    if due is None:break
                    epoch=due
                before_mask,before_ocr=c.mem[0x6e],c.mem[0x47]
                c.cy=5;c.sreg=0;c.timeline=[];c.edges=[];c.calls=[]
                c.timer_writes=[];c.timer0_counter_samples=[]
                c.timer0_phase=(epoch//64)&255;c.timer0_prescaler_phase=epoch%64
                c.timer_live=vector==17
                c.mem[0x6f]=2;c.mem[0x35]&=~2
                c.run(vector*4)
                due=serial_e_deadline(c,vector,epoch,before_mask,before_ocr,due)
                motion.append(dict(vector=vector,entry=epoch,end=epoch+c.cy,
                    edges=[dict(pin=p,high=bool(v),cycle=epoch+t) for p,v,t in c.edges],state=state()))
            assert due is None
            assert c.mem[sense+8]==1 and state()['nominalBalance']==0
            xe=[edge for row in motion for edge in row['edges'] if edge['pin']=='X']
            ep=[edge for row in motion for edge in row['edges'] if edge['pin']=='E0']
            assert [e['high'] for e in xe]==[True,False]
            assert [e['high'] for e in ep]==[True,False]
            assert ep[1]['cycle']-ep[0]['cycle']>=31
            assert not any(e['pin']=='Z' for row in motion for e in row['edges'])

        before=state()
        if prepared is not None:
            # The concurrent witness reuses this exact positive fixture,
            # then executes it with the existing hardware/IRQ scheduler.
            assert case=='positive'
            return prepared(c,before,state,event_storage,event_sites)
        c.cy=0;c.sreg=128;c.minsp=c.sp;c.timeline=[];c.calls=[];c.edges=[];c.timer_live=False
        stores=[];events=[];interruptions=[];footer_exits=[];budget_stores=[];age_comparisons=[]
        original_boundary=c.boundary
        def boundary(pc):
            original_boundary(pc)
            if pc in event_sites:
                events.append(observe_driver_event(c,pc,c.cy,event_storage,event_sites))
            if pc==footer_revoke:
                failed=events[-1] if case=='failed-transfer' and len(event_sites)==5 else None
                footer_exits.append(observe_dirty_footer(c,pc,c.cy,failed))
            if case=='final-age':
                assert budget_contract is not None
                if hex(pc) in budget_contract['budgetStorePcs']:
                    _,op,args,_=img.code[pc]
                    assert op=='std' and c.flag(7)
                    address=c.r[28]+256*c.r[29]+int(args[0][2:])
                    budget_stores.append(dict(cycle=c.cy,pc=hex(pc),address=hex(address),value=c.r[int(args[1][1:])]))
                if hex(pc)==budget_contract['comparisonPc']:
                    elapsed_reg=budget_contract['elapsedRegister'];limit_reg=budget_contract['limitRegister']
                    elapsed=int.from_bytes(c.r[elapsed_reg:elapsed_reg+4],'little')
                    limit=int.from_bytes(c.r[limit_reg:limit_reg+4],'little')
                    assert not c.flag(7) and elapsed==limit==1
                    age_comparisons.append(dict(cycle=c.cy,pc=hex(pc),elapsed=elapsed,budget=limit))
                if hex(pc)==budget_contract['rejectionPc']:
                    assert len(age_comparisons)==1 and not c.flag(0)
                    age_comparisons[0].update(rejectionPc=hex(pc),carry=False,target=budget_contract['rejectionTarget'])
            enabled_instruction=(len(c.timeline)>1 and c.timeline[-2][2])
            selected_cut=(case=='final-context' or
                (case=='final-age' and hex(pc)==budget_contract['entryPc']))
            if selected_cut and not interruptions and c.mem[sense+6]==2 and c.flag(7) and enabled_instruction:
                # Leave one actual instruction after restoring I before
                # selecting the declared interrupt. Both SREG admission
                # conventions admit this boundary. Execute the real vector;
                # no clock byte, context byte or return register is injected.
                saved=(bytes(c.r),c.sp,c.return_stack[:],c.sreg)
                vector=23 if case=='final-age' else 17
                begin=c.cy
                row=dict(vector=vector,start=begin,pc=hex(pc),before=state(),
                    admission='I set, one actual instruction completed after I restore; valid for both SREG admission variants')
                if case=='final-age':
                    address=c.r[28]+256*c.r[29]+budget_contract['budgetStackOffset']
                    checked_reg=budget_contract['checkedAtRegister']
                    checked_at=int.from_bytes(c.r[checked_reg:checked_reg+4],'little')
                    assert c.get(address,2)==1 and checked_at==c.symget(clock,4)==325
                    assert [s['pc'] for s in budget_stores]==budget_contract['budgetStorePcs']
                    row['ageBudget']=dict(contract=budget_contract,stores=budget_stores[:],
                        address=hex(address),positiveBefore=1,checkedAt=checked_at,clockBefore=325)
                interruptions.append(row)
                old_read=c.read
                def irq_read(addr):
                    if vector==17 and addr==0x84:
                        c.tcnt_latch=c.cy-begin
                        assert c.tcnt_latch<61001
                        return c.tcnt_latch&255
                    if vector==17 and addr==0x85:return c.tcnt_latch>>8
                    return old_read(addr)
                c.read=irq_read
                c.setflag(7,False);c.cy+=5
                c.run(vector*4,return_pc=pc)
                c.read=old_read
                assert (bytes(c.r),c.sp,c.return_stack,c.sreg)==saved
                row.update(end=c.cy,after=state())
                if case=='final-age':
                    assert c.symget(clock,4)==326 and c.get(address,2)==1
                    row['ageBudget'].update(clockAfter=326,storedBudgetAfter=1)
        c.boundary=boundary
        original_write=c.write
        def write(addr,value):
            if sense<=addr<sense+26 or offset+8<=addr<offset+14 or gauge+137<=addr<gauge+142:
                stores.append(dict(cycle=c.cy,pc=hex(c.timeline[-1][1]),address=hex(addr),value=value,interrupts=bool(c.flag(7))))
            return original_write(addr,value)
        c.write=write
        c.run(owner)
        c.write=original_write
        c.boundary=original_boundary
        after=state()
        expected_event=8 if confirmation else 4 if case=='failed-transfer' else 3
        assert events and all(e['value']==expected_event for e in events)
        bits={e['testedBit'] for e in events}
        if len(event_sites)==5:
            # The two Failed checks have distinct PCs and the same frame
            # byte. Cover both on a clean publication, only the footer on
            # failure and neither after an already stale confirmation.
            order={'positive':[1,2], 'final-context':[1,2], 'failed-transfer':[1,2],
                   'stale-confirmed':[1], 'zero':[1,2,2,0,3], 'final-age':[1,2,2,0,3]}
            assert [e['testedBit'] for e in events]==order.get(case,[1,2,0,3]),case
            assert len({e['stackByte'] for e in events})==1
            assert len({e['pc'] for e in events})==len(events)
        short_exit=footer_revoke is not None and case in (
            'positive','final-context','failed-transfer','stale-confirmed')
        assert len(footer_exits)==int(short_exit),(case,footer_exits,bits)
        if short_exit:
            # The real dirty branch retires the successor before its Started
            # or Confirmed tests. Publication still consumes the full byte;
            # the explicit case contract requires the actual revoke/return.
            assert 1 in bits and not bits&{0,3},(case,bits)
        else:
            assert bits>={0,1,3},(case,bits)
        if case=='positive':
            assert after['senseMicrometers']==13 and after['effectiveSteps']==int(13*scale/1000+0.5)
            assert after['stage']==1 and after['count']==5 and after['positive']==0
            assert after['physical']==before['physical'] and after['target']==before['target']==0
        elif case=='zero':
            assert after['senseMicrometers']==after['effectiveSteps']==0
            assert after['observation']==0 and after['positive']==0 and after['count']==5
        elif case in ('final-age','final-context'):
            assert len(interruptions)==1
            assert before['positive']==1 and before['nominalBalance']==0
            assert after['senseMicrometers']==after['effectiveSteps']==0 and after['count']==5
            if case=='final-age':
                assert c.symget(clock,4)==326 and after['observation']==0
                assert len(age_comparisons)==1 and age_comparisons[0]['carry'] is False
            else:
                assert interruptions[0]['after']['observation']==3
                assert after['evidence']&3==3
        elif case=='failed-transfer':
            assert after['senseMicrometers']==0 and after['evidence']&3==3
            assert c.mem[gauge+139]==2 and c.mem[gauge+140]==1
        elif case in ('confirmed','offset-fresh-later'):
            assert after['senseMicrometers']==0 and after['observation']==1 and after['evidence']==28
            assert after['stage']==4 and c.mem[gauge+140]==4
        elif case=='stale-confirmed':
            assert after['senseMicrometers']==0 and after['count']==after['sum']==0
            assert after['evidence']&3==3 and c.mem[gauge+140]==4
        else:
            assert after['senseMicrometers']==0 and after['evidence']&3==3
            assert after['stage'] in (1,2) and c.mem[gauge+140]==4
        assert not c.edges and c.sp==0x21ff and not c.return_stack
        masks=[];start=None
        for cycle,pc,enabled,_,_,_ in c.timeline:
            if not enabled and start is None:start=(cycle,pc)
            elif enabled and start is not None:
                a,p=start
                masks.append(dict(start=a,end=cycle,cycles=cycle-a,startPc=hex(p),endPc=hex(pc),
                    calls=[dict(function=name,cycle=t) for name,t in c.calls if a<=t<cycle]))
                start=None
        assert start is None
        service_masks=[m for m in masks if not any(r['start']<=m['start'] and m['end']<=r['end'] for r in interruptions)]
        if case=='positive':
            budget_contract=final_budget_contract(img,offset,stores,service_masks)
        rows.append(dict(case=case,owner='Commands::serviceStrainGauge()',entryPc=hex(owner),
            elapsedCycles=c.cy,
            ownCycles=c.cy-sum(r['end']-r['start'] for r in interruptions),
            maximumObservedIclearCycles=max((m['cycles'] for m in service_masks),default=0),
            serviceIclearIntervals=service_masks,
            declaredPrehistory=dict(numericAcceptedPredecessors=before['count'],
                numericSum=before['sum'],retainedDriverSamples=8,clockMs=now,
                targetAndCurrentC=200,calibratedHotend=0,nominalZ=nominal,
                triggerAndCompletedTransfer='conditional input; current publication/return consumption executed',
                firstLayerProvenance='conditional prepared ring and executed near-bed minimum'),
            stackBytes=0x21ff-c.minsp,before=before,after=after,stores=stores,motion=motion,
            consumedDriverEvents=events,dirtyFooterExit=footer_exits[0] if footer_exits else None,interruptions=interruptions,
            finalBudgetContract=budget_contract if case=='positive' else None,ageComparisons=age_comparisons,
            calls=[dict(function=name,cycle=cycle) for name,cycle in c.calls],
            releaseProof=False,scope='finite actual linked service; declared warm numeric/ADC/thermal prehistory and optional one declared precommit interrupt, no global response bound'))
    return rows
