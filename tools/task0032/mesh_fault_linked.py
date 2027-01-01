"""Finite actual linked M112/sticky-FE admission during live EEPROM storage.

Fresh warm cases; external wire inputs only, no injected firmware fault or
synthetic terminal. Stop at accepted M112 entry or sticky terminal store,
then compose the independently verified exact-image masked cutoff suffix.
"""
from copy import deepcopy
import struct
from command_foreground import checked_frames
from mesh_live_linked import MeshLiveWitness, ReadyAtAddressStart, initial_image, PRESS, MAXIMUM_RATE, SEGMENT_SLOTS, HEADER_ADDRESS, header, transport_terminal_owner
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from printline_layout import QUEUE_METADATA
from twi_peripheral import SCL_CYCLES
from usart_rx import UsartRx
from usart_tx import replay_store_orders

FAULT_START = 101*16000
POWERED_FAULT_START = 107*16000

class AdmissionReached(Exception):
    def __init__(self,row):self.row=row


def linked_range(img,token):
    name,=[n for n,a in img.symbols.items() if a<0x40000 and token in n and img.sizes[n]]
    start=img.symbols[name]
    return start,start+img.sizes[name]


def binary_m112(line):
    raw=struct.pack('<HHHH',0x1083,0,line,112)
    first=second=0
    for value in raw:
        first=(first+value)%255;second=(second+first)%255
    return raw+bytes((first,second))


def verify_header_program(ee, write_stop, polls, now, require_pending):
    """Prove the state before readback, including the last NACK/ACK boundary."""
    program,=ee.programs
    data=header(5)
    assert not program['writeProtected'] and program['address']==HEADER_ADDRESS
    assert bytes(program['data'])==data and write_stop==program['stopCycle']
    ready=program['readyCycle']
    assert ready==write_stop+80000
    # ReadyAtAddressStart samples SLA+W, after the separate START and its ISR.
    # A busy chip at START can already be ready before the address clocks.
    assert polls and all(not p['transmitted'] and
        write_stop < p['startWrite'] < p['addressStart'] and
        p['addressStart'] + 9*SCL_CYCLES < p['stopComplete'] <= now for p in polls)
    ack=polls[-1]['addressAccepted']
    nacks=polls[:-1] if ack else polls
    assert nacks and all(not p['addressAccepted'] and p['addressStart']<ready for p in nacks)
    if ack:
        assert ready<=polls[-1]['addressStart']
    expected=bytearray(initial_image())
    expected[HEADER_ADDRESS:HEADER_ADDRESS+len(data)]=data
    pending=now<ready
    if pending:
        assert not ack and ee.pending is program and 'committedCycle' not in program
        assert ee.memory==initial_image()
        # Leave the live peripheral and clock untouched for the cutoff suffix.
        completed=deepcopy(ee)
        completed.advance(ready)
    else:
        assert not require_pending and ee.pending is None
        completed=ee
    assert completed.pending is None and completed.programs[0]['committedCycle']==ready
    assert completed.memory==expected
    return dict(stopCycle=write_stop,lastPollStop=polls[-1]['stopComplete'],
                readyCycle=ready,nacks=len(nacks),programPending=pending,
                lastPollStart=polls[-1]['startWrite'],lastPollAddress=polls[-1]['addressStart'],
                finalPollAck=ack,unchangedRam=True,completedCopyVerified=pending,
                committedImageVerified=not pending,requiredPending=require_pending)


class FaultWitness(MeshLiveWitness):
    def __init__(self,ee,frames,wire,mode,first_fault_id,powered=False):
        super().__init__(ee,frames,wire)
        self.mode=mode;self.first_fault_id=first_fault_id;self.loss=None
        self.powered=powered

    def attach(self,fg):
        super().attach(fg)
        img=fg.c.img
        self.reset=img.symbols['Commands::emergencyStop()']
        self.storage_range=linked_range(img,'WorkingBedMesh::saveProfileOffset(')
        self.terminal_owner=None
        self.loss_addr=img.addr('UsbSerial::lossFlags_')
        self.terminal_addr=img.addr('Printer::printJob')+5
        assert img.sizes['Printer::printJob']==6
        original=fg.boundary
        def boundary(pc):
            original(pc)
            if pc==self.reset:
                assert self.mode=='M112' and not fg.c.flag(7)
                assert fg.c.mem[self.terminal_addr]==fg.c.mem[self.loss_addr]==0
                self.finish(pc)
        fg.boundary=boundary

    def store(self,addr,value):
        super().store(addr,value)
        c=self.fg.c;clock=self.fg.clock
        if self.powered:self.fg.peripherals.power.store(addr,value,clock)
        if addr==self.loss_addr and value:
            assert self.mode=='sticky-FE' and value==0x10 and self.loss is None
            assert clock.rx_active is not None and not c.flag(7)
            received=clock.rx.reads[-1]
            assert received['id']==self.first_fault_id and received['status']==0x10
            self.loss=dict(cycle=clock.now(),pc=hex(clock.instruction_pc),value=value,byte=received)
        if addr==self.terminal_addr and value:
            assert self.mode=='sticky-FE' and value==3 and self.loss is not None
            assert clock.vector is None and not c.flag(7)
            self.terminal_owner=transport_terminal_owner(c,clock.instruction_pc,caller='EEPROM::serviceMeshIO(bool)')
            self.finish(clock.instruction_pc)

    def header_before_readback(self, require_pending):
        """The earlier powered case must still stop during tWR."""
        fg=self.fg;c=fg.c;bus=fg.dms.twi;now=fg.clock.now()
        assert bus.transaction is None and not fg.dms.external_resets
        if self.mode!='M112':
            assert not c.symget('TwiTransfer::active_',2) and not c.symget('TwiTransfer::activeBuffer_',2)
        assert not self.stores and not any(c.mem[self.offset:self.offset+14])
        assert bytes(c.mem[self.mesh:self.mesh+self.mesh_size])==self.mesh_initial
        frames=fg.dms.external_frames
        write,*polls=[bus.transactions[f['id']-1] for f in frames]
        assert polls
        previous=0
        for frame,t in zip(frames,[write,*polls]):
            assert t['id']==frame['id'] and t['addressByte']==0xa0 and not t['received']
            assert previous<t['startWrite']==frame['startWrite']<t['stopWrite']<t['stopComplete']
            if self.mode=='M112' and t is polls[-1]:
                # waitBounded is still in serviceMeshIO. STOP completed on
                # the bus, but service() has not retired the NACKed probe.
                assert t is bus.transactions[-1] and t['stopComplete']<now
                assert bus.phase=='idle' and bus.control==4 and not t['addressAccepted']
                assert bus.pending is bus.status_pending is None
                assert 'completion' not in frame and frame['addressByte']==0xa0 and frame['length']==0
                owner=fg.dms.external_owner(c.symget('TwiTransfer::active_',2))
                assert owner==frame['owner'] and c.symget('TwiTransfer::activeBuffer_',2)==owner+4
                assert bytes(c.mem[owner+7:owner+11])==bytes((0xa0,0,0,5)) # StopAfterAddressNack
            else:
                assert t['stopComplete']<=frame['completion']<now
                previous=frame['completion']
        data=header(5)
        assert write['addressAccepted'] and bytes(b['value'] for b in write['transmitted'])==HEADER_ADDRESS.to_bytes(2,'big')+data
        return verify_header_program(self.eeprom,write['stopComplete'],polls,now,require_pending)

    def finish(self,pc):
        fg=self.fg;c=fg.c;clock=fg.clock;bus=fg.dms.twi;rx=clock.rx
        assert clock.vector is None and not c.flag(7)
        assert self.queue_at_start is not None and fg.dms.external_frames
        ee=fg.dms.external_frames;begin=ee[0]['startWrite']
        offered=rx.frames[self.first_fault_id:];received=rx.reads[self.first_fault_id:]
        assert len(received)==len(offered)
        assert [(r['id'],r['value']) for r in received]==[(r['id'],r['value']) for r in offered]
        assert not rx.dropped and all(r['status']==0 for r in rx.reads[:self.first_fault_id])
        last=received[-1]
        assert begin<offered[0]['start']<=last['complete']<=last['readComplete']<clock.now()
        assert c.get(self.queue+QUEUE_METADATA+4)>0
        stack=list(c.return_stack)
        in_storage=any(self.storage_range[0]<=a<self.storage_range[1] for a in stack)
        assert len(fg.commands.admitted)==1 and len(fg.commands.retired)==1
        assert bytes(r['value'] for r in clock.tx.completed)==b'ok 1\r\n'
        storage={}
        if self.mode=='M112':
            assert in_storage,'M112 not admitted inside live storage'
            assert self.loss is None and all(x['status']==0 for x in received)
            assert not self.stores,'new offset published before accepted reset'
            if self.powered and c.img.board=='RF2000-X44':
                # The earlier wire input must stop during tWR. At 107 ms
                # verify the whole header even if tWR has already ended.
                storage['storageAtAdmission']=self.header_before_readback(
                    offered[0]['start']!=POWERED_FAULT_START)
            else:
                assert bus.transaction is not None or self.eeprom.pending is not None
            endpoint='accepted Commands::emergencyStop entry (outer serial lock already I-clear)'
        else:
            assert self.loss is not None and c.mem[self.terminal_addr]==3 and c.mem[self.loss_addr]==0x10
            assert in_storage,'sticky loss not admitted inside live storage'
            assert last['status']==0x10 and len(received)==1
            assert self.loss['cycle']<clock.now()
            control=self.powered and offered[0]['start']==POWERED_FAULT_START
            storage['storageAtTerminal']=self.header_before_readback(not control)
            endpoint='actual PrintJob::Terminal::Transport publication (before cutoff suffix)'
        power_witness={}
        if self.powered:
            p=fg.peripherals;power=p.power
            assert power is not None and c.mem[power.duty]==255 and c.mem[0x25]&16
            assert c.mem[0x71]==2 and not p.get('heaterLeaseFailed')
            assert len(power.grants)==len(power.deadlines)==1 and len(power.clears)==1
            rise,=[dict(cycle=t,high=bool(new&16)) for t,a,old,new in p.gpio_writes if a==0x25 and (old^new)&16]
            assert rise['high'] and begin<power.grants[0]['maskCycle']<rise['cycle']<offered[0]['start']
            assert len(p.watchdog_resets)==1 and power.grants[0]['maskCycle']<p.watchdog_resets[0]['cycle']
            assert all(not c.mem[pin+2]&(1<<bit) for pin,bit in p.off_outputs)
            power.check_live()
            power_witness=dict(poweredAdmission=dict(grant=power.grants[0],deadline=power.deadlines[0],
                outputRise=rise,watchdogPass=p.watchdog_resets[0],dutyAtEndpoint=c.mem[power.duty],
                heaterPinHighAtEndpoint=True,leaseMaskAtEndpoint=c.mem[0x71],
                minimumObservedLeaseLeftTicks=power.min_left,
                scope='actual finite nonexpired positive heater before terminal cutoff; suffix separate'))
        raise AdmissionReached(dict(mode=self.mode,endpoint=endpoint,endpointCycle=clock.now(),
            endpointPc=hex(pc),terminalOwner=self.terminal_owner,stack=[hex(a) for a in stack],queueAtWrite=self.queue_at_start,
            liveWriteFirstStart=begin,faultWireStart=offered[0]['start'],lastFaultWireComplete=last['complete'],
            lastFaultUdrReadComplete=last['readComplete'],wireCompleteToAdmissionCycles=clock.now()-last['complete'],
            udrToAdmissionCycles=clock.now()-last['readComplete'],stickyStore=self.loss,
            stickyToTerminalCycles=clock.now()-self.loss['cycle'] if self.loss else None,
            externalTransactions=bus.transactions,externalFrameWitness=ee,ramOffsetStores=self.stores,
            ordinaryBytesRetired=len(fg.rx_reads),actualRxReads=rx.reads,actualRxStatusReads=rx.status_reads,
            controlReadTies=bus.control_read_ties,actualAckHex=b'ok 1\r\n'.hex(),
            finalRxRingCount=(c.mem[fg.rx_base+fg.rx_size]-c.mem[fg.rx_base+fg.rx_size+1])%fg.rx_size,
            noDOR=True,conditionalWarmQueue=True,zeroHeaterDemand=not self.powered,releaseProof=False,**storage,**power_witness))


def replay_fault_case(mod,img,irq,transport,mode,control_order='early',powered=False):
    # Keep the original 107 ms input. The first run separately requires
    # a real pending program even when terminal service at 107 ms is later.
    starts=(POWERED_FAULT_START if powered else FAULT_START,)
    if powered and (mode=='sticky-FE' or (img.board=='RF2000-X44' and mode=='M112')):
        starts=(106*16000,POWERED_FAULT_START)
    elif powered and img.board=='RF1000' and mode=='M112':
        starts=(106*16000,)
    return [row for start in starts for row in _fault_at(
        mod,img,irq,transport,mode,control_order,powered,start)]


def _fault_at(mod,img,irq,transport,mode,control_order,powered,fault_start):
    assert mode in ('M112','sticky-FE')
    lines=(1,);frames=checked_frames(lines,'binary-v2');payload=b''.join(frames)
    start=85*16000
    extra=binary_m112(2) if mode=='M112' else b'\x00'
    wire=[(start+i*640,start+i*640+616,v) for i,v in enumerate(payload)]
    wire.extend((fault_start+i*640,fault_start+i*640+616,v) for i,v in enumerate(extra))
    assert len(wire)<=63
    def run(tx):
        ee=ReadyAtAddressStart(initial_image());rx=UsartRx(wire,peripheral_first=True)
        if mode=='sticky-FE':rx.frames[-1]['status']=0x10
        witness=FaultWitness(ee,frames,wire,mode,len(payload),powered)
        try:
            trial(mod,img,MotionPathCharge(irq),((SEGMENT_SLOTS,SEGMENT_SLOTS,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,powered_heater=powered,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000),control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),commands=lines,
                command_mode='binary-v2',mesh_service=witness)
        except AdmissionReached as result:return result.row
        except AssertionError as error:
            witness.diagnose(error);raise
        raise AssertionError(('expected terminal admission not reached',mode))
    rows=replay_store_orders(run)
    for row in rows:
        print('Mesh fault admission',img.board,mode,control_order,row['wireCompleteToAdmissionCycles'],flush=True)
    return rows
