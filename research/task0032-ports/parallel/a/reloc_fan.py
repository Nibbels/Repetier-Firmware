"""X44. Deliver M106 S128 in place of poll N160 before the N197 test."""
import struct
import sys
from pathlib import Path
from unittest.mock import patch
from reloc_x_adc import Trial,window,cc

LATE=189000000
FAN=window.frames.encoded(struct.pack('<HHBi',0x483,160,106,128))

class Fan(Trial):
    def __init__(self,*args,out):
        super().__init__(*args,out=out)
        assert self.packets[145]==window.frames.encoded(struct.pack('<HHB',0x83,160,105))
        self.packets[145]=FAN
        self.fan_writes=[]
        self.pwm=[]
    def queue(self,earliest):
        if len(self.sent)==182:
            print('credit',self.cy,earliest,self.acked[-1],len(self.host),flush=True)
            assert self.acked[-1][0]==192 and earliest==self.acked[-1][1]+640 and not self.host
            earliest=LATE
        window.focus.Focused.queue(self,earliest)
    def write(self,a,v):
        if a==0x7f7:
            self.fan_writes.append((self.cy,self.pc,v))
        if a==0x22 and (self.mem[a]^v)&32:
            assert not v&8 and self.irq[-1][0]==22,(self.cy,self.pc,self.irq,v)
            assert self.mem[0x21]&32
            self.pwm.append((self.cy,self.pc-2,v&32))
        super().write(a,v)
    def boundary(self,pc):
        if self.stage is None:
            if pc!=0x3516a or self.cy<183000000:
                return window.focus.Focused.boundary(self,pc)
            print('CUT',self.cy,self.port(pc),self.acked[-1],self.sent[-1],self.fan_writes,len(self.pwm),flush=True)
            from reloc_fan_body import sweep
            sweep(self,pc)
            raise cc.c.pair.Finished
        act=window.focus.Focused.boundary(self,pc)
        if not act:self.track(self,pc)
        return act

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    from contextlib import ExitStack
    from solo_endpoint_print import Print
    # The original observer forbids X19 and X24. Keep the X19 check,
    # check X24 transitions separately. CPU.write still sees every bit.
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Fan):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
