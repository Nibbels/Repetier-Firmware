"""Keep actual busy/wait TX on the full heated V1 replay.

The firmware emits 'busy: processing' at 2 s in a busy loop, or
'wait' after more than 1 s of input silence. Only one such status
can fit these two traces. Verify its exact publication, AVR call
context, timing and bytes separately. It grants no host credit.
Keep the unmodified wire report and actual ACK times.
"""
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

from command_foreground import QUEUE_COUNT_OFFSET, acknowledgements

src=Path(__file__).with_name('task0032-v1-bridge.py')
assert sha256(src.read_bytes()).hexdigest()=='0ff0627e1ba547f84800003109d419c321aac9bd9691c5c4f83cb310ff36a7cc'
spec=importlib.util.spec_from_file_location('server_xef',src)
b=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=b
spec.loader.exec_module(b)
assert b.FULL and b.FIRST==15 and b.COUNT==256
WAIT=b'wait\r\n'
BUSY=b'busy: processing\r\n'
ACK=acknowledgements(range(15,271))


class Host(b.V1Host):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.cursor=0
        self.acks=SimpleNamespace(completed=[])
        self.extra=b''
        self.after=None

    def observe(self, now, tx):
        # Separate the line in the actual outgoing byte stream, without
        # altering its completion cycles, the CPU or future RX frames.
        while self.cursor<len(tx.completed):
            v=tx.completed[self.cursor]
            assert v['id']==self.cursor and v['complete']<=now
            self.cursor+=1
            i=len(self.acks.completed)
            if self.after is None and v['value'] in (BUSY[0],WAIT[0]):
                assert i>0 and ACK[i-2:i]==b'\r\n'
                self.extra=BUSY if v['value']==BUSY[0] else WAIT
                self.after=i
                if self.extra==WAIT:
                    assert i==len(ACK) and len(self.received)==256 and not self.outstanding
            if self.after is not None and self.cursor<=self.after+len(self.extra):
                assert v['value']==self.extra[self.cursor-self.after-1]
            else:
                assert i<len(ACK) and v['value']==ACK[i]
                self.acks.completed.append(dict(v,id=i))
        return super().observe(now,self.acks)

    def report(self):
        assert self.cursor==len(ACK)+len(self.extra)
        return dict(super().report(),status=(self.after,self.extra.hex()))


class Commands(b.V1Commands):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.extra=b''
        self.after=None
        self.stores=[]
        self.last_data=None

    def store(self,addr,value):
        c=self.c
        if addr!=self.tx+64 or (self.pending and not self.extra):
            super().store(addr,value)
            if addr==self.queue+QUEUE_COUNT_OFFSET and self.can_finish():
                assert self.last_data is None and len(self.retired)==256
                self.last_data=c.get(self.session+8,4)
            return
        count=(value-self.head)&63
        if self.pending:
            # Same ACK-only assertions as CommandForeground.store, plus
            # the verified number of status bytes in txPublished_.
            assert self.extra==BUSY and len(self.stores)==len(BUSY) and count
            line=c.get(self.ack,4)
            assert line==self.lines[len(self.published)]
            payload=bytes(c.mem[self.tx+((self.head+i)&63)] for i in range(count))
            assert payload==acknowledgements((line,))
            total=len(BUSY)+len(acknowledgements(self.lines[:len(self.published)+1]))
            assert c.symget('UsbSerial::txPublished_',2)==total
            self.published.append(dict(cycle=self.clock.now(),line=line,headBefore=self.head,
                headAfter=value,payloadHex=payload.hex(),totalPublished=total,
                tailAtPublication=c.get(self.tx+65)))
        else:
            # Single byte write() publishes head before txPublished_.
            assert count==1 and not c.get(self.ack+4) and not c.get(self.recovery+12)
            val=c.mem[self.tx+self.head]
            ms=self.fg.peripherals.get('elapsedMs',4)
            if not self.extra:
                self.after=len(acknowledgements(self.lines[:len(self.published)]))
                self.extra=WAIT if val==WAIT[0] else BUSY
            i=len(self.stores)
            assert i<len(self.extra) and val==self.extra[i]
            assert c.symget('UsbSerial::txPublished_',2)==self.after+i
            if self.extra==WAIT:
                assert self.can_finish() and self.last_data is not None
                assert c.get(self.session+8,4)==self.last_data and ms>self.last_data+1000
                assert c.get(self.session+16)==255 and not c.get(self.frame) and not self.clock.rx.unfinished
                assert any(r['function']==c.img.symbols['GCodeInput::readFrame()'] for r in self.fg.active)
            else:
                sym='GCodeInput::keepAlive(FirmwareState)'
                start=c.img.symbols[sym]
                assert any(start<=pc<start+c.img.sizes[sym] for pc in c.return_stack)
                assert c.get(self.session+12,4)==0 and ms>=2000
            self.stores.append(self.clock.now())
        self.head=value

    def report(self,tx):
        assert self.last_data is not None
        stamp=self.c.get(self.session+8,4)
        elapsed=self.fg.peripherals.get('elapsedMs',4)
        if self.extra==WAIT:
            assert self.last_data+1000<stamp<=elapsed<=stamp+1000
            assert self.after==len(ACK) and tx['completedFrames'][self.after-1]['complete']+640<self.stores[0]
        else:
            assert self.last_data==stamp and elapsed<=stamp+1000
        busy=self.c.get(self.session+12,4)
        assert (2000<=busy<=elapsed if self.extra==BUSY else busy==0)
        i=self.after if self.extra else len(ACK)
        j=i+len(self.extra)
        assert bytes(tx['wireBytes'])==ACK[:i]+self.extra+ACK[i:]
        assert self.c.symget('UsbSerial::txPublished_',2)==len(ACK)+len(self.extra)
        assert self.head==self.c.get(self.tx+64)==self.c.get(self.tx+65)
        frames=tx['completedFrames']
        for t,f in zip(self.stores,frames[i:j],strict=True):
            assert t<f['accepted']<f['complete']
        view=dict(tx,wireBytes=tx['wireBytes'][:i]+tx['wireBytes'][j:],
                  completedFrames=frames[:i]+frames[j:])
        r=super().report(view)
        for row in r['ackTimeline']:
            offset=row['firstByteId']
            if offset>=i:
                row['firstByteId']+=len(self.extra)
            else:
                assert offset+row['bytes']<=i
        r['status']=(self.after,self.extra.hex())
        print('STATUS',self.c.img.board,'data',self.last_data,'stamp',stamp,'busy',busy,
              'elapsed',elapsed,'status',self.extra.hex(),'after',self.after,flush=True)
        return r


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,archive,board,mode=sys.argv[1:]
    trial=b.stream.trial
    def checked(*args,**kw):
        row=trial(*args,**kw)
        c,h=row['actualCommands'],row['hostCredit']
        assert c['status']==h['status']
        for a,t in zip(c['ackTimeline'],h['acknowledgements'],strict=True):
            assert a['line']==t['line']+14 and a['wireComplete']==t['wireComplete']
        return row
    with patch.multiple(b,V1Host=Host,V1Commands=Commands),patch.object(b.stream,'trial',checked):
        b.run(Path(source),Path(archive),board)
