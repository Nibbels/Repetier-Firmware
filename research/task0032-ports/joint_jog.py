"""One panel Z tap during the commissioned startup, using joint_start inputs.
This interpreter has no serial device, upload path or runtime SRAM patches.
"""
from pathlib import Path
import hashlib
import sys
from joint_start import Trial, cold_boot, recovery_panel, s, synthetic

# Active-low OK, Next, Bed down contacts. X44 fan, X4 heater and all
# existing IRQs, serial input and temperatures follow the commissioned case.
OK, NEXT, DOWN = (0x32, 32), (0x23, 128), (0x103, 16)
CONTACTS = (OK, NEXT, NEXT, OK, NEXT, OK, DOWN)


# Start cycle, contact spacing, press duration, expected physical prefix.
CASES={"full":(11600000,815000,565000,128),
       "partial":(15000000,1200000,750000,22),
       "cancel":(18100000,1200000,750000,0)}

def stamp_contract(img):
    # PF3 high at completion of SBI, LDS samples TCNT1L in cycle one.
    # Check all unguarded sites in this exact image. The direct panel
    # path has one additional single-cycle register move before the load.
    sites={}
    for pc,(size,op,args,_) in img.code.items():
        if op!="sbi" or args!=("0x11","3"):
            continue
        p=pc+size
        delay=0
        while True:
            size,op,args,_=img.code[p]
            if op=="lds" and int(args[1],0)==0x84:
                break
            assert op in ("lds","sts","mov","sbc","add","adc")
            delay+=2 if op in ("lds","sts") else 1
            p+=size
        sites[pc]=(p,delay+1)
    assert sites=={0x1bf00:(0x1bf34,26),0x332e2:(0x33316,26),
                   0x33818:(0x3384e,27),0x37b88:(0x37bb2,21)}
    assert img.code[0x3382c][1:3]==("mov",("r0","r12"))


class Jog(Trial):
    def __init__(self, boot, bank, name):
        super().__init__(boot, bank, 0, True)
        stamp_contract(self.img)
        self.name=name
        self.key_start,self.spacing,self.duration,self.amount=CASES[name]
        self.base=self.img.addr("Printer::zMotion")
        self.clock=self.img.addr("ZMotion::physicalClock_")
        self.ui=self.img.addr("uid")
        self.actions=[]
        self.pages=[]
        self.pulses=[]
        self.samples=[]
        self.enabled=[]
        self.near=None

    def read(self, a):
        value=super().read(a)
        if a in (0x32,0x23,0x103) and self.cy>=self.key_start:
            i,j=divmod(self.cy-self.key_start,self.spacing)
            if i<len(CONTACTS) and j<self.duration and CONTACTS[i][0]==a:
                mask=CONTACTS[i][1]
                assert not self.mem[a+1]&mask
                value &= ~mask
        return value

    def write(self, a, v):
        if a==0x108 and v&1:   # PK0, Z driver
            if not self.mem[a]&1:
                self.enabled.append(self.cy)
            return cold_boot.linked.CPU.write(self,a,v)
        if a==0x31 and (v|self.mem[a])&8:
            assert not v&0x45  # retain all other PORTF output checks
            if (v^self.mem[a])&8:
                assert self.irq and self.irq[-1][0]==17 and self.mem[0x108]&1
                assert self.mem[0x10b]&2 and self.mem[0x30]&8
                assert not self.mem[self.base+41] and not self.mem[self.base+42]
                self.pulses.append((self.cy,bool(v&8),self.get(self.clock,4,signed=True),
                                    self.cy-self.t1epoch,self.get(self.base,4,signed=True),
                                    self.mem[self.clock+4]))
            return cold_boot.linked.CPU.write(self,a,v)
        super().write(a,v)
        if a==0x91 and v==4:
            self.stop=self.first_wrap+3300000

    def boundary(self, pc):
        if self.started and pc==0x12fa0:
            self.actions.append((self.cy,self.pair(24)))
        if pc==self.loop:
            level=self.mem[self.ui+2]
            current=(level,self.mem[self.ui+3+level],self.get(self.ui+9+2*level,2),self.mem[0x20e])
            if not self.pages or self.pages[-1][1]!=current:
                self.pages.append((self.cy,current))
        if self.pulses and self.irq and self.irq[-1]==(17,len(self.return_stack)):
            self.samples.append((self.cy,self.t1epoch,self.get(self.clock,4,signed=True),
                                 self.mem[self.clock+4],len(self.pulses)))
        taken=super().boundary(pc)
        if taken and self.irq[-1][0]==22 and len(self.rows[22])==4096:
            self.near=(self.cy-5,len(self.pulses),self.get(self.clock,4,signed=True),
                       self.mem[self.clock+4],self.get(self.base,4,signed=True),self.t1epoch)
        return taken

    def verify_motion(self):
        print("PANEL",self.name,self.actions,self.pages)
        print("JOG",self.enabled,len(self.pulses),self.pulses[:2],self.pulses[-2:],self.near)
        print("TEMPS",self.x4,self.reads[-8:],self.rows[22][4095],self.published[127])
        assert self.trace["lease"]==(10331524,132,96)
        assert self.rows[22][0][0]==10345920 and self.loops[0]==10945172
        assert [code for _,code in self.actions]==[1001,1,1,1001,1,1001]
        assert [row[1][:2] for row in self.pages[:7]]==[(0,0),(1,1),(1,2),(1,3),(2,0),(2,1),(3,0)]
        assert any(p==(3,0,20069,2) for _,p in self.pages)
        assert self.pages[-1][1]==(0,0,0,255)
        assert len(self.enabled)==1 and self.enabled[0]>self.pages[6][0]
        assert not self.irq and not self.host and not self.fifo
        assert self.output.count(b"ok 0\r\n")==4
        assert b"TargetExtr0:160" in self.output
        assert self.output.endswith(b"TargetExtr0:0\r\n")
        assert self.received==[(e,v) for e,_,v in self.reads]
        assert bytes(v for _,v in self.received)==b"M115\nM104 S160\nM105\nM104 S0\n"
        assert not self.symget("UsbSerial::lossFlags_")
        assert not self.symget("UsbSerial::blockingTxFailed_")
        assert not self.programs
        # Run beyond the OFF command. The last compare naturally fires
        # while masked, after the heater has gone low. Neither the stale
        # initial flag nor this later match is an armed lease expiry.
        self.t3.advance(self.cy-self.epochs[3])
        self.t5.advance(self.cy-self.epochs[5])
        after=self.first_wrap+(self.grants[-1][1]+1)*256
        assert self.t3.events[2]==[124,after-self.epochs[3]],self.t3.events[2]
        assert not self.t5.events[2]
        assert self.x4[-1][0]<after<self.cy
        assert not any(mask for when,mask in self.mask if when>=self.x4[-1][0])
        assert self.mem[0x71]==0 and not self.mem[0x25]&16
        assert [high for _,high in self.x4]==[True,False]
        assert self.x4[0][0]==12443258 and self.x4[-1][0]>self.reads[-1][1]
        assert self.first_wrap==27108608
        f,entry,update,exit_=self.rows[22][4095]
        start,read,_=self.reads[-8]
        clear,=[p["cycle"]+self.epochs[3] for p in self.t3.clears if p["bit"]==1]
        assert f==27119040 and f<=entry<update<start<clear<exit_<read
        assert self.pre[4095]==(254,31,1,254,2,16,30287)
        assert self.published[127][0]==4096 and self.published[127][2]==1
        n=len(self.rows[22])
        assert n==len(self.adc.reads)==len(self.restarts)-1 and len(self.polls)==n*2
        assert all(self.restarts[j]+1792<self.polls[2*j] for j in range(n))
        assert not self.adc.lost_locked and not self.adc.locked
        assert [x[0] for x in self.published]==list(range(32,n+1,32))
        # No homing, no mesh; equal motor and nominal positions after the
        # physical portion of the request transfers out of the direct slot.
        amount=self.amount
        assert len(self.pulses)==2*amount
        assert self.get(self.base,4)==self.get(self.base+4,4)==amount
        assert not any(self.mem[self.base+8:self.base+32])
        assert not any(self.mem[self.base+40:self.base+43])
        assert self.mem[0x20e]==255 and not self.mem[0x31]&8
        for i in range(amount):
            t,high,age,phase,motor,skip=self.pulses[2*i]
            end,low,after,_,moved,skip2=self.pulses[2*i+1]
            assert high and not low and t<end and not skip and not skip2
            assert motor==i and moved==i+1
            if i:
                assert age+phase==t-self.pulses[2*i-2][0]-27
            else:
                assert age==0xffffff and t>self.enabled[0]+409600
            assert after+phase==-27
        # Check the conservative estimate on every completed #17 after
        # the first Z pulse. The pinned direct path reads TCNT1 27 cycles
        # after PF3 rises. No age is seeded by the interpreter.
        assert bool(self.samples)==bool(amount)
        for t,epoch,age,skip,count in self.samples:
            assert not count%2 and not skip and age<0xffffff
            assert age+t-epoch==t-self.pulses[count-2][0]-27
        t,count,age,skip,steps,epoch=self.near
        assert t==entry and count==2*steps and not skip
        if steps:
            assert age+t-epoch==t-self.pulses[count-2][0]-27
        else:
            assert age==0xffffff
        print("Z_CHECK",self.name,steps,amount,"age samples",len(self.samples),
              "LF to X4 low",self.x4[-1][0]-self.reads[-1][0])


def run_case(boot, bank, name, jog_type):
    test=jog_type(boot,bank,name)
    test.execute()
    test.verify_motion()


def main(jog_type=Jog):
    if not __debug__:
        raise SystemExit("Assertions required")
    source,archive,loader,objdump=map(Path,sys.argv[1:5])
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=="12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
    assert hashlib.sha256(Path(sys.modules["avr_peripherals"].__file__).read_bytes()).hexdigest()=="1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636"
    img=s.candidate_image(archive)
    s.attach(img,loader,objdump)
    boot=s.timeout(img)
    boot.candidate=True
    saved,*_=recovery_panel.first_boot(boot)
    bank=synthetic(saved,source)
    for name in sys.argv[5:] or CASES:
        run_case(boot,bank,name,jog_type)
    print("JOINT_Z_OK RF2000-X44 releaseProof=False")


if __name__=="__main__":
    main()
