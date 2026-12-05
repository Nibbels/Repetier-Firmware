#!/usr/bin/env python3
"""Actual linked all-off Timer3 wrap -> regular thermal restart.

Finite warm component fixture: exact Timer0 PWM/OVF and regular thermal
service; no motion, UART, UI dispatch or boot-reachability assertion.
"""
import argparse, hashlib, json, runpy, struct, subprocess, sys
from pathlib import Path
from zipfile import ZipFile

PIN='acbca7e8a2a9438274995afefa1d8274ec37ad54'
TREE='7512d86748562234ac07e8eb643c5f322fee8bad'
ZIP='154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0'

def main():
    global PIN,TREE,ZIP
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',choices=('1953','1984'),default='1953')
    for name in ('repo','image','elf','out'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--board',required=True)
    p.add_argument('--mode',choices=('held','publication','held-newer'),required=True)
    p.add_argument('--mask',type=int,required=True)
    p.add_argument('--held-channel',type=int,default=0)
    p.add_argument('--phase',type=int,default=3)
    p.add_argument('--adc-phase',type=int,default=1)
    p.add_argument('--read-order',choices=('early-before-clock','late-after-clock'),default='early-before-clock')
    p.add_argument('--defer-sreg',action='store_true')
    a=p.parse_args()
    if a.baseline=='1984':PIN,TREE,ZIP='157251bf1d01988f58a43f5f9a2b301d6e75ff38','aee9f376760b8545cdc574a6c92d1a64b9d8b249','b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914'
    sha=lambda data:hashlib.sha256(data).hexdigest()
    assert sha(a.image.read_bytes())==ZIP
    git=lambda *x:subprocess.check_output(['git','-C',str(a.repo),*x],text=True).strip()
    assert git('rev-parse','HEAD')==PIN and git('rev-parse','HEAD:Repetier')==TREE
    sys.path[:0]=[str(a.repo/'tools/task0032'),str(a.repo/'research/task0032-step-output')]
    from linked_timer1 import load_interpreter
    from nested_e_linked import initialize_rx
    from foreground_fixture import prepare_image
    from peripheral_fixture import WarmPeripherals,ram_symbol
    from avr_peripherals import NormalTimer
    module=load_interpreter()
    image=module.Image(a.image,a.board)
    with ZipFile(a.image) as z:
        summary=json.loads(z.read('summary.json'))
        assert summary['sha']==PIN and not summary['failures']
        target=summary['targets'][a.board]
        elf=z.read(a.board+'/build/Repetier.ino.elf')
        assert elf==a.elf.read_bytes() and sha(elf)==target['elf_sha256']
        # The pinned interpreter consumes the linked disassembly. Verify
        # actual bytes of every decoded instruction against its flash image.
        import re
        for line in z.read(a.board+'/disassembly.txt').decode().splitlines():
            m=re.match(r'^\s*([0-9a-f]+):\s*(.*)$',line)
            if m:
                raw=re.split(r'\t| {2,}',m[2],maxsplit=1)[0].strip()
                if re.fullmatch(r'[0-9a-f]{2}(?: [0-9a-f]{2})*',raw):
                    pc,b=int(m[1],16),bytes.fromhex(raw)
                    assert image.flash[pc:pc+len(b)]==b,(a.board,hex(pc))
        assert sha(z.read(a.board+'/build/sketch/HAL.cpp'))=='2746332e93e92f537f1d14c4059db15085c1a707f540fcb0690193825a7cfd8a'
    c=module.CPU(prepare_image(module,image));initialize_rx(c)
    c.symput('Extruder::current',image.addr('extruder'),2)
    c.symput('Printer::printJob',0)
    c.mem[0x6f]=0
    d=runpy.run_path(str(a.repo/'tools/scan-beta-linked-fit.py'))['Dwarf'](a.elf)
    def fields(name):
        rows=[{k:off for k,(off,_) in d.members(t).items()} for t in d.complete_types(name)]
        assert rows and all(r==rows[0] for r in rows),name
        return rows[0]
    ctl=fields('TemperatureController')
    controllers=[c.get(image.addr('tempController')+2*i,2) for i in range(image.sizes['tempController']//2)]
    n=len(controllers);bed=n-1
    assert n==(3 if a.board in ('RF2000','RF2000v2') else 2) and 0<a.mask<1<<n
    active=[i for i in range(n) if a.mask&(1<<i)]
    assert a.held_channel in active
    names={k:ram_symbol(image,k) for k in ('heaterSampleState','heaterSampleStamp','heaterBatchStart','heaterBatchValid','heaterBatchPrevious','heaterGrantProgress','heaterResetCookie','autotuneIndex')}
    initial=65528;wrap=8*256-a.phase
    previous_deadline=(initial+10000)&65535
    pins=[(0x23,4)]+([(0x100,6)] if n==3 else [])+[(0x100,5) if a.board=='RF1000' else (0x2c,2)]
    duty_caps={i:(192 if i==bed else 64 if i==0 else 128) for i in active}
    grants=[];mask_writes=[];flag_writes=[];state_writes=[];publications=[];calls=[];passes=[]
    class Power(WarmPeripherals):
        def advance(self,now):
            super().advance(now)
            assert not self.t3.flags & self.c.mem[0x71] & (a.mask<<1),('enabled T3 expiry',now)
            assert not self.t5.flags&2,('T5 expiry',now)
        def write(self,addr,value,now,pc=None):
            if addr==0x38:
                self.advance(now)
                assert not value&self.c.mem[0x71],('active compare flag clear',now,value)
                flag_writes.append(dict(cycle=now,value=value,old=self.t3.flags,pc=hex(pc)))
            if addr==0x71 or 0x98<=addr<0x98+2*n:
                self.advance(now)
                assert self.current is None and self.foreground_active and not self.c.flag(7)
                if addr==0x71:
                    old=self.c.mem[addr]
                    assert not value&~(a.mask<<1)
                    for i in range(n):
                        if (value&~old)&(2<<i):
                            assert not self.t3.flags&(2<<i) and 4<(self.t3.ocr[i]-self.t3.counter)&65535<=12500
                            assert self.get('requestedDuty',1) if i==0 else self.c.symget(self.names['requestedDuty'],offset=i)
                    mask_writes.append(dict(cycle=now,old=old,value=value,pc=hex(pc)))
                    self.c.mem[addr]=value
                elif addr&1:self.temp[3]=value
                else:
                    i=(addr-0x98)//2;old_active=bool(self.c.mem[0x71]&(2<<i))
                    assert i in active
                    if old_active:assert 4<(self.t3.ocr[i]-self.t3.counter)&65535<=12500 and not self.t3.flags&(2<<i)
                    deadline=(self.temp[3]<<8)|value
                    self.t3.write_ocr(i,deadline,now)
                    grants.append(dict(cycle=now,channel=i,oldActive=old_active,deadline=deadline,counter=self.t3.counter,oldFlags=self.t3.flags,pc=hex(pc)))
                return True
            if a.board=='RF1000' and self.current is None and self.foreground_active and addr==0x25 and not ((self.c.mem[addr]^value)&~0x80):
                self.advance(now);self.c.mem[addr]=value;return True
            return super().write(addr,value,now,pc)
    peri=Power(c,timer_phase=a.phase,adc_phase=a.adc_phase,timer3_counter=initial,
               foreground=True,timer_read_order=a.read_order,adc_start_tie='edge-before-write',e_old_equality='cancel-old-match')
    peri.t3=NormalTimer(16,256,a.phase,initial,(0,0,0))
    peri.t5=NormalTimer(16,256,a.phase,initial,(previous_deadline,0,0))
    c.put(0x124,initial,2);c.put(0x128,previous_deadline,2);c.mem[0x71]=0
    assert c.symget(names['autotuneIndex'])==255
    assert all(c.symget(peri.names['requestedDuty'],offset=i)==0 for i in range(n))
    if a.board=='RF1000':c.mem[0x24]|=0x80
    for i in active:peri.off_outputs.remove(pins[i])
    peri.adc.inputs.update({13:980,14:980,15:918,12:980})
    for i,ch in enumerate(peri.channels):
        c.symput(peri.names['temperatureAdcReady'],1,offset=i)
        c.symput(peri.names['temperatureAdcValues'],peri.adc.inputs[ch]*4,2,2*i)
        c.symput(peri.names['temperatureAdcPublishedAt'],-5-8*i,4,4*i)
        c.symput(names['heaterSampleState'],3,offset=i)
        c.symput(names['heaterSampleStamp'],initial-1024-256*i,2,2*i)
    c.symput(names['heaterBatchStart'],initial,2)
    c.symput(names['heaterBatchValid'],1)
    c.symput(names['heaterBatchPrevious'],0)
    c.symput(names['heaterResetCookie'],0,4)
    for i,controller in enumerate(controllers):
        assert c.get(controller+ctl['pwmIndex'])==i==c.get(controller+ctl['sensorPin'])
        if i not in active:continue
        cap=duty_caps[i];c.put(controller+ctl['pidMax'],cap)
        c.put(controller+ctl['tunedSensorType'],c.get(controller+ctl['sensorType']))
        c.put(controller+ctl['tunedPowerLimit'],cap)
        def fp(k,x):c.put(controller+ctl[k],int.from_bytes(struct.pack('<f',x),'little'),4)
        fp('tempIStateLimitMax',min(c.get(controller+ctl['pidDriveMax']),cap))
        fp('tempIStateLimitMin',-min(c.get(controller+ctl['pidDriveMin']),cap))
        fp('targetTemperatureC',50 if i==bed else 180)
        fp('previousTemperature',45)
        c.put(controller+ctl['pidHistoryValid'],1)
        c.put(controller+ctl['lastTemperatureUpdate'],-100,4)
    # First regular tick: first COMPB (held) or just after first completed
    # ADC batch (publication). In held-newer, let one whole ADC rotation plus
    # the next channel batch complete before the first tick.
    first_tick_jobs=1 if a.mode=='held' else 33 if a.mode=='publication' else 32*(len(peri.channels)+a.held_channel+1)+2
    assert first_tick_jobs<391
    c.symput('__vector_22::counter100Periodical',391-first_tick_jobs,2)
    # Restricted nonnested interrupt dispatcher, with real return address
    # on the actual interpreter stack. Same entry and MMIO clock semantics
    # as NestedE.run. No synthetic thermal service or GPIO operation.
    original_read,original_write,original_boundary=c.read,c.write,c.boundary
    sentinel=0x3fffe
    context={'vector':None,'pc':None,'return_pc':None,'returns':None,'defer':False}
    state_base=image.addr(names['heaterSampleState'])
    stamp_base=image.addr(names['heaterSampleStamp'])
    def read(addr):
        pc=context['pc'];op=image.code[pc][1]
        value=peri.read(addr,c.cy,c.cy+int(op in ('lds','ld','ldd')),op,pc)
        return original_read(addr) if value is None else value
    def write(addr,value):
        pc=context['pc']
        if state_base<=addr<state_base+len(peri.channels):
            old=c.mem[addr]
            if old!=value:state_writes.append(dict(cycle=c.cy,channel=addr-state_base,old=old,value=value,pc=hex(pc),vector=context['vector'],stamp=c.get(stamp_base+2*(addr-state_base),2)))
        if not peri.write(addr,value,c.cy,pc):original_write(addr,value)
    def vector(v,resume):
        assert v in (22,23) and context['vector'] is None and c.flag(7)
        saved=(bytes(c.r),c.sreg,c.sp,c.return_stack[:],bytes(c.mem[0x5b:0x5d]))
        before=len(peri.adc.reads);old_foreground=peri.foreground_active
        context.update(vector=v,return_pc=resume,returns=c.return_stack[:])
        peri.foreground_active=False
        peri.begin(v,c.cy)
        c.setflag(7,0);c.cy+=5;peri.acknowledge(v,c.cy)
        c.run(v*4,return_pc=resume)
        peri.finish(v,c.cy)
        assert (bytes(c.r),c.sreg,c.sp,c.return_stack,bytes(c.mem[0x5b:0x5d]))==saved
        context.update(vector=None,return_pc=None,returns=None,defer=True)
        peri.foreground_active=old_foreground
        after=len(peri.adc.reads)
        assert after-before in (0,1)
        if after!=before and after%32==0:
            i=peri.channels.index(peri.adc.reads[-1]['channel'])
            batch=peri.adc.reads[after-32:after]
            assert len(batch)==32 and all(x['channel']==peri.channels[i] and x['highCycle'] is not None for x in batch)
            raw=c.symget(peri.names['temperatureAdcValues'],2,2*i)
            assert raw==sum(x['value'] for x in batch)//8
            publications.append(dict(cycle=c.cy,channel=i,raw=raw,state=c.get(state_base+i),stamp=c.get(stamp_base+2*i,2),
                 batchFirstRead=batch[0]['lowCycle'],batchLastRead=batch[-1]['highCycle'],
                 nextBatchStart=c.symget(names['heaterBatchStart'],2),nextBatchValid=c.symget(names['heaterBatchValid']),
                 nextBatchPrevious=c.symget(names['heaterBatchPrevious'])))
    def boundary(pc):
        peri.advance(c.cy)
        if context['vector'] is not None:
            if pc==context['return_pc'] and c.return_stack==context['returns']:return
            assert not c.flag(7)
        else:
            if pc==sentinel:return
            if c.flag(7) and not context['defer']:
                v=peri.select()
                if v is not None:
                    vector(v,pc)
            # After a RETI or explicit SEI, execute the one resumed
            # instruction before admitting another pending interrupt.
        context['pc']=pc
        _,op,args,_=image.code[pc]
        context['defer']=op=='sei' or (op=='bset' and int(args[0],0)==7) or (a.defer_sreg and op in ('out','sts') and int(args[0],0)==(0x3f if op=='out' else 0x5f))
        original_boundary(pc)
    c.read=read;c.write=write;c.boundary=boundary;c.watchdog_reset=lambda:peri.watchdog_reset(c.cy,context['pc'])
    c.setflag(7,1);c.pc=sentinel
    def idle_until(t):
        assert c.flag(7) and c.sp==0x21ff and not c.return_stack
        while c.cy<t:
            peri.advance(c.cy)
            v=peri.select()
            if v is None:
                due=min(t,peri.next_interrupt)
                assert due>c.cy
                c.cy=due;peri.advance(c.cy)
                v=peri.select()
            if v is not None:
                # A foreground idle instruction is available between RETIs.
                if context['defer']:
                    c.cy+=1;peri.advance(c.cy);context['defer']=False;v=peri.select()
                if v is not None:vector(v,sentinel)
        peri.advance(c.cy)
    def next_tick():
        while not c.symget(peri.names['temperatureTick']):
            idle_until(max(c.cy+1,peri.next_interrupt))
        assert not peri.t0.coalesced[1] and not peri.t0.coalesced[4]
    def call(name,args=()):
        for r,v,width in args:
            if width==2:c.setpair(r,v)
            else:c.r[r]=v
        before=c.cy;peri.foreground_active=True
        c.run(image.find(name),limit=3000000)
        peri.foreground_active=False
        assert c.sp==0x21ff and not c.return_stack and c.r[1]==0 and c.flag(7)
        calls.append(dict(name=name,start=before,end=c.cy,return8=c.r[24]))
        return c.r[24]
    scratch=image.addr('__bss_end')+16
    assert scratch+16<0x21ff
    # Source HeaterSample field order and actual linked AVR ABI are checked
    # independently by the object's three-byte DWARF members.
    sm=fields('HAL::HeaterSample')
    assert sm=={'index_':0,'stamp_':1},sm
    obj=scratch;raw=scratch+3;pub=scratch+5
    def read_sample():
        c.put(obj,255);c.put(obj+1,0,2)
        assert call('HAL::HeaterSample::read(',((24,obj,2),(22,a.held_channel,1),(20,raw,2),(18,pub,2)))==1
        assert 0<c.get(raw,2)<4092
        return dict(index=c.get(obj),stamp=c.get(obj+1,2),raw=c.get(raw,2),published=c.get(pub,4),cycle=c.cy)
    def stale_duty():
        old=len(grants);oldmask=c.mem[0x71]
        call('HAL::setHeaterDuty(',((24,a.held_channel,1),(22,duty_caps[a.held_channel],1),(20,obj,2)))
        assert len(grants)==old and c.mem[0x71]==oldmask==0
        assert not any(c.symget(peri.names['requestedDuty'],offset=i) for i in range(n))
        assert not c.symget(peri.names['heaterLeaseFailed'])
    def release():call('HAL::HeaterSample::release()',((24,obj,2),));assert c.get(obj)==255
    def off():return c.mem[0x71]==0 and not any(c.symget(peri.names['requestedDuty'],offset=i) for i in range(n)) and all(not c.mem[p+2]&(1<<b) for p,b in pins)
    old_sample=None;denied=None;newer=None;diagnostic=None
    if a.mode!='publication':
        old_sample=read_sample()
        assert old_sample['index']==a.held_channel and c.get(state_base+a.held_channel)==31 and c.cy<wrap
        if a.mode=='held':
            idle_until(wrap+512)
            assert peri.t3.flags&1 and peri.t3.flags&(2<<a.held_channel) and off()
        else:
            # Keep the actual old object alive through a post-wrap eligible
            # publication of the same channel, before trying to consume it.
            while not any(x['channel']==a.held_channel and x['state']&3==3 for x in publications):
                idle_until(max(c.cy+1,peri.next_interrupt))
                assert c.cy<first_tick_jobs*4096
            newer=[x for x in publications if x['channel']==a.held_channel and x['state']&3==3][-1]
            assert c.get(state_base+a.held_channel)&4 and not c.get(state_base+a.held_channel)&8
        stale_duty()
        denied=dict(cycle=c.cy,state=c.get(state_base+a.held_channel),flags=peri.t3.flags,grants=len(grants))
        assert not denied['state']&8 and not denied['flags']&1
        release()
        if a.mode=='held':
            diagnostic=read_sample()
            assert diagnostic['index']==255
            stale_duty();release()
        else:
            assert c.get(state_base+a.held_channel)&7==3
    assert off()
    for number in range(3):
        next_tick()
        start=c.cy;before=len(grants);feeds=len(peri.watchdog_resets)
        before_states=[c.get(state_base+i) for i in range(len(peri.channels))]
        assert call('Commands::serviceTemperatureTick()')==1
        assert not c.symget(peri.names['temperatureTick'])
        assert len(peri.watchdog_resets)==feeds+1
        assert not c.symget(peri.names['heaterLeaseFailed'])
        new=grants[before:];expected_on=number>0 or a.mode=='held-newer'
        if expected_on:
            assert [x['channel'] for x in new]==active,(number,new,active,before_states)
            assert c.mem[0x71]==a.mask<<1
            assert all(c.symget(peri.names['requestedDuty'],offset=i)==duty_caps.get(i,0) for i in range(n))
            for g in new:
                i=g['channel'];assert any(x['channel']==i and x['state']&3==3 and wrap<x['batchFirstRead']<x['cycle']<g['cycle'] for x in publications)
                assert any(x['channel']==i and x['old']&8 and not x['value']&8 and int(x['pc'],16)>=image.find('HAL::setHeaterDuty(') and x['cycle']<g['cycle'] and x['cycle']>=start for x in state_writes)
        else:assert not new and off(),(number,new,before_states)
        passes.append(dict(number=number,start=start,end=c.cy,initialStates=before_states,grants=new,watchdog=peri.watchdog_resets[-1],duties=[c.symget(peri.names['requestedDuty'],offset=i) for i in range(n)]))
    # Every active pin must really have risen after its first valid grant,
    # and fallen at its partial-duty compare. No rising edge before grant.
    first_grant={i:next(g['cycle'] for g in grants if g['channel']==i) for i in active}
    edges={}
    for i,(pin,bit) in enumerate(pins):
        changes=[dict(cycle=t,high=bool(v&(1<<bit))) for t,addr,old,v in peri.gpio_writes if addr==pin+2 and (old^v)&(1<<bit)]
        if i in active:
            assert any(x['high'] for x in changes) and any(not x['high'] for x in changes)
            assert all(x['cycle']>first_grant[i] for x in changes)
            assert any(f['value']&(2<<i) and f['old']&(2<<i) and first_grant[i]<=f['cycle'] for f in flag_writes)
        else:assert not changes
        edges[i]=changes
    assert peri.t3.events[1]==[wrap] and peri.t5.events[1]==[wrap]
    wrap_clear=[x for x in peri.t3.clears if x['bit']==1];assert len(wrap_clear)==1 and wrap_clear[0]['firstPending']==wrap
    # The first completed ADC batch straddled unproved wrap and cannot
    # authorize even if its diagnostic reading is valid.
    first=publications[0];assert first['channel']==0 and first['cycle']>wrap and not first['state']&3 and first['nextBatchValid']==1
    assert all(not x for x in (peri.t0.coalesced[1],peri.t0.coalesced[4],peri.adc.lost_locked))
    assert c.minsp>scratch+16
    out=dict(source=PIN,production=TREE,archive=ZIP,board=a.board,mode=a.mode,mask=a.mask,heldChannel=a.held_channel,
         wrap=wrap,phase=a.phase,adcPhase=a.adc_phase,readOrder=a.read_order,deferSreg=a.defer_sreg,
         oldSample=old_sample,denial=denied,diagnostic=diagnostic,newerWhileBusy=newer,firstBatch=first,
         publications=publications,passes=passes,grants=grants,maskWrites=mask_writes,flagWrites=flag_writes,wrapClear=wrap_clear,
         stateWrites=state_writes,edges=edges,calls=calls,timerReadTies=peri.timer_read_ties,
         adcCount=len(peri.adc.reads),maxPwmRearm=max(peri.rearms),stackBytes=0x21ff-c.minsp,
         scope='conditional warm no-motion no-UART component execution; actual linked PWM/OVF/ADC/thermal tick/HeaterSample/PID and modeled timers; no arbitrary phase, boot, plant, scan caller or release proof',releaseProof=False)
    a.out.write_text(json.dumps(out,indent=2)+'\n')
    print('OK',a.board,a.mode,a.mask,a.held_channel,'first',first_grant,'wrap',wrap,flush=True)
if __name__=='__main__':main()
