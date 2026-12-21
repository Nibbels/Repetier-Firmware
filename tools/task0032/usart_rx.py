"""Event-level ATmega2560 USART RX buffer, not an analog wire simulator.

DS40002211A 22.7.3/4: two FIFO entries plus a completed shift register;
DOR occurs on a new detected start while all three are occupied. Error
bits travel with a FIFO entry. RXC is not cleared by vector selection.
The caller supplies distinct detected-start and completed-frame instants.
Receiver sampling, oscillator tolerance and exact bus/transfer pipeline
timing remain explicit premises, not facts inferred from this model.
"""
from collections import deque
from uart_fifo2 import certify_fifo2


def rx_ring_size(img):
    """Reviewed linked layouts: byte array followed by one-byte head and tail."""
    size = img.sizes['UsbSerial::rx_'] - 2
    assert size in (128, 256), ('unexpected RX layout', size)
    return size


class UsartRx:
    def __init__(self, frames, *, peripheral_first=True):
        assert type(peripheral_first) is bool
        self.peripheral_first=peripheral_first
        self.frames=[];events=[]
        for i,(start,complete,value) in enumerate(frames):
            assert all(type(v) is int for v in (start,complete,value))
            assert 0<=start<complete and 0<=value<=255
            if self.frames:assert self.frames[-1]['complete']<start
            row=dict(id=i,start=start,complete=complete,value=value,status=0)
            self.frames.append(row)
            events.extend(((start,'start',i),(complete,'complete',i)))
        self.events=deque(sorted(events))
        self.fifo=deque();self.shift=None;self.dor=False;self.pending_read=None
        self.reads=[];self.status_reads=[];self.dropped=[];self.transfers=[]
        self.max_fifo=0;self.max_shift_hold=0;self.last_cycle=0

    @property
    def pending(self):
        return bool(self.fifo)

    @property
    def unfinished(self):
        return bool(self.events or self.fifo or self.shift or self.pending_read)

    @property
    def next_event(self):
        candidates=([self.events[0][0]] if self.events else [])
        if self.pending_read:candidates.append(self.pending_read[0])
        return min(candidates) if candidates else None

    def transfer(self, cycle):
        if self.shift is not None and len(self.fifo)<2:
            row=self.shift;self.shift=None
            row['status']|=8*int(self.dor);self.dor=False
            self.max_shift_hold=max(self.max_shift_hold,cycle-row['complete'])
            self.fifo.append(row)
            self.transfers.append((cycle,row['id'],row['status']))
            self.max_fifo=max(self.max_fifo,len(self.fifo))

    def event(self, cycle, kind, i):
        if kind=='start':
            if self.shift is not None:
                assert len(self.fifo)==2
                self.max_shift_hold=max(self.max_shift_hold,cycle-self.shift['complete'])
                self.dropped.append((cycle,self.shift['id']))
                self.shift=None;self.dor=True
        else:
            assert kind=='complete' and self.shift is None
            self.shift=dict(self.frames[i])
            self.transfer(cycle)

    def finish_read(self):
        cycle,access,i=self.pending_read
        row=self.fifo.popleft();assert row['id']==i
        self.reads.append(dict(row,readAccess=access,readComplete=cycle))
        self.pending_read=None
        self.transfer(cycle)

    def advance(self, cycle):
        assert cycle>=self.last_cycle
        while True:
            peripheral=self.events[0][0] if self.events else None
            read=self.pending_read[0] if self.pending_read else None
            if (peripheral is None or peripheral > cycle) and (read is None or read > cycle):
                break
            if read is not None and (peripheral is None or read<peripheral or
                                      (read==peripheral and not self.peripheral_first)):
                self.finish_read()
            else:
                self.event(*self.events.popleft())
        self.last_cycle=cycle

    def assert_stable_status_head(self, cycle, end):
        """Prove FIFO head/error stability at both endpoints without advancing live RX."""
        assert self.pending and self.pending_read is None, 'RX status head not pinned'
        assert self.last_cycle <= cycle and end == cycle + 1
        head = self.fifo[0]['id'], self.fifo[0]['status']
        # Starts can discard a held shift byte and completions can append
        # behind the head. No UDR release is admitted during this load.
        if self.next_event is not None and self.next_event <= end:
            from copy import deepcopy
            probe = deepcopy(self)
            for at in (cycle, end):
                probe.advance(at)
                assert probe.pending and probe.pending_read is None
                assert (probe.fifo[0]['id'], probe.fifo[0]['status']) == head, 'RX status head changed'
        return head

    def status(self, cycle, *, tx_status=0x20):
        self.advance(cycle)
        assert tx_status in (0,0x20,0x40,0x60)
        value=tx_status # RX-only fixtures retain their declared idle TX state.
        if self.fifo:value|=0x80|self.fifo[0]['status']
        self.status_reads.append((cycle,self.fifo[0]['id'] if self.fifo else None,value))
        return value

    def begin_read(self, cycle, complete_cycle):
        self.advance(cycle)
        assert self.pending_read is None and self.fifo
        assert complete_cycle==cycle+1 # pinned LDS hook -> instruction end
        row=self.fifo[0]
        self.pending_read=(complete_cycle,cycle,row['id'])
        return row['value']

    def report(self):
        assert not self.unfinished
        ids=[r['id'] for r in self.reads]
        lost=[i for _,i in self.dropped]
        assert sorted(ids+lost)==list(range(len(self.frames)))
        assert ids==sorted(ids) and len(ids)==len(set(ids))
        return dict(offeredFrames=len(self.frames),udrReads=len(ids),lostByteIds=lost,
            dorEvents=len(lost),maximumFifoOccupancy=self.max_fifo,
            maximumCompletedShiftHoldCycles=self.max_shift_hold,
            maximumFrameCompleteToUdrCycles=max((r['readComplete']-r['complete'] for r in self.reads),default=0),
            peripheralBeforeReadAtEqualCycle=self.peripheral_first,
            fifo2Certificate=certify_fifo2([],[(r['complete'],r['id']) for r in self.frames],
                [(r['readComplete'],r['id']) for r in self.reads]),
            byteReads=self.reads,releaseProof=False)
