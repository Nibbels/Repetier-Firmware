"""Finite linked Digit Flow and full-ring braking with real command draining.

The parent's ADC conversions drive the normal strain gauge, filter and
interval owner. Each fork changes only the PrintJob phase at a Timer1
entry. Outstanding wire bytes are retained. The host offers no new
frames in the child. No button path, heater cut, reset, presentation,
physical pressure, global timing or release claim.
"""
import json
import os
import tempfile

from g1_xe_cuts import Branches, JOB, OUTPUT, SCALE


class LiveFlow(Branches):
    def __init__(self,*args):
        import struct
        super().__init__(*args)
        c=self.c
        assert c.img.sizes['Printer::layers']==16 and c.img.sizes['Printer::zMotion']==43
        assert c.symget('Printer::zMotion',4,4)==1000 and c.symget('Printer::zMotion',1,41)==1
        assert c.symget('Printer::zMotion',1,42)==0
        c.symput('Printer::zMotion',1,1,42)
        for i,k in enumerate((0,1000,500,500)):
            c.symput('Printer::layers',k,4,4*i)
        # Commissioned flat compensation. The first layer was at 500 Z
        # steps, the warm XY/E programme executes at 1000 Z steps.
        self.a=c.img.addr(SCALE)
        assert not any(c.mem[self.a+6:self.a+13])
        assert struct.unpack_from('<ffH',bytes(c.mem[self.a:self.a+23]),13)==(1.,1.,0)
        c.mem[self.a:self.a+6]=struct.pack('<hhbb',1200,2000,0,-50)
        self.trace=[]
        self.b=-4
        self.fg.mesh_service.store=self.store
        self.sensor=self.fg.peripherals.twi.sensor

    def store(self,addr,value):
        if self.a+10<=addr<=self.a+22:
            q=self.c
            off=addr-self.a
            e=(self.fg.clock.now(),off,value,self.fg.clock.instruction_pc,q.flag(7),self.b,q.symget(SCALE,2,10,signed=True))
            self.trace.append(e)

    def before(self,pending):
        self.setter=None
        self.b=pending['before']['generation']
        # Set the external value for conversions 3 to 5. The wire ledger
        # and both sensor reads are checked by the independent consumer.
        self.sensor.next_raw=3000 if 2<=len(self.sensor.conversions)<=4 else 0
    def after(self,step,now):
        pass
    def report(self):
        return dict(schedule=self.trace,sensor=self.sensor.report())


class StopAtDepth(LiveFlow):
    def __init__(self,*args):
        super().__init__(*args)
        self.planner=self.fg.planner
        self.q=self.planner.queue
        self.stores=[]
        self.clear=None
        self.drain=None
        self.idle=0
        self.failed=[]
    def snapshot(self):
        c,q=self.c,self.q
        return dict(active=c.get(q,2),read=c.get(q+2),write=c.get(q+3),count=c.get(q+4),
            wait=c.symget('stepperWait',4),phase=c.symget(JOB),fault=c.symget(JOB,1,5),
            pending=c.symget(OUTPUT,2,signed=True),lead=c.symget(OUTPUT,2,2,signed=True),
            inhibit=c.symget(OUTPUT,1,16),scale=c.symget(SCALE,2,21),
            published=len(self.planner.publications),retired=len(self.planner.retirements),
            edges=len(self.logs['edges']),pulses=len(self.logs['pulses']))
    def before(self,pending):
        super().before(pending)
        a=pending['before']
        g=a['generation']
        if self.cut is not None:
            assert pending['start']-self.start<1600000
            return
        if not g or g<35 or a['count']!=40 or a['profile']['remaining']!=1:
            return
        flags=a['profile']['flags']&96
        if flags not in (32,96):return
        side='first' if flags==32 else 'second'
        if side in self.results:return
        out=tempfile.TemporaryFile(mode='w+')
        pid=os.fork()
        if pid:
            _,status=os.waitpid(pid,0)
            out.seek(0)
            if os.waitstatus_to_exitcode(status):
                self.failed.append(side)
                self.results[side]=None
            else:
                self.results[side]=json.load(out)
            out.close()
            return
        self.out=out
        self.start=pending['start']
        self.cut=side
        self.offsets={k:len(v) for k,v in self.logs.items()}
        self.events=[]
        self.initial=self.snapshot()
        print('CUT',side,g,self.start,self.initial,flush=True)
        assert self.initial['count']==40 and self.initial['phase']==1 and self.initial['fault']==0
        self.fg.mesh_service.observe_wire=lambda *args:None
        from command_foreground import QUEUE_COUNT_OFFSET
        q=self.fg.commands
        self.dropped=[]
        self.completed=[]
        self.idle_wait=[]
        self.wire_end=len(self.fg.clock.rx.frames)
        self.wire_at_cut=len(self.fg.rx_reads)
        # A paid 18-byte G1 may be in the hardware RX or parser until
        # well after the last motion pulse. Wait for the complete suffix.
        assert all(len(frame)==18 for frame in q.input_frames)
        assert self.wire_end%18==0 and self.wire_end>18*len(q.admitted)
        self.dispatched=len(q.executed)
        self.admitted=len(q.admitted)
        self.blocked=[]
        self.unwind=[]
        self.mask=[]
        def stop_mask(pc,now,old,new):
            key,=[k for k in self.c.img.symbols if k.startswith('ExtrusionOutput::resetClock()') and self.c.img.sizes[k]]
            assert self.c.img.symbols[key]<=pc<self.c.img.symbols[key]+self.c.img.sizes[key]
            assert self.drain and not self.c.flag(7) and self.fg.clock.vector is None
            assert old in (5,7) and new==5
            self.mask.append((pc,now,old,new))
        self.fg.peripherals.stop_mask=stop_mask
        returned=self.planner.returned
        def planner_return(row):
            if '_plannerContext' in row:
                item=row['planner']
                kind=item['kind']
                if kind in (self.planner.CALIBRATION_WAIT,*self.planner.EXTRA_CALLS[:2]):
                    frames,sp=row.pop('_plannerContext')
                    assert self.c.return_stack==frames and self.c.sp==sp
                    already=item['line']==self.initial['published']
                    code=2 if kind==self.planner.EXTRA_CALLS[1] else 1
                    assert self.c.r[24]==(code if already else 0), (kind,self.c.r[24],item['line'],self.initial['published'])
                    assert item['line']==self.dispatched+1
                    self.unwind.append((row['end'],kind,item['line'],self.c.r[24]))
                    return
            returned(row)
        self.planner.returned=planner_return
        def stop_enter(row):
            assert q.kinds.get(row['function'])!='execute', 'dispatch after stop'
        def stop_return(row):
            if '_commandContext' in row:
                frames,sp=row.pop('_commandContext')
                assert self.c.return_stack==frames and self.c.sp==sp
                if row['command']['kind']=='execute':
                    assert row['start']<self.start and row['command']['decoded']['line']==self.dispatched+1
                    self.unwind.append((row['end'],'execute',row['command']['decoded']['line'],None))
        q.enter=stop_enter
        q.returned=stop_return
        def track_command(addr,value):
            # While blocked the foreground retires an admitted command
            # without executing it. Record every such FIFO decrement.
            if addr==q.queue+QUEUE_COUNT_OFFSET and value==q.count-1:
                assert self.c.symget(JOB) in (7,9) and len(q.executed)==self.dispatched
                line=q.admitted[len(q.retired)]['line']
                assert line==q.lines[len(q.retired)] and line>=self.dispatched
                dropped=dict(cycle=self.fg.clock.now(),line=line,count=value)
                q.retired.append(dropped)
                (self.dropped if line>self.initial['published'] else self.completed).append(dropped)
                q.count=value
                return
            assert addr!=q.queue+QUEUE_COUNT_OFFSET, 'host FIFO grew after stop'
            if addr==q.ack+4 and value:
                # A valid blocked line can still be acknowledged, but must
                # neither enter the FIFO nor execute.
                self.blocked.append((self.fg.clock.now(),self.c.get(q.ack,4)))
        q.store=track_command
        self.original=self.planner.store
        self.planner.store=self.queue_store
        self.publish(pending,JOB,0,1,7)
    def queue_store(self,address,value):
        c,q=self.c,self.q
        now=self.fg.clock.now()
        wait=c.img.addr('stepperWait')
        if self.clear and wait<=address<wait+4:
            assert self.fg.clock.vector==17 and value==0
            self.idle_wait.append((now,self.fg.clock.instruction_pc,address,value))
            return self.original(address,value)
        if self.drain and (q<=address<q+5 or wait<=address<wait+4):
            pc=self.fg.clock.instruction_pc
            key='PrintLine::discardQueuedMoves()'
            assert c.img.symbols[key]<=pc<c.img.symbols[key]+c.img.sizes[key], ('late queue write',pc,address,value)
            assert self.fg.clock.vector is None and not c.flag(7)
            self.stores.append((now,pc,address,value))
            if len(self.stores)==8:
                self.clear=(now,self.snapshot())
                print('CLEAR',self.cut,self.clear,flush=True)
                assert self.clear[1]['count']==self.clear[1]['active']==self.clear[1]['wait']==0
                assert self.clear[1]['read']==self.clear[1]['write']
                self.planner.active_generation=None
            return
        if self.drain:
            assert not (self.planner.base<=address<q)
        self.original(address,value)
    def store(self,address,value):
        super().store(address,value)
        if self.cut and address==self.c.img.addr(JOB):
            assert value==9 and self.drain is None and self.fg.clock.vector is None and not self.c.flag(7)
            self.drain=(self.fg.clock.now(),self.fg.clock.instruction_pc,self.snapshot())
            print('DRAIN',self.cut,self.drain,flush=True)
    def after(self,step,now):
        if not self.clear:return
        self.idle+=1
        assert step['primarySlots']==0
        if self.idle<2 or now-self.clear[0]<48000:return
        if self.fg.commands.count or len(self.fg.rx_reads)<self.wire_end:return
        if not self.blocked or self.blocked[-1][1]!=self.wire_end//18:return
        q=self.fg.commands
        if self.c.get(q.ack+4) or self.c.get(q.frame+96) or self.c.get(q.frame+100):return
        assert [line for _,line in self.blocked]==list(range(self.admitted+1,self.wire_end//18+1))
        assert len(self.fg.rx_reads)==self.wire_end
        assert len(self.fg.commands.executed)==self.dispatched
        row=dict(start=self.start,end=now,events=self.events,initial=self.initial,
            dispatched=self.dispatched,admitted=self.admitted,dropped=self.dropped,
            unwind=self.unwind,mask=self.mask,completed=self.completed,
            idleWait=self.idle_wait,idle=self.idle,wireStart=self.wire_at_cut,
            wireEnd=self.wire_end,consumed=len(self.fg.rx_reads),
            commands=len(q.admitted),fifo=q.count,blocked=self.blocked,
            remaining=[self.c.get(p) for p in (q.ack+4,q.frame+96,q.frame+100)],
            drain=self.drain,clear=self.clear,stores=self.stores,final=self.snapshot(),
            **{k:v[self.offsets[k]:] for k,v in self.logs.items()})
        print('END',self.cut,row['final'],flush=True)
        json.dump(row,self.out)
        self.out.flush()
        os._exit(0)
    def report(self):
        assert not self.failed and set(self.results)=={'first','second'},self.failed
        return dict(**super().report(),stops=self.results)
