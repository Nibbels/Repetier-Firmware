"""Passive actual parser, queue, ACK-publication and dispatch witnesses.

Only the existing CPU executes firmware and changes its state. This observer
reads completed stores and real entry/return contexts; it never publishes
commands, ACK bytes, firmware time or motion.
"""
import struct
from peripheral_fixture import ram_symbol
from usart_rx import rx_ring_size


# Reviewed ATmega2560 decoded GCode layout; verify exact DWARF below.
GCODE_SLOT_BYTES = 45
QUEUE_READ_OFFSET = 2 * GCODE_SLOT_BYTES
QUEUE_WRITE_OFFSET = QUEUE_READ_OFFSET + 1
QUEUE_COUNT_OFFSET = QUEUE_WRITE_OFFSET + 1
# Reviewed candidate AVR layout; required_layout must match actual DWARF.
INACTIVITY_ACTIVITY_OFFSET = 0
INACTIVITY_ACTIVITY_BYTES = 4


def required_layout():
    return {
        'GCode':(GCODE_SLOT_BYTES,{'params':0,'params2':2,'N':4,'G':8,'X':10,'E':22,'F':26,
                                  'i_':38,'text':42,'T':44}),
        'CommandQueue':(QUEUE_COUNT_OFFSET+1,{'slots_':0,'read_':QUEUE_READ_OFFSET,
                         'write_':QUEUE_WRITE_OFFSET,'count_':QUEUE_COUNT_OFFSET}),
        'ReceiveFrame':(101,{'length':0,'expectedLength':1,'binary':2,'comment':3,'borrowedText':4,'bytes':5}),
        'ReceiveSession':(18,{'lastLineNumber':0,'currentLineNumber':4,'timeOfLastDataPacket':8,
            'lastBusySignal':12,'waitingForResend':16,'lastCommandWasBinary':17}),
        'PendingAck':(5,{'line':0,'pending':4}),
        'ResendPolicy':(16,{'expected_':0,'last_':4,'elapsed_':8,'phase_':12,'cause_':13,'requests_':14,'wasReady_':15}),
        'MachineInactivity':(9,{'lastActivity_':INACTIVITY_ACTIVITY_OFFSET,'motorSeconds_':4,
                                 'motorQuanta_':6,'heatQuanta_':7,'waitActive_':8})}


def checked_frames(lines,mode,motion_x=None,motion_e=None):
    assert mode in ('ascii','binary-v2')
    assert motion_e is None or motion_x is not None
    frames=[]
    for line in lines:
        move=motion_x is not None and line==1
        if mode=='ascii':
            text=(f'N{line} G1 X{motion_x:.9g}' if move else f'N{line} G21')
            if move and motion_e is not None:text+=f' E{motion_e:.9g}'
            payload=text.encode('ascii');checksum=0
            for byte in payload:checksum^=byte
            frames.append(payload+b'*'+str(checksum).encode('ascii')+b'\n')
        else:
            params=0x108d if move else 0x1085
            if move and motion_e is not None:params|=64
            payload=struct.pack('<HHHH',params,0,line,1 if move else 21)
            if move:payload+=struct.pack('<f',motion_x)
            if move and motion_e is not None:payload+=struct.pack('<f',motion_e)
            first=second=0
            for byte in payload:
                first=(first+byte)%255;second=(second+first)%255
            frames.append(payload+bytes((first,second)))
    return frames


def acknowledgements(lines):
    return b''.join(f'ok {line}\r\n'.encode('ascii') for line in lines)


def frame_marker(img):
    """Authenticate inlined frame admission for the two reviewed RX layouts."""
    if rx_ring_size(img) == 128:
        # Legacy head snapshots are 0..127. Two spare values bracket the frame.
        name, begin, end = 'previewedHead', 0xfe, 0xff
    else:
        # At 256 both values are legal cursors. Observe the dedicated bool.
        name, begin, end = 'admittingFrame', 1, 0
    symbol = ram_symbol(img, name)
    assert img.sizes[symbol] == 1
    return img.addr(symbol), begin, end


class CommandForeground:
    EXTRA_CALLS=('GCodeInput::processFrame(', 'GCodeInput::readFrame()', 'GCodeInput::parseAscii(',
                 'UsbSerial::tryWriteSpan(', 'Commands::executeGCode(')

    def __init__(self,foreground,lines,mode,motion_x=None,motion_e=None):
        self.fg=foreground;self.c=foreground.c;self.clock=foreground.clock
        self.lines=tuple(lines)
        self.motion_x=motion_x
        self.motion_e=motion_e
        self.mode=mode;self.input_frames=checked_frames(self.lines,mode,motion_x,motion_e)
        assert self.lines==tuple(range(1,len(self.lines)+1))
        c=self.c;img=c.img
        self.queue=img.addr(ram_symbol(img,'commandQueue'))
        self.session=img.addr(ram_symbol(img,'serialReceive'))
        self.ack=img.addr(ram_symbol(img,'pendingAck'))
        self.recovery=img.addr(ram_symbol(img,'recovery'))
        self.checked=img.addr(ram_symbol(img,'checkedStream'))
        self.frame=img.addr(ram_symbol(img,'5frameE'))
        self.tx=img.addr('UsbSerial::tx_')
        self.inactivity=img.addr('Printer::inactivity')
        self.kinds={}
        frame,visit,parse,span,execute=self.EXTRA_CALLS
        separate=any(frame in call['name'] for call in foreground.calls.values())
        self.frame_marker=None
        if not separate:
            self.frame_marker,self.frame_begin,self.frame_end=frame_marker(img)
        for token,kind in ((frame if separate else visit,'frame' if separate else 'visit'),
                           (parse,'parse'),(span,'span'),(execute,'execute')):
            pc,=[pc for pc,call in foreground.calls.items() if token in call['name']]
            self.kinds[pc]=kind
        assert set(self.kinds)<=set(foreground.calls)
        assert c.get(self.queue+QUEUE_COUNT_OFFSET)==c.get(self.ack+4)==c.get(self.recovery+12)==0
        assert c.get(self.session,4)==c.get(self.session+4,4)==0
        assert c.get(self.tx+64)==c.get(self.tx+65)==c.symget('UsbSerial::txPublished_',2)==0
        assert c.mem[0xc1]==0x98 and not self.clock.tx.initial_txc
        self.count=self.head=self.pending=0
        self.admitted=[];self.staged=[];self.published=[];self.cleared=[];self.retired=[]
        self.executed=[];self.parsed=[];self.spans=[];self.frames=[]
        self.initial_modal=self.modal()
        self.frame_rejection=None

    def modal(self):
        c=self.c
        return {n:bytes(c.mem[c.img.addr(n):c.img.addr(n)+c.img.sizes[n]]).hex()
                for n in ('Printer::gcodeModes','Printer::feedrate','Printer::feedrateMultiply')}

    def command(self,ptr):
        c=self.c
        assert ptr in (self.queue,self.queue+GCODE_SLOT_BYTES)
        # The source witness is the actual admitted FIFO address, not a byte
        # of GCode state (offset 45 now belongs to the next slot/read index).
        row=dict(address=hex(ptr),origin='host-fifo',
                 fifoSlot=(ptr-self.queue)//GCODE_SLOT_BYTES,
                 params=c.get(ptr,2),params2=c.get(ptr+2,2),
                 line=c.get(ptr+4,2),g=c.get(ptr+8,2))
        params=5 if self.mode=='ascii' else 0x1085
        move=self.motion_x is not None and row['line']==1
        if move:
            params|=8
            row['x']=struct.unpack('<f',bytes(c.mem[ptr+10:ptr+14]))[0]
            assert row['x']==self.motion_x,(row,self.motion_x)
            if self.motion_e is not None:
                params|=64
                row['e']=struct.unpack('<f',bytes(c.mem[ptr+22:ptr+26]))[0]
                assert row['e']==self.motion_e,(row,self.motion_e)
        assert (row['params'],row['params2'],row['g'])==(params,0,1 if move else 21),row
        return row

    def capture_frame(self,ptr):
        c=self.c
        assert ptr==self.queue+GCODE_SLOT_BYTES*c.get(self.queue+QUEUE_WRITE_OFFSET)
        raw=bytes(c.mem[self.frame+5:self.frame+5+c.get(self.frame)])
        expected=self.input_frames[len(self.frames)]
        assert raw==(expected[:-1]+b'\0' if self.mode=='ascii' else expected),(raw,expected)
        assert bool(c.get(self.frame+2))==(self.mode=='binary-v2')
        assert len(self.admitted)==len(self.frames)
        return dict(address=ptr,rawFrameHex=raw.hex(),binary=bool(c.get(self.frame+2)),
                    admissionsBefore=len(self.admitted))

    def check_frame_publication(self,d):
        d['decoded']=self.command(d['address'])
        # Only the explicit overcredit negative witness may observe a
        # complete frame that failed admission after an actual RX loss.
        if self.frame_rejection is not None and len(self.admitted)==d['admissionsBefore']:
            self.frame_rejection(d)
            return
        assert len(self.admitted)==d['admissionsBefore']+1
        assert all(self.admitted[-1][k]==v for k,v in d['decoded'].items())
        assert self.c.get(self.ack+4)==1 and self.c.get(self.ack,4)==d['decoded']['line']

    def enter(self,row):
        kind=self.kinds.get(row['function'])
        if kind is None:return
        c=self.c
        row['_commandContext']=(c.return_stack[:-1],c.sp+3)
        data=row['command']=dict(kind=kind)
        if kind in ('frame','parse','execute'):
            ptr=c.pair(24);assert ptr in (self.queue,self.queue+GCODE_SLOT_BYTES)
            data['address']=ptr
        if kind=='frame':
            data.update(self.capture_frame(ptr))
        if kind=='execute':
            command=self.command(ptr);line=command['line']
            assert line==self.lines[len(self.executed)] and not c.get(self.ack+4)
            assert c.get(self.queue+QUEUE_COUNT_OFFSET)>0 and ptr==self.queue+GCODE_SLOT_BYTES*c.get(self.queue+QUEUE_READ_OFFSET)
            admission,=[a for a in self.admitted if a['line']==line]
            assert all(admission[k]==v for k,v in command.items())
            publication,=[p for p in self.published if p['line']==line]
            assert admission['cycle']<publication['cycle']<row['start']
            data.update(decoded=command,modal=self.modal(),
                        startMs=self.fg.peripherals.get('elapsedMs',4),
                        startActivityMs=c.get(self.inactivity+INACTIVITY_ACTIVITY_OFFSET,INACTIVITY_ACTIVITY_BYTES),
                        activityStores=[])
        elif kind=='span':
            count=c.r[22];ptr=c.pair(24)
            assert c.get(self.ack+4)==1
            line=c.get(self.ack,4)
            payload=bytes(c.mem[ptr:ptr+count])
            assert payload==acknowledgements((line,))
            data.update(line=line,payloadHex=payload.hex(),publicationsBefore=len(self.published))

    def returned(self,row):
        if '_commandContext' not in row:return
        frames,sp=row.pop('_commandContext')
        assert self.c.return_stack==frames and self.c.sp==sp,'command call did not restore its actual caller'
        d=row['command'];kind=d['kind'];d['callerRestored']=True
        if kind=='frame':
            self.check_frame_publication(d)
            self.frames.append(dict(start=row['start'],end=row['end'],**d))
        elif kind=='visit' and 'frame' in d:
            # A completed frame must release the canonical processing marker
            # after queue and ACK publication, before its real caller returns.
            witness=d['frame']
            assert witness['end']<=row['end']
            witness.update(callerRestored=True,readFrameReturnCycle=row['end'])
            self.frames.append(witness)
        elif kind=='parse':
            assert self.c.r[24]==1
            d['decoded']=self.command(d['address'])
            self.parsed.append(dict(start=row['start'],end=row['end'],**d))
        elif kind=='span':
            assert self.c.r[24]==1 and len(self.published)==d['publicationsBefore']+1
            d['publicationCycle']=self.published[-1]['cycle']
            self.spans.append(dict(start=row['start'],end=row['end'],**d))
        elif kind=='execute':
            assert self.modal()==d['modal']==self.initial_modal
            d['lastActivityMs']=self.c.get(self.inactivity+INACTIVITY_ACTIVITY_OFFSET,INACTIVITY_ACTIVITY_BYTES)
            # This finite replay admits the first G1 when a planner fixture
            # exists (its actual append is proved independently). G21 is
            # a modal compatibility no-op, not a machine heartbeat. A
            # same-value four-byte write is also forbidden for G21.
            if d['decoded']['g']==21:
                assert not d['activityStores'] and d['lastActivityMs']==d['startActivityMs'], d
            else:
                assert d['decoded']['g']==1 and self.motion_x is not None and d['decoded']['line']==1
                assert d['startMs']<=d['lastActivityMs']<=self.fg.peripherals.get('elapsedMs',4), d
                assert sorted(s['offset'] for s in d['activityStores'])==list(range(INACTIVITY_ACTIVITY_BYTES)), d
            self.executed.append(dict(start=row['start'],end=row['end'],**d))

    def store(self,addr,value):
        c=self.c;now=self.clock.now()
        if addr==self.frame_marker:
            # LTO can inline processFrame into readFrame. The same foreground
            # owner brackets it with stores before admission and after release.
            visit=next((r for r in reversed(self.fg.active)
                        if self.kinds.get(r['function'])=='visit'),None)
            if value==self.frame_begin:
                assert visit is not None and 'frame' not in visit['command']
                slot=self.queue+GCODE_SLOT_BYTES*c.get(self.queue+QUEUE_WRITE_OFFSET)
                visit['command']['frame']=dict(kind='frame',start=now,
                    startStorePc=hex(self.clock.instruction_pc),**self.capture_frame(slot))
            elif visit is not None and 'frame' in visit['command']:
                d=visit['command']['frame']
                assert value==self.frame_end and c.get(self.frame)==0 and 'end' not in d
                self.check_frame_publication(d)
                d.update(end=now,endStorePc=hex(self.clock.instruction_pc))
        if addr==self.queue+QUEUE_COUNT_OFFSET:
            old=self.count;self.count=value
            if value==old+1:
                slot=(c.get(self.queue+QUEUE_WRITE_OFFSET)-1)%2
                decoded=self.command(self.queue+GCODE_SLOT_BYTES*slot)
                assert decoded['line']==self.lines[len(self.admitted)]
                assert c.get(self.session,4)==decoded['line']
                self.admitted.append(dict(cycle=now,count=value,**decoded))
            else:
                assert value==old-1 and self.executed
                line=self.lines[len(self.retired)]
                assert self.executed[-1]['decoded']['line']==line
                self.retired.append(dict(cycle=now,line=line,count=value))
        elif addr==self.ack+4:
            assert value!=self.pending and value in (0,1)
            self.pending=value;line=c.get(self.ack,4)
            if value:
                assert line==self.lines[len(self.staged)]==self.admitted[-1]['line']
                self.staged.append(dict(cycle=now,line=line))
            else:
                assert self.published[-1]['line']==line
                self.cleared.append(dict(cycle=now,line=line))
        elif addr==self.tx+64:
            count=(value-self.head)&63
            assert count and self.pending
            line=c.get(self.ack,4)
            assert line==self.lines[len(self.published)]
            payload=bytes(c.mem[self.tx+((self.head+i)&63)] for i in range(count))
            assert payload==acknowledgements((line,))
            total=sum(len(bytes.fromhex(p['payloadHex'])) for p in self.published)+count
            assert c.symget('UsbSerial::txPublished_',2)==total
            self.published.append(dict(cycle=now,line=line,headBefore=self.head,headAfter=value,
                payloadHex=payload.hex(),totalPublished=total,tailAtPublication=c.get(self.tx+65)))
            self.head=value
        elif self.inactivity+INACTIVITY_ACTIVITY_OFFSET<=addr<self.inactivity+INACTIVITY_ACTIVITY_OFFSET+INACTIVITY_ACTIVITY_BYTES:
            for row in reversed(self.fg.active):
                if self.kinds.get(row['function'])=='execute':
                    row['command']['activityStores'].append(dict(cycle=now,offset=addr-self.inactivity-INACTIVITY_ACTIVITY_OFFSET,value=value))
                    break

    def can_finish(self):
        return len(self.retired)==len(self.lines) and self.count==self.pending==0

    def report(self,tx_report,expected_modal=None):
        c=self.c;lines=list(self.lines)
        if expected_modal is None:expected_modal=self.initial_modal
        assert self.can_finish() and self.modal()==expected_modal
        for rows in (self.admitted,self.staged,self.published,self.cleared,self.retired,self.spans):
            assert [r['line'] for r in rows]==lines
        assert [r['decoded']['line'] for r in self.frames]==lines
        assert [r['decoded']['line'] for r in self.parsed]==(lines if self.mode=='ascii' else [])
        assert [r['decoded']['line'] for r in self.executed]==lines
        assert c.get(self.session,4)==c.get(self.session+4,4)==lines[-1]
        assert c.get(self.session+16)==255 and c.get(self.session+17)==(self.mode=='binary-v2')
        assert c.get(self.recovery+12)==c.get(self.recovery+13)==c.get(self.recovery+14)==0
        assert c.get(self.checked)==(1 if self.mode=='ascii' else 2) and c.get(self.frame)==c.get(self.frame+4)==0
        assert tx_report['wireBytes']==list(acknowledgements(self.lines))
        cursor=0;acks=[]
        for admitted,staged,published,cleared,executed,retired in zip(
                self.admitted,self.staged,self.published,self.cleared,self.executed,self.retired):
            assert admitted['cycle']<staged['cycle']<published['cycle']<cleared['cycle']<executed['start']<executed['end']<retired['cycle']
            count=len(bytes.fromhex(published['payloadHex']))
            frames=tx_report['completedFrames'][cursor:cursor+count]
            assert published['cycle']<frames[0]['accepted']
            acks.append(dict(line=published['line'],publicationCycle=published['cycle'],
                executeStart=executed['start'],executeEnd=executed['end'],firstByteId=cursor,
                wireStart=frames[0]['start'],wireComplete=frames[-1]['complete'],bytes=count))
            cursor+=count
        return dict(lines=lines,mode=self.mode,inputHex=b''.join(self.input_frames).hex(),expectedAckHex=acknowledgements(self.lines).hex(),
            admissions=self.admitted,ackStaging=self.staged,ackPublications=self.published,
            ackClears=self.cleared,frameCalls=self.frames,asciiParserCalls=self.parsed,spanCalls=self.spans,
            executions=self.executed,retirements=self.retired,ackTimeline=acks,
            finalCheckedStream='ASCII' if self.mode=='ascii' else 'Binary',modalState=expected_modal,releaseProof=False,
            scope=('Actual finite checked G1 and G21 parse/queue/ACK/dispatch on shared CPU; ACK publication is not execution, wire completion or host receipt; actual planner append is reported separately; no global deadlines'
                if self.motion_x is not None else 'Actual finite checked G21 parse/queue/ACK/dispatch on shared CPU; ACK publication is not execution, wire completion or host receipt; no planner refill or global deadlines'))
