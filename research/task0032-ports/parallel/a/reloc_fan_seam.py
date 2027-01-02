"""X44 V1. Fan instead of M114 at N15. Fork before M105 at N58.
Use the seven paths of parallel.c.current_capture, C at 8602cc7f.
"""
from contextlib import ExitStack
from pathlib import Path
import json
import os
import struct
import sys
import traceback
from unittest.mock import patch

from parallel.c import current_capture as cc
from joint.solo_host_frames import encoded
from solo_endpoint_print import Print

FIRST=encoded(struct.pack('<HHB',0x83,15,114))
FAN=encoded(struct.pack('<HHBi',0x483,15,106,128))
CUT=cc.CUT

class Probe(cc.Probe):
    def __init__(self,*args,out):
        super().__init__(*args,out=out)
        assert self.packets[0]==FIRST and self.packets[43][4]==105
        self.packets[0]=FAN
        self.pwm=[]
        self.settings=[]

    def write(self,a,v):
        if a==0x7f7:
            self.settings.append((self.cy,self.pc,v))
        if a==0x22 and (self.mem[a]^v)&32:
            assert self.mem[0x21]&32 and self.irq[-1][0]==22 and not v&8
            self.pwm.append((self.cy,self.pc-2,v&32))
        super().write(a,v)

    def partition(self):
        assert self.profile=='pause' and CUT<=self.cy<CUT+10
        assert len(self.acked)==43 and len(self.sent)==48 and not self.fifo
        assert self.hold==self.acked[38][1]+640 and self.sent[43][1]==self.hold+32000000
        assert list(self.host)==[(s+640*i,v) for (_,s,_),frame in
                zip(self.sent[43:],self.packets[43:48],strict=True) for i,v in enumerate(frame,1)]
        print('CUT',self.cy,self.hold,self.retired[-1],len(self.pwm),self.settings,flush=True)
        from reloc_seam_inputs import starts
        for start in starts(self.out):
            assert self.cy<start<self.sent[43][1]
            pid=os.fork()
            if pid==0:
                try:
                    sys.stdout=sys.stderr=(self.out/(str(start)+'.log')).open('x')
                    self.profile=str(start)
                    self.start=start
                    self.next_cut=1<<60
                    self.retime(start)
                    return
                except BaseException:
                    traceback.print_exc()
                    os._exit(1)
            assert os.waitpid(pid,0)[1]==0 and (self.out/str(start)).is_file(),start
        raise cc.c.pair.Finished

    def finish(self):
        assert self.done
        (self.out/(self.profile+'.pwm')).write_text(json.dumps([self.settings,self.pwm])+'\n')
        super().finish()

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Probe):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
