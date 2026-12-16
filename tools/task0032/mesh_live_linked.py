"""Actual panel-driven format-10 live header update on linked AVR main/IRQs.

Declared warm Off profile, panel edge, host windows, and sensor timing.
No production service call, RAM publication or ACK is synthesized.
This finite healthy case does not establish a powered heater or fault
response bound. Existing independent DMS, UART and motion oracles still run.
"""
import bisect
import hashlib
import json
import math
import struct
import zlib

from command_foreground import checked_frames, QUEUE_READ_OFFSET, QUEUE_COUNT_OFFSET
from foreground_fixture import ui_layout, mesh_layout
from peripheral_fixture import ram_symbol
from mesh_profile_seed import ProfileSeed, off_seed, measured_seed
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from printline_layout import QUEUE_METADATA, SLOT_SIZE, REMAINING
from twi_peripheral import AdsStatusOverlap, PageEeprom, SCL_CYCLES
from usart_rx import UsartRx, rx_ring_size
from usart_tx import replay_store_orders

HEADER_ADDRESS = 0x4000
SELECTOR_ADDRESS = 0x7c00
CLOCK = 16_000_000
MAXIMUM_RATE = 5000
PRESS = (78 * 16000, 115 * 16000)
SEGMENT_SLOTS=240


def require_storage_ingress(begin, publish, read_cycles):
    assert any(begin<t<publish for t in read_cycles), 'no actual ingress during live storage'


def verified_read_cycles(reads, wire):
    """Bind every captured UDR read to the offered wire byte, in order."""
    assert len(reads)==len(wire) and [r['id'] for r in reads]==list(range(len(wire)))
    assert [(r['start'],r['complete'],r['value']) for r in reads]==wire
    assert all(r['complete']<=r['readAccess'] and r['readComplete']==r['readAccess']+1 for r in reads)
    cycles=[r['readComplete'] for r in reads]
    assert all(a<b for a,b in zip(cycles,cycles[1:]))
    return cycles


def credit_blocked_coverage_control(host, begin, publish, read_cycles):
    """Authenticate a missing-overlap control from the real ACK credit ledger.

    This does not turn an uncovered schedule into a positive storage/RX proof.
    All charged frames must already have left the wire before storage, with
    more unsent frames blocked by the six-frame window until a real later ACK.
    """
    assert host['limit']==63 and host['peakReservedBytes']==60 and host['fixedTailRelease'] is None
    assert not any(begin<t<publish for t in read_cycles)
    commands=host['commands'];ledger=host['ledger']
    assert len(commands)==20 and all(c['bytes']==10 for c in commands)
    assert len(read_cycles)==sum(c['bytes'] for c in commands)
    assert all(a<b for a,b in zip(read_cycles,read_cycles[1:]))
    queued=[c for c in commands if c['queued']<begin]
    assert 0<len(queued)<len(commands)
    assert all(c['lastFrameComplete']<begin for c in queued)
    before=[e for e in ledger if e['cycle']<begin]
    assert before and before[-1]['outstanding']==60
    assert not any(begin<=e['cycle']<=publish for e in ledger)
    later=[e for e in ledger if e['cycle']>publish]
    assert later and later[0]['kind']=='ackReceived' and later[0]['delta']==-10
    first=commands[len(queued)]
    assert first['queued']==later[0]['cycle']
    assert publish<later[0]['wireComplete']<later[0]['receivedAt']<=first['queued']<first['wireStart']
    return dict(scope='negative coverage control: real ACK-limited host had no offered ingress during storage',
        credit=63,chargedBytesAtStorageStart=60,queuedFramesAtStorageStart=len(queued),
        totalFrames=len(commands),lastOfferedByteBeforeStorage=max(c['lastFrameComplete'] for c in queued),
        firstLaterCreditReturn=later[0],firstLaterCommand=first,
        positiveIngressCoverage=False)


class MissingStorageIngress(AssertionError):
    """Only the final coverage assertion failed; all functional oracles ran."""
    def __init__(self,result,report,read_cycles):
        super().__init__('no actual ingress during live storage')
        self.result,self.report,self.read_cycles=result,report,read_cycles


def crc_bytes(data):
    return struct.pack('<I', zlib.crc32(data))


def header(manual):
    data = struct.pack('<HBBBBii', 10, 0, 0, 0, 0, 0, manual)
    return data + crc_bytes(data)


def initial_image():
    image = bytearray((i * 13 + 19) & 255 for i in range(32768))
    image[HEADER_ADDRESS:HEADER_ADDRESS+18] = header(0)
    selector = struct.pack('<HBB', 10, 0, 0)
    image[SELECTOR_ADDRESS:SELECTOR_ADDRESS+8] = selector + crc_bytes(selector)
    return bytes(image)


class ReadyAtAddressStart(PageEeprom):
    """Explicit earlier recognition endpoint, not a silicon ordering proof."""
    def __init__(self, initial):
        super().__init__(initial, write_cycles=80000)
        self.readiness_ties = []

    def address_status(self, read, start, end):
        self.advance(start)
        assert end-start == 9*SCL_CYCLES
        if self.pending and self.pending['readyCycle'] <= end:
            assert self.pending['readyCycle'] > start
            self.readiness_ties.append(dict(start=start, end=end,
                ready=self.pending['readyCycle'], recognition='start'))
            return 0x48 if read else 0x20
        return super().address_status(read, start, end)


class MeshLiveWitness:
    def __init__(self, eeprom, frames, wire, host=None, profile=None):
        self.eeprom, self.frames, self.wire = eeprom, frames, wire
        self.host=host
        self.profile=off_seed() if profile is None else profile
        assert self.profile.header()!=self.profile.header(True)
        self.stores = []
        self.queue_at_start = None

    def prepare(self, c):
        # Warm panel page; actual active-low key is observed by the PWM ISR.
        size, fields = ui_layout(c.img.board)
        assert c.img.sizes['uid'] == size
        c.symput('uid', 1, 1, fields['menuPos'])
        assert c.symget('uid', 1, fields['menuLevel']) == 0
        self.offset = c.img.addr('Printer::zOffset')
        assert c.img.sizes['Printer::zOffset'] == 14
        assert not any(c.mem[self.offset:self.offset+14])
        self.queue = c.img.addr('PrintLine::queue')
        scale = c.img.addr('Printer::axisStepsPerMM_')
        scales = struct.unpack('<fff', bytes(c.mem[scale:scale+12]))
        self.scale = scales[2]
        assert self.scale > 0
        name=ram_symbol(c.img,'workingMesh')
        self.mesh=c.img.addr(name)
        self.mesh_size,_=mesh_layout(c.img.board)
        assert c.img.sizes[name]==self.mesh_size
        assert bytes(c.mem[self.mesh:self.mesh+self.mesh_size])==off_seed().mesh_bytes(c.img.board,scales)
        self.mesh_initial=self.profile.mesh_bytes(c.img.board,scales)
        assert len(self.mesh_initial)==self.mesh_size
        assert self.eeprom.memory==self.profile.image()
        if self.profile.slot:
            # Warm premise only, before any timed instruction; no fake
            # publication of the candidate header or active CMP behavior.
            c.mem[self.mesh:self.mesh+self.mesh_size]=self.mesh_initial
            c.mem[self.offset:self.offset+14]=self.profile.offset_bytes(self.scale)
            c.img.foreground_initial=dict(c.img.foreground_initial,
                calibration='conditional verified measured slot; explicit pre-run mesh and ZOffset inputs; CMP remains disabled')
        assert bytes(c.mem[self.offset:self.offset+14])==self.profile.offset_bytes(self.scale)

    def attach(self, fg):
        self.fg = fg
        if self.host is not None:
            fg.scope_ms=250
            fg.expected_thermal_passes=2
        c=fg.c
        # Capture the actual rejected instruction before any call unwinds.
        # This is deliberately not a relaxation of the shared MMIO model.
        for method in ('read','write'):
            original=getattr(c,method)
            def observe(*args,_original=original,_method=method):
                try:return _original(*args)
                except AdsStatusOverlap:
                    raise
                except AssertionError as error:
                    self.diagnose(error,operation=_method,operands=args)
                    raise
            setattr(c,method,observe)

    def diagnose(self,error,**extra):
        if not hasattr(self,'fg') or getattr(self,'diagnosed',False):return
        self.diagnosed=True
        fg=self.fg;c=fg.c;clock=fg.clock;bus=fg.dms.twi
        # Pin the first failure and live state, not just its generic assertion.
        funcs=sorted((a,a+c.img.sizes[n],n) for n,a in c.img.symbols.items()
                     if a<0x40000 and c.img.sizes.get(n))
        def location(pc):
            matches=[(a,b,n) for a,b,n in funcs if a<=pc<b]
            return dict(pc=hex(pc),owners=[n for _,_,n in matches])
        sram={n:c.symget(n) for n in ('Printer::flag0','UsbSerial::lossFlags_') if n in c.img.symbols}
        tx=clock.tx;rx=clock.rx
        row=dict(board=c.img.board,cycle=clock.now(),instruction=location(clock.instruction_pc),
            stack=[location(a) for a in c.return_stack],vector=clock.vector,error=repr(error),
            irqEnabled=bool(c.flag(7)),timer0Mask=c.mem[0x6e],timer1Mask=c.mem[0x6f],
            printJobTerminal=c.symget('Printer::printJob',1,5),state=sram,
            extrusionState=bytes(c.mem[clock.debt:clock.debt+17]).hex(),
            ringHead=c.mem[fg.rx_base+fg.rx_size],ringTail=c.mem[fg.rx_base+fg.rx_size+1],
            rxWireFrames=len(rx.frames),rxUdrReads=len(rx.reads),rxDropped=rx.dropped,
            rxLastReads=rx.reads[-12:],ordinaryRxRetired=len(fg.rx_reads),
            ackWireBytes=bytes(r['value'] for r in tx.completed).hex(),
            queueAtStart=self.queue_at_start,ramOffsetStores=self.stores,
            thermalCalls=fg.calls[fg.thermal]['completed'], finish=dict(queue=fg.dms.queue_state(),gauge=fg.dms.gauge_state(),feature=fg.dms.feature_calls[-1:] ,dms=fg.dms.can_finish(),commands=fg.commands.can_finish(),host=self.can_finish(),due=clock.due,rx=rx.unfinished,tx=tx.unfinished,pwm=len(fg.peripherals.services[22])),twiControl=bus.control,
            twiPhase=bus.phase,twiTransactions=bus.transactions,
            controlReadTies=bus.control_read_ties,**extra)
        print('Mesh live first failure '+json.dumps(row,default=str),flush=True)

    def observe_wire(self, now, tx):
        if self.host is not None:self.host.observe(now,tx)

    def can_finish(self):
        return self.host is None or len(self.host.received)==len(self.frames)

    def queue_snapshot(self):
        c = self.fg.c
        meta = self.queue + QUEUE_METADATA
        active, count = c.get(meta, 2), c.mem[meta+4]
        assert active and 1 <= count <= 3
        assert (active-self.queue) % SLOT_SIZE == 0
        return dict(active=active, count=count, activeRemaining=c.get(active+REMAINING,4))

    def store(self, addr, value):
        clock = self.fg.clock
        if addr == 0xbc and value == 0xa4 and self.fg.dms.external_frames:
            frame = self.fg.dms.external_frames[-1]
            if frame['startWrite'] == clock.now() and self.queue_at_start is None:
                self.queue_at_start = self.queue_snapshot()
        if self.offset <= addr < self.offset+14:
            self.stores.append(dict(cycle=clock.now(), offset=addr-self.offset, value=value,
                                    vector=clock.vector, pc=hex(clock.instruction_pc)))

    def storage_stores(self):
        return self.stores

    def final_offset_bytes(self):
        return self.profile.offset_bytes(self.scale,True)

    def report(self, result, x_rises, e_rises):
        fg, c = self.fg, self.fg.c
        hardware = result['actualPeripherals']['actualTwi']['transactions']
        external = result['actualDms']['externalFrames']
        assert external and self.queue_at_start is not None
        ee = [hardware[f['id']-1] for f in external]
        begin = ee[0]['startWrite']
        program, = self.eeprom.programs
        address=self.profile.address
        expected=self.profile.header(True)
        assert program['address']==address and bytes(program['data'])==expected
        assert program['committedCycle'] == program['stopCycle'] + 80000
        assert not self.eeprom.pending
        write, = [f for f in ee if f['addressByte']==0xa0 and len(f['transmitted'])>2]
        assert bytes(r['value'] for r in write['transmitted']) == address.to_bytes(2,'big')+expected
        assert write['stopComplete'] == program['stopCycle']
        polls = [f for f in ee if f['addressByte']==0xa0 and not f['transmitted']]
        assert polls and any(not f['addressAccepted'] for f in polls)
        assert polls[-1]['addressAccepted']
        assert all(not f['addressAccepted'] for f in polls[:-1])
        pointer, = [f for f in ee if f['addressByte']==0xa0 and len(f['transmitted'])==2]
        assert bytes(r['value'] for r in pointer['transmitted']) == address.to_bytes(2,'big')
        read, = [f for f in ee if f['addressByte']==0xa1]
        assert read['addressAccepted'] and bytes(r['value'] for r in read['received']) == expected
        assert [r['address'] for r in read['received']] == list(range(address,address+18))
        assert write['stopComplete'] < polls[0]['startWrite'] < pointer['startWrite'] < read['startWrite']
        assert program['committedCycle'] < read['startWrite']
        assert ee == [write,*polls,pointer,read]
        image=bytearray(self.profile.image(True))
        assert self.eeprom.memory==image
        assert bytes(c.mem[self.mesh:self.mesh+self.mesh_size])==self.mesh_initial, (
            'header-only publication changed measured mesh RAM')
        assert result['actualPeripherals']['actualTwi']['eeprom']['finalImageSha256'] == hashlib.sha256(image).hexdigest()
        stores=self.storage_stores()
        assert stores and all(s['vector'] is None for s in stores)
        before=self.profile.offset_bytes(self.scale)
        for s in stores:
            if s['cycle']<=read['stopComplete']:
                assert s['value']==before[s['offset']], 'changed live offset before readback'
        assert bytes(c.mem[self.offset:self.offset+14])==self.final_offset_bytes()
        publish = max(s['cycle'] for s in stores)
        assert begin < read['stopComplete'] < publish
        # Charge complete numbered frames at first detected start and return
        # credit only when the matching real ACK has left the UART.
        ack = result['actualCommands']['ackTimeline']
        limit=127
        closed_loop=None
        if self.host is not None:
            limit=self.host.credit
            closed_loop=self.host.report()
            self.wire=[(r['start'],r['complete'],r['value']) for r in self.host.rx.frames]
            assert [r['wireComplete'] for r in closed_loop['acknowledgements']]==[r['wireComplete'] for r in ack]
        events = []
        pos = 0
        for line, (frame, a) in enumerate(zip(self.frames,ack),1):
            assert a['line']==line
            start=self.wire[pos][0]
            pos+=len(frame)
            assert self.wire[pos-1][1] < a['wireComplete']
            events.extend(((start,0,len(frame),line),(a['wireComplete'],1,-len(frame),line)))
        assert pos == len(self.wire) and len(ack)==len(self.frames)
        outstanding=peak=0
        ledger=[]
        for cycle,kind,delta,line in sorted(events):
            outstanding+=delta
            assert 0<=outstanding<=limit, ('host byte credit', cycle, outstanding)
            peak=max(peak,outstanding)
            ledger.append(dict(cycle=cycle,kind='send' if kind==0 else 'wireAck',line=line,
                               byteDelta=delta,outstanding=outstanding))
        assert outstanding==0
        rx = result['actualRx']
        assert rx['dorEvents']==rx['firmwareLossFlags']==0
        assert rx['fifo2Certificate']['sufficient']
        assert rx['udrReads']==rx['softwareRingConsumedBytes']==pos
        read_cycles = verified_read_cycles(rx['byteReads'],self.wire)
        consume = [r['cycle'] for r in result['actualForeground']['rxCommittedReads']]
        occupancy=peak_ring=0
        for _,_,delta in sorted([(t,0,1) for t in read_cycles]+[(t,1,-1) for t in consume]):
            occupancy+=delta
            assert 0<=occupancy<=limit
            peak_ring=max(peak_ring,occupancy)
        assert occupancy==0
        assert not any(begin<t<read['stopComplete'] for t in consume)
        assert not any(begin<a['publicationCycle']<read['stopComplete'] for a in ack)
        x_before=bisect.bisect_left(x_rises,begin)
        x_after=bisect.bisect_right(x_rises,publish)
        e_during=[t for t in e_rises if begin<t<publish]
        # Independent declared 720 primary slots at no more than 5000/s;
        # use observed first-start position, not measured average speed.
        reserve=(3*SEGMENT_SLOTS-x_before-1)*(CLOCK//MAXIMUM_RATE)
        assert len(x_rises)==3*SEGMENT_SLOTS and 0<x_before<x_after<len(x_rises) and e_during
        assert reserve>publish-begin
        thermal=fg.calls[fg.thermal]['completed'][0]
        assert begin<thermal['start']<thermal['end']<publish, 'temperature pass did not overlap storage'
        report=dict(scope='finite actual linked panel/Off profile/zero-demand thermal path; no powered heater, terminal latency or silicon bound',
            releaseProof=False,program=program,readback=read,externalTransactionIds=[f['id'] for f in external],
            readinessTies=self.eeprom.readiness_ties,ramStores=stores,firstStartCycle=begin,
            lastPublicationCycle=publish,observedServiceCycles=publish-begin,
            storageIngress=dict(readIds=[r['id'] for r in rx['byteReads'] if begin<r['readComplete']<publish],
                positiveIngressCoverage=any(begin<t<publish for t in read_cycles)),
            hostCredit=dict(limit=limit,peak=peak,ledger=ledger,observedRingUpper=peak_ring,
                            closedLoop=closed_loop,
                            priorAckWireCompletionDuringService=[a for a in ack
                                if a['publicationCycle']<begin<a['wireComplete']<publish],
                            dorEvents=rx['dorEvents'],firmwareLossFlags=rx['firmwareLossFlags']),
            movement=dict(queueAtStart=self.queue_at_start,xRisesDuring=x_after-x_before,
                eRisesDuring=len(e_during),remainingSlotTimeLowerCycles=reserve,
                remainingReserveLowerAfterObservedService=reserve-(publish-begin)),
            zeroDemandThermalCall=thermal)
        if self.profile.slot:
            report['scope']='finite actual linked measured-slot header edit; CMP disabled; no powered heater or silicon bound'
            report['profile']=dict(slot=self.profile.slot,x=self.profile.xs,y=self.profile.ys,depths=self.profile.depths,
                payloadCrc=self.profile.payload_crc,oldOffsetHex=before.hex(),
                finalOffsetHex=self.final_offset_bytes().hex(),deltaMicrometers=self.profile.delta,
                meshRamSha256=hashlib.sha256(self.mesh_initial).hexdigest(),
                payloadSha256=hashlib.sha256(self.profile.payload).hexdigest(),
                initialEepromSha256=hashlib.sha256(self.profile.image()).hexdigest(),
                finalEepromSha256=hashlib.sha256(image).hexdigest())
        # Keep the original strict overlap assertion, after every independent
        # storage, motion, thermal and transport oracle. The frozen phase may
        # be retained explicitly as a negative coverage control by its caller.
        try:
            require_storage_ingress(begin,publish,read_cycles)
        except AssertionError as error:
            raise MissingStorageIngress(result,report,read_cycles) from error
        return report


class OvercreditTerminal(Exception):
    def __init__(self,row):self.row=row


def transport_terminal_owner(c, pc, *, caller='serviceTransportFailure()'):
    """Require the actual receiver owner, including the outlined terminal call."""
    img = c.img
    name, = (n for n in img.symbols if n.startswith(caller))

    def inside(symbol, address):
        entry = img.symbols[symbol]
        return entry <= address < entry + img.sizes[symbol]

    if inside(name, pc):
        return name  # historical inlined store
    owner = 'Printer::stopForForegroundFault(Printer::ForegroundFault)'
    assert owner in img.symbols and inside(owner, pc)
    assert c.return_stack
    resume = c.return_stack[-1]
    assert inside(name, resume)
    # Authenticate the actual saved return address against a direct CALL
    # from the scenario's required caller, not just any return into it.
    calls = []
    for width, op in ((4, 'call'), (2, 'rcall')):
        site = resume-width
        ins = img.code.get(site)
        if inside(name, site) and ins and ins[:2] == (width, op):
            arg, = ins[2]
            target = int(arg, 0) if op == 'call' else resume + int(arg[1:])
            if target == img.symbols[owner]:
                calls.append(site)
    assert len(calls) == 1, (name, owner, hex(resume), calls)
    return owner


class OvercreditWitness(MeshLiveWitness):
    """Frozen #2567 prefix, extended for RX255. Stop at real transport admission."""
    def attach(self,fg):
        super().attach(fg)
        self.loss=None
        self.loss_addr=fg.c.img.addr('UsbSerial::lossFlags_')
        assert fg.c.img.sizes['Printer::printJob']==6
        self.terminal_addr=fg.c.img.addr('Printer::printJob')+5
        self.rejected=[]
        assert fg.commands.frame_rejection is None
        fg.commands.frame_rejection=self.reject_frame_after_loss

    def command_state(self):
        cmd=self.fg.commands;c=cmd.c
        return dict(admitted=len(cmd.admitted),staged=len(cmd.staged),
            published=len(cmd.published),cleared=len(cmd.cleared),
            executed=len(cmd.executed),retired=len(cmd.retired),
            committedLine=c.get(cmd.session,4),ackLine=c.get(cmd.ack,4),
            pendingAck=c.get(cmd.ack+4),recovery=c.get(cmd.recovery+12),
            checked=c.get(cmd.checked),
            queue=list(c.mem[cmd.queue+QUEUE_READ_OFFSET:cmd.queue+QUEUE_COUNT_OFFSET+1]))

    def reject_frame_after_loss(self,d):
        # The completed wire frame is decoded but its final admission
        # check may observe an ISR loss before queue/ACK publication.
        # This is not a successful frame or a new firmware transition.
        fg=self.fg;c=fg.c;now=fg.clock.now()
        assert self.loss is not None and not self.rejected
        assert fg.clock.vector is None and self.loss['cycle']<now
        assert c.mem[self.loss_addr]==1 and c.mem[self.terminal_addr]==0
        state=self.command_state()
        assert state==self.loss['commandState']
        committed=state['committedLine']
        assert state['admitted']==d['admissionsBefore']==state['staged']==state['published']==state['cleared']==committed
        assert state['pendingAck']==state['recovery']==0
        assert d['decoded']['line']==committed+1 and d['decoded']['g']==21
        assert 0<=committed<len(self.frames) and bytes.fromhex(d['rawFrameHex'])==self.frames[committed]
        d['rejectedAfterLoss']=True
        self.rejected.append(dict(cycle=now,decoded=d['decoded'],rawFrameHex=d['rawFrameHex'],
                                  commandState=state))

    def verify_rejected_frames(self,actual):
        if not self.rejected:return
        # No later admission, ACK publication, execution, or FIFO mutation
        # before the real terminal latch; previously published bytes may drain.
        assert len(self.rejected)==1 and self.command_state()==self.rejected[0]['commandState']
        allowed=b''.join(bytes.fromhex(p['payloadHex']) for p in self.fg.commands.published)
        assert allowed.startswith(actual)

    def store(self,addr,value):
        super().store(addr,value)
        fg=self.fg;c=fg.c;clock=fg.clock;rx=clock.rx;tx=clock.tx
        if addr==self.loss_addr and value:
            assert self.loss is None and value==1 and clock.rx_active is not None
            assert not c.flag(7) and rx.pending_read is None and not rx.dropped
            byte=rx.reads[-1]
            assert byte['status']==0
            head,tail=c.mem[fg.rx_base+fg.rx_size:fg.rx_base+fg.rx_size+2]
            assert (head-tail)%fg.rx_size==fg.rx_size-1
            assert len(rx.reads)==len(fg.rx_reads)+fg.rx_size
            self.loss=dict(cycle=clock.now(),pc=hex(clock.instruction_pc),byte=byte,
                           ringCount=fg.rx_size-1,ordinaryRetired=len(fg.rx_reads),commandState=self.command_state())
        if addr!=self.terminal_addr or not value:return
        assert value==3 and self.loss is not None and clock.vector is None and not c.flag(7)
        assert c.mem[addr]==3 and c.mem[self.loss_addr]==1 and not rx.dropped
        terminal_owner=transport_terminal_owner(c,clock.instruction_pc)
        verified_read_cycles(rx.reads,self.wire[:len(rx.reads)])
        if fg.rx_size == 256:
            assert self.loss['byte']['id'] >= 240  # Entire frozen prefix fit.
        # Independently charge entire host frames at their offered start;
        # do not confuse ACK publication with actual wire completion.
        expected=b''.join(f'ok {n}\r\n'.encode() for n in range(1,len(self.frames)+1))
        actual=bytes(b['value'] for b in tx.completed)
        assert expected.startswith(actual)
        self.verify_rejected_frames(actual)
        events=[];pos=0
        for i,frame in enumerate(self.frames,1):
            at=self.wire[pos][0];pos+=len(frame)
            if at<=clock.now():events.append((at,0,len(frame),i))
        pos=0
        for i,frame in enumerate(self.frames,1):
            pos+=len(f'ok {i}\r\n')
            if pos<=len(actual):events.append((tx.completed[pos-1]['complete'],1,-len(frame),i))
        credit=0;ledger=[]
        for at,kind,delta,line in sorted(events):
            credit+=delta
            assert credit>=0
            ledger.append(dict(cycle=at,line=line,delta=delta,outstanding=credit))
        violation=next(row for row in ledger if row['outstanding']>127)
        assert violation['cycle']<self.loss['cycle']<clock.now()
        assert self.queue_at_start is not None and fg.dms.external_frames
        assert self.eeprom.memory==bytearray(initial_image()[:HEADER_ADDRESS]+header(5)+initial_image()[HEADER_ADDRESS+18:])
        assert len(self.eeprom.programs)==1 and self.eeprom.pending is None
        assert struct.unpack('<iihi',bytes(c.mem[self.offset:self.offset+14]))==(0,5,0,math.floor(5*self.scale/1000+0.5))
        row=dict(scope='Negative host overcredit witness, actual linked RX loss and terminal admission; stop before output-cut suffix',
                 releaseProof=False,mode='software-ring-overcredit',board=c.img.board,
                 endpointPc=hex(clock.instruction_pc),endpointCycle=clock.now(),firstCreditViolation=violation,
                 scheduledBytes=len(self.wire),creditLedger=ledger,stickyLoss=self.loss,stickyToTerminalCycles=clock.now()-self.loss['cycle'],
                 terminalValue=value,terminalOwner=terminal_owner,rejectedFrames=self.rejected,actualRxReads=rx.reads,actualWireAckHex=actual.hex(),
                 hardwareDOR=0,queueAtStart=self.queue_at_start,ramOffsetStores=self.stores,
                 twiTransactions=fg.dms.twi.transactions,controlReadTies=fg.dms.twi.control_read_ties)
        raise OvercreditTerminal(row)


def replay_mesh_live(mod,img,irq,transport):
    # First retain the frozen initial diagnostic. Each additional case
    # actually gates future RX frames by the real TX ACK completion.
    rows=[];failures=[]
    # Distinct fixed-window and genuine closed-loop cases. Continue the
    # independent diagnostics even if one fails, but never accept a red
    # case or remove the old linked checks from canonical qualification.
    # Keep the original 85-ms/63-byte input as a coverage control. On the
    # Task0043 RF2000 image all already funded frames finish before storage;
    # the remaining frames need a later real ACK. Do not count this gap as
    # positive overlap. Starting all traffic at100ms was rejected: it lost
    # the independent RX/TX overlap witness on all four original #2815 ELFs.
    # Keep the original first six frames at85..90ms, then defer frame7+ to
    # the fixed100ms thermal epoch. Queued future bytes still consume credit.
    # This required positive case retains200 bytes,63-byte credit and1-ms
    # pacing on every board. No observed service time selects an input phase.
    for credit,tail_release,coverage_control in ((63,None,True),(63,(6,100*16000),False),(127,None,False)):
        try:
            early=replay_mesh_case(mod,img,irq,transport,credit,'early',
                tail_release=tail_release,coverage_control=coverage_control)
            rows.extend(early)
            if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
                rows.extend(replay_mesh_case(mod,img,irq,transport,credit,'late',
                    tail_release=tail_release,coverage_control=coverage_control))
        except AssertionError as error:
            failures.append((credit,tail_release,repr(error)))
    assert not failures,(img.board,'live cases failed',failures)
    return rows


def replay_mesh_case(mod,img,irq,transport,credit,control_order,profile=None,*,tail_release=None,coverage_control=False):
    extend63 = img.board=='RF1000' and credit==63 and tail_release is None and profile is None
    if extend63 or (img.board in ('RF1000','RF2000-X44') and credit==127):
        # A faster receiver can finish all 20 commands before the first
        # DMS START. Retain the full original and extend the same input by
        # four commands. Both use the same start, real ACKs and 1 ms pace.
        # Only the original 63-byte schedule may be a negative storage
        # control. Its extension must exercise both storage and DMS ingress.
        assert tail_release is None and (extend63 or not coverage_control)
        def replay(length):
            return _mesh_phase(mod,img,irq,transport,credit,control_order,profile,None,
                               coverage_control and length==20,85*16000,False,dms_length=length)
        prefix=replay(20)
        extended=replay(24)
        for original in prefix:
            for row in extended:
                check_dms_extension(original,row,profile,credit)
        return prefix+extended
    # At exactly 85 ms on RF1000 or X44 the UDR reads can all fall between TX
    # bytes. Retain the full original run and require positive overlap on
    # a second fixed input half a command period later. The 100 ms tail,
    # storage ingress, wire ACKs, credit and movement gates stay identical.
    paired=(img.board in ('RF1000','RF2000-X44') and credit==63 and tail_release==(6,100*16000))
    if paired:
        assert profile is None and not coverage_control
    phases=(0,8000) if paired else (0,)
    return [row for phase in phases for row in _mesh_phase(
        mod,img,irq,transport,credit,control_order,profile,tail_release,coverage_control,
        85*16000+phase,paired and not phase)]


def check_dms_extension(prefix,extended,profile=None,credit=127):
    if 'actualMeshIngressCoverageControl' in prefix:
        assert credit==63 and profile is None and 'actualMeshLiveService' not in prefix
        before=prefix['actualMeshIngressCoverageControl']['verifiedStorageAndMotion']
    else:
        before=prefix['actualMeshLiveService']
    after=extended['actualMeshLiveService']
    assert credit in (63,127) and after['storageIngress']['positiveIngressCoverage']
    for mesh in (before,after):
        host=mesh['hostCredit']['closedLoop']
        assert host['limit']==credit and host['fixedTailRelease'] is None
        assert host['minimumFrameStartPeriodCycles']==16000 and host['commands'][0]['wireStart']==85*16000
    before_slot,after_slot=before.get('profile'),after.get('profile')
    assert before_slot==after_slot
    if profile is None:
        assert before_slot is None
    else:
        assert before_slot and before_slot['slot']==profile.slot
        assert before_slot['deltaMicrometers']==profile.delta
        assert before_slot['initialEepromSha256']==hashlib.sha256(profile.image()).hexdigest()
    def wire(row):
        return [(b['start'],b['complete'],b['value']) for b in row['actualRx']['byteReads']]
    before,after=wire(prefix),wire(extended)
    assert len(before)==200 and len(after)==240 and before==after[:200]
    first=extended['actualDms']['transactionMotionAndRxOverlap'][0]
    commits=extended['actualForeground']['rxCommittedReads']
    assert len(commits)==len(after)
    assert all(r['index']==i and r['value']==after[i][2] and r['cycle']>after[i][1]
               for i,r in enumerate(commits))
    during=[r for r in commits if first['start']<=r['cycle']<=first['hardwareEnd']]
    assert first['foregroundRxReads']==during
    assert any(r['index']>=200 for r in during), 'no appended RX byte during first DMS transfer'
    if credit==63:
        # The shorter run may also complete its last ACK before START.
        # Require actual TX traffic on this same first gauge transaction.
        tx=extended['actualCommands']['twiOverlap']['transactions']
        matches=[t for t in tx if t['transactionId']==first['frameId']]
        assert len(matches)==1
        overlap=matches[0]
        assert (overlap['start'],overlap['end'])==(first['start'],first['hardwareEnd'])
        assert overlap['txFrameIds'] and overlap['udreStarts']


def verify_mesh_orders(rows,key):
    """Require both real ADS observations and each branch's own TX witnesses."""
    conversion,start,end,ready=key
    assert conversion==1 and ready==2080000 and start<ready<start+160 and end-start==1440
    groups={'busy':[],'ready':[]}
    seen=set()
    for row in rows:
        # Overcredit terminal reports have no completed gauge history.
        # Never accept a status ambiguity there without a separate proof.
        assert 'actualDms' in row and 'actualPeripherals' in row
        twi=row['actualPeripherals']['actualTwi']
        assert twi['sensor']['completions']==[dict(id=1,acceptedCycle=0,readyCycle=ready,
                                                  raw=-1234,prehistory=True)]
        status=[(t,b) for t in twi['transactions'] for b in t['received'] if 'statusSample' in b]
        assert len(status)==1
        t,b=status[0]
        assert t['addressByte']==0x93 and len(t['received'])==3 and t['received'][2] is b
        assert (b['index'],b['byteStart'],b['byteComplete'],b['conversionReadyCycle'])==(2,start,end,ready)
        order=b['statusSample']
        assert order in groups
        busy=order=='busy'
        assert (b['value'],b['resultId'],b['busyConversionId'])==(
            (0x9c,0,1) if busy else (0x1c,1,None))
        assert [(v['value'],v['resultId']) for v in t['received'][:2]]==[(0x7f,0),(0xff,0)]
        seen.add((twi['controlReadOrder'],t['id'],t['startWrite']))
        # DMS ids are global bus ids. EEPROM frames can intervene.
        dms=row['actualDms']
        frames=dms['frames']
        indices=[i for i,f in enumerate(frames) if f['id']==t['id']]
        assert len(indices)==1
        remaining=frames[indices[0]:]
        assert [f['phase'] for f in remaining]==([4,4,5,3] if busy else [4,5,3])
        frame=remaining[0]
        assert frame['completion']['transfer']['bytes']==[0x7f,0xff,b['value']]
        state=frame['gaugeReturn']['state']
        assert state['sequence']==state['historySize']==0 and state['phase']==(4 if busy else 5)
        assert remaining[-3]['completion']['transfer']['bytes'][2]==0x1c
        result=remaining[-2]
        assert result['completion']['transfer']['bytes']==[0xfb,0x2e,0x1c]
        assert len(dms['publications'])==1 and dms['publications'][0]['frameId']==result['id']
        groups[order].append(row['actualTx'].get('emptyCompletionStore'))
    assert len(seen)==1
    for ties in groups.values():
        if ties==[None]:
            continue
        assert len(ties)==2 and all(ties)
        assert {t['order'] for t in ties}=={'complete-before-store','store-before-complete'}
        assert {k:v for k,v in ties[0].items() if k!='order'}=={
                k:v for k,v in ties[1].items() if k!='order'}


def replay_mesh_orders(run):
    """Restart one physical input from scratch for each actual ADS/TX tie."""
    try:
        return replay_store_orders(run)
    except AdsStatusOverlap as tie:
        key=tie.key
        print('Mesh ADS status bit, replay both orders',key,flush=True)
    rows=[]
    for order in ('busy','ready'):
        rows.extend(replay_store_orders(lambda tx:run(tx,(key,order))))
    verify_mesh_orders(rows,key)
    return rows


def _mesh_phase(mod,img,irq,transport,credit,control_order,profile,tail_release,
                coverage_control,host_start,wire_phase_control,dms_length=None):
    profile=off_seed() if profile is None else profile
    assert not profile.slot or credit is not None
    assert not coverage_control or (credit==63 and tail_release is None and not profile.slot)
    # Preserve the frozen 240-byte overcredit schedule as a prefix. A
    # 255-byte receiver cannot overflow on those 240 bytes alone. Continue
    # the second burst with numbered frames, at the same wire rate.
    count = 24 if rx_ring_size(img) == 128 else 48
    if credit is not None:
        count=dms_length or 20
    lines=tuple(range(1,count+1))
    frames=checked_frames(lines,'binary-v2')
    assert all(len(f)==10 for f in frames)
    wire=[]
    # This open-loop input deliberately violates the 127-byte host limit.
    # Require the violation before the first loss using actual wire ACKs.
    if credit is None:
        for at, burst in ((96*16000,frames[:12]),(1936000,frames[12:])):
            payload=b''.join(burst)
            wire.extend((at+i*640,at+i*640+616,v) for i,v in enumerate(payload))
    def run(tx,status_order=None):
        ee=ReadyAtAddressStart(profile.image())
        rx=UsartRx(wire,peripheral_first=True)
        host=None
        if credit is not None:
            from mesh_host_credit import CreditHost
            host=CreditHost(rx,frames,credit=credit,start=host_start,frame_period=16000,tail_release=tail_release)
        witness=MeshLiveWitness(ee,frames,wire,host,profile) if credit is not None else OvercreditWitness(ee,frames,wire)
        witness.wire_phase_control=wire_phase_control
        witness.dms_prefix_control=dms_length==20
        slots=144 if credit is None else SEGMENT_SLOTS
        try:
            result=trial(mod,img,MotionPathCharge(irq),((slots,slots,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,
                rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS if profile.delta>0 else None,
                    panel_bed_up=PRESS if profile.delta<0 else None,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000,status_order=status_order),
                                     control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),
                commands=lines,command_mode='binary-v2',mesh_service=witness)
            assert credit is not None,'expected overcredit terminal not reached'
            result['actualMeshLiveService']['hostStartCycle']=host_start
            result['actualMeshLiveService']['wirePhaseControl']=wire_phase_control
            if dms_length:
                result['actualMeshLiveService']['dmsRxRole']='prefix' if dms_length==20 else 'required extension'
            result['actualMeshLiveService']['coverageRole']='frozen 85-ms control with real ingress' if coverage_control else 'required positive ingress'
            return result
        except OvercreditTerminal as terminal:
            assert credit is None
            return {'actualMeshOvercredit':terminal.row}
        except MissingStorageIngress as gap:
            if not coverage_control:
                witness.diagnose(gap)
                raise
            mesh=gap.report
            control=credit_blocked_coverage_control(mesh['hostCredit']['closedLoop'],
                mesh['firstStartCycle'],mesh['lastPublicationCycle'],gap.read_cycles)
            # Preserve the complete real trace, but use a different key from
            # actualMeshLiveService so the absent stress is never a PASS row.
            gap.result['actualMeshIngressCoverageControl']=dict(control,hostStartCycle=host_start,
                verifiedStorageAndMotion=mesh)
            return gap.result
        except AdsStatusOverlap:
            # Signal a fresh paired replay, not an accepted partial row.
            raise
        except AssertionError as error:
            witness.diagnose(error)
            raise
    try:
        rows = replay_mesh_orders(run)
    except AssertionError as error:
        print('Mesh live replay failure',img.board,'credit',credit,'control order',control_order,repr(error),flush=True)
        raise
    for row in rows:
        if credit is None:
            neg=row['actualMeshOvercredit']
            print('Mesh overcredit replay',img.board,control_order,'sticky to terminal clocks',neg['stickyToTerminalCycles'],flush=True)
            continue
        if 'actualMeshIngressCoverageControl' in row:
            control=row['actualMeshIngressCoverageControl']
            print('Mesh ingress coverage control',img.board,'credit',credit,'host start',host_start,
                'control order',control_order,'no offered traffic: real credit blocked; not positive overlap',flush=True)
            continue
        mesh=row['actualMeshLiveService']
        print('Mesh live replay',img.board,'credit',credit,'control order',control_order,'service clocks',mesh['observedServiceCycles'],
              'DOR',mesh['hostCredit']['dorEvents'],'ring upper',mesh['hostCredit']['observedRingUpper'],
              'remaining reserve clocks',mesh['movement']['remainingReserveLowerAfterObservedService'],flush=True)
    return rows



def replay_mesh_overcredit(mod,img,irq,transport):
    rows=replay_mesh_case(mod,img,irq,transport,None,'early')
    if any(row['actualMeshOvercredit']['controlReadTies'] for row in rows):
        rows.extend(replay_mesh_case(mod,img,irq,transport,None,'late'))
    return [r['actualMeshOvercredit'] for r in rows]


def measured_profile_case(direction):
    assert direction in ('down','up')
    # In this full independent X/E-motion replay CMP is disabled. The
    # actual feature service clears any nonzero SenseOffset when CMP is
    # disabled; do not seed an unreachable retained SenseOffset. Active
    # CMP / partial transfer requires its own dynamic-Z motion oracle.
    positive=measured_seed(5)
    return ProfileSeed(slot=positive.slot,xs=positive.xs,ys=positive.ys,depths=positive.depths,
        reference=positive.reference,manual=10 if direction=='down' else 15,
        sense=0,delta=5 if direction=='down' else -5)
