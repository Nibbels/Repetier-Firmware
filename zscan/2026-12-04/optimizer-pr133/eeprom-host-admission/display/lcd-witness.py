#!/usr/bin/env python3
"""Run the real AVR main, first fit and a successful bed grant in a warm fixture."""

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
    p.add_argument('--elf', required=True, type=Path)
    p.add_argument('--points', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--owner', choices=('z-offset', 'bed-mesh'), required=True)
    p.add_argument('--lcd-initial-age-ms', type=int)
    p.add_argument('--finish-redraw', action='store_true')
    p.add_argument('--compensation-countdown', type=int, default=62)
    p.add_argument('--compb', type=int, default=255)
    p.add_argument('--ads-ready-cycle', type=int, default=1_999_700)
    p.add_argument('--ads-duration',type=int,default=2_000_000)
    p.add_argument('--align',action='store_true')
    p.add_argument('--timer-phase', type=int, default=3)
    p.add_argument('--adc-phase', type=int, default=1)
    p.add_argument('--first-t1', type=int, default=1_000)
    p.add_argument('--verbose', action='store_true')
    a=p.parse_args()
    root=a.repo.resolve()
    sys.path[:0]=[str(root/'tools/task0032'), str(root/'research/task0032-step-output')]
    from linked_timer1 import load_interpreter
    from nested_e_linked import NestedE, initialize_rx
    from peripheral_fixture import WarmPeripherals, ram_symbol
    from foreground_fixture import prepare_image, Foreground, InterruptReady, ui_layout
    from avr_peripherals import NormalTimer
    from usart_rx import UsartRx

    module=load_interpreter()
    image=module.Image(a.image,'RF2000v2')
    digest=lambda b:hashlib.sha256(b).hexdigest()
    with ZipFile(a.image) as archive:
        summary=json.loads(archive.read('summary.json'))
        target=summary['targets'][image.board]
        elf=archive.read('RF2000v2/build/Repetier.ino.elf')
        assert elf==a.elf.read_bytes() and digest(elf)==target['elf_sha256']
        hex_image=archive.read('RF2000v2/build/Repetier.ino.hex')
        assert digest(hex_image)==target['image_sha256']['Repetier.ino.hex']
        disassembly=archive.read('RF2000v2/disassembly.txt')
        for line in disassembly.decode().splitlines():
            match=re.match(r'^\s*([0-9a-f]+):\s*(.*)$',line)
            if match:
                raw_column=re.split(r'\t| {2,}',match[2],maxsplit=1)[0].strip()
                if re.fullmatch(r'[0-9a-f]{2}(?: [0-9a-f]{2})*',raw_column):
                    address,raw=int(match[1],16),bytes.fromhex(raw_column)
                    assert image.flash[address:address+len(raw)]==raw,(image.board,hex(address))
    assert subprocess.check_output(['git','-C',root,'rev-parse','HEAD'],text=True).strip()==summary['sha']
    d=runpy.run_path(str(root/'tools/scan-beta-linked-fit.py'))['Dwarf'](a.elf)
    fit_image=d.layouts(24)
    source_points=json.loads(a.points.read_text())['captured_points']

    def fields(type_name):
        rows=[{name:off for name,(off,_) in d.members(t).items()} for t in d.complete_types(type_name)]
        assert all(r==rows[0] for r in rows)
        return rows[0]

    def fieldput(c, base, f, key, value, size=1):
        c.put(base+f[key],value,size)

    class Thermo(WarmPeripherals):
        def __init__(self,c):
            previous_age_ticks=6250
            super().__init__(c,timer_phase=a.timer_phase,adc_phase=a.adc_phase,
                             timer3_counter=previous_age_ticks,foreground=True,
                             timer_read_order='early-before-clock',adc_start_tie='edge-before-write',
                             e_old_equality='cancel-old-match',
                             twi_options=dict(sensor=dict(ready_cycle=a.ads_ready_cycle,raw=500,previous_raw=500,next_conversion_cycles=a.ads_duration)))
            self.initial_counter=previous_age_ticks
            self.bed=2
            self.bed_mask=8
            self.bed_pin=(0x2c,2)
            assert self.bed_pin in self.off_outputs
            self.off_outputs.remove(self.bed_pin)
            a_phase=a.timer_phase
            self.t3=NormalTimer(16,256,a_phase,previous_age_ticks,(0,0,12500))
            self.t5=NormalTimer(16,256,a_phase,previous_age_ticks,(12500,0,0))
            self.t3_writes=[]
            self.lcd_writes = []
            c.mem[0x71]=8
            c.put(0x9c,12500,2)
            c.put(0x124, previous_age_ticks,2)
            c.symput(self.names['requestedDuty'],255,offset=2)
            c.symput(ram_symbol(c.img,'heaterResetCookie'),0xd39a6c51,4)
            self.adc.inputs.update({13:980,14:980,15:918,12:980})
            for i,ch in enumerate(self.channels):
                c.symput(self.names['temperatureAdcReady'],1,offset=i)
                c.symput(self.names['temperatureAdcValues'],self.adc.inputs[ch]*4,2,2*i)
                c.symput(self.names['temperatureAdcPublishedAt'],0,4,4*i)
                c.symput(self.names['heaterSampleState'],3,offset=i)
                c.symput(ram_symbol(c.img,'heaterSampleStamp'),previous_age_ticks-1024,2,2*i)
            c.symput(ram_symbol(c.img,'heaterBatchStart'),previous_age_ticks)
            c.symput(ram_symbol(c.img,'heaterBatchValid'),1)
            self.initial.update(powerScope='bed-only active, valid distinct cached tickets and plausible raw values',
                                timer3Counter=previous_age_ticks,timer5Counter=previous_age_ticks,
                                timer3Ocr=[0,0,12500],timer3Mask=8,
                                channelInput10bit=self.adc.inputs,
                                ticketAgeTicks=1024)

        def write(self,addr,value,now):
            # Exact RF2000v2 LCD pins from Pins.h and FastIO.h.
            mask = {0x22: 0x02, 0x31: 0x20, 0x105: 0x08, 0x108: 0x0e}.get(addr, 0)
            if mask and self.current is None and self.foreground_active:
                before = self.c.mem[addr]
                changed = before ^ value
                if changed and not (changed & ~mask):
                    self.advance(now)
                    self.lcd_writes.append((now, addr, before, value))
                    self.c.mem[addr] = value
                    return True
            if addr not in (0x71,0x9c,0x9d):
                return super().write(addr,value,now)
            assert self.current is None and self.foreground_active and not self.c.flag(7)
            self.advance(now)
            if addr==0x71:
                assert value in (0,self.bed_mask),('heater other than bed armed',value)
                self.c.mem[addr]=value
            elif addr==0x9d:
                self.temp[3]=value
            else:
                deadline=(self.temp[3]<<8)|value
                assert 4 < (self.t3.ocr[2]-self.t3.counter)&65535 <= 12500
                assert self.t3.flags & self.bed_mask == 0
                self.t3.write_ocr(2,deadline,now)
                self.t3_writes.append(dict(cycle=now,value=deadline,counter=self.t3.counter))
            return True

        def advance(self,now):
            super().advance(now)
            assert not (self.t3.flags & self.c.mem[0x71] & self.bed_mask), ('unexpected active heater expiry',now)
            assert not (self.t5.flags&2), ('unexpected progress expiry',now)

    class ScanForeground(Foreground):
        scope_ms=650
        def __init__(self,c,clock):
            super().__init__(c,clock)
            self.fit=c.img.find('ProbeTrace::advanceFit(')
            self.seal=c.img.find('ProbeTrace::beginFit(')
            self.seals=[]
            self.bed_sample_publications=[]
            renders = [addr for name, addr in c.img.symbols.items()
                       if re.match(r'^UIDisplay::serviceDisplay\(\)(?:$| \[clone)', name)]
            self.render, = renders
            self.calls[self.fit]=dict(name='ProbeTrace::advanceFit',completed=[])
            self.calls[self.render]=dict(name='UIDisplay::serviceDisplay',completed=[])
            self.temperature_flag_stores=[]
            self.fit_starts=[]

        def full_redraw_after_fit(self):
            if not self.calls[self.fit]['completed']:
                return False
            fit_end = self.calls[self.fit]['completed'][0]['end']
            return sum(addr == 0x108 and value & 8 and not (before & 8) and cycle > fit_end
                       for cycle, addr, before, value in self.clock.peripherals.lcd_writes) >= 168

        def boundary(self,pc):
            if a.align and self.calls[self.fit]['completed'] and self.clock.peripherals.watchdog_resets:
                fit_end=self.calls[self.fit]['completed'][0]['end']
                if (self.clock.peripherals.watchdog_resets[-1]['cycle'] > fit_end
                    and (not a.finish_redraw or self.full_redraw_after_fit())):
                    self.finished=True
                    raise InterruptReady(None)
            if a.lcd_initial_age_ms is None:
                assert not self.clock.peripherals.lcd_writes, 'quiet control reached LCD writes'
            feed=self.feed
            self.feed=-1  # Existing fixture otherwise asserts zero heat demand.
            try:
                super().boundary(pc)
            finally:
                self.feed=feed
            if pc==feed:
                assert (self.c.r[24],self.c.r[22])==(1,1)
            if pc==self.seal:
                self.seals.append(self.clock.now())
            if pc==self.fit:
                self.fit_starts.append(self.clock.now())

    c=module.CPU(prepare_image(module,image))
    initialize_rx(c)
    peripherals=Thermo(c)
    clock=NestedE(c,False,peripherals=peripherals,rx=UsartRx([]),rx_bounds={})
    fg=ScanForeground(c,clock)
    observed_write=c.write
    temp_flag=image.addr(peripherals.names['temperatureTick'])
    bed_sample_state=image.addr(peripherals.names['heaterSampleState'])+2
    def observe_write(addr,value):
        if addr==temp_flag:
            fg.temperature_flag_stores.append(dict(cycle=clock.now(),value=value,pc=hex(clock.instruction_pc)))
        if addr==bed_sample_state and clock.vector==22 and (value&3)==3:
            stamp=c.symget(ram_symbol(image,'heaterSampleStamp'),2,offset=4)
            fg.bed_sample_publications.append(dict(cycle=clock.now(),timer3_batch_start=stamp))
        observed_write(addr,value)
    c.write=observe_write
    observed_read=c.read
    def observe_read(addr):
        if addr==0xc1:
            raise AssertionError(('unexpected USART foreground read',clock.now(), c.calls[-20:], fg.fit_starts,
                                  peripherals.t3_writes, fg.temperature_flag_stores[-3:]))
        return observed_read(addr)
    c.read=observe_read
    c.symput('Extruder::current', image.addr('extruder'), 2)  # warm post-setup T0
    c.symput('Printer::printJob',0)
    c.symput('Printer::idleStatus',0,1,4)
    if a.lcd_initial_age_ms is None:
        refresh_age, button_age = 100, 21_000
    else:
        assert 0 < a.lcd_initial_age_ms < 800
        refresh_age, button_age = a.lcd_initial_age_ms, 1_000
    c.symput('uid', -refresh_age, 4, ui_layout(image.board)[1]['lastRefresh'])
    c.symput('uid', -button_age, 4, ui_layout(image.board)[1]['lastButtonStart'])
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
    if a.owner == 'z-offset':
        owner = image.addr(ram_symbol(image, 'zOffsetScanE'))
        fieldput(c, owner, fields('::ZOffsetScan'), 'phase_', 8)  # MeasureSurface
    else:
        owner = image.addr(ram_symbol(image, 'heatBedScanE'))
        fieldput(c, owner, fields('::HeatBedScan'), 'phase_', 14)  # MeasureMeshPoint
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
    # First pressure window armed after guarded move. One old conversion is in flight.
    measure=pressure+pressure_fields['measurement_']
    m=fields('PressureMeasurement')
    setting=fields('PressureMeasurement::Settings')
    fieldput(c,measure+m['settings_'],setting,'readings',3)
    fieldput(c,measure+m['settings_'],setting,'spacingMs',15,2)
    fieldput(c,measure+m['settings_'],setting,'tolerance',15,2)
    for key,value,width in [('nextAt_',115,4),('firstStartedAtMs_',0,4),('lastReadAtMs_',0,4),
                            ('sum_',0,4),('minimum_',32767,2),('maximum_',-32768,2),('allMinimum_',32767,2),
                            ('allMaximum_',-32768,2),('lastSequence_',0,2),('count_',0,1),('result_',1,1)]:
        fieldput(c,measure,m,key,value,width)
    zm=fields('ZMotion')
    fieldput(c,image.addr('Printer::zMotion'),zm,'scanSteps_',-383,4)
    eo=fields('ExtrusionOutput')
    fieldput(c,image.addr('Printer::extrusionOutput'),eo,'inhibitMask_',4)  # MotorsDisabled
    gauge=image.addr('Printer::strainGauge')
    c.put(gauge+11,-130,4);c.put(gauge+15,-1,4);c.put(gauge+19,162,2);c.put(gauge+21,500,2)
    c.put(gauge+131,162,2);c.put(gauge+133,125,2);c.put(gauge+137,1);c.put(gauge+138,1);c.put(gauge+139,1)
    bed=image.addr('heatedBedController')
    ctl=fields('TemperatureController')
    float_bits=lambda v:int.from_bytes(struct.pack('<f',v),'little')
    fieldput(c,bed,ctl,'targetTemperatureC',float_bits(50),4)
    fieldput(c,bed,ctl,'pidHistoryValid',1)
    c.put(bed+ctl['tunedSensorType'],c.get(bed+ctl['sensorType']))
    c.put(bed+ctl['tunedPowerLimit'],c.get(bed+ctl['pidMax']))
    fieldput(c,bed,ctl,'lastTemperatureUpdate',-100,4)
    fieldput(c,bed,ctl,'previousTemperature',float_bits(45),4)
    assert 1 <= a.compensation_countdown <= 63
    c.symput('__vector_22::compensationCountdown', a.compensation_countdown)
    c.symput('__vector_22::counter100Periodical',a.compb,2)
    c.put(0x88,3000,2)
    now=0;t1_due=a.first_t1
    def may_finish():
        if not fg.calls[fg.fit]['completed']:
            return False
        fit_end=fg.calls[fg.fit]['completed'][0]['end']
        return (not a.finish_redraw or fg.full_redraw_after_fit()) and (
            not a.align or any(x['cycle'] > fit_end for x in peripherals.deadline_writes))
    while True:
        vector,now=fg.run_until_interrupt(now,t1_due,may_finish)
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
            assert vector in (22,23)
            now=clock.run(vector,now,interrupted=True)
    assert fg.fit_starts and peripherals.watchdog_resets and len(peripherals.t3_writes)>=4
    assert not c.symget(peripherals.names['heaterLeaseFailed']) and peripherals.t3.ocr[2]!=12500
    assert c.symget(peripherals.names['requestedDuty'],offset=2)>0
    assert c.symget(peripherals.names['requestedDuty'],2)==0
    assert peripherals.t5.ocr[0]!=12500
    first_fit=fg.calls[fg.fit]['completed'][0]
    first_heat=next((x for x in peripherals.t3_writes if x['cycle']>first_fit['end']),None)
    first_watch=next((x for x in peripherals.deadline_writes if x['cycle']>first_fit['end']),None)
    previous_heat=max((x for x in peripherals.t3_writes if x['cycle']<first_fit['start']),key=lambda x:x['cycle'])
    previous_watch=max((x for x in peripherals.deadline_writes if x['cycle']<first_fit['start']),key=lambda x:x['cycle'])
    assert previous_heat['cycle'] < previous_watch['cycle'] < first_fit['start']
    assert fg.seals[0] < first_fit['start'] < first_fit['end']
    if a.align:
        assert first_fit['end'] < first_heat['cycle'] < first_watch['cycle']
    assert any(p['cycle']<previous_heat['cycle'] for p in fg.bed_sample_publications)
    if a.align:
        assert any(previous_heat['cycle']<p['cycle']<first_heat['cycle'] for p in fg.bed_sample_publications)
    assert c.get(trace+tm['count_'])==len(source_points)
    assert c.get(trace+4*(len(source_points)-1),2,signed=True)==source_points[-1][0]
    assert c.get(trace+4*(len(source_points)-1)+2,2,signed=True)==source_points[-1][1]
    r=dict(scope='Conditional finite warm linked clearance replay; stationary Timer1, warm state directly after returned guarded clearance, new empty pressure window and an older active conversion. Real TWI status and result frames complete last conversion, production code seals the recorded pressure window and enters first fit, and actual thermal scheduler commits both previous and next bed/progress renewals. Bed-only tuned target, quiet UART, released keys, normal LCD refresh enabled according to the initial display state. Finite fixture with declared motion prehistory and timing phases.',
           board=image.board,source_sha=summary['sha'],build_profile=summary.get('profile',summary.get('build_profile')),
           sha_elf=digest(elf),sha_hex=digest(hex_image),sha_disassembly=digest(disassembly),capture=source_points,
           owner=a.owner,lcd_initial_age_ms=a.lcd_initial_age_ms,
           lcd_calls=fg.calls[fg.render]['completed'],
           lcd_strobe_rises=sum(addr == 0x108 and value & 8 and not (before & 8)
                                for _, addr, before, value in peripherals.lcd_writes),
           compensation_countdown_start=a.compensation_countdown,
           temperature_counter_start=a.compb,first_timer1_release=a.first_t1,
           first_fit=first_fit,heater_commits=peripherals.t3_writes,progress_commits=peripherals.deadline_writes,
           watchdog_feeds=peripherals.watchdog_resets,compare_tail_bound_observed=max(peripherals.rearms),
           thermal_calls=fg.calls[fg.thermal]['completed'],temperature_flag_stores=fg.temperature_flag_stores,
           pressure_seal=fg.seals[0],bed_sample_publications=fg.bed_sample_publications,
           twi_completed_reads=[dict(start=t['startWrite'],stopComplete=t['stopComplete'],
                                     data=[x['value'] for x in t['received']]) for t in peripherals.twi.transactions
                                if 'startWrite' in t and 'stopComplete' in t and t['received']],
           heater_grant_epoch_age_at_fit_ticks=(peripherals.t3.counter_at(first_fit['start'])-(previous_heat['value']-12500))&65535,
           progress_grant_epoch_age_at_fit_ticks=(peripherals.t5.counter_at(first_fit['start'])-(previous_watch['value']-12500))&65535,
           heater_commit_to_fit_entry_cycles=first_fit['start']-previous_heat['cycle'],
           progress_commit_to_fit_entry_cycles=first_fit['start']-previous_watch['cycle'],
           heater_commit_interval_cycles=first_heat['cycle']-previous_heat['cycle'] if first_heat else None,
           progress_commit_interval_cycles=first_watch['cycle']-previous_watch['cycle'] if first_watch else None,
           latest_measurement=dict(sequence=c.get(gauge+131,2), transaction_count=len(peripherals.twi.transactions),
                                   final_point=source_points[-1],ads_ready_cycle=a.ads_ready_cycle),
           heater_commit_after_fit_return_cycles=first_heat['cycle']-first_fit['end'] if first_heat else None,
           progress_commit_after_fit_return_cycles=first_watch['cycle']-first_fit['end'] if first_watch else None,
           active_heater_duty=c.symget(peripherals.names['requestedDuty'],offset=2),
           interrupts=len(fg.interruptions),foreground_max_observed_mask_cycles=max(end-begin for begin,end in fg.masked_intervals),
           initial_peripherals=peripherals.initial)
    a.out.write_text(json.dumps(r,indent=2)+'\n')

if __name__=='__main__':
    main()
