"""Actual panel-driven format-10 live header update on linked AVR main/IRQs.

Declared warm Off profile, panel edge, host windows, and sensor timing.
No production service call, RAM publication or ACK is synthesized.
This finite healthy case does not establish a powered heater or fault
response bound. Existing independent DMS, UART and motion oracles still run.
"""
import bisect
import hashlib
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
    def __init__(self, eeprom, frames, wire):
        self.eeprom, self.frames, self.wire = eeprom, frames, wire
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
            assert 0<=outstanding<=127, ('host byte credit', cycle, outstanding)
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
            assert 0<=occupancy<=127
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
            hostCredit=dict(limit=127,peak=peak,ledger=ledger,observedRingUpper=peak_ring,
                            dorEvents=rx['dorEvents'],firmwareLossFlags=rx['firmwareLossFlags']),
            movement=dict(queueAtStart=self.queue_at_start,xRisesDuring=x_after-x_before,
                eRisesDuring=len(e_during),remainingSlotTimeLowerCycles=reserve,
                remainingReserveLowerAfterObservedService=reserve-(publish-begin)),
            zeroDemandThermalCall=thermal)


def replay_mesh_live(mod,img,irq,transport):
    lines=tuple(range(1,25))
    frames=checked_frames(lines,'binary-v2')
    assert all(len(f)==10 for f in frames)
    wire=[]
    # Two predeclared 120-byte credit windows. The real wire ACK chronology
    # must demonstrate that the second window is actually funded.
    for at, burst in ((96*16000,frames[:12]),(1936000,frames[12:])):
        payload=b''.join(burst)
        wire.extend((at+i*640,at+i*640+616,v) for i,v in enumerate(payload))
    def run(tx):
        ee=ReadyAtAddressStart(initial_image())
        witness=MeshLiveWitness(ee,frames,wire)
        return trial(mod,img,MotionPathCharge(irq),((144,144,1,1310),)*3,MAXIMUM_RATE,0,True,
            40 if img.board=='RF2000v2' else 36,False,
            rx=UsartRx(wire,peripheral_first=True),rx_bounds=receiver_bounds(transport),
            peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                timer_read_order='early-before-clock',panel_bed_down=PRESS,
                twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000))),
            foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),
            commands=lines,command_mode='binary-v2',mesh_service=witness)
    try:
        rows = replay_store_orders(run)
    except AssertionError as error:
        print('Mesh live replay failure',img.board,repr(error),flush=True)
        raise
    for row in rows:
        mesh=row['actualMeshLiveService']
        print('Mesh live replay',img.board,'service clocks',mesh['observedServiceCycles'],
              'DOR',mesh['hostCredit']['dorEvents'],'ring upper',mesh['hostCredit']['observedRingUpper'],
              'remaining reserve clocks',mesh['movement']['remainingReserveLowerAfterObservedService'],flush=True)
    return rows
