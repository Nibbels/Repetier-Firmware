"""One 20 mm X move, back-to-back half moves or a dry control on #2995 Solo."""
from functools import partial
from pathlib import Path
import struct
import sys
from unittest.mock import patch

from solo_e_watch import Watch, solo_route, PINS, validate
from solo_endpoint_binary import Print, encoded


def packets(case):
    q=[]
    for n,x,e in ([(15,19.4,0.4),(16,29.4,0.8)] if case=='split' else
                   [(15,29.4,0 if case=='dry' else 0.8)]):
        q.append(encoded(struct.pack('<HHHHfff',0x11cd,0,n,1,x,e,5880)))
    if len(q)==1:
        q.append(encoded(struct.pack('<HHHH',0x1083,0,16,105)))
    q.extend(encoded(struct.pack('<HHHH',0x1083,0,n,m))
             for n,m in ((17,400),(18,114)))
    q.append(encoded(struct.pack('<HHHHi',0x1483,0,19,104,0)))
    return q


class Ramp(Watch):
    def __init__(self,*args,case):
        super().__init__(*args,ms=0)
        self.case=case
        self.packets=packets(case)
        self.next_disp[-1]=7+len(self.packets)
        self.sample=[]
        self.tops=[]

    def write(self,a,v):
        if a==0x88 and self.sent:
            self.tops.append((self.cy,self.pc,v))
        super().write(a,v)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and self.sent and pc in (
            0x2cc20,0x2cc24,0x2cc28,0x2cc2c,0x2ce3a,0x2ce3e,0x2cea0,0x2cea4,
            0x2cc84,0x2cf98,0x2d9c0,0x2ceb2,0x2cfa6,0x313ca,0x2c970,0x312a8):
            self.sample.append((self.cy,pc,self.pair(22)+65536*self.pair(24),
                                self.irq[-1][0] if self.irq else 0,self.mem[0x168f]))
        return act

    def record(self,bank):
        d=Print.record(self,bank)
        d.update(case=self.case,packets=self.sent,acknowledgements=self.acked,
                 sample=self.sample,tops=self.tops,depths=self.depths,
                 eLog=dict(begin=self.before_e,end=self.e_state(),
                           writes=self.observed,entries=self.visits))
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9 or sys.argv[1] not in ('wet','dry','split'):
        raise SystemExit('Supply wet|dry|split FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-trace.json')
    *args,root,archive,path=(Path(x).resolve() for x in sys.argv[2:])
    assert not path.exists()
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',path,PINS,0x3B2EC,partial(Ramp,case=sys.argv[1]))
