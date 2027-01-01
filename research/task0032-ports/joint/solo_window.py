"""X44 #3000. Distinguish lost replies from lost commands at the same host window."""
from functools import partial
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_pair as pair, solo_host_frames as frames

focus=pair.focus
warm=focus.warm
POLL={'ack':(53,54,55,211),'gap':(53,54,160,211)}


def commands(name):
    """Use the observed N48..N59 framing. Keep later polls at reference indices."""
    moves=iter(range(len(frames.host.MOVES)))
    result=[]
    for n in range(15,229):
        if n==15 or n in POLL[name]:
            frame=struct.pack('<HHB',0x83,n,114 if n==15 else 105)
        else:
            i=next(moves)
            flags,data=frames.host.expected(i)
            frame=struct.pack('<HHB',flags,n,1)+data
            assert frames.host.verify_move(frames.encoded(frame),n,i)==1
        result.append(frames.encoded(frame))
    assert next(moves,None) is None
    result.extend(frames.make('buffer')[1][-3:])
    result.append(frames.encoded(struct.pack('<HHBi',0x483,232,140,0)))
    return result


class Trial(focus.Focused):
    def __init__(self,*args,name):
        warm.Heated.__init__(self,*args)
        self.configure_link(name)

    def configure_link(self,name):
        self.setup_focus(name)
        self.packets=commands(name)
        self.waits=[]
        self.resync=[]
        self.discarded_window=[]

    def emit(self,data,begin):
        assert begin>=self.ready_next
        self.host.extend((begin+j*640,v) for j,v in enumerate(data,1))
        self.ready_next=begin+len(data)*640

    def burst(self,earliest,end):
        for n in range(15+len(self.sent),end+1):
            begin=max(self.ready_next,earliest)
            self.emit(self.packets[n-15],begin)
            self.sent.append((n,begin,self.ready_next))

    def queue(self,earliest):
        # End the controlled prefix with ACK47. Suppress further credit on
        # the return link, or drop the entire forward window through N53.
        ack=14+len(self.acked)
        if ack<47:
            self.burst(earliest,min(47,ack+5))
        elif ack==47:
            if self.profile=='ack':
                self.burst(earliest,53)
        elif self.profile=='gap' or ack>=54:
            self.burst(earliest,min(232,ack+5))

    def write(self,a,v):
        if a!=0xc6 or v!=10 or not self.sent:
            return super().write(a,v)
        line=self.output.split(b'\n')[-1].strip(b'\r')
        if line in (b'Resend:48',b'ok'):
            assert self.profile=='gap' and len(self.acked)==33 and len(self.waits)==2
            assert not self.resync
            self.observe(a,v)
            warm.heat.Print.write(self,a,v)
            if line==b'ok':
                assert self.output.endswith(b'\r\nResend:48\r\nok\r\n')
                start=max(self.ready_next,self.tx_end+17*16000)
                self.emit(bytes(64),start)
                self.burst(self.ready_next,48)
                self.resync=[self.tx_end,start,self.ready_next]
            return
        super().write(a,v)
        if line==b'wait':
            self.waits.append(self.tx_end)
            assert len(self.waits)<=2
            if len(self.waits)==2:
                at=self.tx_end+640
                if self.profile=='ack':
                    assert len(self.acked)==39
                    self.burst(at,59)
                else:
                    assert len(self.acked)==33
                    self.emit(b''.join(self.packets[39:45]),at)
                    self.discarded_window=[at,self.ready_next]

    def record(self,bank):
        data=super().record(bank)
        data.update(waits=self.waits,resync=self.resync,rejected=self.discarded_window)
        return data


def run(name,source,previous,loader,objdump,old,candidate,out):
    pair.pair.solo_compare.verify(old,pair.CI)
    pair.pair.solo_compare.verify(candidate,pair.ARDUINO)
    assert not out.exists() and name in POLL
    with patch.object(pair.route.base,'image',partial(pair.image,old)), \
            patch.object(pair.route.start,'synthetic',partial(pair.bank.commissioned,archive=previous)):
        pair.route.simulate(source,previous,loader,objdump,candidate,'mesh',out,
                            pair.IMAGES[0]['PINS'],0x3b2ec,partial(Trial,name=name))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply ack or gap, source, #2992, boot, objdump, #2995, #3000 and fresh trace')
    run(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
