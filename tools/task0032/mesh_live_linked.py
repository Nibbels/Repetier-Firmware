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

from command_foreground import checked_frames
from foreground_fixture import ui_layout
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from printline_layout import QUEUE_METADATA, SLOT_SIZE, REMAINING
from twi_peripheral import PageEeprom, SCL_CYCLES
from usart_rx import UsartRx
from usart_tx import replay_store_orders

HEADER_ADDRESS = 0x4000
SELECTOR_ADDRESS = 0x7c00
CLOCK = 16_000_000
MAXIMUM_RATE = 5000
PRESS = (78 * 16000, 115 * 16000)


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
    def __init__(self, eeprom, frames, wire, host=None):
        self.eeprom, self.frames, self.wire = eeprom, frames, wire
        self.host=host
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
        scale = c.img.addr('Printer::axisStepsPerMM_')+8
        self.scale = struct.unpack('<f', bytes(c.mem[scale:scale+4]))[0]
        assert self.scale > 0

    def attach(self, fg):
        self.fg = fg
        c=fg.c
        # Capture the actual rejected instruction before any call unwinds.
        # This is deliberately not a relaxation of the shared MMIO model.
        for method in ('read','write'):
            original=getattr(c,method)
            def observe(*args,_original=original,_method=method):
                try:return _original(*args)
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
        sram={n:c.symget(n) for n in ('Printer::blockAll','Printer::flag0','UsbSerial::lossFlags_') if n in c.img.symbols}
        tx=clock.tx;rx=clock.rx
        row=dict(board=c.img.board,cycle=clock.now(),instruction=location(clock.instruction_pc),
            stack=[location(a) for a in c.return_stack],vector=clock.vector,error=repr(error),
            irqEnabled=bool(c.flag(7)),timer0Mask=c.mem[0x6e],timer1Mask=c.mem[0x6f],
            printJobTerminal=c.symget('Printer::printJob',1,5),state=sram,
            extrusionState=bytes(c.mem[clock.debt:clock.debt+17]).hex(),
            ringHead=c.mem[fg.rx_base+128],ringTail=c.mem[fg.rx_base+129],
            rxWireFrames=len(rx.frames),rxUdrReads=len(rx.reads),rxDropped=rx.dropped,
            rxLastReads=rx.reads[-12:],ordinaryRxRetired=len(fg.rx_reads),
            ackWireBytes=bytes(r['value'] for r in tx.completed).hex(),
            queueAtStart=self.queue_at_start,ramOffsetStores=self.stores,
            thermalCalls=fg.calls[fg.thermal]['completed'],twiControl=bus.control,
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

    def report(self, result, x_rises, e_rises):
        fg, c = self.fg, self.fg.c
        hardware = result['actualPeripherals']['actualTwi']['transactions']
        external = result['actualDms']['externalFrames']
        assert external and self.queue_at_start is not None
        ee = [hardware[f['id']-1] for f in external]
        begin = ee[0]['startWrite']
        program, = self.eeprom.programs
        expected = header(5)
        assert program['address'] == HEADER_ADDRESS and bytes(program['data']) == expected
        assert program['committedCycle'] == program['stopCycle'] + 80000
        assert not self.eeprom.pending
        write, = [f for f in ee if f['addressByte']==0xa0 and len(f['transmitted'])>2]
        assert bytes(r['value'] for r in write['transmitted']) == bytes([0x40,0])+expected
        assert write['stopComplete'] == program['stopCycle']
        polls = [f for f in ee if f['addressByte']==0xa0 and not f['transmitted']]
        assert polls and any(not f['addressAccepted'] for f in polls)
        assert polls[-1]['addressAccepted']
        assert all(not f['addressAccepted'] for f in polls[:-1])
        pointer, = [f for f in ee if f['addressByte']==0xa0 and len(f['transmitted'])==2]
        assert bytes(r['value'] for r in pointer['transmitted']) == bytes([0x40,0])
        read, = [f for f in ee if f['addressByte']==0xa1]
        assert read['addressAccepted'] and bytes(r['value'] for r in read['received']) == expected
        assert [r['address'] for r in read['received']] == list(range(HEADER_ADDRESS,HEADER_ADDRESS+18))
        assert write['stopComplete'] < polls[0]['startWrite'] < pointer['startWrite'] < read['startWrite']
        assert program['committedCycle'] < read['startWrite']
        assert ee == [write,*polls,pointer,read]
        image = bytearray(initial_image())
        image[HEADER_ADDRESS:HEADER_ADDRESS+18] = expected
        assert self.eeprom.memory == image
        assert result['actualPeripherals']['actualTwi']['eeprom']['finalImageSha256'] == hashlib.sha256(image).hexdigest()
        assert self.stores and all(s['vector'] is None for s in self.stores)
        assert all(read['stopComplete'] < s['cycle'] for s in self.stores if s['value'])
        assert struct.unpack('<iihi', bytes(c.mem[self.offset:self.offset+14])) == (
            0, 5, 0, math.floor(5*self.scale/1000+0.5))
        publish = max(s['cycle'] for s in self.stores)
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
        read_cycles = [r['readComplete'] for r in rx['byteReads']]
        consume = [r['cycle'] for r in result['actualForeground']['rxCommittedReads']]
        occupancy=peak_ring=0
        for _,_,delta in sorted([(t,0,1) for t in read_cycles]+[(t,1,-1) for t in consume]):
            occupancy+=delta
            assert 0<=occupancy<=limit
            peak_ring=max(peak_ring,occupancy)
        assert occupancy==0
        assert any(begin<t<publish for t in read_cycles), 'no actual ingress during live storage'
        assert not any(begin<t<read['stopComplete'] for t in consume)
        assert not any(begin<a['publicationCycle']<read['stopComplete'] for a in ack)
        x_before=bisect.bisect_left(x_rises,begin)
        x_after=bisect.bisect_right(x_rises,publish)
        e_during=[t for t in e_rises if begin<t<publish]
        # Independent declared 432 primary slots at no more than 5000/s;
        # use observed first-start position, not measured average speed.
        reserve=(432-x_before-1)*(CLOCK//MAXIMUM_RATE)
        assert len(x_rises)==432 and 0<x_before<x_after<len(x_rises) and e_during
        assert reserve>publish-begin
        thermal,=fg.calls[fg.thermal]['completed']
        assert begin<thermal['start']<thermal['end']<publish, 'temperature pass did not overlap storage'
        return dict(scope='finite actual linked panel/Off profile/zero-demand thermal path; no powered heater, terminal latency or silicon bound',
            releaseProof=False,program=program,readback=read,externalTransactionIds=[f['id'] for f in external],
            readinessTies=self.eeprom.readiness_ties,ramStores=self.stores,firstStartCycle=begin,
            lastPublicationCycle=publish,observedServiceCycles=publish-begin,
            hostCredit=dict(limit=limit,peak=peak,ledger=ledger,observedRingUpper=peak_ring,
                            closedLoop=closed_loop,
                            priorAckWireCompletionDuringService=[a for a in ack
                                if a['publicationCycle']<begin<a['wireComplete']<publish],
                            dorEvents=rx['dorEvents'],firmwareLossFlags=rx['firmwareLossFlags']),
            movement=dict(queueAtStart=self.queue_at_start,xRisesDuring=x_after-x_before,
                eRisesDuring=len(e_during),remainingSlotTimeLowerCycles=reserve,
                remainingReserveLowerAfterObservedService=reserve-(publish-begin)),
            zeroDemandThermalCall=thermal)


def replay_mesh_live(mod,img,irq,transport):
    # First retain the frozen initial diagnostic. Each additional case
    # actually gates future RX frames by the real TX ACK completion.
    rows=[];failures=[]
    # Distinct fixed-window and genuine closed-loop cases. Continue the
    # independent diagnostics even if one fails, but never accept a red
    # case or remove the old linked checks from canonical qualification.
    for credit in (None,63,127):
        try:
            early=replay_mesh_case(mod,img,irq,transport,credit,'early')
            rows.extend(early)
            if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
                rows.extend(replay_mesh_case(mod,img,irq,transport,credit,'late'))
        except AssertionError as error:
            failures.append((credit,repr(error)))
    assert not failures,(img.board,'live cases failed',failures)
    return rows


def replay_mesh_case(mod,img,irq,transport,credit,control_order):
    lines=tuple(range(1,25 if credit is None else 33))
    frames=checked_frames(lines,'binary-v2')
    assert all(len(f)==10 for f in frames)
    wire=[]
    # Two predeclared 120-byte credit windows. The real wire ACK chronology
    # must demonstrate that the second window is actually funded.
    if credit is None:
        for at, burst in ((96*16000,frames[:12]),(1936000,frames[12:])):
            payload=b''.join(burst)
            wire.extend((at+i*640,at+i*640+616,v) for i,v in enumerate(payload))
    def run(tx):
        ee=ReadyAtAddressStart(initial_image())
        rx=UsartRx(wire,peripheral_first=True)
        host=None
        if credit is not None:
            from mesh_host_credit import CreditHost
            host=CreditHost(rx,frames,credit=credit,start=92*16000)
        witness=MeshLiveWitness(ee,frames,wire,host)
        try:
            return trial(mod,img,MotionPathCharge(irq),((144,144,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,
                rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000),control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),
                commands=lines,command_mode='binary-v2',mesh_service=witness)
        except AssertionError as error:
            witness.diagnose(error)
            raise
    try:
        rows = replay_store_orders(run)
    except AssertionError as error:
        print('Mesh live replay failure',img.board,'credit',credit,'control order',control_order,repr(error),flush=True)
        raise
    for row in rows:
        mesh=row['actualMeshLiveService']
        print('Mesh live replay',img.board,'credit',credit,'control order',control_order,'service clocks',mesh['observedServiceCycles'],
              'DOR',mesh['hostCredit']['dorEvents'],'ring upper',mesh['hostCredit']['observedRingUpper'],
              'remaining reserve clocks',mesh['movement']['remainingReserveLowerAfterObservedService'],flush=True)
    return rows
