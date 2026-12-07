"""Finite actual linked M112/sticky-FE admission during live EEPROM storage.

Fresh warm cases; external wire inputs only, no injected firmware fault or
synthetic terminal. Stop at accepted M112 entry or sticky terminal store,
then compose the independently verified exact-image masked cutoff suffix.
"""
import struct
from command_foreground import checked_frames
from mesh_live_linked import MeshLiveWitness, ReadyAtAddressStart, initial_image, PRESS, MAXIMUM_RATE, SEGMENT_SLOTS, HEADER_ADDRESS, header
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from printline_layout import QUEUE_METADATA
from usart_rx import UsartRx
from usart_tx import replay_store_orders

FAULT_START = 101*16000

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


class FaultWitness(MeshLiveWitness):
    def __init__(self,ee,frames,wire,mode,first_fault_id):
        super().__init__(ee,frames,wire)
        self.mode=mode;self.first_fault_id=first_fault_id;self.loss=None

    def attach(self,fg):
        super().attach(fg)
        img=fg.c.img
        self.reset=img.symbols['Commands::emergencyStop()']
        self.storage_range=linked_range(img,'WorkingBedMesh::saveProfileOffset(')
        self.failure_range=linked_range(img,'serviceTransportFailure()')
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
        if addr==self.loss_addr and value:
            assert self.mode=='sticky-FE' and value==0x10 and self.loss is None
            assert clock.rx_active is not None and not c.flag(7)
            received=clock.rx.reads[-1]
            assert received['id']==self.first_fault_id and received['status']==0x10
            self.loss=dict(cycle=clock.now(),pc=hex(clock.instruction_pc),value=value,byte=received)
        if addr==self.terminal_addr and value:
            assert self.mode=='sticky-FE' and value==3 and self.loss is not None
            assert clock.vector is None and not c.flag(7)
            assert self.failure_range[0]<=clock.instruction_pc<self.failure_range[1]
            self.finish(clock.instruction_pc)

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
        if self.mode=='M112':
            assert in_storage,'M112 not admitted inside live storage'
            assert self.loss is None and all(x['status']==0 for x in received)
            assert not self.stores,'new offset published before accepted reset'
            assert bus.transaction is not None or self.eeprom.pending is not None
            endpoint='accepted Commands::emergencyStop entry (outer serial lock already I-clear)'
        else:
            assert self.loss is not None and c.mem[self.terminal_addr]==3 and c.mem[self.loss_addr]==0x10
            assert not in_storage and not bus.transaction,'sticky loss terminal must follow restricted service'
            assert last['status']==0x10 and len(received)==1
            assert self.loss['cycle']<clock.now()
            # Loss does not abort this existing restricted storage service.
            assert len(self.eeprom.programs)==1 and self.eeprom.pending is None
            assert self.eeprom.memory==bytearray(initial_image()[:HEADER_ADDRESS]+header(5)+initial_image()[HEADER_ADDRESS+18:])
            read,=[t for t in bus.transactions if t.get('addressByte')==0xa1]
            assert self.loss['cycle']<read['stopComplete']<max(s['cycle'] for s in self.stores)<clock.now()
            assert struct.unpack('<iihi',bytes(c.mem[self.offset:self.offset+14]))==(0,5,0,int(5*self.scale/1000+0.5))
            endpoint='actual PrintJob::Terminal::Transport publication (before cutoff suffix)'
        raise AdmissionReached(dict(mode=self.mode,endpoint=endpoint,endpointCycle=clock.now(),
            endpointPc=hex(pc),stack=[hex(a) for a in stack],queueAtWrite=self.queue_at_start,
            liveWriteFirstStart=begin,faultWireStart=offered[0]['start'],lastFaultWireComplete=last['complete'],
            lastFaultUdrReadComplete=last['readComplete'],wireCompleteToAdmissionCycles=clock.now()-last['complete'],
            udrToAdmissionCycles=clock.now()-last['readComplete'],stickyStore=self.loss,
            stickyToTerminalCycles=clock.now()-self.loss['cycle'] if self.loss else None,
            externalTransactions=bus.transactions,externalFrameWitness=ee,ramOffsetStores=self.stores,
            ordinaryBytesRetired=len(fg.rx_reads),actualRxReads=rx.reads,actualRxStatusReads=rx.status_reads,
            controlReadTies=bus.control_read_ties,actualAckHex=b'ok 1\r\n'.hex(),
            finalRxRingCount=(c.mem[fg.rx_base+128]-c.mem[fg.rx_base+129])&127,
            noDOR=True,conditionalWarmQueue=True,zeroHeaterDemand=True,releaseProof=False))


def replay_fault_case(mod,img,irq,transport,mode,control_order='early'):
    assert mode in ('M112','sticky-FE')
    lines=(1,);frames=checked_frames(lines,'binary-v2');payload=b''.join(frames)
    start=85*16000
    extra=binary_m112(2) if mode=='M112' else b'\x00'
    wire=[(start+i*640,start+i*640+616,v) for i,v in enumerate(payload)]
    wire.extend((FAULT_START+i*640,FAULT_START+i*640+616,v) for i,v in enumerate(extra))
    assert len(wire)<=63
    def run(tx):
        ee=ReadyAtAddressStart(initial_image());rx=UsartRx(wire,peripheral_first=True)
        if mode=='sticky-FE':rx.frames[-1]['status']=0x10
        witness=FaultWitness(ee,frames,wire,mode,len(payload))
        try:
            trial(mod,img,MotionPathCharge(irq),((SEGMENT_SLOTS,SEGMENT_SLOTS,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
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
