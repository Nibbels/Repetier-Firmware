"""Declared warm planner initialization and passive real G1 publication witnesses.

The prepared prefix remains explicit prehistory. Only actual foreground
instructions publish the appended move; Timer1 owns all physical steps.
"""
import printline_layout as pl
import struct
from thermal_layout import HEATER, TUNE_START, TUNE_END

LENGTHS={'RF1000':(245.,245.,195.),'RF2000':(180.,245.,200.),'RF2000v2':(170.,290.,185.),'RF2000-X44':(230.,245.,200.)}
LAYOUT={
 'MoveTarget':(48,{'machineMM_':0,'remainderMM_':16,'workOffsetMM_':32,'jogReference_':44}),
 'CartesianPlanner':(12,{'lastQueuedSteps_':0}),
 'ExtrusionPlanner':(12,{'queued_':0,'stepRemainder_':8}),
 'PrintLayers':(16,{'pendingLayerSteps_':0,'currentLayerSteps_':4,'previousLayerSteps_':8,'fadeStartSteps_':12}),
 'GCodeModes':(2,{'relativeXYZ_':0,'relativeEOverride_':1}),
}

def fget(c,name,index=0):
 return struct.unpack('<f',bytes(c.mem[c.img.addr(name)+index*4:c.img.addr(name)+index*4+4]))[0]

def fput(c,name,value,index=0):
 c.mem[c.img.addr(name)+index*4:c.img.addr(name)+index*4+4]=struct.pack('<f',value)

def floats(c,name,n):return [fget(c,name,i) for i in range(n)]

def tune_stamps(c):
 n=c.img.sizes['tempController']//2
 return [bytes(c.mem[c.get(c.img.addr('tempController')+2*i,2)+TUNE_START:c.get(c.img.addr('tempController')+2*i,2)+TUNE_END]).hex() for i in range(n)]

def run_call(c,symbol):
 before=c.cy;c.sreg=0
 pc=c.img.symbols[symbol]
 mmio=[];writes=[];oldwrite=c.write
 def record(a,v):
  if 0x20<=a<0x200:mmio.append((c.cy,a,v))
  writes.append((c.cy,a,v));oldwrite(a,v)
 c.write=record
 try:c.run(pc,limit=300000)
 finally:c.write=oldwrite
 assert c.sp==0x21ff and not c.return_stack and c.r[1]==0
 return {'entry':hex(pc),'cycles':c.cy-before,'stackBytes':0x21ff-c.minsp,
         'mmioWrites':[{'cycle':t-before,'address':hex(a),'value':v} for t,a,v in mmio],
         'storeCount':len(writes)}

def tx_state(c):
 tx=c.img.addr('UsbSerial::tx_');head=c.get(tx+64);tail=c.get(tx+65)
 data=bytes(c.mem[tx+((tail+i)&63)] for i in range((head-tail)&63))
 return {'head':head,'tail':tail,'published':c.symget('UsbSerial::txPublished_',2),'payloadHex':data.hex(),
         'failed':c.symget('UsbSerial::blockingTxFailed_'),'ucsr0b':c.mem[0xc1]}

def initialize_planner(c,mod,*,prefix_x_steps=432,prefix_e_steps=432,initial_xyz=(1000,1000,1000),append_e_steps=0,advance_ms=20.):
 """Set declared admitted defaults, execute actual derived settings, then coherent endpoint seed.

 Must be called after prepare_chain and before the shared clock is attached.
 No heater tune, physical calibration, EEPROM load or host admission is asserted.
 """
 img=c.img
 assert append_e_steps in (0,4)
 assert img.sizes['Printer::moveTarget']==48 and img.sizes['Printer::cartesianPlanner']==12 and img.sizes['Printer::extrusionPlanner']==12
 for name,n in [('Printer::axisStepsPerMM_',16),('Printer::axisMMPerSteps_',16),('Printer::axisLengthMM_',12),('Printer::maxPrintAccelerationStepsPerSquareSecond_',16),('Printer::maxTravelAccelerationStepsPerSquareSecond_',16)]:assert img.sizes[name]==n
 # This existing queued epoch has no prior maintenance displacement.
 assert c.symget('Printer::moveTarget',4,44)==0
 assert all(x=='0000' for x in tune_stamps(c))
 initial_tx=tx_state(c)
 assert initial_tx['head']==initial_tx['tail']==initial_tx['published']==initial_tx['failed']==0
 for i,v in enumerate(LENGTHS[img.board]):fput(c,'Printer::axisLengthMM_',v,i)
 fput(c,'Printer::maxXYJerk_',13.)
 fput(c,'Printer::maxZJerk_',.3)
 # Execute the real derived-parameter update on a separate reference.
 # Unified distance/energy treats jerk as a configured ceiling, not a
 # minimum speed. It must leave the exact binary32 values unchanged
 # and publish no old normalization warning or other serial output.
 reference=mod.CPU(img);reference.mem=c.mem[:]
 normalized=run_call(reference,'Printer::updateDerivedParameter()')
 normalized['tx']=tx_state(reference)
 normalized['defaultJerks']=[13.,struct.unpack('<f',struct.pack('<f',.3))[0]]
 normalized['effectiveJerks']=[fget(reference,'Printer::maxXYJerk_'),fget(reference,'Printer::maxZJerk_')]
 normalized['policy']='configured-jerk-ceiling-no-normalization'
 assert normalized['effectiveJerks']==normalized['defaultJerks'],normalized
 assert normalized['tx']==initial_tx,normalized
 assert all(int(x['address'],16) in (0x5d,0x5e,0x5f) for x in normalized['mmioWrites']),normalized
 # The measured warm state uses the same configured values; rerunning
 # the actual initializer must remain idempotent and silent.
 for name,value in zip(('Printer::maxXYJerk_','Printer::maxZJerk_'),normalized['effectiveJerks']):fput(c,name,value)
 derived=run_call(c,'Printer::updateDerivedParameter()')
 assert tx_state(c)==initial_tx
 assert all(int(x['address'],16) in (0x5d,0x5e,0x5f) for x in derived['mmioWrites']),derived
 current=c.symget('Extruder::current',2)
 assert current==img.addr('extruder')
 # The gain-1310 prefix requires 20 ms. X-only carry-in also permits Advance off.
 assert advance_ms == 20. or (advance_ms == 0. and prefix_e_steps == 0)
 c.mem[current+25:current+29]=struct.pack('<f',advance_ms)
 before_tune=tune_stamps(c)
 tool=run_call(c,'Extruder::applyCurrentSettings()')
 assert tx_state(c)==initial_tx
 assert tune_stamps(c)==before_tune
 assert all(int(x['address'],16) in (0x5d,0x5e,0x5f,0x6e) for x in tool['mmioWrites']),tool
 assert not c.edges
 # The admitted prepared XYZ prefix declares an already referenced machine.
 # PR #138 checks this at actual G0/G1 ingress (after the queue wait).
 # Seed only the homing state of that prehistory, not the admission result.
 # The shared linked layout check pins ZMotion::homed_ at byte 41.
 assert img.sizes['Printer::xyReferenceFlags']==1 and img.sizes['Printer::zMotion']==43
 c.symput('Printer::xyReferenceFlags',c.symget('Printer::xyReferenceFlags')|3)
 c.symput('Printer::zMotion',1,1,41)
 steps=floats(c,'Printer::axisStepsPerMM_',4)
 endpoint=[initial_xyz[0]+prefix_x_steps,initial_xyz[1],initial_xyz[2]]
 for i,v in enumerate(endpoint):
  c.symput('Printer::cartesianPlanner',v,4,4*i)
  fput(c,'Printer::moveTarget',v/steps[i],i)
  fput(c,'Printer::moveTarget',0.,4+i)
  fput(c,'Printer::moveTarget',0.,8+i)
 e=struct.unpack('<f',struct.pack('<f',prefix_e_steps/steps[3]))[0]
 fput(c,'Printer::moveTarget',e,3);fput(c,'Printer::moveTarget',0.,7)
 fput(c,'Printer::extrusionPlanner',e,0);fput(c,'Printer::extrusionPlanner',0.,1);fput(c,'Printer::extrusionPlanner',0.,2)
 assert bytes(c.mem[img.addr('Printer::moveTarget')+12:img.addr('Printer::moveTarget')+16])==bytes(c.mem[img.addr('Printer::extrusionPlanner'):img.addr('Printer::extrusionPlanner')+4])
 # Prove independently that binary32 XYZ endpoint * actual steps/mm rounds back exactly.
 # The actual G1 component below also exercises this on AVR for all unaffected axes.
 for v,mm,cal in zip(endpoint,floats(c,'Printer::moveTarget',3),steps):
  product=struct.unpack('<f',struct.pack('<f',mm*cal))[0]
  assert int(product+.5)==v,(v,mm,cal,product)
 report={'board':img.board,'defaultLengths':LENGTHS[img.board], 'defaultNormalizationReference':normalized,
         'derivedInitialization':derived,'toolInitialization':tool,
         'stepsPerMm':steps,'mmPerStep':floats(c,'Printer::axisMMPerSteps_',4),
         'printAccelerationSteps':[c.symget('Printer::maxPrintAccelerationStepsPerSquareSecond_',4,4*i) for i in range(4)],
         'travelAccelerationSteps':[c.symget('Printer::maxTravelAccelerationStepsPerSquareSecond_',4,4*i) for i in range(4)],
         'effectiveJerks':normalized['effectiveJerks'],
         'maxFeedrate':floats(c,'Printer::maxFeedrate_',4),
         'softEndstopSteps':[c.symget('Printer::maxSoftEndstopSteps_',4,4*i,signed=True) for i in range(2)],
         'zMaxSteps':c.symget('Printer::zMotion',4,32,signed=True),
         'initialExecutedXYZ':initial_xyz,'prefixEndpointXYZ':endpoint,'declaredHomedXYZ':[True]*3,
         'moveTargetFloats':floats(c,'Printer::moveTarget',11),
         'extrusionPlannerFloats':floats(c,'Printer::extrusionPlanner',3),
         'extrusionIntervalTicks':c.symget('Printer::extrusionOutput',4,5),
         'tuneStampsBeforeAfter':before_tune,'txBeforeAfter':initial_tx,
         'scope':'Explicit coherent admitted warm planning snapshot, actual derived/tool initializer instructions; no boot, EEPROM, calibration, heater or host-ingress proof', 'releaseProof':False}
 c.cy=0;c.timeline=[];c.calls=[];c.edges=[];c.minsp=c.sp
 report['motionX']=struct.unpack('<f',struct.pack('<f',(endpoint[0]+8)/steps[0]))[0]
 if append_e_steps:
  # Declared previously calibrated heater-off state. No calibration or
  # EEPROM/boot execution is inferred. The real host admission guards run
  # unchanged inside the measured G1; target/duty remain zero throughout.
  controllers=[]
  for i in range(img.sizes['tempController']//2):
   ptr=c.get(img.addr('tempController')+2*i,2)
   get=lambda off:struct.unpack('<f',bytes(c.mem[ptr+off:ptr+off+4]))[0]
   assert c.get(ptr+HEATER['pwmIndex'])==i
   sensor,power=c.get(ptr+HEATER['sensorType']),c.get(ptr+HEATER['pidMax'])
   pg,ig,dg=(get(HEATER[key]) for key in ('pidPGain','pidIGain','pidDGain'))
   assert sensor and power>=40 and 0<pg<=1000 and 0<ig<=1000 and 0<=dg<=100000
   assert get(HEATER['targetTemperatureC'])==0 and c.mem[ptr+TUNE_START:ptr+TUNE_END]==b'\0\0'
   c.mem[ptr+TUNE_START:ptr+TUNE_END]=bytes((sensor,power))
   controllers.append(dict(index=i,sensor=sensor,power=power,pidGains=[pg,ig,dg],
                           targetC=0,tuneStampHex=bytes((sensor,power)).hex()))
  # Independent binary32 input/quantization oracle, before any measured
  # parser, planner, publication or service instruction has executed.
  f32=lambda v:struct.unpack('<f',struct.pack('<f',v))[0]
  motion_e=f32((prefix_e_steps+append_e_steps)/steps[3])
  menu_flow=fget(c,'Printer::menuExtrusionFactor')
  digit_name='Printer::digitCompensation'
  digit=c.img.addr(digit_name)
  # The separately linked 0043 closeout drops the Digit CMP flag byte.
  flow_offset={24:14,23:13}[c.img.sizes[digit_name]]
  digit_flow=struct.unpack_from('<f',c.mem,digit+flow_offset)[0]
  assert menu_flow==digit_flow==1.
  requested=f32(f32(motion_e-e)*f32(menu_flow*digit_flow))
  requested=f32(requested*steps[3])
  quantized=int(requested+.5)
  remainder=f32(requested-quantized)
  assert quantized==append_e_steps and -.5<=remainder<.5
  assert advance_ms==struct.unpack('<f',bytes(c.mem[current+25:current+29]))[0]
  gain=int(f32(f32(append_e_steps/8)*f32(advance_ms*f32(65.536))))
  assert gain==(655 if advance_ms else 0)
  report.update(motionE=motion_e,appendExtrusion=dict(
      nominalSteps=append_e_steps,leadGainQ16=gain,
      independentMaximumRateUpper=31250,
      advanceMilliseconds=advance_ms,
      flowMultiplier=menu_flow,digitFlowAmountFactor=digit_flow,
      requestedStepsBinary32=requested,expectedStepRemainder=remainder,
      expectedFinalLogicalEHex=struct.pack('<fff',motion_e,0.,remainder).hex(),
      calibratedHeaterOffControllers=controllers,
      scope='Declared prior calibration metadata and independent input geometry; real host guards must admit E; no calibration, EEPROM or heater-power execution'))
 return report


def required_layout():
    return {**LAYOUT,
        'PrintLine': pl.PRINT_LINE, 'StepProfile': pl.STEP_PROFILE,
        'LookaheadData': pl.LOOKAHEAD, 'MoveQueue': pl.MOVE_QUEUE}


class PlannerForeground:
    """Observe one declared X-only or X/E append without changing firmware state."""

    EXTRA_CALLS = ('Printer::queueGCodeCoordinates(',
                   'PrintLine::prepareQueueMove(',
                   'MotionPlanner::prepareCheckedMove(',
                   'MotionPlanner::updateLookahead(')
    CALIBRATION_CALLS = ('gcodeExtrusionCalibrated(',)
    INLINE_CALIBRATION = 'Extruder::allHeatersCalibrated('
    CALIBRATION_WAIT = 'PrintLine::waitForFreeLine('
    from g1_cost_partition import COST_CALLS

    @classmethod
    def calibration_observation(cls, img):
        def symbols(token):
            return [(name, addr) for name, addr in img.symbols.items()
                    if addr < 0x40000 and img.sizes[name] and token in name and '::__c' not in name]
        if symbols(cls.CALIBRATION_CALLS[0]):
            # Preserve the original separate-wrapper witness unchanged.
            assert len(symbols(cls.CALIBRATION_CALLS[0])) == 1
            return cls.CALIBRATION_CALLS, {}
        # LTO may inline the reporting wrapper into the G1 handler. Require
        # both actual callee sites in the same recognized motion owner, with
        # the real queue wait between them. Other all-heater checks (M-code,
        # completion, etc.) cannot substitute for either G1 guard.
        guard, = symbols(cls.INLINE_CALIBRATION)
        wait, = symbols(cls.CALIBRATION_WAIT)
        candidates = []
        for name, start in img.symbols.items():
            if not any(t in name for t in (cls.EXTRA_CALLS[0], '::dispatchMotion(', 'Commands::executeGCode(')):
                continue
            end = start + img.sizes[name]
            calls = {guard[1]: [], wait[1]: []}
            for pc, (size, op, args, _) in img.code.items():
                if not start <= pc < end or op not in ('call', 'rcall'):
                    continue
                target = int(args[0], 0) if op == 'call' else pc + size + int(args[0][1:])
                if target in calls:
                    calls[target].append(pc + size)
            sites = sorted(calls[guard[1]])
            if len(sites) != 2:
                continue
            waits = [pc for pc in calls[wait[1]] if sites[0] < pc < sites[1]]
            assert len(waits) == 1, (name, sites, waits)
            candidates.append({cls.INLINE_CALIBRATION: tuple(sites), cls.CALIBRATION_WAIT: tuple(waits)})
        sites, = candidates
        return (cls.INLINE_CALIBRATION, cls.CALIBRATION_WAIT), sites

    def __init__(self, foreground, initial):
        self.fg = foreground
        self.c = foreground.c
        self.clock = foreground.clock
        self.initial = initial
        self.base = self.c.img.addr('PrintLine::queue')
        self.queue = self.base + pl.QUEUE_METADATA
        self.slot = self.base + 3*pl.SLOT_SIZE
        self.count = self.c.get(self.queue+4)
        assert self.count == 3 and self.c.get(self.queue+3) == 3
        self.active_bytes = set()
        self.active_address = 0
        self.last_active = 0
        self.calls = []
        self.publications = []
        self.activations = []
        self.retirements = []
        self.slot_stores = []
        self.steps = []
        self.calibration_calls, self.calibration_sites = (self.calibration_observation(self.c.img)
            if 'appendExtrusion' in initial else ((), {}))
        tokens = self.EXTRA_CALLS + self.COST_CALLS + self.calibration_calls
        self.kinds = {pc: next((token for token in tokens if token in item['name']), None)
                      for pc, item in foreground.calls.items()}
        self.kinds = {pc: kind for pc, kind in self.kinds.items() if kind is not None}
        for token in self.EXTRA_CALLS[1:3] + self.COST_CALLS + self.calibration_calls:
            assert sum(kind == token for kind in self.kinds.values()) == 1, token
        self.initial_e = self.bytes('Printer::extrusionPlanner')
        self.append_e=initial.get('appendExtrusion')
        self.expected_e=(bytes.fromhex(self.append_e['expectedFinalLogicalEHex'])
                         if self.append_e is not None else self.initial_e)
        self.initial_tune = tune_stamps(self.c)

    def bytes(self, name):
        address = self.c.img.addr(name)
        return bytes(self.c.mem[address:address+self.c.img.sizes[name]])

    def snapshot(self):
        c, p = self.c, self.slot
        return dict(address=hex(p), joinFlags=c.get(p), flags=c.get(p+1),
            primaryAxis=c.get(p+2), direction=c.get(p+3),
            delta=[c.get(p+4+4*i,4,signed=True) for i in range(4)],
            remaining=c.get(p+pl.REMAINING,4), maximumRate=c.get(p+pl.V_MAX,2),
            acceleration=c.get(p+pl.ACCELERATION,4),
            startRate=c.get(p+pl.V_START,2), endRate=c.get(p+pl.V_END,2), leadGain=c.get(p+pl.ADVANCE,2),
            preparedBytes=bytes(c.mem[p:p+pl.SLOT_SIZE]).hex())

    def enter(self, row):
        kind = self.kinds.get(row['function'])
        if kind is None:
            return
        c = self.c
        if kind in self.calibration_sites and row['returnPc'] not in self.calibration_sites[kind]:
            return
        row['_plannerContext'] = (c.return_stack[:-1], c.sp+3)
        row['planner'] = dict(kind=kind, countAtEntry=c.get(self.queue+4),
            activeAtEntry=hex(c.get(self.queue,2)), readAtEntry=c.get(self.queue+2),
            writeAtEntry=c.get(self.queue+3))
        if kind in self.calibration_sites:
            row['planner']['returnPc'] = row['returnPc']

    def returned(self, row):
        if '_plannerContext' not in row:
            return
        frames, sp = row.pop('_plannerContext')
        assert self.c.return_stack == frames and self.c.sp == sp
        item = row['planner']
        kind = item['kind']
        if kind in self.EXTRA_CALLS[:3] + self.calibration_calls:
            expected = 2 if kind == self.EXTRA_CALLS[1] else 1
            assert self.c.r[24] == expected, (kind, self.c.r[24])
            item['returnValue'] = self.c.r[24]
        self.calls.append(dict(start=row['start'], end=row['end'], callerRestored=True, **item))

    def store(self, address, value):
        c, q, now = self.c, self.queue, self.clock.now()
        if self.base <= address < q and self.clock.vector is None:
            index = (address-self.base)//pl.SLOT_SIZE
            active = c.get(q,2)
            following = self.base+pl.SLOT_SIZE*((c.get(q+2)+1)%pl.QUEUE_CAPACITY) if active and c.get(q+4)>=2 else None
            assert self.base+pl.SLOT_SIZE*index not in (active, following), ('foreground overwrote reserved move', index)
            # This finite append enters with fewer than three published slots;
            # no old-tail replan is part of this fixture.
            assert index == 3, ('unexpected old-tail write', index)
            self.slot_stores.append(dict(cycle=now, offset=address-self.slot, value=value,
                active=hex(active), following=hex(following) if following else None))
        if address in (q, q+1):
            assert self.clock.vector == 17 and not c.flag(7)
            assert address not in self.active_bytes
            self.active_bytes.add(address)
            if len(self.active_bytes) == 2:
                active = c.get(q,2)
                if active:
                    self.last_active = active
                if active == self.slot:
                    assert len(self.publications) == 1
                    assert self.publications[0]['cycle'] < now
                    snapshot = self.snapshot()
                    assert snapshot['joinFlags'] & 1 and not snapshot['flags'] & 128
                    if self.append_e is not None:
                        for field in ('primaryAxis','direction','delta','maximumRate','acceleration','leadGain'):
                            assert snapshot[field]==self.publications[0][field],('changed immutable planner input',field)
                    self.activations.append(dict(cycle=now, **snapshot))
                self.active_address = active
                self.active_bytes.clear()
        if address != q+4:
            return
        old_count = self.count
        self.count = value
        if self.clock.vector is None:
            assert value == old_count+1 and not self.publications and not c.flag(7)
            assert c.get(q+3) == 4 and 0 < old_count < 3
            assert self.base <= c.get(q,2) < self.slot, 'append did not refill running motion'
            assert any(row.get('planner',{}).get('kind') == self.EXTRA_CALLS[1] for row in self.fg.active)
            snapshot = self.snapshot()
            extra=self.append_e['nominalSteps'] if self.append_e is not None else 0
            assert snapshot['delta'] == [8,0,0,extra] and snapshot['remaining'] == 8
            assert snapshot['primaryAxis'] == 0 and snapshot['direction'] == (0x9f if extra else 0x1f)
            assert snapshot['joinFlags'] & 1 and not snapshot['flags'] & 128
            assert snapshot['startRate'] == snapshot['endRate'] == 0
            assert snapshot['leadGain'] == (self.append_e['leadGainQ16'] if self.append_e is not None else 0)
            assert 0 < snapshot['maximumRate'] <= 5000
            assert [c.symget('Printer::cartesianPlanner',4,4*i,signed=True) for i in range(3)] == [1440,1000,1000]
            assert self.bytes('Printer::extrusionPlanner') == self.expected_e
            if self.append_e is not None:
                assert snapshot['maximumRate']<=self.append_e['independentMaximumRateUpper']
            self.publications.append(dict(cycle=now, countBefore=old_count, countAfter=value,
                active=hex(c.get(q,2)), readIndex=c.get(q+2), writeIndex=c.get(q+3), **snapshot))
        else:
            assert self.clock.vector == 17 and value == old_count-1
            if self.last_active == self.slot:
                assert c.get(self.slot+pl.REMAINING,4) == 0 and len(self.steps) in (7,8)
                self.retirements.append(dict(cycle=now, remaining=0, countAfter=value,
                    readIndex=c.get(q+2), active=hex(c.get(q,2))))

    def record_step(self, index, cycle, period):
        if index != 3:
            return
        assert len(self.publications) == len(self.activations) == 1
        assert self.publications[0]['cycle'] < self.activations[0]['cycle'] < cycle
        if self.append_e is not None:
            snapshot = self.snapshot()
            for field in ('primaryAxis','delta','maximumRate','acceleration','leadGain'):
                assert snapshot[field] == self.publications[0][field], ('changed execution geometry',field)
            # finishMove clears the movement bits only after the final slot.
            assert snapshot['direction'] == (0x0f if len(self.steps)==7 else 0x9f)
        self.steps.append(dict(cycle=cycle, armedPeriod=period))
        assert len(self.steps) <= 8

    def report(self, foreground):
        assert not self.active_bytes and self.count == 0
        assert len(self.publications) == len(self.activations) == len(self.retirements) == 1
        assert len(self.steps) == 8 and self.steps[-1]['cycle'] < self.retirements[0]['cycle']
        assert self.bytes('Printer::extrusionPlanner') == self.expected_e
        assert tune_stamps(self.c) == self.initial_tune
        for token in self.EXTRA_CALLS[1:3]:
            assert sum(row['kind'] == token for row in self.calls) == 1, token
        if self.append_e is not None:
            guards = [row for row in self.calls if row['kind'] == self.calibration_calls[0]]
            assert len(guards) == 2 and all(row['returnValue'] == 1 for row in guards)
            prepare, = [row for row in self.calls if row['kind'] == self.EXTRA_CALLS[1]]
            assert guards[0]['end'] <= guards[1]['start'] < guards[1]['end'] <= prepare['start']
            if self.calibration_sites:
                assert tuple(row['returnPc'] for row in guards) == self.calibration_sites[self.INLINE_CALIBRATION]
                wait, = [row for row in self.calls if row['kind'] == self.CALIBRATION_WAIT]
                assert wait['returnValue'] == 1 and wait['returnPc'] == self.calibration_sites[self.CALIBRATION_WAIT][0]
                assert guards[0]['end'] <= wait['start'] < wait['end'] <= guards[1]['start']
        for row in self.calls:
            row['ownBodyCycles'] = sum(max(0,min(end,row['end'])-max(start,row['start']))
                for start,end in foreground['foregroundSlices'])
            row['inclusiveBodyCycles'] = row['end']-row['start']
            assert 0 < row['ownBodyCycles'] <= row['inclusiveBodyCycles']
        return dict(initialState=self.initial, completedCalls=self.calls,
            absentSeparateCallSymbols=[token for token in self.EXTRA_CALLS if token not in self.kinds.values()],
            updateLookaheadSeparateCallObserved=any(row['kind']==self.EXTRA_CALLS[3] for row in self.calls),
            publications=self.publications, activations=self.activations,
            retirements=self.retirements, foregroundSlotStores=self.slot_stores,
            physicalXSteps=self.steps, finalLogicalEBytes=self.expected_e.hex(),
            releaseProof=False,
            scope=('One real X/E G1 append with declared prior calibration and independently specified nominal E geometry; immutable publication/activation fields checked; no old-tail replan, full/wrapped queue, calibration execution, sustained refill or global response proof'
                if self.append_e is not None else 'One real X-only G1 append during the declared prepared prefix; no old-tail replan, full/wrapped queue, E-command calibration, sustained refill or global response proof'))
