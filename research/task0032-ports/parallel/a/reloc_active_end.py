"""X44 V1. Repeat the two moving N88 cases and the normal control to power-off.
Use the seven boot arguments of reloc_active_fan with a fresh directory.
"""
from contextlib import ExitStack
from pathlib import Path
import os
import sys
import traceback
from unittest.mock import patch
from reloc_fan_seam import Probe,Print,cc
from reloc_active_fan import ORIGINAL,START
from reloc_thermal_body import sample,port,pack,PINS
from joint_rx import cold_boot

STARTS=(148070422,148114879,ORIGINAL)

class Complete(Probe):
    choice=None

    def __init__(self,*args,out):
        self.repeat=[]
        self.waits=[]
        super().__init__(*args,out=out)

    def queue(self,earliest):
        if len(self.sent)==73:
            assert self.choice in STARTS and earliest==ORIGINAL and not self.host
            assert self.acked[-1]==(83,ORIGINAL-640) and self.ready_next<=earliest<=self.choice
            earliest=self.choice
        super().queue(earliest)

    def write(self,a,v):
        # PrintLine::queue at 0xc6b, flags at offset one of each 65-byte slot.
        if 0xc6c<=a<0x1693 and (a-0xc6c)%65==0 and self.idx==3:
            before=self.mem[a]
            if (v^before)&96:
                self.repeat.append([self.cy,self.pc,(a-0xc6c)//65,before,v,len(self.commands)+7,
                                    self.mem[0x1695],self.mem[0x1696],self.mem[0x1697],
                                    int(self.flag(7)),self.irq[-1][0] if self.irq else 0])
        super().write(a,v)
        if self.choice is not None and a==0x128:
            self.feed.append([self.cy,self.pc-4,self.get(a,2)])

    def boundary(self,pc):
        if self.cy>=143800000 and self.profile=='pause':
            assert self.cy==143800001 and len(self.sent)==48
            self.profile=str(START)
            self.retime(START)
        if self.choice is None and self.cy>=147980000 and not self.irq and not self.adc.locked:
            assert len(self.sent)<=73
            self.fork_all(pc)
            raise cc.c.pair.Finished
        action=cc.c.Refill.boundary(self,pc)
        if self.choice is not None and not action and not self.irq:
            if self.cy>=215250000 and pc in (0x114a8,0x1150e,0x18378,0x11512,0x20910):
                self.waits.append(port(self,pc))
            if pc in (0x1db26,0x1dbb4,0x2bd14,0x2bd3a):sample(self,pc)
            if pc in PINS or pc in (self.tag,0x20c5c,0x20910):
                self.detail.append(port(self,pc))
        return action

    def follow(self,pc,start):
        self.choice=start
        self.detail=[]
        self.samples32=[]
        self.feed=[]
        original=self.ee[:]
        self.t5.advance(self.cy-self.epochs[5])
        init=[port(self,pc),self.epochs[5],self.t5.due(2)+self.epochs[5]]
        print('BEGIN',start,init,flush=True)
        try:
            self.run(pc,150000000)
        except cold_boot.Done:
            pass
        else:raise AssertionError('missing job end')
        self.t5.advance(self.cy-self.epochs[5])
        last=port(self,self.pc)
        print('END',start,last,len(self.acked),len(self.sent),flush=True)
        assert not self.t5.events[2] and not self.adc.lost_locked and not last['loss']
        data=cc.c.pair.focus.Focused.record(self,original)
        data.update(repeat=self.repeat,waits=self.waits,start=start,finish=last,init=init,feed=self.feed,ports=self.detail,
                    samples32=self.samples32,changes=self.marks,guards=self.guards,
                    storage=self.storage,depths=self.depths,pwm=self.pwm,settings=self.settings,
                    clock=self.epochs[5]+self.t5.due(2),releaseProof=False)
        (self.out/str(start)).write_text(pack(data))
        print('WRITTEN',start,len(self.detail),len(self.feed),flush=True)

    def fork_all(self,pc):
        children=[]
        for start in STARTS:
            pid=os.fork()
            if pid:
                children.append((start,pid))
                continue
            try:
                sys.stdout=sys.stderr=(self.out/(str(start)+'.log')).open('x')
                self.follow(pc,start)
            except BaseException:
                traceback.print_exc()
                os._exit(1)
            os._exit(0)
        results=[(s,os.waitpid(pid,0)[1]) for s,pid in children]
        assert all(not code and (self.out/str(s)).is_file() for s,code in results),results

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Complete):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
