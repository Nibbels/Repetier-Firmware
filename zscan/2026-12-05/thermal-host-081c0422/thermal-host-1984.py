#!/usr/bin/env python3
"""Exact #1984 integration continuation: both scan owners, linked main, UART and thermal endpoints. Finite warm model, not global qualification."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
from zipfile import ZipFile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--image', required=True, type=Path)
    p.add_argument('--board', choices=('RF1000','RF2000','RF2000v2','RF2000-X44'), default='RF2000v2')
    p.add_argument('--elf', required=True, type=Path)
    p.add_argument('--points', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--compb', type=int, default=255)
    p.add_argument('--ads-ready-cycle', type=int, default=1_999_700)
    p.add_argument('--timer-phase', type=int, default=3)
    p.add_argument('--adc-phase', type=int, default=1)
    p.add_argument('--first-t1', type=int, default=1_000)
    p.add_argument('--verbose', action='store_true')
    p.add_argument('--host', default='M117 After first fit')
    p.add_argument('--wire-offset', type=int, default=2000)
    p.add_argument('--owner', choices=('panel-zos','panel-hbs','host-zos'), default='panel-zos')
    p.add_argument('--display-age', type=int, default=100)
    p.add_argument('--dense', action='store_true', help='conditional 24-point sealed trace, NOT mechanical acquisition proof')
    p.add_argument('--burst', choices=('none','ascii127','binary120'), default='none', help='finite ordinary diagnostic stream, no credit refill')
    p.add_argument('--heat-mask', type=lambda s:int(s,0), default=None, help='logical powered-channel bits, defaults to bed only')
    p.add_argument('--partial', action='store_true', help='conditional admitted tune with distinct legal power caps 64/128/192')
    p.add_argument('--wrap-after-ticks', type=int, default=0, help='initial T3/T5 offset so wrap occurs after this many /256 ticks; zero selects ordinary baseline')
    p.add_argument('--must-wrap-channel', type=int, default=-1, help='require actual T3 wrap while this channel owns a reservation')
    p.add_argument('--tx-tie-order', choices=('complete-before-store','store-before-complete'), default=None)
    p.add_argument('--tx-tie-cycle', type=int, default=None)
    p.add_argument('--tx-tie-value', type=int, default=None)
    p.add_argument('--stationary', type=Path, required=True)
    p.add_argument('--composition', type=Path, required=True)
    a=p.parse_args()
    assert (a.tx_tie_order is None)==(a.tx_tie_cycle is None)==(a.tx_tie_value is None)
    assert a.must_wrap_channel<0 or a.wrap_after_ticks>0
    assert a.wire_offset > 0 and (a.wrap_after_ticks==0 or 1024<=a.wrap_after_ticks<=12500)
    if a.burst!='none': assert a.dense and a.host=='M360'
    import lzma
    st=lzma.decompress(a.stationary.read_bytes());co=lzma.decompress(a.composition.read_bytes())
    assert hashlib.sha256(st).hexdigest()=='ce8f79a13672d6c52aa9256fba969a56fcbb70644349b0e43b4bad58c92c79e6'
    assert hashlib.sha256(co).hexdigest()=='cec2d97bac3fdf0cdd2c676d8fffaa77a8794381b6b3021ea4475d53729b44ff'
    st=json.loads(st)['new'];co=json.loads(co)
    assert st['tested_sha']==co['source']=='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
    st,co=st['boards'][a.board],co['boards'][a.board]
    root=a.repo.resolve()
    assert hashlib.sha256(a.image.read_bytes()).hexdigest() == 'b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914'
    sys.path[:0]=[str(root/'tools/task0032'), str(root/'research/task0032-step-output')]
    from linked_timer1 import load_interpreter
    from nested_e_linked import NestedE, initialize_rx, receiver_bounds, transmitter_bounds
    from peripheral_fixture import WarmPeripherals, ram_symbol
    from foreground_fixture import prepare_image, Foreground, InterruptReady, ui_layout
    from avr_peripherals import NormalTimer
    from usart_rx import UsartRx
    from usart_tx import UsartTx

    module=load_interpreter()
    image=module.Image(a.image,a.board)
    digest=lambda b:hashlib.sha256(b).hexdigest()
    with ZipFile(a.image) as archive:
        summary=json.loads(archive.read('summary.json'))
        assert summary['sha']=='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
        transport=json.loads(archive.read('task0032/linked-transport.json'))['boards'][image.board]
        target=summary['targets'][image.board]
        elf=archive.read(a.board+'/build/Repetier.ino.elf')
        assert elf==a.elf.read_bytes() and digest(elf)==target['elf_sha256']
        hex_image=archive.read(a.board+'/build/Repetier.ino.hex')
        assert digest(hex_image)==target['image_sha256']['Repetier.ino.hex']
        disassembly=archive.read(a.board+'/disassembly.txt')
        for line in disassembly.decode().splitlines():
            match=re.match(r'^\s*([0-9a-f]+):\s*(.*)$',line)
            if match:
                raw_column=re.split(r'\t| {2,}',match[2],maxsplit=1)[0].strip()
                if re.fullmatch(r'[0-9a-f]{2}(?: [0-9a-f]{2})*',raw_column):
                    address,raw=int(match[1],16),bytes.fromhex(raw_column)
                    assert image.flash[address:address+len(raw)]==raw,(image.board,hex(address))
    assert subprocess.check_output(['git','-C',root,'rev-parse','HEAD'],text=True).strip()=='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
    assert subprocess.check_output(['git','-C',root,'rev-parse','HEAD^{tree}'],text=True).strip()=='5f066754783cfcdf0b67b00c762532f8ea10b1f2'
    assert subprocess.check_output(['git','-C',root,'rev-parse','HEAD:Repetier'],text=True).strip()=='aee9f376760b8545cdc574a6c92d1a64b9d8b249'
    d=runpy.run_path(str(root/'tools/scan-beta-linked-fit.py'))['Dwarf'](a.elf)
    fit_image=d.layouts(24)
    source_points=json.loads(a.points.read_text())['captured_points']
    if a.dense:
        # Deterministic interpolation, preserve every original sample and both
        # clearance endpoints. Twenty-three preceding points are declared
        # warm prehistory; the last point still comes from the actual ADC path.
        assert len(source_points)==9
        inserts=(2,2,2,2,2,2,1,2)
        dense=[]
        for (z0,y0),(z1,y1),n in zip(source_points,source_points[1:],inserts):
            dense.append([z0,y0])
            assert z1-z0>n
            for i in range(1,n+1):
                z=z0+(z1-z0)*i//(n+1)
                y=y0+(y1-y0)*(z-z0)//(z1-z0)
                dense.append([z,y])
        dense.append(source_points[-1])
        assert len(dense)==24 and all(a[0]<b[0] for a,b in zip(dense,dense[1:]))
        source_points=dense

    def fields(type_name):
        rows=[{name:off for name,(off,_) in d.members(t).items()} for t in d.complete_types(type_name)]
        assert all(r==rows[0] for r in rows)
        return rows[0]

    def fieldput(c, base, f, key, value, size=1):
        c.put(base+f[key],value,size)

    class Thermo(WarmPeripherals):
        def __init__(self,c):
            # Prior completed grant age is 6250 timer ticks in both cases.
            # Moving the initial counter changes only its modulo epoch, not age.
            previous_age_ticks=6250
            initial_counter=65536-a.wrap_after_ticks if a.wrap_after_ticks else previous_age_ticks
            previous_deadline=(initial_counter+12500-previous_age_ticks)&65535
            super().__init__(c,timer_phase=a.timer_phase,adc_phase=a.adc_phase,
                             timer3_counter=initial_counter,foreground=True,
                             timer_read_order='early-before-clock',adc_start_tie='edge-before-write',
                             e_old_equality='cancel-old-match',
                             twi_options=dict(sensor=dict(ready_cycle=a.ads_ready_cycle,raw=500,previous_raw=500)))
            self.initial_counter=initial_counter
            self.previous_deadline=previous_deadline
            ctl=fields('TemperatureController')
            bed=c.img.addr('heatedBedController')
            self.bed=c.get(bed+ctl['pwmIndex'])
            assert self.bed==c.get(bed+ctl['sensorPin'])==(2 if a.board in ('RF2000','RF2000v2') else 1)
            assert self.channels[self.bed]==15
            self.heat_mask=(1<<self.bed) if a.heat_mask is None else a.heat_mask
            assert 0<self.heat_mask<(2<<self.bed)
            self.active_channels=[i for i in range(self.bed+1) if self.heat_mask&(1<<i)]
            self.initial_duties={i:(64 if i==0 else 128 if i==1 and i!=self.bed else 192) if a.partial else 255 for i in self.active_channels}
            self.reference=self.bed if self.bed in self.active_channels else self.active_channels[0]
            self.compare_mask=self.heat_mask<<1
            self.heater_pins=[(0x23,4)]+([(0x100,6)] if self.bed==2 else [])+[(0x100,5) if a.board=='RF1000' else (0x2c,2)]
            self.ocr_by_addr={0x98+2*i:i for i in self.active_channels}
            for i in self.active_channels:
                pin=self.heater_pins[i]
                assert pin in self.off_outputs
                self.off_outputs.remove(pin)
            # RF1000 LED_PIN 13 = PB7, foreground temperature status only.
            self.led_writes=[]
            if a.board=='RF1000': c.mem[0x24]|=0x80
            a_phase=a.timer_phase
            ocr=[previous_deadline if i in self.active_channels else 0 for i in range(3)]
            self.t3=NormalTimer(16,256,a_phase,initial_counter,ocr)
            self.t5=NormalTimer(16,256,a_phase,initial_counter,(previous_deadline,0,0))
            self.t3_writes=[]
            # Exact board Pins.h / FastIO.h LCD signal masks by PORT MMIO address.
            self.lcd=({0x31:0x20,0x108:0x1e,0x10b:0x20} if a.board=='RF1000'
                      else {0x22:0x02,0x31:0x20,0x105:0x08,0x108:0x0e})
            self.lcd_writes=[]
            c.mem[0x71]=self.compare_mask
            c.put(0x124,initial_counter,2)
            c.put(0x128,previous_deadline,2)
            for i in self.active_channels:
                c.put(0x98+2*i,previous_deadline,2)
                c.symput(self.names['requestedDuty'],self.initial_duties[i],offset=i)
            c.symput(ram_symbol(c.img,'heaterResetCookie'),0xd39a6c51,4)
            self.adc.inputs.update({13:980,14:980,15:918,12:980})
            for i,ch in enumerate(self.channels):
                c.symput(self.names['temperatureAdcReady'],1,offset=i)
                c.symput(self.names['temperatureAdcValues'],self.adc.inputs[ch]*4,2,2*i)
                c.symput(self.names['temperatureAdcPublishedAt'],0,4,4*i)
                c.symput(self.names['heaterSampleState'],3,offset=i)
                c.symput(ram_symbol(c.img,'heaterSampleStamp'),initial_counter-1024,2,2*i)
            # A uint16_t batch stamp, not the legacy fixture's low-byte seed.
            c.symput(ram_symbol(c.img,'heaterBatchStart'),initial_counter,2)
            c.symput(ram_symbol(c.img,'heaterBatchValid'),1)
            self.initial.update(powerScope='selected powered channels, valid cached tickets and plausible raw values',
                                timer3Counter=initial_counter,timer5Counter=initial_counter,
                                timer3Ocr=ocr,timer5Ocr=[previous_deadline,0,0],timer3Mask=self.compare_mask,bedIndex=self.bed,
                                priorGrantAgeTicks=previous_age_ticks,initialRequestedDuty=self.initial_duties,
                                heaterPins=self.heater_pins,activeChannels=self.active_channels,
                                channelInput10bit=self.adc.inputs,
                                ticketAgeTicks=1024)

        def write(self,addr,value,now,pc=None):
            if self.current is None and self.foreground_active and addr in self.lcd:
                current=self.c.mem[addr]
                changed=current ^ value
                if changed and not (changed & ~self.lcd[addr]):
                    self.advance(now)
                    self.lcd_writes.append(dict(cycle=now,addr=addr,old=current,value=value))
                    self.c.mem[addr]=value
                    return True
            if a.board=='RF1000' and self.current is None and self.foreground_active and addr==0x25:
                changed=self.c.mem[addr]^value
                if changed and not changed&~0x80:
                    self.advance(now)
                    self.led_writes.append(dict(cycle=now,old=self.c.mem[addr],value=value))
                    self.c.mem[addr]=value
                    return True
            if addr!=0x71 and (addr&~1) not in self.ocr_by_addr:
                return super().write(addr,value,now,pc)
            assert self.current is None and self.foreground_active and not self.c.flag(7)
            self.advance(now)
            if addr==0x71:
                assert not value&~self.compare_mask,('unexpected heater armed',value)
                self.c.mem[addr]=value
            elif addr&1:
                self.temp[3]=value
            else:
                channel=self.ocr_by_addr[addr]
                deadline=(self.temp[3]<<8)|value
                assert 4 < (self.t3.ocr[channel]-self.t3.counter)&65535 <= 12500
                assert self.t3.flags & (2<<channel) == 0
                self.t3.write_ocr(channel,deadline,now)
                self.t3_writes.append(dict(cycle=now,value=deadline,counter=self.t3.counter,channel=channel))
            return True

        def advance(self,now):
            super().advance(now)
            assert not (self.t3.flags & self.c.mem[0x71] & self.compare_mask), ('unexpected active heater expiry',now)
            assert not (self.t5.flags&2), ('unexpected progress expiry',now)

    class ScanForeground(Foreground):
        scope_ms=300
        def __init__(self,c,clock):
            super().__init__(c,clock)
            self.fit=c.img.find('ProbeTrace::advanceFit(')
            self.seal=c.img.find('ProbeTrace::beginFit(')
            self.seals=[]
            self.sample_publications={i:[] for i in self.peripherals.active_channels}
            renders = [addr for name, addr in c.img.symbols.items()
                       if re.match(r'^UIDisplay::renderNormalRow\(unsigned char\)(?:$| \[clone)', name)]
            self.render, = renders
            self.calls[self.fit]=dict(name='ProbeTrace::advanceFit',completed=[])
            self.calls[self.render]=dict(name='UIDisplay::renderNormalRow',completed=[])
            self.execute=c.img.symbols['Commands::executeGCode(GCode*)']
            self.calls[self.execute]=dict(name='Commands::executeGCode',completed=[])
            self.temperature_flag_stores=[]
            self.fit_starts=[]
            self.service_tick=c.img.find('Commands::serviceTemperatureTick()')
            self.preview=c.img.find('GCodeInput::serviceEmergencyInput()')
            for f,name in [(self.service_tick,'Commands::serviceTemperatureTick'),(self.preview,'GCodeInput::serviceEmergencyInput')]:
                assert f not in self.calls
                self.calls[f]=dict(name=name,completed=[])
            self.ticket_changes=[]
            self.rx_ring_peak=0
            self.rx_ring_peak_cycle=None
            self.rx_at_first_fit_return=None

        def boundary(self,pc):
            feed=self.feed
            finish_now=(a.burst!='none' and pc==self.head and self.may_finish() and bool(self.calls[self.thermal]['completed']))
            finish_predicate=self.may_finish
            if finish_now: self.may_finish=lambda:False
            self.feed=-1  # Existing fixture otherwise asserts zero heat demand.
            try:
                super().boundary(pc)
            finally:
                self.feed=feed
                self.may_finish=finish_predicate
            if self.rx_at_first_fit_return is None and self.calls[self.fit]['completed']:
                self.rx_at_first_fit_return=(self.c.mem[self.rx_base+128]-self.c.mem[self.rx_base+129])&127
            if finish_now:
                # Deliberately stop at the actual main-loop boundary with the
                # unconsumed diagnostic backlog, not an empty-ring assertion.
                assert self.c.sp==self.main_sp and self.c.return_stack==[self.crt_return]
                assert self.peripherals.select() is None and self.t1_due>self.clock.now() and not rx.unfinished
                count=(self.c.mem[self.rx_base+128]-self.c.mem[self.rx_base+129])&127
                assert count==len(wire)-first_frame_length,(count,len(wire),first_frame_length,self.rx_reads)
                assert [r['value'] for r in self.rx_reads]==list(wire[:first_frame_length])
                tail=self.c.mem[self.rx_base+129]
                residual=bytes(self.c.mem[self.rx_base+((tail+i)&127)] for i in range(count))
                assert residual==wire[first_frame_length:]
                self.finished=True
                raise InterruptReady(None)
            if pc==feed:
                assert (self.c.r[24],self.c.r[22])==(1,1)
            if pc==self.seal:
                self.seals.append(self.clock.now())
            if pc==self.fit:
                now=self.clock.now()
                if not self.fit_starts:
                    start=now+a.wire_offset
                    frames.extend((start+i*640,start+i*640+639,byte) for i,byte in enumerate(wire))
                    scheduled=UsartRx(frames)
                    assert not rx.events and not rx.frames and not rx.unfinished
                    rx.frames=scheduled.frames
                    rx.events=scheduled.events
                self.fit_starts.append(now)

    c=module.CPU(prepare_image(module,image))
    initialize_rx(c)
    peripherals=Thermo(c)
    wire=(a.host+'\n').encode('ascii')
    first_frame_length=len(wire)
    if a.burst=='ascii127':
        wire+=b'M105\n'*24+b'\n\n'
        assert len(wire)==127
    elif a.burst=='binary120':
        # Same V2 flags and checksum arithmetic as the pinned repository's
        # checked_frames fixture, using M instead of G and no parameters.
        def frame(line,m):
            payload=struct.pack('<HHHH',0x1083,0,line,m)
            first=second=0
            for byte in payload:
                first=(first+byte)%255;second=(second+first)%255
            return payload+bytes((first,second))
        wire=frame(1,360)+b''.join(frame(line,105) for line in range(2,13))
        first_frame_length=10
        assert len(wire)==120
    frames=[]
    tie=None if a.tx_tie_order is None else (a.tx_tie_cycle,a.tx_tie_value,a.tx_tie_order)
    rx,tx=UsartRx(frames),UsartTx(tied_store=tie)
    clock=NestedE(c,False,peripherals=peripherals,rx=rx,rx_bounds=receiver_bounds(transport),
                  tx=tx,tx_bounds=transmitter_bounds(transport))
    fg=ScanForeground(c,clock)
    observed_write=c.write
    temp_flag=image.addr(peripherals.names['temperatureTick'])
    active_sample_states={image.addr(peripherals.names['heaterSampleState'])+i:i for i in peripherals.active_channels}
    def observe_write(addr,value):
        if addr==temp_flag:
            old=c.mem[addr]
            row=dict(cycle=clock.now(),value=value,old=old,pc=hex(clock.instruction_pc),vector=clock.vector)
            if clock.vector==22 and value==1:
                assert peripherals.current is not None
                row['origin']=peripherals.current['due']
            fg.temperature_flag_stores.append(row)
        if addr in active_sample_states:
            channel=active_sample_states[addr]
            stamp=c.symget(ram_symbol(image,'heaterSampleStamp'),2,offset=2*channel)
            old=c.mem[addr]
            if clock.vector==22 and (old&3)!=3 and (value&3)==3:
                # A continuous-wrap state update can retain Valid|Fresh; it
                # is not an ADC publication. The actual publisher first clears
                # both bits, then sets both after its stamp store.
                fg.sample_publications[channel].append(dict(cycle=clock.now(),timer3_batch_start=stamp))
            if clock.vector is None and (old^value)&8:
                fg.ticket_changes.append(dict(cycle=clock.now(),pc=hex(clock.instruction_pc),old=old,value=value,stamp=stamp,channel=channel,kind='reserve' if value&8 else 'retire'))
        observed_write(addr,value)
        if addr in (fg.rx_base+128,fg.rx_base+129):
            count=(c.mem[fg.rx_base+128]-c.mem[fg.rx_base+129])&127
            if count>fg.rx_ring_peak:
                fg.rx_ring_peak=count
                fg.rx_ring_peak_cycle=clock.now()
    c.write=observe_write
    # Seed warm post-setup T0 selection for the normal LCD temperature fields.
    c.symput('Extruder::current',image.addr('extruder'),2)
    c.symput('Printer::printJob',0)
    c.symput('Printer::idleStatus',0,1,4)
    c.symput('uid',-a.display_age,4,ui_layout(image.board)[1]['lastRefresh'])
    c.symput('uid',-21_000,4,ui_layout(image.board)[1]['lastButtonStart'])
    c.symput('uid',-100,4,ui_layout(image.board)[1]['lastSwitch'])
    # Conditional warm state at the sealed trace boundary, prior to first advance.
    scan=image.addr('Calibration::scanProbe')
    scan_fields=fields('Calibration::ScanProbe')
    fieldput(c,scan,scan_fields,'pointPhase_',5)  # ClearanceEnd
    fieldput(c,scan,scan_fields,'plateauMin_',500,2)
    fieldput(c,scan,scan_fields,'plateauMax_',500,2)
    fieldput(c,scan,scan_fields,'releaseStartZ_',-691,4)
    fieldput(c,scan,scan_fields,'freeZ_',-639,4)
    fieldput(c,scan,scan_fields,'idleDigits_',500,2)
    fieldput(c,scan,scan_fields,'releaseMin_',470,2)
    fieldput(c,scan,scan_fields,'releaseMax_',530,2)
    cfg=image.addr(ram_symbol(image,'scanSettings'))
    cfg_fields=fields('ScanSettings')
    fieldput(c,cfg,cfg_fields,'pressureTolerance',15,2)
    fieldput(c,cfg,cfg_fields,'pressureReadCount',3,2)
    fieldput(c,cfg,cfg_fields,'pressureReadDelayMs',15,2)
    fieldput(c,cfg,cfg_fields,'slowStepDelayMs',100,2)
    zos=image.addr(ram_symbol(image,'zOffsetScanE'))
    zos_fields=fields('::ZOffsetScan')
    if a.owner=='panel-hbs':
        hbs=image.addr(ram_symbol(image,'heatBedScan'))
        fieldput(c,hbs,fields('::HeatBedScan'),'phase_',14)  # MeasureMeshPoint
    else:
        fieldput(c,zos,zos_fields,'phase_',8)  # MeasureSurface
        fieldput(c,zos,zos_fields,'hostCommandPending_',int(a.owner=='host-zos'))
    pressure=image.addr('Calibration::scanPressure')
    pressure_fields=fields('Calibration::ScanPressure')
    fieldput(c,pressure,pressure_fields,'relativeGuard_',1)
    fieldput(c,pressure,pressure_fields,'localReference_',500,2)
    fieldput(c,pressure,pressure_fields,'synchronize_',1)
    trace=pressure+fit_image['trace_offset'];tm=fit_image['trace_members']
    for i,(z,raw) in enumerate(source_points[:-1]):
        c.put(trace+4*i,z,2);c.put(trace+4*i+2,raw,2)
    c.put(trace+tm['epoch_'],7,2);c.put(trace+tm['count_'],len(source_points)-1);c.put(trace+tm['active_'],1)
    c.put(trace+tm['status_'],0);c.put(pressure+fit_image['trace_epoch_offset'],7,2)
    c.put(trace+tm['beganAt_'],-10_000,4);c.put(trace+tm['lastReadAt_'],-500,4);c.put(trace+tm['lastSequence_'],163,2)
    # Two stable windows precede the warm snapshot, the last ADS1100 conversion was just triggered.
    measure=pressure+pressure_fields['measurement_']
    m=fields('PressureMeasurement')
    setting=fields('PressureMeasurement::Settings')
    fieldput(c,measure+m['settings_'],setting,'readings',3)
    fieldput(c,measure+m['settings_'],setting,'spacingMs',15,2)
    fieldput(c,measure+m['settings_'],setting,'tolerance',15,2)
    for key,value,width in [('nextAt_',-115,4),('firstStartedAtMs_',-260,4),('lastReadAtMs_',-1,4),
                            ('sum_',1000,4),('minimum_',500,2),('maximum_',500,2),('allMinimum_',500,2),
                            ('allMaximum_',500,2),('lastSequence_',165,2),('count_',2,1),('result_',1,1)]:
        fieldput(c,measure,m,key,value,width)
    zm=fields('ZMotion')
    fieldput(c,image.addr('Printer::zMotion'),zm,'scanSteps_',-383,4)
    eo=fields('ExtrusionOutput')
    fieldput(c,image.addr('Printer::extrusionOutput'),eo,'inhibitMask_',4)  # MotorsDisabled
    gauge=image.addr('Printer::strainGauge')
    c.put(gauge+11,-130,4);c.put(gauge+15,-1,4);c.put(gauge+19,165,2);c.put(gauge+21,500,2)
    c.put(gauge+131,165,2);c.put(gauge+133,125,2);c.put(gauge+137,1);c.put(gauge+138,1);c.put(gauge+139,1)
    ctl=fields('TemperatureController')
    float_bits=lambda v:int.from_bytes(struct.pack('<f',v),'little')
    controllers=[c.get(image.addr('tempController')+2*i,2) for i in range(image.sizes['tempController']//2)]
    assert len(controllers)==peripherals.bed+1
    for channel,controller in enumerate(controllers):
        assert c.get(controller+ctl['pwmIndex'])==channel==c.get(controller+ctl['sensorPin'])
        if channel not in peripherals.active_channels: continue
        if a.partial:
            # Conditional prehistory of an admitted tune at the legal cap;
            # mirror updateTempControlVars on its initially zero I term.
            # This tests the real PID/PWM path, not physical tune stability.
            cap=peripherals.initial_duties[channel]
            assert 40<=cap<254 and c.get(controller+ctl['tempIState'],4)==0
            c.put(controller+ctl['pidMax'],cap)
            fieldput(c,controller,ctl,'tempIStateLimitMax',float_bits(min(c.get(controller+ctl['pidDriveMax']),cap)),4)
            fieldput(c,controller,ctl,'tempIStateLimitMin',float_bits(-float(min(c.get(controller+ctl['pidDriveMin']),cap))),4)
        target=50 if channel==peripherals.bed else 180
        fieldput(c,controller,ctl,'targetTemperatureC',float_bits(target),4)
        fieldput(c,controller,ctl,'pidHistoryValid',1)
        c.put(controller+ctl['tunedSensorType'],c.get(controller+ctl['sensorType']))
        c.put(controller+ctl['tunedPowerLimit'],c.get(controller+ctl['pidMax']))
        fieldput(c,controller,ctl,'lastTemperatureUpdate',-100,4)
        fieldput(c,controller,ctl,'previousTemperature',float_bits(45),4)
    c.symput('__vector_22::counter100Periodical',a.compb,2)
    c.put(0x88,3000,2)
    now=0;t1_due=a.first_t1
    while 1:
        vector,now=fg.run_until_interrupt(now,t1_due,lambda: len(peripherals.watchdog_resets)>=2 and bool(fg.calls[fg.fit]['completed']))
        if vector is None:break
        if a.verbose:print('IRQ',vector,now,hex(c.pc), file=sys.stderr)
        if vector==17:
            original_top=c.get(0x88,2)
            elapsed=now-t1_due
            assert elapsed<=original_top
            c.mem[0x36]=0
            now=clock.run(vector,now,elapsed,interrupted=True)
            top=c.get(0x88,2)
            assert top==3000 and now-t1_due<=top
            t1_due+=top+1
        else:
            assert vector in (22,23,25,26)
            now=clock.run(vector,now,interrupted=True)
    active=peripherals.active_channels;reference=peripherals.reference
    assert fg.fit_starts and len(peripherals.watchdog_resets)==2 and len(peripherals.t3_writes)==2*len(active)
    assert not c.symget(peripherals.names['heaterLeaseFailed'])
    assert all(peripherals.t3.ocr[i]!=peripherals.previous_deadline for i in active)
    assert all(bool(c.symget(peripherals.names['requestedDuty'],offset=i))==(i in active) for i in range(peripherals.bed+1))
    assert c.mem[0x71]==peripherals.compare_mask
    reference_grants=[g for g in peripherals.t3_writes if g['channel']==reference]
    assert len(reference_grants)==2
    assert peripherals.t5.ocr[0]!=peripherals.previous_deadline
    first_fit=fg.calls[fg.fit]['completed'][0]
    first_heat=reference_grants[-1]
    executions=fg.calls[fg.execute]['completed']
    queue=image.addr(ram_symbol(image,'commandQueue'))
    queue_count=c.get(queue+fields('::CommandQueue')['count_'])
    if a.owner=='host-zos':
        assert not executions and queue_count==1 and c.get(zos+zos_fields['hostCommandPending_'])==1
        execute=None
    else:
        execute,=executions
        assert queue_count==0
    assert first_fit['start'] < frames[0][0] and frames[-1][1] < first_fit['end']
    # The current row-service renderer is allowed to renew the lease
    # inside a normal command (notably M117). Retain dispatch-after-fit
    # and renewal-after-fit independently; record their exact ordering.
    assert first_fit['end'] < first_heat['cycle']
    if execute is not None:
        assert first_fit['end'] < execute['start'] < execute['end']
        relation = ('before-dispatch' if first_heat['cycle'] < execute['start']
                    else 'during-dispatch' if first_heat['cycle'] <= execute['end']
                    else 'after-dispatch')
    else:
        relation='deferred-by-host-scan'
    print('HOST ORDER',a.owner,a.host,first_fit,execute,first_heat,relation,flush=True)
    assert [r['value'] for r in rx.reads]==list(wire) and not rx.dropped
    assert c.symget('UsbSerial::lossFlags_')==0
    assert not c.symget('UsbSerial::blockingTxFailed_')
    assert tie is None or tx.store_order_record is not None
    assert [r['value'] for r in tx.completed]==[r['value'] for r in tx.accepted[:len(tx.completed)]]
    rx_report=rx.report()
    if a.burst!='none':
        assert fg.rx_ring_peak==len(wire) and fg.rx_at_first_fit_return==len(wire)
        assert fg.rx_ring_peak_cycle<first_fit['end']
    first_watch=peripherals.deadline_writes[-1]
    previous_heat,previous_watch=reference_grants[0],peripherals.deadline_writes[0]
    assert previous_heat['cycle'] < previous_watch['cycle'] < fg.seals[0] < first_fit['start'] < first_fit['end'] < first_heat['cycle'] < first_watch['cycle'], (fg.seals, first_fit, peripherals.t3_writes, peripherals.deadline_writes, fg.temperature_flag_stores)
    assert any(p['cycle']<previous_heat['cycle'] for p in fg.sample_publications[reference])
    assert any(previous_heat['cycle']<p['cycle']<first_heat['cycle'] for p in fg.sample_publications[reference])
    assert c.get(trace+tm['count_'])==len(source_points)
    assert c.get(trace+4*(len(source_points)-1),2,signed=True)==source_points[-1][0]
    assert c.get(trace+4*(len(source_points)-1)+2,2,signed=True)==source_points[-1][1]
    r=dict(scope='Conditional finite warm linked clearance replay on #1984. Stationary Timer1, partial pressure window and active converter; two settled conversions in declared prehistory. Actual main, TWI, fit, LCD row rendering and RX/TX, selected tuned powered channels and two regular grant/progress renewals. A finite diagnostic stream starts after first fit entry. No unrestricted host/phase/motion or release proof.',
           board=image.board,source_sha=summary['sha'],integration_sha='157251bf1d01988f58a43f5f9a2b301d6e75ff38',production_tree='aee9f376760b8545cdc574a6c92d1a64b9d8b249',build_profile=summary.get('profile',summary.get('build_profile')),
           sha_elf=digest(elf),sha_hex=digest(hex_image),sha_disassembly=digest(disassembly),capture=source_points,
           temperature_counter_start=a.compb,first_timer1_release=a.first_t1,
           first_fit=first_fit,heater_commits=reference_grants,all_heater_commits=peripherals.t3_writes,progress_commits=peripherals.deadline_writes,
           watchdog_feeds=peripherals.watchdog_resets,compare_tail_bound_observed=max(peripherals.rearms),
           thermal_calls=fg.calls[fg.thermal]['completed'],temperature_flag_stores=fg.temperature_flag_stores,
           pressure_seal=fg.seals[0],sample_publications=fg.sample_publications,
           twi_completed_reads=[dict(start=t['startWrite'],stopComplete=t['stopComplete'],
                                     data=[x['value'] for x in t['received']]) for t in peripherals.twi.transactions
                                if 'startWrite' in t and 'stopComplete' in t and t['received']],
           heater_grant_epoch_age_at_fit_ticks=(peripherals.t3.counter_at(first_fit['start'])-(previous_heat['value']-12500))&65535,
           progress_grant_epoch_age_at_fit_ticks=(peripherals.t5.counter_at(first_fit['start'])-(previous_watch['value']-12500))&65535,
           heater_commit_to_fit_entry_cycles=first_fit['start']-previous_heat['cycle'],
           progress_commit_to_fit_entry_cycles=first_fit['start']-previous_watch['cycle'],
           heater_commit_interval_cycles=first_heat['cycle']-previous_heat['cycle'],
           progress_commit_interval_cycles=first_watch['cycle']-previous_watch['cycle'],
           latest_measurement=dict(sequence=c.get(gauge+131,2), transaction_count=len(peripherals.twi.transactions),
                                   final_point=source_points[-1],ads_ready_cycle=a.ads_ready_cycle),
           heater_commit_after_fit_return_cycles=first_heat['cycle']-first_fit['end'],
           progress_commit_after_fit_return_cycles=first_watch['cycle']-first_fit['end'],
           active_heater_duty=c.symget(peripherals.names['requestedDuty'],offset=reference),
           heat_mask=peripherals.heat_mask,active_channels=active,reference_channel=reference,
           active_heater_duties={i:c.symget(peripherals.names['requestedDuty'],offset=i) for i in active},
           interrupts=len(fg.interruptions),foreground_max_observed_mask_cycles=max(end-begin for begin,end in fg.masked_intervals),
           initial_peripherals=peripherals.initial)
    # Associate each completed bed renewal with the actual originating COMPB equality,
    # reservation-bit set and retirement-bit clear (consume is inlined in positive setHeaterDuty).
    # Store-cycle endpoints are conservative for the associated earlier clock reads.
    # The sufficient reservation/consume/progress limits are from thermal-service-f92f669b.
    origins=[x for x in fg.temperature_flag_stores if 'origin' in x]
    clears=[x for x in fg.temperature_flag_stores if x['value']==0 and x['old']==1]
    assert len(origins)==len(clears)==len(peripherals.deadline_writes)==2
    assert not any(peripherals.t0.coalesced[k] for k in (1,4))
    duty=image.find('HAL::setHeaterDuty(')
    duty_name=next(n for n,v in image.symbols.items() if v==duty and n.startswith('HAL::setHeaterDuty('))
    all_endpoints={}
    for channel in active:
        reserves=[x for x in fg.ticket_changes if x['kind']=='reserve' and x['channel']==channel]
        retires=[x for x in fg.ticket_changes if x['kind']=='retire' and x['channel']==channel]
        grants=[x for x in peripherals.t3_writes if x['channel']==channel]
        assert len(reserves)==len(retires)==len(grants)==2,(channel,reserves,retires,grants)
        assert reserves[0]['stamp']!=reserves[1]['stamp']
        assert any(p['cycle']<grants[0]['cycle'] for p in fg.sample_publications[channel])
        assert any(grants[0]['cycle']<p['cycle']<grants[1]['cycle'] for p in fg.sample_publications[channel])
        endpoints=[]
        for t,clear,res,ret,grant,progress in zip(origins,clears,reserves,retires,grants,peripherals.deadline_writes):
            assert t['old']==0 and t['origin']<=t['cycle']<=clear['cycle']<=res['cycle']<ret['cycle']<grant['cycle']<progress['cycle']
            assert duty<=int(ret['pc'],16)<duty+image.sizes[duty_name],ret
            age_at_retire=(peripherals.t3.counter_at(ret['cycle'])-res['stamp'])&65535
            assert age_at_retire<=6250,(ret,res,age_at_retire)
            newer=[p for p in fg.sample_publications[channel] if res['cycle']<p['cycle']<ret['cycle']]
            if newer:
                assert ret['stamp']==newer[-1]['timer3_batch_start']!=res['stamp']
                assert not ret['old']&16 and ret['value']&2,(ret,newer)
            else:
                assert ret['stamp']==res['stamp'] and ret['old']&16 and not ret['value']&2,(ret,res)
            assert not ret['value']&(8|16|64)
            reserve_limit=st['reserve_budget_cycles']
            assert clear['cycle']-t['origin']<1601536
            # Previous #1939 reserve endpoint is a regression reference only.
            # #1948 stationary recurrence has to be proved again. A finite
            # observed fresh ticket/grant is still independently checked.
            assert progress['cycle']-t['origin']<=1597183
            endpoints.append(dict(channel=channel,origin=t['origin'],post=t['cycle'],clear=clear['cycle'],reserve=res,retire=ret,grant=grant,progress=progress,
                age_at_retire_timer3_ticks=age_at_retire,current_conditional_reserve_limit_cycles=reserve_limit,intervening_new_publications=newer,
                tick_to_clear=clear['cycle']-t['origin'],tick_to_reserve=res['cycle']-t['origin'],reserve_to_retire=ret['cycle']-res['cycle'],tick_to_grant=grant['cycle']-t['origin'],tick_to_progress=progress['cycle']-t['origin']))
        all_endpoints[channel]=endpoints
    endpoints=all_endpoints[reference]
    # Actual accepted call interval identified by the real 1->0 tick store.
    # Merely checking a flag is not an accepted service. A post within the
    # short entry prefix is allowed, and is recorded as such.
    observations=[]
    for i,(t,clear) in enumerate(zip(origins,clears)):
        visits=[v for v in fg.calls[fg.service_tick]['completed'] if v['start']<=clear['cycle']<v['end']]
        v,=visits
        therm,=[q for q in fg.calls[fg.thermal]['completed'] if clear['cycle']<=q['start']<q['end']<=v['end']]
        previews=[q for q in fg.calls[fg.preview]['completed'] if q['end']>t['cycle'] and q['start']<v['start']]
        reserves=[all_endpoints[ch][i]['tick_to_reserve'] for ch in active]
        elapsed=max(0,v['start']-t['cycle'])
        observations.append(dict(origin=t['origin'],post=t['cycle'],clear=clear['cycle'],acceptedService=v,thermal=therm,
          previewsBeforeAcceptedEntry=previews,postToEntry=elapsed,equalityToEntry=max(0,v['start']-t['origin']),
          entrySufficientLimit=co['latest_service_entry_after_post'],entrySufficientConditionMet=elapsed<=co['latest_service_entry_after_post'],
          lastReserveFromEquality=max(reserves),reserveLimit=st['reserve_budget_cycles'],reserveConditionMet=max(reserves)<=st['reserve_budget_cycles'],
          passReturnFromEquality=v['end']-t['origin'],fullProgressLimit=1597183,
          passReturnSufficientConditionMet=v['end']-t['origin']<=1597183))
    r['accepted_temperature_service_observations']=observations
    # Prove the modeled PWM outputs really switched at partial duty, not
    # merely that a synthetic nonzero requestedDuty was present at stop.
    edges={}
    for i in active:
        pin,bit=peripherals.heater_pins[i];mask=1<<bit
        changes=[dict(cycle=t,high=bool(v&mask)) for t,addr,old,v in peripherals.gpio_writes if addr==pin+2 and (old^v)&mask]
        if a.partial:
            assert 0<c.symget(peripherals.names['requestedDuty'],offset=i)<=peripherals.initial_duties[i]<254
            assert any(e['high'] for e in changes) and any(not e['high'] for e in changes),(i,changes)
            assert any(e['cycle']>previous_watch['cycle'] and e['high'] for e in changes)
            assert any(e['cycle']>previous_watch['cycle'] and not e['high'] for e in changes)
        edges[i]=changes
    wraps=list(peripherals.t3.events[1]);progress_wraps=list(peripherals.t5.events[1])
    if a.wrap_after_ticks:
        assert len(wraps)==len(progress_wraps)==1 and wraps==progress_wraps
        w=wraps[0]
        assert w==a.wrap_after_ticks*256-a.timer_phase and previous_watch['cycle']<w<first_watch['cycle']
        clears=[v for v in peripherals.t3.clears if v['bit']==1]
        assert len(clears)==1 and clears[0]['firstPending']==w and w<clears[0]['cycle']<first_watch['cycle']
        assert all(not peripherals.t3.events[2<<i] for i in active) and not peripherals.t5.events[2]
    else:
        assert not wraps and not progress_wraps
    if a.must_wrap_channel>=0:
        e=all_endpoints[a.must_wrap_channel][1]
        w,=wraps
        assert e['reserve']['cycle']<w<e['retire']['cycle'],(a.must_wrap_channel,w,e)
        # Only the actual ISR/foreground wrap synchronization can set
        # ReservationPrevious on an already reserved sample. Verify it
        # is still set immediately before consume and cleared afterward.
        assert e['retire']['old']&64 and not e['retire']['value']&64,(a.must_wrap_channel,e)
        assert clears[0]['cycle']<=e['retire']['cycle']
    r.update(partial_power=a.partial,wrap_after_ticks=a.wrap_after_ticks,heater_edges=edges,
             must_wrap_channel=a.must_wrap_channel,tx_empty_completion_store=tx.store_order_record,
             timer3_wraps=wraps,timer5_wraps=progress_wraps,timer3_flag_clears=peripherals.t3.clears,
             timer_read_ties=peripherals.timer_read_ties,heater_grant_progress_at_stop=c.symget(ram_symbol(image,'heaterGrantProgress')))
    phase=('during-fit' if first_fit['start']<=origins[1]['origin']<first_fit['end'] else 'before-fit' if origins[1]['origin']<first_fit['start'] else 'after-fit')
    r.update(owner=a.owner, releaseProof=False, tick_endpoints=endpoints, queue_count_at_stop=queue_count,
             tick_origin_relation_to_first_fit=phase, display_initial_age_ms=a.display_age,
             capture_origin='synthetic interpolated 24-point sealed trace' if a.dense else 'earlier source replay 9-point capture',
             observed_distinct_reservation_interval_cycles=endpoints[1]['reserve']['cycle']-endpoints[0]['reserve']['cycle'],
             all_channel_endpoints=all_endpoints,
             host_command=a.host, host_wire_start=frames[0][0], host_dispatch=execute,
             thermal_grant_relative_to_dispatch=relation,
             rx_accepted=len(rx.reads),burst=a.burst,offered_wire_hex=wire.hex(),
             rx_ring_peak=fg.rx_ring_peak,rx_ring_peak_cycle=fg.rx_ring_peak_cycle,
             rx_at_first_fit_return=fg.rx_at_first_fit_return,
             rx_ring_at_stop=(c.mem[fg.rx_base+128]-c.mem[fg.rx_base+129])&127,
             rx_foreground_consumed=len(fg.rx_reads),rx_hardware=rx_report,
             tx_uart_writes=len(tx.accepted), lcd=fg.calls[fg.render]['completed'],
             lcd_data_transitions=len(peripherals.lcd_writes),
             lcd_strobe_rises=sum(row['addr']==0x108 and row['value']&8 and not row['old']&8 for row in peripherals.lcd_writes))
    a.out.write_text(json.dumps(r,indent=2)+'\n')

if __name__=='__main__':
    main()
