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
    p.add_argument('--compb', type=int, default=255)
    p.add_argument('--ads-ready-cycle', type=int, default=1_999_700)
    p.add_argument('--timer-phase', type=int, default=3)
    p.add_argument('--adc-phase', type=int, default=1)
    p.add_argument('--first-t1', type=int, default=1_000)
    p.add_argument('--verbose', action='store_true')
    p.add_argument('--transport-report', type=Path)
    p.add_argument('--wire-start', type=int, default=2_130_001)
    a=p.parse_args()
    root=a.repo.resolve()
    sys.path[:0]=[str(root/'tools/task0032'), str(root/'research/task0032-step-output')]
    from linked_timer1 import load_interpreter
    from nested_e_linked import NestedE, initialize_rx, receiver_bounds, transmitter_bounds
    from peripheral_fixture import WarmPeripherals, ram_symbol
    from foreground_fixture import prepare_image, Foreground, ui_layout
    from avr_peripherals import NormalTimer
    from usart_rx import UsartRx
    from usart_tx import UsartTx

    module=load_interpreter()
    image=module.Image(a.image,'RF2000v2')
    digest=lambda b:hashlib.sha256(b).hexdigest()
    with ZipFile(a.image) as archive:
        summary=json.loads(archive.read('summary.json'))
        linked_uart = a.transport_report.read_bytes() if a.transport_report else archive.read('task0032/linked-transport.json')
        uart_report = json.loads(linked_uart)
        assert uart_report['candidate_sha'] == summary['sha']
        transport = uart_report['boards'][image.board]
        target=summary['targets'][image.board]
        elf=archive.read('RF2000v2/build/Repetier.ino.elf')
        assert elf==a.elf.read_bytes() and digest(elf)==target['elf_sha256']
        hex_image=archive.read('RF2000v2/build/Repetier.ino.hex')
        assert digest(hex_image)==target['image_sha256']['Repetier.ino.hex']
        disassembly=archive.read('RF2000v2/disassembly.txt')
        assert digest(elf) == transport['elf_sha256']
        assert digest(disassembly) == transport['disassembly_sha256']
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
                             twi_options=dict(sensor=dict(ready_cycle=a.ads_ready_cycle,raw=500,previous_raw=500)))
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
            # RF2000v2 Pins.h / FastIO.h LCD signal masks by PORT MMIO address.
            self.lcd={0x22:0x02, 0x31:0x20, 0x105:0x08, 0x108:0x0e}
            self.lcd_writes=[]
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
            if self.current is None and self.foreground_active and addr in self.lcd:
                current=self.c.mem[addr]
                changed=current ^ value
                if changed and not (changed & ~self.lcd[addr]):
                    self.advance(now)
                    self.lcd_writes.append(dict(cycle=now,addr=addr,old=current,value=value))
                    self.c.mem[addr]=value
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
        scope_ms=250
        def __init__(self,c,clock):
            super().__init__(c,clock)
            self.fit=c.img.find('ProbeTrace::advanceFit(')
            self.seal=c.img.find('ProbeTrace::beginFit(')
            self.seals=[]
            self.bed_sample_publications=[]
            renders = [addr for name, addr in c.img.symbols.items()
                       if re.match(r'^UIDisplay::refreshNormalPage\(\)(?:$| \[clone)', name)]
            self.render, = renders
            self.calls[self.fit]=dict(name='ProbeTrace::advanceFit',completed=[])
            self.calls[self.render]=dict(name='UIDisplay::refreshNormalPage',completed=[])
            self.execute=c.img.symbols['Commands::executeGCode(GCode*)']
            self.calls[self.execute]=dict(name='Commands::executeGCode',completed=[])
            self.temperature_flag_stores=[]
            self.fit_starts=[]

        def boundary(self,pc):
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
    host='M114'
    wire=(host+'\n').encode('ascii')
    queue=image.addr(ram_symbol(image,'commandQueue'))
    queue_layout=fields('::CommandQueue')
    assert c.get(queue+queue_layout['count_'])==0
    queue_read_at_entry=c.get(queue+queue_layout['read_'])
    frames=[(a.wire_start+i*640,a.wire_start+i*640+639,byte) for i,byte in enumerate(wire)]
    rx,tx=UsartRx(frames),UsartTx()
    clock=NestedE(c,False,peripherals=peripherals,rx=rx,rx_bounds=receiver_bounds(transport),
                  tx=tx,tx_bounds=transmitter_bounds(transport))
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
    # Seed warm post-setup T0 selection for the normal LCD temperature fields.
    c.symput('Extruder::current',image.addr('extruder'),2)
    c.symput('Printer::printJob',0)
    c.symput('Printer::idleStatus',0,1,4)
    c.symput('uid',-100,4,ui_layout(image.board)[1]['lastRefresh'])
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
    fieldput(c,zos,zos_fields,'phase_',8)  # MeasureSurface
    fieldput(c,zos,zos_fields,'hostCommandPending_',1)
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
    bed=image.addr('heatedBedController')
    ctl=fields('TemperatureController')
    float_bits=lambda v:int.from_bytes(struct.pack('<f',v),'little')
    fieldput(c,bed,ctl,'targetTemperatureC',float_bits(50),4)
    fieldput(c,bed,ctl,'pidHistoryValid',1)
    c.put(bed+ctl['tunedSensorType'],c.get(bed+ctl['sensorType']))
    c.put(bed+ctl['tunedPowerLimit'],c.get(bed+ctl['pidMax']))
    fieldput(c,bed,ctl,'lastTemperatureUpdate',-100,4)
    fieldput(c,bed,ctl,'previousTemperature',float_bits(45),4)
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
    assert fg.fit_starts and peripherals.watchdog_resets and len(peripherals.t3_writes)==2
    assert not c.symget(peripherals.names['heaterLeaseFailed']) and peripherals.t3.ocr[2]!=12500
    assert c.symget(peripherals.names['requestedDuty'],offset=2)>0
    assert c.symget(peripherals.names['requestedDuty'],2)==0
    assert peripherals.t5.ocr[0]!=12500
    first_fit=fg.calls[fg.fit]['completed'][0]
    first_heat=peripherals.t3_writes[-1]
    execute_calls=fg.calls[fg.execute]['completed']
    assert first_fit['start'] < frames[0][0] and frames[-1][1] < first_fit['end']
    assert not execute_calls, execute_calls
    assert c.get(queue+queue_layout['count_'])==1
    assert c.get(queue+queue_layout['read_'])==queue_read_at_entry
    slot_size=d.size(d.complete_types('GCode')[0])
    assert slot_size*2==queue_layout['read_']
    slot=queue+queue_layout['slots_']+queue_read_at_entry*slot_size
    gcode=fields('GCode')
    pending_m=c.get(slot+gcode['M'],2)
    assert c.get(slot+gcode['params'],2)&6==2 and pending_m==114
    assert [r['value'] for r in rx.reads]==list(wire) and not rx.dropped
    assert c.symget('UsbSerial::lossFlags_')==0
    first_watch=peripherals.deadline_writes[-1]
    previous_heat,previous_watch=peripherals.t3_writes[0],peripherals.deadline_writes[0]
    assert previous_heat['cycle'] < previous_watch['cycle'] < fg.seals[0] < first_fit['start'] < first_fit['end'] < first_heat['cycle'] < first_watch['cycle'], (fg.seals, first_fit, peripherals.t3_writes, peripherals.deadline_writes, fg.temperature_flag_stores)
    assert any(p['cycle']<previous_heat['cycle'] for p in fg.bed_sample_publications)
    assert any(previous_heat['cycle']<p['cycle']<first_heat['cycle'] for p in fg.bed_sample_publications)
    assert c.get(trace+tm['count_'])==len(source_points)
    assert c.get(trace+4*(len(source_points)-1),2,signed=True)==source_points[-1][0]
    assert c.get(trace+4*(len(source_points)-1)+2,2,signed=True)==source_points[-1][1]
    r=dict(scope='Warm RF2000v2 host-started scan with a seeded admitted host barrier, an already stationary Timer1, and an M114 received during the first fit. Unchanged ordinary UART ordering is confirmed through the next real heater and watchdog grants; M114 remains queued. No universal workload bound.',
           board=image.board,source_sha=summary['sha'],build_profile=summary.get('profile',summary.get('build_profile')),
           sha_elf=digest(elf),sha_hex=digest(hex_image),sha_disassembly=digest(disassembly),capture=source_points,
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
           heater_commit_interval_cycles=first_heat['cycle']-previous_heat['cycle'],
           progress_commit_interval_cycles=first_watch['cycle']-previous_watch['cycle'],
           latest_measurement=dict(sequence=c.get(gauge+131,2), transaction_count=len(peripherals.twi.transactions),
                                   final_point=source_points[-1],ads_ready_cycle=a.ads_ready_cycle),
           heater_commit_after_fit_return_cycles=first_heat['cycle']-first_fit['end'],
           progress_commit_after_fit_return_cycles=first_watch['cycle']-first_fit['end'],
           active_heater_duty=c.symget(peripherals.names['requestedDuty'],offset=2),
           interrupts=len(fg.interruptions),foreground_max_observed_mask_cycles=max(end-begin for begin,end in fg.masked_intervals),
           initial_peripherals=peripherals.initial)
    r.update(host_command=host, host_wire_start=a.wire_start, host_dispatch=None, pending_m=pending_m,
             rx_accepted=len(rx.reads),
             tx_uart_writes=len(tx.accepted), lcd=fg.calls[fg.render]['completed'],
             lcd_data_transitions=len(peripherals.lcd_writes),
             lcd_strobe_rises=sum(row['addr']==0x108 and row['value']&8 and not row['old']&8 for row in peripherals.lcd_writes))
    a.out.write_text(json.dumps(r,indent=2)+'\n')

if __name__=='__main__':
    main()
