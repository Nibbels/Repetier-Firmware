"""RF2000-X44 #2995. Repeat a fractional XY rectangle with ordinary credited V2 G1s."""
from pathlib import Path
import struct
import sys
from functools import partial
from hashlib import sha256

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwindow as win
from solo_endpoint_binary import Stream, Print

from joint.solo_contour_job import MODES, pause_index, packets

START=120474342


class Run(Stream):
    def __init__(self,*args,mode_name,ms):
        super().__init__(*args)
        assert not ms
        self.configure(mode_name)

    def configure(self,name):
        self.case=name
        x,self.ms=MODES[name]
        self.packets=packets(x)
        assert max(map(len,self.packets))*5<=127
        self.next_disp[-1]=7+len(self.packets)
        self.retired=[]
        self.eBook=[]
        self.gap=None

    def send(self):
        if self.idx==2:
            assert self.cy==START and self.xyz==[1432,0,256] and not self.nete
        super().send()

    def queue(self,earliest):
        if self.ms and len(self.sent)==pause_index(self.case):
            self.gap=max(earliest,self.ready_next)
            earliest=self.gap+16000*self.ms
        super().queue(earliest)

    def write(self,a,v):
        if a==0xa35 and self.sent and self.pc in (0x2d454,0x2d4f4):
            ratio,carry=struct.unpack_from('<ii',self.mem,0x7da)
            self.eBook.append([self.cy,self.pc,ratio,carry])
        if a==0x168f and self.sent and v<self.mem[a]:
            assert self.pc==0x28484 and self.mem[a]==v+1
            q,lead=struct.unpack_from('<hH',self.mem,0xa35)
            z=struct.unpack_from('<5i',self.mem,0x45e)
            self.retired.append([self.cy,v,*self.xyz,self.nete,q,lead,*z])
        super().write(a,v)

    def record(self,bank):
        assert len(self.acked)==len(self.sent)==len(self.packets) and len(self.commands)==self.next_disp[-1]
        assert sha256(bank).hexdigest()==win.watch.BANK
        trace=Print.record(self,bank)
        return dict(case=self.case,book=self.eBook,retired=self.retired,packets=self.sent,acks=self.acked,
                    gap=self.gap,depth=self.depth_max,**{k:trace[k] for k in
                    ('states','reads','received','tx','pulses','extruder','finalE','checkpoints','bank','external')})


def run(case,target,*args):
    if not __debug__ or case not in MODES or len(args)!=6 or target.exists():
        raise ValueError('Expected mode, new output path and six boot inputs with assertions')
    win.simulate(*args,target,partial(Run,mode_name=case))


if __name__=='__main__':
    run(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
