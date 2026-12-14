"""Finite powered mesh replay: actual ADC, PID, lease grants and GPIO.

Only one declared hotend may heat. No expired armed Timer3 event is in
this domain: encountering one fails instead of suppressing an interrupt.
All timed grants, clears and output changes are actual linked instructions.
"""
import struct
from thermal_layout import HEATER, TUNE_START,TUNE_END
from peripheral_fixture import ram_symbol
from mesh_live_linked import MeshLiveWitness,ReadyAtAddressStart,PRESS,MAXIMUM_RATE,SEGMENT_SLOTS
from mesh_host_credit import CreditHost
from command_foreground import checked_frames
from nested_e_linked import MotionPathCharge,receiver_bounds,transmitter_bounds,trial
from usart_rx import UsartRx
from usart_tx import replay_store_orders
from mesh_profile_seed import off_seed


class PoweredLease:
    def __init__(self,p):
        self.p=p;self.c=c=p.c
        self.set_start=c.img.find('HAL::setHeaterDuty(')
        self.set_end=self.set_start+next(c.img.sizes[n] for n,a in c.img.symbols.items() if a==self.set_start and n.startswith('HAL::setHeaterDuty('))
        self.pwm=c.img.addr('__vector_22::pwm_count_heater')
        self.pos=c.img.addr('__vector_22::pwm_pos_set')
        self.duty=c.img.addr(p.names['requestedDuty']);self.duty_size=c.img.sizes[p.names['requestedDuty']]
        self.state=c.img.addr(p.names['heaterSampleState'])
        self.stamp=c.img.addr(ram_symbol(c.img,'heaterSampleStamp'))
        self.grant=c.img.addr(ram_symbol(c.img,'heaterGrantProgress'))
        self.cookie=c.img.addr(ram_symbol(c.img,'heaterResetCookie'))
        self.deadlines=[];self.masks=[];self.clears=[];self.edges=[];self.grants=[];self.min_left=12500
        self.reserved=None;self.consumed=None;self.last_read=None;self.high=None
        # Already running heater PWM phase, previously all off. First
        # positive frame expected ~105ms, inside this EEPROM operation.
        assert c.mem[self.pwm]==c.mem[self.pos]==0 and c.mem[self.duty]==0
        c.mem[self.pwm]=204
        p.off_outputs.remove((0x23,4))
        self.thermal=c.img.find('Extruder::manageTemperatures()')
        self.thermal_end=self.thermal+c.img.sizes['Extruder::manageTemperatures()']
        if c.img.board=='RF1000':
            c.mem[0x24]|=128 # stock LED_PIN=13, separate indication
            p.initial['gpio']['0x23']['direction']=c.mem[0x24]
        self.revoke=c.img.find('revokeHeaterLocked(')
        self.revoke_end=self.revoke+next(c.img.sizes[n] for n,a in c.img.symbols.items() if a==self.revoke and n.startswith('revokeHeaterLocked('))
        p.initial.update(powerScope='conditional calibrated hotend0 demand, all other heat/fan outputs off except allowed cooler',initialHeaterPwmPhase=204)

    def in_set(self,pc):return pc is not None and self.set_start<=pc<self.set_end

    def check_live(self):
        c=self.c;p=self.p
        assert not c.mem[0x71]&~2
        if c.mem[0x71]&2:
            left=(p.t3.ocr[0]-p.t3.counter)&65535
            assert not p.t3.flags&2 and 4<left<=12500, 'armed lease outside finite nonexpiry model'
            self.min_left=min(self.min_left,left)

    def counter_read(self,pc,sample,now):
        if self.in_set(pc):self.last_read=(sample,now,pc)

    def ocr_write(self,addr,value,now,pc):
        c=self.c;p=self.p
        assert p.foreground_active and p.current is None and not c.flag(7) and self.in_set(pc)
        if addr==0x99:
            assert self.high is None
            self.high=value
        else:
            assert addr==0x98 and self.high is not None and self.last_read and self.consumed
            deadline=self.high*256+value;self.high=None
            sample,t,read_pc=self.last_read
            assert t<now and deadline==(sample+12500)&65535
            assert 0<=(sample-self.consumed['stamp'])&65535<6250
            assert not self.deadlines or self.consumed['stamp']!=self.deadlines[-1]['sampleStamp']
            p.t3.write_ocr(0,deadline,now)
            self.deadlines.append(dict(cycle=now,pc=hex(pc),counter=sample,counterReadCycle=t,counterReadPc=hex(read_pc),deadline=deadline,sampleStamp=self.consumed['stamp'],ticket=self.consumed))
            self.consumed=None

    def mask_write(self,value,now,pc):
        c=self.c
        assert self.p.foreground_active and not c.flag(7)
        assert self.in_set(pc) or self.revoke<=pc<self.revoke_end
        old=c.mem[0x71]
        assert value in (0,2) and (old==value or (old==0 and value==2 and self.in_set(pc)))
        if value==2 and self.in_set(pc):
            assert self.grants and self.grants[-1]['cycle']<now
            self.grants[-1]['maskCycle']=now
        self.masks.append(dict(cycle=now,pc=hex(pc),before=old,after=value))
        c.mem[0x71]=value
        self.check_live()

    def clear(self,value,now,pc):
        if value&2:
            assert value==2 and not self.c.mem[0x71]&2 and self.in_set(pc) and len(self.deadlines)==1
            self.clears.append(dict(cycle=now,pc=hex(pc)))

    def store(self,addr,value,clock):
        c=self.c
        if addr==self.state:
            if value&8 and value&16:
                if self.reserved is None:
                    assert not c.flag(7) and value&7==7
                    self.reserved=dict(cycle=clock.now(),stamp=c.get(self.stamp,2),state=value)
            elif self.reserved is not None and value&31==15:
                assert getattr(self,'required_passes',0)>=2
                assert clock.vector==22 or clock.peripheral_active is not None
                assert c.get(self.stamp,2)!=self.reserved['stamp']
                self.reserved['replacement']=c.get(self.stamp,2)
            elif self.reserved is not None and value&4 and not value&8:
                assert self.in_set(clock.instruction_pc) and not c.flag(7)
                if value&2:
                    # An ADC publication between reservation and consumption
                    # preserves the old ticket and the new batch's eligibility.
                    assert getattr(self,'required_passes',0)>=2
                    assert value&31==7 and c.get(self.stamp,2)!=self.reserved['stamp']
                    assert 'replacement' in self.reserved
                    assert self.reserved['replacement']==c.get(self.stamp,2)
                else:
                    assert 'replacement' not in self.reserved
                self.consumed=dict(self.reserved,consumeCycle=clock.now(),consumedState=value)
                self.reserved=None
        if addr==self.duty and value:
            assert value==255 and self.in_set(clock.instruction_pc) and not c.flag(7)
            assert c.get(self.cookie,4)==0xd39a6c51 and c.mem[self.grant]&1
            assert len(self.deadlines)==len(self.grants)+1
            self.grants.append(dict(cycle=clock.now(),pc=hex(clock.instruction_pc),duty=value,deadline=self.deadlines[-1]['deadline']))
        if self.duty<addr<self.duty+self.duty_size:assert not value

    def begin_pwm(self,row):
        c=self.c
        self.pwm_before=(c.mem[self.pwm],c.mem[self.pos],c.mem[self.duty],bool(c.mem[0x25]&16))

    def finish_pwm(self,row,now):
        c=self.c;phase,pos,duty,pin=self.pwm_before
        assert c.mem[self.pwm]==(phase+2)&255
        if phase==0:
            pos=duty&254
            if pos:pin=True
        if phase==pos and pos!=254:pin=False
        assert c.mem[self.pos]==pos and bool(c.mem[0x25]&16)==pin
        if pin:assert c.mem[0x71]==2 and c.mem[self.duty]==255
        if phase==0:self.edges.append(dict(start=row['start'],end=now,phase=phase,frameDuty=pos,outputHigh=pin))

    def report(self):
        c=self.c;p=self.p
        passes=getattr(self,'required_passes',2)
        assert passes>=2 and len(self.grants)==len(self.deadlines)==passes and len(self.clears)==1
        assert c.mem[self.duty]==255 and not any(c.mem[self.duty+1:self.duty+self.duty_size])
        assert c.mem[0x71]==2 and c.mem[0x25]&16
        assert all(g['cycle']<g['maskCycle'] for g in self.grants)
        assert self.min_left>4
        actual=[dict(cycle=t,high=bool(new&16)) for t,a,old,new in p.gpio_writes if a==0x25 and (old^new)&16]
        rise,=actual
        assert rise['high'] and self.grants[0]['maskCycle']<rise['cycle']<self.grants[1]['cycle']
        assert len(p.watchdog_resets)==passes and all(g['maskCycle']<w['cycle'] for g,w in zip(self.grants,p.watchdog_resets))
        return dict(grants=self.grants,deadlineWrites=self.deadlines,maskWrites=self.masks,initialFlagClear=self.clears,
                    pwmFrames=self.edges,actualOutputEdges=actual,minimumObservedLeaseLeftTicks=self.min_left,
                    finalDuty=c.mem[self.duty],scope='finite actual positive duty and nonexpired lease; expiry interrupt intentionally outside admitted model')


class PoweredMeshWitness(MeshLiveWitness):
    def store(self,addr,value):
        super().store(addr,value)
        self.fg.peripherals.power.store(addr,value,self.fg.clock)

    def report(self,result,x_rises,e_rises):
        out=super().report(result,x_rises,e_rises)
        power=result['actualPeripherals']['actualPoweredLease'];begin=out['firstStartCycle'];end=out['lastPublicationCycle']
        assert begin<power['grants'][0]['cycle']<power['actualOutputEdges'][0]['cycle']<end
        out['poweredThermalCall']=out.pop('zeroDemandThermalCall')
        out['scope']='finite positive hotend0 lease and PWM with real EEPROM write, zero CMP, no silicon or global timing bound'
        out['poweredLease']=power
        return out


def replay_powered(mod,img,irq,transport,control_order='early'):
    profile=off_seed();lines=tuple(range(1,21));frames=checked_frames(lines,'binary-v2')
    def run(tx):
        ee=ReadyAtAddressStart(profile.image());rx=UsartRx([],peripheral_first=True)
        host=CreditHost(rx,frames,credit=127,start=85*16000,frame_period=16000)
        witness=PoweredMeshWitness(ee,frames,[],host,profile)
        try:
            return trial(mod,img,MotionPathCharge(irq),((SEGMENT_SLOTS,SEGMENT_SLOTS,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,powered_heater=True,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000),control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),commands=lines,
                command_mode='binary-v2',mesh_service=witness)
        except AssertionError as error:
            witness.diagnose(error);raise
    return replay_store_orders(run)
