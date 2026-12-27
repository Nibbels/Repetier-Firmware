"""Simulated #2995 Solo boot with changing signed one-step E targets."""
from functools import partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch
from joint_rx import snapshot
from solo_e_watch import Watch, solo_route, PINS, validate
from solo_endpoint_binary import Print, encoded

CASES=('alternating','positive','negative','cancel','inverse')


def units(case):
    if case=='cancel':
        return [1,0]*15
    if case in ('positive','negative'):
        return [i if case=='positive' else -i for i in range(1,32)]
    assert case in ('alternating','inverse')
    return [(-1)**(i+(case=='inverse')) for i in range(31)]


def packets(case):
    steps=units(case)
    q=[encoded(struct.pack('<HHHHfff',0x11cd,0,15+i,1,9.4+(i+1)/5,v/280,240))
       for i,v in enumerate(steps)]
    last=15+len(q)
    q.extend(encoded(struct.pack('<HHHH',0x1083,0,n,m))
             for n,m in ((last,400),(last+1,114)))
    q.append(encoded(struct.pack('<HHHHi',0x1483,0,last+2,104,0)))
    return q


class First(Watch):
    case=None
    def select(self,name):
        self.case=name
        self.packets=packets(name)
        self.next_disp[-1]=7+len(self.packets)

    def send(self):
        if self.idx==2 and self.case is None:
            assert not self.sent and self.before_e is None and not self.irq
            for name in CASES[1:]:
                q=snapshot(self)
                q.select(name)
                # Resume at the same first loop boundary. The unchanged
                # reference runs the rest of the original send() inline.
                q.send()
                try:
                    q.run(q.pc,60000000)
                except solo_route.cold_boot.Done:
                    trace=q.record(q.ee)
                else:
                    raise AssertionError('uncompleted branch')
                (folder/(name+'.json')).write_text(json.dumps(trace,separators=(',',':'))+'\n')
            self.select(CASES[0])
        super().send()

    def record(self,bank):
        assert len(self.acked)==len(self.sent)==len(self.packets)
        assert len(self.commands)==7+len(self.acked)
        d=Print.record(self,bank)
        d.update(case=self.case,packets=self.sent,acknowledgements=self.acked,
                 eLog=dict(begin=self.before_e,end=self.e_state(),
                           writes=self.observed,entries=self.visits))
        print('FIRST',self.case,len(self.reads),len(self.e_edges),self.nete,self.cy,flush=True)
        return d


if __name__=='__main__':
    if len(sys.argv)==9 and sys.argv[-1] in CASES:
        CASES=(sys.argv.pop(),)
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-folder [one-case]')
    *args,root,archive,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/(CASES[0]+'.json'),PINS,0x3B2EC,partial(First,ms=0))
