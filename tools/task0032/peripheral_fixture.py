"""Declared heater-off warm state for finite linked T1/E/PWM/OVF/RX traces.

Only the existing firmware instructions may publish samples, post ticks,
advance firmware time or complete an optional real-foreground thermal pass.
No boot reachability or global service claim. Hardware events never stand
in for executed services.
"""
from avr_peripherals import NormalTimer, WarmAdc
import hashlib
import math
import re
import struct

from thermal_layout import HEATER

PIN = (0x20, 0x23, 0x26, 0x29, 0x2c, 0x2f, 0x32, 0x100, 0x103, 0x106, 0x109)
VECTOR_BIT = {21: 2, 22: 4, 23: 1}


def ram_symbol(img, part):
    names = [n for n, a in img.symbols.items() if a >= 0x800200 and part in n]
    assert len(names) == 1, (part, names)
    return names[0]


def e_compare_sites(img):
    """Find the E owner's TCNT samples and the masked start's first W1C."""
    start_name, = [name for name in img.symbols if name.startswith('ExtrusionOutput::startTimer(')]
    samples = set()
    for name in (start_name, '__vector_21'):
        base = img.symbols[name]
        body = [pc for pc in range(base, base + img.sizes[name], 2) if pc in img.code]
        reads = [pc for pc in body if img.code[pc][1] == 'in'
                 and img.code[pc][2][1] == '0x26']
        assert len(reads) == (1 if name == start_name else 3), (img.board, name, reads)
        samples.update(reads)
        if name == start_name:
            first_clear, = [pc for pc in body if pc < min(reads)
                            and img.code[pc][1] == 'out' and img.code[pc][2][0] == '0x15']
    return samples, first_clear


def linked_watchdog_guard(img, read_pc):
    """Verify exact read-only guard instructions and the TCNT5 latch owner."""
    owners = [name for name in img.symbols if name.startswith('(anonymous namespace)::watchdogProgressLive()')]
    assert len(owners) == 1, ('progress read owner', owners, hex(read_pc))
    owner = owners[0]
    start = img.symbols[owner]
    # Reviewed linked helper on all four #1991 images. Exact instructions:
    # read OCR5A, coherent TCNT5, unsigned (OCR-counter-5)<12496,
    # check OCF5A and return 0/1. No write, call or persistent sample.
    # Pin its relative branch destinations and operands as well as opcodes.
    reviewed = bytes.fromhex(
        '809128019091290120912401309125010597821b930b803d904330f4'
        '8ab38695817091e08927089580e00895')
    assert img.sizes[owner] == len(reviewed)
    assert bytes(img.flash[start:start+len(reviewed)]) == reviewed, 'review progress-read helper'
    assert read_pc == start + 8, (img.board, 'progress read owner', hex(read_pc))
    return start


def linked_zero_duty_lease_guard(img, read_pc):
    """Recognize the linked frame guard and prove its all-off path.

    This is not a powered lease proof. Follow only the actual zero-duty
    branches, with the ready/nonfailed premise checked by the observer.
    No counter-dependent instruction, call or persistent store is reached
    after the coherent sample on this path. Reject another code shape.
    """
    owners=[n for n in img.symbols if n.startswith('(anonymous namespace)::checkHeaterLeases()')]
    if not any(img.symbols[n] <= read_pc < img.symbols[n]+img.sizes[n] for n in owners):
        return None
    assert len(owners)==1, ('lease read owner', owners)
    owner=owners[0];start=img.symbols[owner];ret=start+img.sizes[owner]-2
    duty=ram_symbol(img,'requestedDuty');channels=img.sizes[duty]-2
    assert channels in (2,3)
    def instruction(pc,size,op,*args):
        assert img.code[pc][:3]==(size,op,tuple(args)), ('lease zero-duty path',hex(pc),img.code[pc])
    def lds(pc,reg,addr):
        instruction(pc,4,'lds',reg,'0x%04X'%addr)
    def branch(pc,target):
        size,op,args,_=img.code[pc]
        assert size==2 and op=='breq' and len(args)==1
        assert args[0].startswith('.') and pc+2+int(args[0][1:])==target, ('lease duty branch',hex(pc),args)
    assert read_pc==start+16
    lds(start,'r24',img.addr(ram_symbol(img,'heaterLeaseReady')))
    instruction(start+4,2,'and','r24','r24');branch(start+6,ret)
    lds(start+8,'r25',img.addr(ram_symbol(img,'heaterLeaseFailed')))
    instruction(start+12,2,'cpse','r25','r1')
    # With r25==r1==0 the next single-word branch is skipped.
    assert img.code[start+14][:2]==(2,'rjmp')
    lds(read_pc,'r20',0x94);lds(read_pc+4,'r21',0x95)
    pc=read_pc+8
    for channel in range(channels):
        lds(pc,'r25',img.addr(duty)+channel)
        instruction(pc+4,2,'and','r25','r25')
        target=ret if channel+1==channels else pc+34
        branch(pc+6,target);pc=target
    instruction(ret,2,'ret')
    return channels


class WarmPeripherals:
    power = None
    twi = None
    lcd = None
    panel_bed_down = None
    panel_bed_up = None
    _masked_start_shadow = None

    def __init__(self, c, *, timer_phase=0, adc_phase=0, timer3_counter=0, adc_start_tie='reject',
                 foreground=False, timer_read_order='reject', twi_options=None, e_old_equality='reject',
                 panel_bed_down=None,panel_bed_up=None,powered_heater=False,accessory=None):
        assert 0 <= timer_phase < 256 and 0 <= timer3_counter <= 65535
        assert timer_read_order in ('reject','early-before-clock','late-after-clock')
        self.c = c
        self.foreground = foreground
        self.panel_bed_down = panel_bed_down
        self.panel_bed_up = panel_bed_up
        if panel_bed_down is not None and panel_bed_up is not None:
            assert foreground and panel_bed_down[1]<panel_bed_up[0]<panel_bed_up[1]
        panel=panel_bed_down if panel_bed_down is not None else panel_bed_up
        if panel is not None:
            assert foreground and 0 < panel[0] < panel[1]
        self.foreground_active = False
        self.twi = None
        if twi_options is not None:
            from twi_peripheral import WarmTwi, SingleShotAds
            assert foreground
            options = dict(twi_options)
            sensor = SingleShotAds(**options.pop('sensor', {}))
            self.twi = WarmTwi(sensor=sensor, **options)
            if self.twi.control_read_order!='reject':
                assert panel is not None
                # The single actual TWCR read in the linked service body;
                # LTO may outline the body behind its caller's busy guard.
                name, = [name for name in c.img.symbols
                         if re.fullmatch(r'TwiTransfer::service\(unsigned long\)(?: \[clone \.part\.\d+\])?',name)
                         and c.img.sizes[name]]
                entry=c.img.symbols[name]
                end=entry+c.img.sizes[name]
                self.twi_control_site, = [pc for pc,(size,op,args,_) in c.img.code.items()
                                          if entry<=pc<end and size==4 and op=='lds' and int(args[1],0)==0xbc]
        self.timer_read_order = timer_read_order
        self.timer_read_ties = []
        self.watchdog_resets = []
        self.deadline_writes = []
        self.t0 = NormalTimer(8, 64, timer_phase % 64, ocr=(0, 64), old_equality=e_old_equality)
        self.t3 = NormalTimer(16, 256, timer_phase, timer3_counter, (0, 0, 0))
        self.t5 = NormalTimer(16, 256, timer_phase, 0, (12500, 0, 0))
        self.adc = WarmAdc(adc_phase, start_tie=adc_start_tie)
        self.temp = {3: 0, 5: 0}
        self.arm_sites, self.start_clear = e_compare_sites(c.img)
        self._masked_start_shadow = None
        self.masked_start_coincidences = []
        self.services = {22: [], 23: []}
        self.current = None
        self.rearms = []
        self.gpio_writes = []
        self.names = {n: ram_symbol(c.img, n) for n in (
            'watchdogActive', 'watchdogStarted', 'heaterLeaseReady', 'heaterLeaseFailed',
            'elapsedMs', 'remainder', 'temperatureAdcCount', 'temperatureAdcSum',
            'temperatureAdcPosition', 'temperatureAdcReady', 'temperatureAdcValues',
            'temperatureAdcPublishedAt', 'heaterSampleState', 'requestedDuty',
            'scanTick', 'compensationTick', 'featureTick', 'temperatureTick')}
        # The linked addresses are fixed for this image. Read the live bytes on every check.
        self.addresses = {n: c.img.addr(symbol) for n, symbol in self.names.items()}
        for name in ('watchdogActive', 'watchdogStarted', 'heaterLeaseReady'):
            c.symput(self.names[name], 1)
        # Explicit already-running clocks; hardware OC pins are disconnected.
        config = {0x44: 0, 0x45: 3, 0x46: 0, 0x47: 0, 0x48: 64, 0x6e: 5,
                  0x90: 0, 0x91: 4, 0x92: 0, 0x71: 0,
                  0x120: 0, 0x121: 4, 0x122: 0, 0x73: 0,
                  0x35: 0, 0x38: 0, 0x3a: 0, 0x7a: 0xc7, 0x7b: 8, 0x7c: 0x45}
        for addr, value in config.items():
            c.mem[addr] = value
        if foreground:
            # Declared completed DMS trigger prehistory. Only the optional
            # TWI owner admits actual later transactions; old cases reject.
            c.mem[0xb8]=72;c.mem[0xb9]&=~3;c.mem[0xbb]=0x9c;c.mem[0xbc]=4
            c.mem[0x29]|=3;c.mem[0x2a]&=~3;c.mem[0x2b]|=3
        c.put(0x94, timer3_counter, 2)
        c.put(0x124, 0, 2)
        c.put(0x128, 12500, 2)
        self.lcd = None
        self.initial_clock = (self.get('elapsedMs', 4), self.get('remainder'))
        assert self.initial_clock == (0, 0)
        # All other interrupt sources are disabled in this explicit state.
        assert all(c.mem[a] == 0 for a in (0x3d,0x68,0x70,0x72,0xc9,0xd1,0x131))
        assert c.mem[0xc1] == 0x98 and not self.adc.control & 8
        # Stable released keys, as well as the existing motion/endstop inputs.
        keys = [(0x32, 5), (0x23, 5), (0x109, 7), (0x103, 2), (0x103, 4),
                (0x103, 5), (0x103, 6), (0x100, 7), (0x100, 2)]
        keys += [(0x2c, 3), (0x100, 3)] if c.img.board == 'RF1000' else [(0x23, 7), (0x100, 0)]
        for pin, bit in keys:
            c.mem[pin] |= 1 << bit
            c.mem[pin + 1] &= ~(1 << bit)
        self.wdi = (0x26, 0) if c.img.board == 'RF1000' else (0x20, 7)
        self.outputs = [(0x23, 4), (0x20, 5)]
        self.outputs += [(0x100, 5)] if c.img.board == 'RF1000' else [(0x2c, 2)]
        if c.img.board in ('RF2000', 'RF2000v2'):
            self.outputs.append((0x100, 6))
        # No standard build assigns X44 to the PWM ISR. PC5 must never
        # appear in the set of pins writable by a lower interrupt.
        # X45 has a separate foreground owner. Keep PF4 out of the PWM
        # and lower-IRQ masks, even when the case fan is fitted.
        if foreground and c.img.board in ('RF2000', 'RF2000v2', 'RF2000-X44'):
            c.mem[0x30] |= 0x10  # DDRF4, initialized output
            assert not c.mem[0x31] & 0x10
        # These two traces start after the menu/EEPROM owner has restored
        # the selected mode. A static pump starts high, Auto starts cold.
        self.accessory = accessory
        if accessory is not None:
            assert foreground and powered_heater and c.img.board == 'RF2000-X44'
            assert accessory in ('X19 On', 'X44 Auto')
            states = ram_symbol(c.img, 'AccessoryOutputs12_GLOBAL__N_16statesE')
            assert c.img.sizes[states] == 5 and not c.symget(states, 5)
            c.symput(states, 1 if accessory == 'X19 On' else 2, 1, 2 if accessory == 'X19 On' else 4)
            c.mem[0x21] |= 8     # DDRA3, X19
            c.mem[0x27] |= 0x30  # DDRC4/5, X42/X44
            assert not c.mem[0x22] & 8 and not c.mem[0x28] & 0x30
            if accessory == 'X19 On':
                c.mem[0x22] |= 8
        # No part-fan command. PoweredLease removes only its admitted heater.
        self.off_outputs = list(self.outputs)
        for pin, bit in self.outputs + [self.wdi]:
            c.mem[pin + 1] |= 1 << bit
            c.mem[pin + 2] &= ~(1 << bit)
        if panel is not None:
            from mesh_lcd_gpio import PanelLcd
            self.lcd = PanelLcd(c)
        # startWatchdog's immediate ping has left WDI high in this warm state.
        c.mem[self.wdi[0] + 2] |= 1 << self.wdi[1]
        channels = [n for n, a in c.img.symbols.items()
                    if a < 0x40000 and 'temperatureAdcChannels' in n]
        assert len(channels) == 1
        name = channels[0]
        count = c.img.sizes[name]
        self.channels = list(c.img.flash[c.img.symbols[name]:c.img.symbols[name] + count])
        assert self.channels[0] == 13
        assert count == c.img.sizes[self.names['temperatureAdcReady']]
        self.initial = dict(sharedTimerPrescalerPhase=timer_phase, adcPrescalerPhase=adc_phase,
                            timer0Counter=0, timer3Counter=timer3_counter, timer5Counter=0,
                            timer0Ocr=[0, 64], timer3Ocr=[0, 0, 0], timer5Ocr=[12500, 0, 0],
                            timerFlags=[0, 0, 0], timerMasks=[5, 0, 0],
                            elapsedMs=0, remainder=0, adcChannels=self.channels, adcStartTieOrder=adc_start_tie,
                            channelInput10bit=512, adcState='first useful conversion requested; dummy discarded',
                            gpio={hex(p): dict(input=c.mem[p], direction=c.mem[p+1], output=c.mem[p+2])
                                  for p in PIN}, watchdogPermissionTicks=12500)
        if foreground or timer_read_order != 'reject':
            self.initial['timer16ReadOrder']=timer_read_order
        if foreground:
            self.initial['powerScope']='heaters off; actual cooler control allowed'
        if powered_heater:
            assert foreground and panel is not None
            from mesh_powered import PoweredLease
            self.power=PoweredLease(self)

    def check_cooling_rise(self, pc, addr, changed, value):
        """Prove the foreground writer and fresh hot E0 premise at each Auto edge."""
        c = self.c
        img = c.img
        assert self.foreground and self.foreground_active and self.current is None
        assert img.board in ('RF2000', 'RF2000v2', 'RF2000-X44')
        if addr == 0x28:
            assert self.accessory == 'X44 Auto'
            states = ram_symbol(img, 'AccessoryOutputs12_GLOBAL__N_16statesE')
            assert c.symget(states, 1, 4) == 2
            bit = 5
        else:
            assert addr == 0x31
            bit = 4
        assert changed == 1 << bit and value & changed and c.mem[addr-1] & changed
        fan = 'CaseFan::service()'
        owner = 'Extruder::manageTemperatures()'
        assert img.symbols[fan] <= pc < img.symbols[fan] + img.sizes[fan]
        assert img.code[pc][:3] == (2, 'sbi', (f'0x{addr-0x20:02x}', str(bit)))
        assert c.return_stack
        call = c.return_stack[-1] - 4
        assert img.symbols[owner] <= call < img.symbols[owner] + img.sizes[owner]
        assert img.code[call][:2] == (4, 'call') and int(img.code[call][2][0], 0) == img.symbols[fan]
        mode = ram_symbol(img, 'CaseFan12_GLOBAL__N_18selectedE')
        assert img.sizes[mode] == 1 and c.symget(mode, 1) == 2  # Auto
        ledger = ram_symbol(img, 'ThermalEmergency12_GLOBAL__N_16ledgerE')
        assert not any(c.mem[img.addr(ledger):img.addr(ledger) + img.sizes[ledger]])
        readings = ram_symbol(img, 'controllerReadings')
        assert img.sizes[readings] == 5 * (img.sizes['tempController'] // 2)
        assert c.symget(readings, 1, 4) == 2  # ReadingState::Control
        age = (self.get('elapsedMs', 4) - c.symget(readings, 4)) & 0xffffffff
        assert age <= 100
        e0 = c.get(img.addr('tempController'), 2)
        assert c.mem[e0 + HEATER['pwmIndex']] == 0 and c.mem[e0 + HEATER['sensorType']]
        start = e0 + HEATER['currentTemperatureC']
        temperature = struct.unpack('<f', bytes(c.mem[start:start + 4]))[0]
        assert math.isfinite(temperature) and temperature > 50.0

    def get(self, name, size=1):
        return self.c.get(self.addresses[name], size)

    def advance(self, now):
        self.t0.advance(now)
        self.t3.advance(now)
        self.t5.advance(now)
        self.adc.advance(now)
        if self.power is not None:self.power.check_live()
        if self._masked_start_shadow is not None:
            shadow, row = self._masked_start_shadow
            assert not self.c.flag(7) and not self.c.mem[0x6e] & 2, (
                'masked-start ordering observed before convergence', row, now)
            shadow.advance(now)
            assert self.t0.events[2][-1] == shadow.events[2][-1] == row['cycle'], (
                'another E match before masked-start convergence', row, now)
        if self.twi is not None:
            self.twi.advance(now)

    @property
    def e_due(self):
        return self.t0.due(2) if self.c.mem[0x6e] & 2 else None

    def select(self):
        eligible = self.t0.flags & self.c.mem[0x6e]
        if not eligible:
            return None
        return next((v for v in (21, 22, 23) if eligible & VECTOR_BIT[v]), None)

    @property
    def next_interrupt(self):
        return min(self.t0.due(bit) for bit in (1, 2, 4) if self.c.mem[0x6e] & bit)

    def acknowledge(self, vector, now):
        assert self._masked_start_shadow is None, 'IRQ before masked-start convergence'
        bit = VECTOR_BIT[vector]
        assert self.t0.flags & bit
        first = self.t0.pending[bit]
        self.t0.clear(bit, now, 'vector-' + str(vector))
        if vector == 23:
            assert now - first < 16384, 'lost overflow outside loss-free fixture'
        if vector in (22, 23):
            assert self.current['vector'] == vector
            self.current['acknowledge'] = now

    def begin(self, vector, now):
        assert vector in (22, 23) and self.current is None
        self.current = dict(vector=vector, start=now, due=self.t0.pending[VECTOR_BIT[vector]],
                            clockBefore=(self.get('elapsedMs', 4), self.get('remainder')))
        # A later publication of the tied channel must copy the previous
        # batch's start, not a value read back from the destination itself.
        if self.power is not None and vector==22:self.power.begin_pwm(self.current)
        self.batch_start_before_pwm = None
        if vector==22 and not self.foreground and any(
                'sampleStampPublished' in tie for tie in self.timer_read_ties):
            self.batch_start_before_pwm = self.c.symget(ram_symbol(self.c.img,'heaterBatchStart'),2)

    def finish(self, vector, now):
        self.advance(now)
        row = self.current
        assert row is not None and row['vector'] == vector
        if vector == 22:
            assert 'rearm' in row
            if self.power is not None:self.power.finish_pwm(row,now)
            if not self.foreground and self.timer_read_ties:
                for tie in self.timer_read_ties:
                    if tie['timer']==5:
                        if row['start'] <= tie['firstCycle'] < now:
                            # This is the PWM frame's live-progress guard,
                            # not a Timer3 ADC batch stamp. Its OCR5A is
                            # unchanged in this ISR-only warm fixture.
                            linked_watchdog_guard(self.c.img,int(tie['readPc'],16))
                            assert not self.deadline_writes and not self.watchdog_resets
                            assert self.t5.ocr==self.initial['timer5Ocr']
                            assert not self.t5.flags&2 and not self.t5.events[2]
                            early=self.t5.counter_at(tie['firstCycle']-1)
                            late=self.t5.counter_at(tie['lastCycle'])
                            assert row['start'] <= tie['firstCycle'] < tie['lastCycle'] < now
                            assert (early,late)==(tie['beforeClock'],tie['afterClock'])
                            assert (late-early)&65535==1
                            before=self.timer_read_order=='early-before-clock'
                            assert tie['selected']==(early if before else late)
                            assert tie['clockOrder']==('before' if before else 'after')
                            assert tie['logicalAccessBoundary']==(tie['firstCycle'] if before else tie['lastCycle'])
                            deadline=self.t5.ocr[0]
                            left=[(deadline-sample)&65535 for sample in (early,late)]
                            assert self.initial['watchdogPermissionTicks']==12500
                            assert all(4<v<=12500 for v in left)
                            tie.update(guardIsrStart=row['start'],guardIsrReturn=now,
                                       guardDeadline=deadline,guardEarlyLeft=left[0],guardLateLeft=left[1])
                        continue
                    assert tie['timer']==3
                    if 'zeroDutyLeaseReadPc' in tie:
                        if row['start'] <= tie['firstCycle'] < now:
                            # This TCNT3 sample is discarded by the linked
                            # all-off frame guard, not published as ADC data.
                            channels=linked_zero_duty_lease_guard(self.c.img,int(tie['zeroDutyLeaseReadPc'],16))
                            assert channels<=len(self.channels)<=channels+1
                            assert self.get('heaterLeaseReady')==1 and not self.get('heaterLeaseFailed')
                            assert self.c.mem[0x71]==0 and not self.get('requestedDuty',channels)
                            assert row['start'] <= tie['firstCycle'] < tie['lastCycle'] < now
                            early=self.t3.counter_at(tie['firstCycle']-1)
                            late=self.t3.counter_at(tie['lastCycle'])
                            assert (early,late)==(tie['beforeClock'],tie['afterClock'])
                            assert (late-early)&65535==1
                            before=self.timer_read_order=='early-before-clock'
                            assert tie['selected']==(early if before else late)
                            assert tie['clockOrder']==('before' if before else 'after')
                            assert tie['logicalAccessBoundary']==(tie['firstCycle'] if before else tie['lastCycle'])
                            # A coincident actual ADC publication needs its
                            # own separate stamp witness, not this proof.
                            assert len(self.adc.reads)//32==tie['adcReadCount']//32
                            assert self.c.symget(ram_symbol(self.c.img,'heaterBatchStart'),2)==tie['batchStampBefore']
                            assert self.c.symget(ram_symbol(self.c.img,'heaterSampleStamp'),2*len(self.channels))==tie['sampleStampsBefore']
                            tie.update(leaseCheckIsrStart=row['start'],leaseCheckIsrReturn=now)
                        continue
                    if row['start'] <= tie['firstCycle'] < now:
                        assert self.c.symget(ram_symbol(self.c.img,'heaterBatchStart'),2)==tie['selected']
                        tie['batchIsrStart'],tie['batchIsrReturn']=row['start'],now
                    elif 'batchIsrReturn' in tie:
                        reads=self.adc.reads
                        if reads and len(reads)%32==0 and row['start'] <= reads[-1]['highCycle'] < now:
                            channel=self.channels.index(reads[-1]['channel'])
                            stamp=self.c.symget(ram_symbol(self.c.img,'heaterSampleStamp'),2,2*channel)
                            if 'sampleStampPublished' not in tie:
                                assert stamp==tie['selected']
                                tie.update(sampleStampPublished=now,sampleStampIndex=channel)
                            elif channel==tie['sampleStampIndex']:
                                expected=self.batch_start_before_pwm
                                assert expected is not None and expected!=tie['selected']
                                assert stamp==expected, ('replacement ADC timestamp',channel,stamp,expected)
                                tie['sampleStampReplacement']=dict(adcHighCycle=reads[-1]['highCycle'],
                                    isrReturn=now,stamp=expected)
        else:
            ms, fraction = row['clockBefore']
            assert self.get('elapsedMs', 4) == (ms + 1 + (fraction + 3 >= 125)) & 0xffffffff
            assert self.get('remainder') == (fraction + 3) % 125
        row['end'] = now
        self.services[vector].append(row)
        self.current = None

    def read(self, addr, now, end, operation=None, pc=None):
        """Return None for non-owned registers; never delegate owned timers."""
        if addr >= 0x200 or addr < 32:
            return None
        self.advance(now)
        if self.twi is not None and addr in (0xb8, 0xb9, 0xbb, 0xbc):
            assert self.foreground_active and self.current is None, 'TWI read outside actual foreground'
            allow=False
            if addr==0xbc and self.twi.control_read_order!='reject' and pc==self.twi_control_site:
                # A stack-owned EEPROM transfer, not the independent ADS
                # gauge object. No other MMIO access gains an exemption.
                owner=self.c.symget('TwiTransfer::active_',2)
                allow=(self.c.sp<owner<=0x21ff-11
                       and self.c.mem[owner+7] in self.twi.eeprom.addresses)
                if allow:assert operation=='lds' and end==now+1
            return self.twi.read(addr, now, end, allow_control_tie=True) if allow else self.twi.read(addr, now, end)
        if addr in PIN:
            assert not (self.twi is not None and addr == 0x29), 'TWI line sampling outside byte model'
            direction = self.c.mem[addr + 1]
            inputs = self.c.mem[addr]
            if addr == 0x103:
                for window,mask in ((self.panel_bed_down,0x10),(self.panel_bed_up,0x04)):
                    if window is None:continue
                    start,release=window
                    assert not direction&mask
                    inputs=(inputs&~mask) if start<=now<release else (inputs|mask)
                    assert not (now<start<=end or now<release<=end), 'panel edge overlaps read'
            return (inputs & ~direction) | (self.c.mem[addr + 2] & direction)
        if addr in (0x35, 0x38, 0x3a):
            assert addr != 0x35 or self._masked_start_shadow is None, (
                'read of possibly differing Timer0 flags before convergence', now, pc)
            return {0x35: self.t0, 0x38: self.t3, 0x3a: self.t5}[addr].flags
        if addr == 0x46:
            return self.t0.counter
        if addr in (0x47, 0x48):
            return self.t0.ocr[addr - 0x47]
        if 0x78 <= addr <= 0x7c:
            if addr == 0x78:
                assert self.adc.control & 0xd0 == 0x90, 'ADC result read without completed conversion'
            return self.adc.read(addr, now, end)
        for number, low, timer in ((3, 0x94, self.t3), (5, 0x124, self.t5)):
            if addr == low:
                early=timer.counter_at(max(0,now-1));late=timer.counter_at(end)
                sample=timer.counter
                if early != late:
                    assert self.timer_read_order != 'reject', (
                        'TCNT transition inside read interval', number, now, end)
                    assert operation=='lds' and end==now+1, 'timer read sensitivity requires one two-cycle LDS'
                    assert (late-early)&65535 == 1, 'more than one timer edge inside read'
                    sample=early if self.timer_read_order=='early-before-clock' else late
                    self.timer_read_ties.append(dict(timer=number,firstCycle=now,lastCycle=end,
                        beforeClock=early,afterClock=late,selected=sample,
                        logicalAccessBoundary=now if self.timer_read_order=='early-before-clock' else end,
                        clockOrder='before' if self.timer_read_order=='early-before-clock' else 'after'))
                    if number == 5 and pc is not None:
                        self.timer_read_ties[-1]['readPc'] = hex(pc)
                    if number==3 and pc is not None and not self.foreground:
                        channels=linked_zero_duty_lease_guard(self.c.img,pc)
                        if channels is not None:
                            assert self.current is not None and self.current['vector']==22
                            assert not self.c.flag(7) and self.c.r[1]==0
                            assert channels<=len(self.channels)<=channels+1
                            assert self.get('heaterLeaseReady')==1 and not self.get('heaterLeaseFailed')
                            assert self.c.mem[0x71]==0 and not self.get('requestedDuty',channels)
                            self.timer_read_ties[-1].update(zeroDutyLeaseReadPc=hex(pc),
                                adcReadCount=len(self.adc.reads),
                                batchStampBefore=self.c.symget(ram_symbol(self.c.img,'heaterBatchStart'),2),
                                sampleStampsBefore=self.c.symget(ram_symbol(self.c.img,'heaterSampleStamp'),2*len(self.channels)))
                # This pure counter preview never advances the hardware clock
                # or its flags past now. CPU execution reaches end before the
                # next boundary. Both bytes come from the same declared latch.
                if number==3 and self.power is not None:self.power.counter_read(pc,sample,now)
                self.temp[number] = sample >> 8
                return sample & 255
            if addr == low + 1:
                return self.temp[number]
            if low + 4 <= addr < low + 10:
                offset = addr - low - 4
                return (timer.ocr[offset // 2] >> (8 * (offset % 2))) & 255
        allowed = {p+1 for p in PIN} | {p+2 for p in PIN} | {
            0x36,0x44,0x45,0x6e,0x6f,0x71,0x73,0x84,0x85,0x88,0x89,
            0x5b,0x5c,0x5d,0x5e,0x5f,0x90,0x91,0x92,0x120,0x121,0x122}
        assert addr >= 0x200 or addr < 32 or addr in allowed, ('unsupported MMIO read', hex(addr))
        return None

    def write(self, addr, value, now, pc=None):
        if addr >= 0x200 or addr < 32:
            return False
        self.advance(now)
        if self.twi is not None and addr in (0xb8, 0xb9, 0xbb, 0xbc):
            assert self.foreground_active and self.current is None, 'TWI write outside actual foreground'
            self.twi.write(addr, value, now)
            return True
        if self.power is not None and addr in (0x98,0x99):
            self.power.ocr_write(addr,value,now,pc)
            return True
        if self.foreground_active:
            allowed={0x38,0x71,0x128,0x129,0x5b,0x5c,0x5d,0x5e,0x5f}|{p+2 for p in PIN}
            assert addr in allowed, ('foreground changed another MMIO owner',hex(addr))
        assert addr!=0x3a, 'runtime Timer5 flag clear outside warm model'
        if self.current is not None and addr < 0x200:
            allowed={0x5b,0x5c,0x5d,0x5e,0x5f}
            if self.current['vector']==22:
                allowed |= {0x38,0x48,0x7a,0x7b,0x7c} | {p+2 for p in PIN}
            assert addr in allowed, ('lower IRQ changed another MMIO owner',self.current['vector'],hex(addr))
        if addr in (0x35, 0x38, 0x3a):
            if addr==0x38 and self.power is not None:self.power.clear(value,now,pc)
            if addr == 0x35 and self._masked_start_shadow is not None:
                shadow, row = self._masked_start_shadow
                assert value == 2 and pc != self.start_clear and 'retarget' in row, (
                    'masked-start alternative requires the second W1C', row, now, pc)
                row['secondClearCycle'] = now
                row['secondClearPc'] = hex(pc)
                row['beforeSecondClear'] = [
                    dict(flags=t.flags, pending=dict(t.pending), coalesced=dict(t.coalesced))
                    for t in (self.t0, shadow)]
                self.t0.clear(2, now, 'W1C')
                shadow.clear(2, now, 'W1C')
                # No flag read or interrupt admission occurred, and no new
                # A event occurred. Both actual timer states must converge;
                # retain distinct histories instead of normalizing a report.
                for field in ('now', 'ticks', 'ocr', 'flags', 'pending', 'events', 'retained_matches'):
                    assert getattr(self.t0, field) == getattr(shadow, field), (field, row)
                assert not self.t0.flags & 2 and self.t0.next_flag(2) == shadow.next_flag(2) > now
                row.update(nextFlagCycle=self.t0.next_flag(2),
                           clearHistories=[t.clears[row['clearHistoryStart']:] for t in (self.t0, shadow)],
                           coalescedAfter=[dict(t.coalesced) for t in (self.t0, shadow)],
                           convergedBeforeEnable=True, releaseProof=False)
                self.masked_start_coincidences.append(row)
                self._masked_start_shadow = None
            elif (addr == 0x35 and value == 2 and pc == self.start_clear
                  and self.t0.events[2] and self.t0.events[2][-1] == now):
                assert not self.c.flag(7) and not self.c.mem[0x6e] & 2
                import copy
                shadow = copy.deepcopy(self.t0)
                row = dict(cycle=now, firstClearPc=hex(pc), oldOcr=self.t0.ocr[0],
                           counter=self.t0.counter, previousPending=self.t0.pending[2],
                           clearHistoryStart=len(self.t0.clears),
                           orders=['clear-wins', 'event-wins'])
                self.t0.clear(2, now, 'W1C', masked_start_order='clear-wins')
                shadow.clear(2, now, 'W1C', masked_start_order='event-wins')
                assert not self.t0.flags & 2 and shadow.flags & 2
                self._masked_start_shadow = shadow, row
            else:
                timer = {0x35: self.t0, 0x38: self.t3, 0x3a: self.t5}[addr]
                try:
                    timer.clear(value, now, 'W1C')
                except AssertionError as error:
                    raise AssertionError((str(error), 'linked W1C',
                        getattr(self.c.img, 'board', None), hex(pc) if pc is not None else None,
                        hex(addr), value, timer.counter, timer.ocr, self.c.mem[0x6e],
                        self.c.flag(7), self.start_clear)) from error
        elif addr in (0x47, 0x48):
            if addr == 0x48:
                row = self.current
                assert row is not None and row['vector'] == 22 and 'rearm' not in row
                assert value == (self.t0.ocr[1] + 64) & 255
                delay = now - row['due']
                assert 0 < delay < 4032, ('PWM strict pre-equality rearm outside model', delay)
                row['rearm'] = now
                self.rearms.append(delay)
            self.t0.write_ocr(addr - 0x47, value, now)
            if self._masked_start_shadow is not None:
                shadow, row = self._masked_start_shadow
                assert addr == 0x47 and 'retarget' not in row, (row, now)
                shadow.write_ocr(0, value, now)
                row['retarget'] = dict(cycle=now, pc=hex(pc), ocr=value)
        elif addr == 0x6e:
            assert self._masked_start_shadow is None, 'enable before masked-start convergence'
            assert value in (5, 7)
            self.c.mem[addr] = value
        elif addr in (0x71, 0x73):
            if addr==0x71 and self.power is not None:self.power.mask_write(value,now,pc)
            else:
                assert value == 0
                self.c.mem[addr] = value
        elif addr in (0x128,0x129):
            assert self.foreground and self.foreground_active and not self.c.flag(7)
            if addr==0x129:
                self.temp[5]=value
            else:
                deadline=self.temp[5]*256+value
                self.t5.write_ocr(0,deadline,now)
                self.deadline_writes.append(dict(cycle=now,value=deadline))
                if pc is not None:
                    self.deadline_writes[-1]['writePc'] = hex(pc)
        elif addr in (0x7a, 0x7b, 0x7c):
            self.adc.write(addr, value, now)
        else:
            # Only known motion-owned timer MMIO and GPIO may escape this
            # adapter. Runtime timer/ADC/reset/clock reconfiguration fails.
            allowed = {p + 2 for p in PIN} | {0x36, 0x6f, 0x88, 0x89, 0x5b, 0x5c, 0x5d, 0x5e, 0x5f}
            assert addr >= 0x200 or addr < 32 or addr in allowed, ('unsupported MMIO write', hex(addr))
            if addr == 0x6f:
                assert value in (0,2), 'unsupported Timer1 enable'
            if self.current is not None:
                assert addr != 0x36, 'lower IRQ changed Timer1 flag'
            lcd = False
            if self.lcd is not None and self.foreground_active and addr in {p + 2 for p in PIN}:
                assert self.current is None
                lcd = self.lcd.write(addr,value,now,pc)
            if addr in {p + 2 for p in PIN} and self.c.mem[addr] != value:
                changed=self.c.mem[addr]^value
                if self.current is not None:
                    allowed_bits=sum(1<<b for p,b in self.outputs+[self.wdi] if p+2==addr)
                    assert self.current['vector']==22 and not changed & ~allowed_bits, (
                        'lower IRQ changed another GPIO owner', self.current['vector'],hex(addr),changed)
                cooling = (addr == 0x31 and changed & 0x10) or (self.accessory == 'X44 Auto' and addr == 0x28 and changed & 0x20)
                if cooling:
                    self.check_cooling_rise(pc, addr, changed, value)
                if self.foreground_active and not lcd:
                    allowed_bits=sum(1<<b for p,b in self.outputs if p+2==addr)
                    if cooling:
                        allowed_bits |= changed  # exact single-bit rise verified above
                    if self.power is not None and self.c.img.board=='RF1000' and addr==0x25 and changed&128:
                        assert self.power.thermal<=pc<self.power.thermal_end and self.c.mem[0x24]&128
                        allowed_bits|=128 # RF1000 temperature demand LED, not a heater
                    assert not changed & ~allowed_bits, ('foreground changed unrelated GPIO',hex(addr),changed)
                assert all(not value & (1<<b) for p,b in self.off_outputs if p+2==addr), 'heater/part-fan-off fixture drove power'
                self.gpio_writes.append((now, addr, self.c.mem[addr], value))
            return False
        if addr in (0x35, 0x47, 0x48, 0x6e):
            self.c.timer_writes.append((self.c.cy, addr, value))
        return True

    def watchdog_reset(self,now,pc):
        assert self.foreground and self.foreground_active and self.current is None
        self.advance(now)
        assert self.deadline_writes and self.deadline_writes[-1]['cycle']<now
        assert not self.t5.flags&2, 'WDR after sticky progress expiry'
        assert 4<((self.t5.ocr[0]-self.t5.counter)&65535)<=12500, 'WDR without live guarded permission'
        assert self.get('watchdogActive') and self.get('watchdogStarted')
        self.watchdog_resets.append(dict(cycle=now,pc=hex(pc),counter=self.t5.counter,
            deadline=self.t5.ocr[0],flags=self.t5.flags))

    def compare_batch_stamp(self, state):
        """Check the selected TCNT3 value before comparing the rest of the CPU and SRAM."""
        # A Timer5 guard tie is permitted only with both live outcomes
        # independently checked at vector return; it does not change any
        # timestamp and receives no SRAM normalization.
        assert all('guardIsrReturn' in t for t in self.timer_read_ties if t['timer']==5)
        # Lease frame guards do not publish stamps either. Require their
        # validated return and leave *all* SRAM bytes in the comparison.
        assert all('leaseCheckIsrReturn' in t for t in self.timer_read_ties if 'zeroDutyLeaseReadPc' in t)
        stamp_ties=[t for t in self.timer_read_ties if t['timer']==3 and 'zeroDutyLeaseReadPc' not in t]
        if stamp_ties:
            # Retain the single ADC timestamp normalization contract.
            tie,=stamp_ties
            batches=self.adc.reads[31::32]
            i,=(i for i,b in enumerate(batches)
                if tie['batchIsrStart'] <= b['highCycle'] < tie['firstCycle'])
            # publishHeaterSample timestamps the next batch from the start
            # of its conversion window. Confirm the receiving channel from
            # the observed ADC input and the actual publication at ISR return.
            following=batches[i+1]
            assert tie['batchIsrReturn'] < following['highCycle'] < tie['sampleStampPublished']
            channel=self.channels.index(following['channel'])
            assert tie['sampleStampIndex']==channel
            name=ram_symbol(self.c.img,'heaterSampleStamp')
            assert self.c.img.sizes[name]==2*len(self.channels)
            addr=self.c.img.addr(name)+2*channel
            tie.update(sampleStampAddress=hex(addr),nextBatchAdcHigh=following['highCycle'])
            later=[b for b in batches[i+2:] if b['channel']==following['channel']]
            if later:
                # The original tied value was checked at its publication.
                # Require the actual final replacement, independently
                # checked against the batch start at the last publication.
                # No byte of the final CPU/SRAM is normalized in this case.
                assert 'sampleStampReplacement' in tie, 'missing ADC stamp replacement witness'
                replacement=tie['sampleStampReplacement']
                assert replacement['stamp']!=tie['selected']
                assert tie['sampleStampPublished'] < later[-1]['highCycle'] < replacement['isrReturn']
                assert replacement['adcHighCycle']==later[-1]['highCycle']
                assert self.c.get(addr,2)==replacement['stamp']
            else:
                assert 'sampleStampReplacement' not in tie
                assert self.c.get(addr,2)==tie['selected']
                # Only this independently checked word is replaced in the
                # comparison copy. Each original final state retains its hash.
                state[addr-0x200:addr-0x200+2]=tie['beforeClock'].to_bytes(2,'little')
        return hashlib.sha256(state).hexdigest()

    def report(self, now):
        self.advance(now)
        assert self._masked_start_shadow is None, 'unfinished masked-start alternative'
        assert self.current is None and self.select() is None
        assert not self.t0.coalesced[1] and not self.t0.coalesced[4]
        assert not self.adc.locked and not self.adc.lost_locked
        assert not self.get('heaterLeaseFailed') and self.c.mem[0x73]==0
        if self.power is None:
            assert self.c.mem[0x71]==0
            duty = self.names['requestedDuty']
            assert not self.c.symget(duty, self.c.img.sizes[duty])
        assert all(not self.c.mem[p+2] & (1 << b) for p, b in self.off_outputs)
        count = len(self.adc.reads)
        assert count >= 64 * len(self.channels)
        assert [x['channel'] for x in self.adc.reads] == [self.channels[(i // 32) % len(self.channels)] for i in range(count)]
        assert all(x['value'] == 512 and x['highCycle'] is not None for x in self.adc.reads)
        assert self.get('temperatureAdcCount') == count % 32
        assert self.get('temperatureAdcSum', 2) == (count % 32) * 512
        assert self.get('temperatureAdcPosition') == (count // 32) % len(self.channels)
        assert self.get('temperatureAdcReady', len(self.channels)) == int.from_bytes(bytes([1])*len(self.channels), 'little')
        assert self.get('temperatureAdcValues', 2*len(self.channels)) == int.from_bytes(bytes([0,8])*len(self.channels), 'little')
        completed = len(self.services[23])
        assert (1000*self.get('elapsedMs', 4) + 8*self.get('remainder')) & 0xffffffff == (1024*completed) & 0xffffffff
        pwm = len(self.services[22])
        assert pwm >= 400
        if not self.foreground:
            assert all(self.get(n) for n in ('scanTick', 'compensationTick', 'featureTick', 'temperatureTick'))
        assert self.c.symget('__vector_22::counter100Periodical', 2) == pwm % 391
        assert self.c.symget('__vector_22::counter10Periodical') == pwm % 39
        port, bit = self.wdi[0] + 2, self.wdi[1]
        wdi = [(t, (new >> bit) & 1) for t, p, old, new in self.gpio_writes if p == port and (old ^ new) & (1 << bit)]
        assert len(wdi) == (pwm // 125)*2 + int(pwm % 125 >= 62)
        assert [v for _, v in wdi] == [i % 2 for i in range(len(wdi))]
        final_state=bytearray(self.c.mem[0x200:])+bytes(self.c.r)+bytes([self.c.sreg])+self.c.sp.to_bytes(2,'little')
        result=dict(initialState=self.initial, timer0=self.t0.report(), timer3=self.t3.report(),
                    timer5=self.t5.report(), adc=self.adc.report(),
                    actualPwmServices=self.services[22], actualOverflowServices=self.services[23],
                    maximumObservedPwmRearmCycles=max(self.rearms), watchdogOutputEdges=wdi,
                    elapsedMs=self.get('elapsedMs', 4), fractionalRemainder=self.get('remainder'),
                    adcSamplesConsumed=count, adcBatchesPublished=count // 32,
                    heaterSampleState=list(self.c.mem[self.c.img.addr(self.names['heaterSampleState']):
                                                       self.c.img.addr(self.names['heaterSampleState'])+len(self.channels)]),
                    pendingTicks={n: bool(self.get(n)) for n in ('scanTick','compensationTick','featureTick','temperatureTick')},
                    foregroundCompletions=0, stopCycle=now, releaseProof=False,
                    finalGpio={hex(p): dict(direction=self.c.mem[p+1],output=self.c.mem[p+2]) for p in PIN},
                    finalCpuAndSramSha256=hashlib.sha256(final_state).hexdigest(),
                    scope='Finite warm heater/fan-off fixture; actual ISR time/sample/tick state, no boot, foreground, thermal or global response proof')
        if self.masked_start_coincidences:
            result['maskedStartClearCoincidences'] = self.masked_start_coincidences
        if self.foreground or self.timer_read_order != 'reject':
            result['timer16ReadCoincidences']=self.timer_read_ties
        if not self.foreground and self.timer_read_order!='reject':
            result['finalCpuAndSramWithEarlyStampSha256']=self.compare_batch_stamp(final_state)
        if self.foreground:
            result.update(watchdogResetInstructions=self.watchdog_resets,timer5DeadlineWrites=self.deadline_writes,
                scope='Finite conditional warm heater-off main fixture; actual services; no boot, powered lease, WDT reset or global response proof')
            result.pop('foregroundCompletions')
        if self.twi is not None:
            result['actualTwi'] = self.twi.report(now)
        if self.lcd is not None:
            result['actualPanelLcd'] = self.lcd.report()
        if self.accessory is not None:
            water = self.accessory == 'X19 On'
            assert bool(self.c.mem[0x22] & 8) == water
            assert self.c.mem[0x28] & 0x30 == (0 if water else 0x20)
            assert self.c.mem[0x31] & 0x10 and not self.c.mem[0x2e] & 0x20
            edges = [(t, a, old ^ new) for t, a, old, new in self.gpio_writes
                     if (old ^ new) & {0x22:8, 0x28:0x30, 0x31:0x10, 0x2e:0x20}.get(a, 0)]
            assert [(a, mask) for _, a, mask in edges] == ([] if water else [(0x28, 0x20)]) + [(0x31, 0x10)]
            result['accessory'] = dict(setting=self.accessory, risingEdges=edges, mainsOn=False)
        if self.power is not None:
            result['actualPoweredLease']=self.power.report()
            result['scope']='finite conditional powered hotend0 main fixture; actual nonexpired lease, no boot or expiry interrupt'
        return result
