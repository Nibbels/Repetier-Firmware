"""X44 #2995. Place a single real COMPA service around the linked Advance calculation."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

import cold_boot
import solo_block_lead as host
from solo_rise_linked import BOARD,REF

E=0xa35
ADVANCE,CLI,SEI,RESUME=0x312a8,0x312c8,0x31318,0x3131c


class Trial(cold_boot.boot_cpu()):
    def boundary(self,pc):
        if pc==0x3fffe:
            raise cold_boot.Done
        if self.masked:
            assert not self.flag(7)
        if pc==self.service:
            self.saved=(pc,self.sp,self.sreg,bytes(self.r))
            assert self.flag(7) and self.mem[0x6e]&2
            self.service=None
            self.pushreturn(pc)
            self.setflag(7,False)
            self.pc=4*21
            return True
        if self.saved and pc==self.saved[0]:
            assert self.saved==(pc,self.sp,self.sreg,bytes(self.r))
            self.saved=None
        if ADVANCE<=pc<=CLI or RESUME<=pc<=0x31322:
            assert self.flag(7)
            self.sites.append(pc)
        if pc==CLI:
            self.masked=True
            self.before=self.balance()
        if pc==0x312e6:
            assert not self.flag(7)
            self.product=self.pair(22)+65536*self.pair(24)
        if pc==0x31300:
            assert self.balance()==self.before
            self.tested=True
        if pc==SEI:
            self.masked=False
        if pc==0x3131a:
            assert self.flag(7)
            self.after=self.balance()

    def write(self,addr,value):
        if E<=addr<E+4:
            assert not self.flag(7)
            self.writes.append((self.pc,addr,value,self.cy))
        super().write(addr,value)

    def balance(self):
        return self.get(E,2,True),self.get(E+2,2,True)

    def replay(self,speed,gain,lead,pending,service=None):
        self.masked=self.tested=False
        self.saved=None
        self.sites=[]
        self.writes=[]
        self.service=service
        self.put(E,pending,2)
        self.put(E+2,lead,2)
        self.put(E+5,36,4)
        self.put(E+13,1)
        self.put(E+15,1)
        self.mem[0x22]=64
        self.mem[0x6e]=7
        slot=self.img.addr('PrintLine::queue')
        self.put(slot+58,gain,2)
        self.setpair(24,slot)
        self.setpair(22,speed)
        self.sreg=128
        self.pushreturn(0x3fffe)
        try:
            self.run(ADVANCE,800)
        except cold_boot.Done:
            pass
        assert self.sp==0x21ff and not self.return_stack and self.flag(7)
        assert self.service is self.saved is None and self.product==speed*gain
        assert self.tested==bool(self.product%65536 and self.product//65536<lead)
        assert self.mem[0x22]==64
        for hi,lo in zip(self.writes[::2],self.writes[1::2],strict=True):
            assert hi[1]==lo[1]+1 and hi[3]+2==lo[3]
        return self


def image(root,archive):
    host.blocks.space.solo.verify(root,archive)
    with ZipFile(archive) as z:
        assert sha256(z.read(BOARD+'/build/Repetier.ino.hex')).hexdigest()==REF
    img=cold_boot.linked.Image(archive,BOARD)
    assert img.addr('Printer::extrusionOutput')==E
    assert img.find('StepExecutor::updateAdvanceSteps(')==ADVANCE
    assert img.addr('__vector_21')==0xd8cc and img.code[4*21][1]=='jmp'
    assert img.code[CLI][1]=='cli' and img.code[SEI][1]=='sei' and img.code[SEI+2][1]=='pop'
    return img


def compare(img,speed,site):
    cpu=Trial(img).replay(speed,152,10,1,site)
    early=site<=CLI
    pulse=early or speed>=4312
    assert cpu.before==(1-early,10)
    assert cpu.after==(int(pulse and not early),9+pulse)
    assert cpu.balance()==(0,9+pulse)
    if pulse:
        assert [pc for pc,*_ in cpu.writes]==[0xda48,0xda4a]
        assert [(pin,value) for pin,value,_ in cpu.edges]==[('E0',1),('E0',0)]
        assert cpu.edges[0][2]+4==cpu.writes[-1][3]
    else:
        assert [pc for pc,*_ in cpu.writes]==[0x2ee8c,0x2ee90,0x2eea0,0x2eea4]
        assert cpu.writes[1][3]+10==cpu.writes[-1][3] and not cpu.edges
    return cpu.before,cpu.after,int(pulse)


def main(root,archive):
    img=image(root,archive)
    # All executed instruction starts through CLI and after the instruction
    # following SEI. Only compare order. No counter phase or IRQ arrival model.
    sites=Trial(img).replay(4311,152,10,1).sites
    assert len(set(sites))==len(sites)==18 and sites[13:15]==[CLI,RESUME]
    for speed in (4311,4312):
        groups=Counter(compare(img,speed,site) for site in sites)
        print('speed',speed,'(pending,lead) before and after, pulses',groups)
    for speed,gain,lead,q,expected in ((4096,160,11,0,10),(4095,160,11,0,10),
                                       (4095,160,11,1,9),(0,152,10,0,0)):
        cpu=Trial(img).replay(speed,gain,lead,q)
        assert cpu.balance()==(q+expected-lead,expected)
    speeds=Counter()
    vectors=Counter()
    with host.blocks.space.build(root,archive,fixture=host.instrument) as binary:
        for feed in host.blocks.FEEDS:
            run=host.blocks.read(binary,feed)
            speed,extra,*_=host.witness(run)
            assert extra==(6660<=feed<=7200)
            speeds[speed]+=1
            for site in sites:
                compare(img,speed,site)
            for x,t,v,gain,product,lead,q,target in host.verify(run)[-1]:
                cpu=Trial(img).replay(v,gain,lead,q)
                assert cpu.before==(q,lead) and cpu.product==product
                assert cpu.after==cpu.balance()==(q+target-lead,target) and not cpu.edges
                vectors[(q>0)-(q<0)]+=1
    assert speeds=={4283:2,4284:10,4285:19,4286:11,4323:10}
    assert vectors=={-1:342,0:2580,1:302}
    print(speeds,vectors,'54 x 18 placements, 4 controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
