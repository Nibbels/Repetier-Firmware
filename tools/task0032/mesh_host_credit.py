"""Finite closed-loop host credit based on actual USART TX completion.

This is a declared, ordered binary-command host policy, not Repetier Server
runtime emulation. The host charges a complete queued frame, then releases
that credit only when its matching entire ACK has left the actual USART
and the declared host reception delay has elapsed. The CPU never consumes
or acknowledges an RX byte on behalf of firmware.
"""
from collections import deque


class CreditHost:
    def __init__(self, rx, frames, *, credit, start, ack_delay=640, frame_period=0, tail_release=None, burst_ms=()):
        assert credit in (63,127) and start>0 and ack_delay>0
        assert not rx.frames and not rx.events and rx.last_cycle==0
        self.rx=rx;self.frames=tuple(bytes(f) for f in frames)
        assert self.frames and all(0<len(f)<=credit for f in self.frames)
        self.ack_frames=tuple(f'ok {n}\r\n'.encode('ascii') for n in range(1,len(self.frames)+1))
        self.credit=credit;self.ack_delay=ack_delay;self.next_start=start
        assert frame_period>=0
        self.frame_period=frame_period
        # Optional fixed external transmitter pause. Future wire bytes remain
        # charged immediately when queued; the pause neither creates credit
        # nor observes firmware/storage progress to choose its release time.
        if tail_release is not None:
            after,not_before=tail_release
            assert type(after) is int and 0<after<len(self.frames)
            assert type(not_before) is int and not_before>start
            tail_release=(after,not_before)
        self.tail_release=tail_release
        self.burst_ms=tuple(burst_ms)
        if self.burst_ms:
            assert len(self.frames)==128 and tail_release is None
            assert len(self.burst_ms)==7 and all(type(x) is int and x>0 for x in self.burst_ms)
            assert all(a<b for a,b in zip(self.burst_ms,self.burst_ms[1:]))
        self.scheduled=[];self.pending=deque();self.received=[]
        self.tx_index=self.ack_line=self.ack_byte=0
        self.outstanding=self.peak=0;self.ledger=[];self.now=0
        self._fill(0)

    def _fill(self, now):
        # Charge before queueing all bytes in the host transmitter. A
        # subsequent ACK can never release a not-yet-received command.
        while len(self.scheduled)<len(self.frames):
            line=len(self.scheduled)+1;frame=self.frames[line-1]
            if self.outstanding+len(frame)>self.credit:break
            self.outstanding+=len(frame);self.peak=max(self.peak,self.outstanding)
            at=max(self.next_start,now+1)
            if self.tail_release is not None and line>self.tail_release[0]:
                at=max(at,self.tail_release[1])
            if self.burst_ms and line>72:
                # A fixed earliest transmission time for each 8-line group.
                # No access to queue depth, service timing or future ACKs.
                at=max(at,self.burst_ms[(line-73)//8]*16000)
            assert at>self.rx.last_cycle
            row=dict(line=line,queued=now,wireStart=at,bytes=len(frame))
            for value in frame:
                i=len(self.rx.frames)
                rxrow=dict(id=i,start=at,complete=at+616,value=value,status=0)
                assert not self.rx.frames or self.rx.frames[-1]['complete']<at
                self.rx.frames.append(rxrow)
                self.rx.events.extend(((at,'start',i),(at+616,'complete',i)))
                at+=640
            row['lastFrameComplete']=at-24
            self.next_start=max(at,row['wireStart']+self.period_for(frame))
            self.scheduled.append(row)
            self.ledger.append(dict(cycle=now,kind='queue',line=line,delta=len(frame),outstanding=self.outstanding))

    def period_for(self, frame):
        return self.frame_period

    def observe(self, now, tx):
        assert self.now<=now
        self.now=now
        while self.tx_index<len(tx.completed):
            byte=tx.completed[self.tx_index]
            assert byte['id']==self.tx_index and byte['complete']<=now
            assert self.ack_line<len(self.ack_frames), 'extra wire ACK'
            expected=self.ack_frames[self.ack_line]
            assert byte['value']==expected[self.ack_byte], ('unexpected wire ACK',self.ack_line+1,self.ack_byte,byte)
            self.tx_index+=1;self.ack_byte+=1
            if self.ack_byte==len(expected):
                line=self.ack_line+1
                assert line<=len(self.scheduled)
                command=self.scheduled[line-1]
                assert command['lastFrameComplete']<byte['complete'], 'ACK before complete offered command'
                self.pending.append(dict(line=line,wireComplete=byte['complete'],
                                         receivedAt=byte['complete']+self.ack_delay,bytes=command['bytes']))
                self.ack_line+=1;self.ack_byte=0
        while self.pending and self.pending[0]['receivedAt']<=now:
            row=self.pending.popleft()
            assert row['line']==len(self.received)+1
            self.outstanding-=row['bytes']
            assert 0<=self.outstanding<=self.credit
            self.received.append(row)
            self.ledger.append(dict(cycle=now,kind='ackReceived',line=row['line'],delta=-row['bytes'],
                                    wireComplete=row['wireComplete'],receivedAt=row['receivedAt'],outstanding=self.outstanding))
        self._fill(now)

    def report(self):
        assert len(self.scheduled)==len(self.received)==len(self.frames)
        assert not self.outstanding and not self.pending and not self.ack_byte
        assert self.ack_line==len(self.frames)
        tail=getattr(self,'transport_only',b'')
        assert sum(r['bytes'] for r in self.scheduled)+len(tail)==len(self.rx.frames)
        if tail:
            assert bytes(r['value'] for r in self.rx.frames[-len(tail):])==tail
        return dict(limit=self.credit,peakReservedBytes=self.peak,hostReceiveDelayCycles=self.ack_delay,minimumFrameStartPeriodCycles=self.frame_period,
                    fixedTailRelease=None if self.tail_release is None else dict(afterFrames=self.tail_release[0],notBeforeCycle=self.tail_release[1]),
                    commands=self.scheduled,acknowledgements=self.received,ledger=self.ledger,
                    scope='Actual ACK wire bytes drive subsequent external RX scheduling; finite declared host policy, no executable Repetier Server or USB timing model')
