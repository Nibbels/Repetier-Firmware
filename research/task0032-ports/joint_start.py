"""Finite startup and timer witness for the RF2000 Solo X44 Arduino #2992 build.

Supply the source checkout, Arduino ZIP, Mega2560 bootloader HEX and
avr-objdump executable. Add --shifted for 640 RX completion offsets.
Only the *previous* recovery boot used to form a synthetic settings bank
uses the old functional panel fixture. The timed replay starts at application
entry, with the bootloader handoff intact and the saved bank as input.
"""
from pathlib import Path
import hashlib, sys
import cold_boot
import startup_serial as s
import recovery_panel
sys.path.insert(0,str(Path(cold_boot.__file__).resolve().parents[2]/"tools/task0032"))
from avr_peripherals import NormalTimer, WarmAdc

INF = 1 << 60

class Trial(s.Serial):
    adc13 = 977

    def __init__(self, boot, bank, phase, sticky):
        super().__init__(boot, bank=bank)
        self.phase, self.sticky = phase, sticky
        self.t0 = self.t3 = self.t5 = None
        self.t1epoch = self.cold1 = self.tx_empty = self.tx_end = INF
        self.b = self.o = self.t = INF
        self.adc = None
        self.dummy = None
        self.irq = []
        self.rows = {i: [] for i in [17,22,23,25,26]}
        self.skip = False
        self.trace = {}
        self.ee_reads = 0
        self.epochs = {}
        self.loops = []
        self.t3reads = []
        self.loaded = 0
        self.fan=[]
        self.host=[]
        self.received=[]
        self.comp_hits=[]
        self.fifo=[]
        self.reads=[]
        self.published=[]
        self.polls=[]
        self.pre=[]
        self.restarts=[]
        self.adc_names={}
        for suffix in ["Values", "Ready", "PublishedAt"]:
            name,=[n for n,a in self.img.symbols.items() if a>=0x800200 and 'temperatureAdc'+suffix in n]
            self.adc_names[suffix]=self.img.addr(name)
        self.x4=[]
        self.grants=[]
        self.mask=[]
        self.first_wrap=None
        self.stop=INF

    def ticks(self, a, b, d):
        return (b+self.phase)//d - (a+self.phase)//d

    def read(self, a):
        if a >= 0x200:
            return self.mem[a]
        t = self.cy
        if a==0xc6:
            assert self.flag(7)==0 and self.irq[-1][0]==25 and self.fifo
            end,value=self.fifo.pop(0)
            if not self.fifo:
                self.mem[0xc0]&=127
            assert end+33<=t+1<end+1280
            self.reads.append((end,t+1,value))
            return value
        if a == 0x46:
            return self.t0.counter_at(t-self.zero)
        if a == 0x35:
            # TOV0 or the E gate of Timer1. Compare A is always masked.
            self.t0.advance(t-self.zero)
            return self.t0.flags
        if a == 0x36:
            assert self.mem[0x81] == 9
            return 2*int(t>=self.t)
        if a == 0x84:
            assert self.mem[0x81] == 9
            self.latched = t-self.t1epoch
            assert 0 <= self.latched < 65536
            return self.latched & 255
        if a == 0x85:
            return self.latched >> 8
        if a in (0x38,0x3a,0x94,0x95,0x124,0x125):
            three = a in (0x38,0x94,0x95)
            timer = self.t3 if three else self.t5
            now = t - self.epochs[3 if three else 5]
            timer.advance(now)
            if a in (0x38,0x3a):
                return timer.flags
            if a in (0x94,0x124):
                self.tmp = timer.counter
                if three:
                    self.t3reads.append((t,self.tmp))
                return self.tmp & 255
            return self.tmp >> 8
        if 0x78 <= a <= 0x7c:
            if self.adc is not None:
                if a==0x7a:
                    self.polls.append(t)
                return self.adc.read(a,t-self.warm,t-self.warm+1)
            if a == 0x7a and self.dummy and t>=self.dummy:
                self.mem[0x7a]=0x97
                self.put(0x78,977,2)
        return super().read(a)

    def write(self, a, v):
        if a>=0x200:
            self.mem[a] = v&255
            return
        t=self.cy
        if a==0x25 and (self.mem[a]^v)&16:
            assert self.started
            if v&16:
                self.t3.advance(t-self.epochs[3])
                assert self.irq[-1][0]==22
                assert self.mem[0x71]==2 and self.grants
                assert not self.t3.flags&2
            self.x4.append((t,bool(v&16)))
            return cold_boot.linked.CPU.write(self,a,v)
        if a==0x25 and v&16:
            return cold_boot.linked.CPU.write(self,a,v)
        if a==0x98 and self.t3 is not None:
            top=self.mem[0x99]*256+v
            assert top==(self.t3reads[-1][1]+12500)&65535
            self.t3.write_ocr(0,top,t-self.epochs[3])
            self.grants.append((t,top))
        if a==0x71 and self.t3 is not None:
            assert v in (0,2)
            self.t3.advance(t-self.epochs[3])
            if (v|self.mem[a])&2:
                assert not self.t3.flags&2
            self.mask.append((t,v))
        if a==0x28:
            assert not v&16
            if (self.mem[a]^v)&32:
                assert self.mem[0x27]&32
                self.fan.append((t,bool(v&32)))
            return cold_boot.linked.CPU.write(self,a,v)
        if a==0x3f:
            assert not v&2  # both banks load without writes
        if a==0x3f and v&1:
            self.ee_reads+=1
            self.cy+=4
        if a==0x45 and v==3:
            # First start of Timer0, followed by a rewrite of the same
            # prescaler without a counter or prescaler reset.
            assert self.mem[0x48]==64
            if self.t0 is None:
                assert self.mem[0x46]==0
                self.zero=t
                self.t0=NormalTimer(8,64,(self.phase+t)%64,ocr=(0,64))
                self.o=t+self.t0.next_flag(1)
            else:
                assert self.mem[a]==v
        if a==0x35 and self.t0 is not None:
            assert v==4 and not self.mem[0x6e]&4
            self.t0.clear(4,t-self.zero,"W1C")
            self.b=self.zero+self.t0.next_flag(4)
            self.trace["w1c"]=t
            return
        if a==0x48 and self.t0 is not None:
            assert v==(self.t0.ocr[1]+64)%256
            self.t0.write_ocr(1,v,t-self.zero)
            row=self.rows[22][-1]
            row.append(t)
            assert self.b==row[0]+4096==self.zero+self.t0.next_flag(4)
            assert 0<t-row[0]<4032
        if a==0x81 and v==3:
            self.t1init=t
        if a==0x80 and not v and self.mem[0x81]==3:
            # No interrupt on this timer yet. With phase-correct PWM,
            # 255 up, 255 down. OCR1A=0 matched many times while masked.
            u=self.ticks(self.t1init,t,64)
            assert u>1020 and self.get(0x88,2)==0
            self.stop_phase=t
            self.counter=min(u%510,510-u%510)
            assert 0<self.counter<255
        if a==0x81 and v==9:
            self.cold1=t
            c=self.counter+self.ticks(self.stop_phase,t,64)
            self.t1epoch=t-c
            self.trace["ctc"]=(t,c)
        if a==0x88:
            assert t-self.t1epoch>=0
            top=self.mem[0x89]*256+v
            assert t-self.t1epoch<top
            self.t=self.t1epoch+top+1
        if a==0x6f and v and "enable" not in self.trace:
            assert v==2 and self.get(0x88,2)==65500
            self.trace["enable"]=t
        if a==0x91 and v==4:
            assert not self.get(0x94,2) and not self.get(0x98,2)
            self.epochs[3]=t
            self.t3=NormalTimer(16,256,(self.phase+t)%256,ocr=(0,0,0))
            self.first_wrap=t+self.t3.next_flag(1)
            self.stop=self.first_wrap+400000
            self.trace["lease"]=(t,(self.phase+t)%256,self.t0.counter_at(t-self.zero))
        if a==0x121 and v==4:
            assert not self.get(0x124,2) and self.get(0x128,2)==12500
            self.epochs[5]=t
            self.t5=NormalTimer(16,256,(self.phase+t)%256,ocr=(12500,0,0))
        if a==0x128 and self.t5 is not None:
            self.t5.write_ocr(0,self.mem[0x129]*256+v,t-self.epochs[5])
            self.loaded+=1
        if a==0x38 and self.t3 is not None:
            if v&2:
                assert not self.mem[0x71]&2
            self.t3.clear(v,t-self.epochs[3],"W1C")
            return
        if a==0x7a and not self.adc:
            if not v&64:
                assert v==0x97
                self.aden=t
                self.mem[a]=0x87
            elif not self.dummy:
                assert v==0xd7 and self.mem[0x7c]==64
                self.dummy=t+128-(t-self.aden)%128+25*128
                self.mem[a]=0xc7
                self.trace["dummy"]=(t,self.dummy)
            else:
                assert v==0xd7 and t>self.dummy and self.mem[0x7c]==0x45 and self.mem[0x7b]==8
                self.warm=t
                self.restarts.append(t)
                self.adc=WarmAdc((t-self.aden)%128,inputs={13:self.adc13,15:977,12:977},start_tie="edge-before-write")
            return
        if 0x78<=a<=0x7c and self.adc:
            if a==0x7a:
                self.restarts.append(t)
            self.adc.write(a,v,t-self.warm)
            return
        if a==0xc6:
            assert self.ready and self.mem[0xc0]&32
            self.tx_empty=max(t,self.tx_end if self.tx_end!=INF else 0)
            self.tx_end=self.tx_empty+640
            if self.tx_empty>t:
                self.mem[0xc0]&=~32
        super().write(a,v)

    def boundary(self,pc):
        t=self.cy
        if pc==0x28bfc:
            count=len(self.rows[22])
            index=((count-1)//32)%3
            addr=self.adc_names
            assert self.mem[addr["Ready"]+index]==1
            assert self.get(addr["Values"]+2*index,2)==(4*self.adc13 if index==0 else 3908)
            stamp=self.get(addr["PublishedAt"]+4*index,4)
            assert stamp==self.symget("(anonymous namespace)::elapsedMs",4)
            self.published.append((count,t,index,stamp))
        if self.irq and len(self.return_stack)==self.irq[-1][1]:
            n,_=self.irq.pop()
            self.rows[n][-1].append(t)
            assert self.flag(7)
        if self.tx_empty<=t:
            self.mem[0xc0]|=32
            self.tx_empty=INF
        if self.host and t>=self.host[0][0]:
            assert self.ready and self.mem[0xc1]&16
            self.received.append(self.host[0])
            self.fifo.append(self.host.pop(0))
            assert len(self.fifo)<=2
            self.mem[0xc0]|=128
        if self.skip:
            self.skip=self.img.code[pc][1] in ("reti","sei")
            return False
        op=self.img.code[pc][1]
        if op in ("reti","sei"):
            self.skip=True
        if pc==self.loop:
            self.started=True
            self.loops.append(t)
            if len(self.loops)==1:
                print("LOOP",t,self.trace,self.output,len(self.rows[22]),flush=True)
                # Byte completion times, 10 bits at nominal 250 kbaud.
                # Place the last command inside B4096, with TOV3 pending.
                target=self.rows[22][0][0]+4095*4096+128
                for start,command in ((t+640,b"M115"),(t+400000,b"M104 S160"),
                                      (t+3600000,b"M105"),(target,b"M104 S0")):
                    self.host.extend((start+i*640,v) for i,v in enumerate(command+b"\n"))
            if t>=self.stop:
                raise cold_boot.Done
        if not self.flag(7):
            return False
        if self.mem[0x6f]&2 and (self.sticky or t>=self.t):
            n=17
            due=self.trace["enable"] if self.sticky else self.t
            if not self.sticky:
                assert t+5<self.t+self.get(0x88,2)+1
                self.t1epoch=self.t
                self.t+=self.get(0x88,2)+1
            self.sticky=False
        elif self.mem[0x6e]&2 and t>=self.next_a:
            # Only the extrusion route enables COMPA. Keep it ahead of B.
            n=21
            due=self.next_a
            self.t0.clear(2,t+5-self.zero,"vector")
            assert self.t0.clears[-1]["firstPending"]+self.zero==due
            self.next_a=self.zero+self.t0.next_flag(2)
        elif t>=self.b and self.mem[0x6e]&4:
            n=22
            k=len(self.pre)
            countdown=self.symget("__vector_22::compensationCountdown")
            long_period=self.symget("__vector_22::longCompensationPeriod")
            assert long_period==(k%125>=62)
            assert countdown==(125 if long_period else 62)-k%125
            if countdown==1:
                self.comp_hits.append(k+1)
            self.pre.append((self.mem[0x4fb],self.mem[0x4cd],self.mem[0x4cc],self.mem[0x4f8],self.mem[0x71],self.mem[0x25]&16,self.get(0x4ce,2)))
            due=self.b
            self.b+=4096
            self.t0.clear(4,t+5-self.zero,"vector")
            assert self.t0.clears[-1]["firstPending"]+self.zero==due
        elif t>=self.o and self.mem[0x6e]&1:
            n=23
            due=self.o
            self.o+=16384
            self.t0.clear(1,t+5-self.zero,"vector")
            assert self.t0.clears[-1]["firstPending"]+self.zero==due
            assert t+5-due<16384
        elif self.fifo and self.mem[0xc1]&128:
            n=25
            due=self.fifo[0][0]
        elif self.mem[0xc1]&self.mem[0xc0]&32:
            n=26
            due=t
        else:
            return False
        assert not self.irq or self.irq[-1][0]==17 and n!=17
        self.skip=False
        self.irq.append((n,len(self.return_stack)))
        self.rows[n].append([due,t])
        self.setflag(7,False)
        self.pushreturn(pc)
        self.pc=n*4
        self.cy+=5
        return True

    def execute(self):
        try:
            self.run(0,35000000)
        except cold_boot.Done:
            pass

    def verify(self,pid):
        print("TRACE", self.cy, self.trace, self.epochs, "PID", pid)
        print("ROWS",{n:len(r) for n,r in self.rows.items()},self.rows[17][:2],self.rows[22][:2])
        print("RX",self.reads[-8:],"X4",self.x4,"X44",self.fan,"grants",self.grants)
        print("WRAP",self.first_wrap, self.t3.clears[-2:], self.rows[22][4092:4097])
        print("ADC",len(self.polls),len(self.restarts),len(self.adc.reads),
              self.polls[:4],self.restarts[:4],self.pre[:2],self.pre[4095:4097],
              self.published[:2],self.published[127:129])
        print("LEASE",self.t3.events[2],self.t5.events[2],self.mask[:2],self.mask[-2:])
        t=self.cy
        assert not self.irq and not self.host and not self.fifo
        self.t3.advance(t-self.epochs[3])
        self.t5.advance(t-self.epochs[5])
        self.t0.advance(t-self.zero)
        assert not self.t0.coalesced[1]
        first=256-(self.epochs[3]+self.phase)%256
        assert self.t3.events[2]==([first] if pid else [first,first+16777216])
        assert len(self.grants)==10*pid and self.loaded==10
        assert (b"TargetExtr0:160" in self.output)==bool(pid)
        assert (b"Error:PID tune required" in self.output)==(not pid)
        assert self.output.endswith(b"TargetExtr0:0\r\n")
        assert self.symget("UsbSerial::lossFlags_")==0
        assert self.symget("UsbSerial::blockingTxFailed_")==0
        assert self.tx_end<=self.cy
        assert self.received==[(e,v) for e,_,v in self.reads]
        assert bytes(v for _,v in self.received)==b"M115\nM104 S160\nM105\nM104 S0\n"
        assert self.x4==[(12443258,True),(self.x4[-1][0],False)] if pid else not self.x4
        assert [x for t,x in self.fan]==[True,False]
        assert self.zero==36236 and not self.programs and self.ee_reads==2845
        assert self.epochs[3]==(10331524 if pid else 10330846)
        assert self.trace["w1c"]==self.epochs[3]+16
        q=self.rows[22][0][0]-self.epochs[3]+self.trace["lease"][1]
        assert q==(14528 if pid else 15296)
        assert self.loops[0]==(10945172 if pid else 10942595)
        assert self.trace["ctc"]==(self.epochs[3]+31,215 if pid else 204)
        assert self.trace["enable"]==self.epochs[3]+42
        assert self.rows[17][0][1]==self.trace["enable"]
        flag,entry,update,exit_=self.rows[22][4095]
        start,read,_=self.reads[-8]
        clear,=[f["cycle"]+self.epochs[3] for f in self.t3.clears if f["bit"]==1]
        assert flag-self.first_wrap==q-4096
        assert flag<=entry<update<start<clear<exit_<read
        assert self.pre[4095][3:6]==(254*pid,2*pid,16*pid)
        assert self.published[127][0]==4096 and self.published[127][2]==1
        assert self.comp_hits[0]==62 and 4096 not in self.comp_hits
        print("PHASE",q,"B4096",flag,entry,update,start,clear,exit_,read,"ADC",self.published[127])
        assert not self.t5.events[2]
        assert not self.mem[0x25]&16 and self.mem[0x71]==0
        assert self.output.count(b"ok 0\r\n")==4
        m=len(self.rows[22])
        assert len(self.adc.reads)==len(self.restarts)-1==m and len(self.polls)==2*m
        assert not self.adc.lost_locked and not self.adc.locked
        assert [x[0] for x in self.published]==list(range(32,m+1,32))
        for j,r in enumerate(self.adc.reads):
            assert (r['channel'],r['value'])==((13,15,12)[j//32%3],977)
            assert self.pre[j][:3]==(j*2%256,j%32,j//32%3)
            assert self.pre[j][-1]==(j%32)*977
            assert self.restarts[j]+1792<self.polls[2*j]<r['lowCycle']+self.warm<r['highCycle']+self.warm<self.polls[2*j+1]<self.restarts[j+1]
        print("min ADC",min(self.polls[2*j]-self.restarts[j] for j in range(m)),self.warm)
        print("final RX",max(t-e for e,t,_ in self.reads))

def phase_bounds(zero=36236,lease=10330846):
    # For every possible shared phase at application entry, fix the
    # index of the first useful B flag from the observed PWM-zero run.
    # This arithmetic concerns timers only. No indirect claim that
    # early firmware calls keep a particular fixed latency.
    bounds, points, hot, band = [], set(), set(), set()
    for p in range(256):
        f = ((zero+p)//64 + 65 + 629*256)*64 - p
        lo = f - 16384 - 16 + 1
        hi = 256*((f+p-1792+255)//256) - 1 - p
        assert lo < lease-1024 and lease+1024 < hi
        assert f > hi+781
        assert f-16384 < lo+16
        q = lambda t: f+p-256*((t+p)//256)
        assert q(hi)>1792 and q(hi+1)<=1792
        bounds.append((lo-lease, hi-lease))
        points.add(q(lease))
        hot.add(q(lease+678))
        band.update(range(q(lease+1024),q(lease-1024)+1,256))
    assert (max(t[0] for t in bounds),min(t[1] for t in bounds))==(-1313,13230)
    assert points==set(range(15040,15297,64))
    assert hot==set(range(14400,14657,64))
    assert band==set(range(14016,16321,64))
    # Conditional projection, assuming no missed service or conversion.
    assert [m for m in range(1,126) if (4096*m)%125 in (62,0)]==[97,125]
    print("PID_BAND q",sorted(hot))
    print("COLD_BAND q",sorted(points),"q with +/-1024",min(band),max(band),
          "q>1792 if delta in [-1313,13230]")

def synthetic(bank, source, *, with_bed_pid=False):
    import ctypes as c
    import subprocess
    import tempfile
    assert hashlib.sha256(bank).hexdigest()=="8d7d8cf5bebd46ff42cb7b53540cb8d19446f56ce4816aaa9ed702a9c0ff1a2a"
    assert subprocess.check_output(["git","-C",source,"rev-parse","HEAD"]).strip()==b"357988099d0d52480b8ea785bb44b8549069eb46"
    assert not subprocess.check_output(["git","--no-optional-locks","-C",source,"status","--porcelain","--","Repetier"])
    state=(c.c_uint8*4096).from_buffer_copy(bank)
    with tempfile.TemporaryDirectory() as work:
        lib=Path(work)/"test.so"
        subprocess.run(["g++","-std=c++11","-O2","-Wall","-Wextra","-Werror","-fPIC","-shared",
                        "-DNUM_EXTRUDER=1","-I",source/"Repetier",Path(__file__).with_name("joint_bank.cpp"),"-o",lib],check=True)
        model=c.CDLL(str(lib))
        f=model.syntheticPrint if with_bed_pid else model.synthetic
        f.argtypes=[c.POINTER(c.c_uint8)]
        f.restype=None
        f(state)
    result=bytes(state)
    recovery_panel.integrity(result,recovery_panel.BED,2)
    return result

def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    shifted=sys.argv[-1]=="--shifted"
    source,archive,loader,objdump=map(Path,sys.argv[1:-1] if shifted else sys.argv[1:])
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=="12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
    assert hashlib.sha256(Path(sys.modules["avr_peripherals"].__file__).read_bytes()).hexdigest()=="1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636"
    phase_bounds()
    img=s.candidate_image(archive)
    s.attach(img,loader,objdump)
    boot=s.timeout(img)
    boot.candidate=True
    saved,*_=recovery_panel.first_boot(boot)
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing
    global replay_boot
    replay_boot=boot
    samples=[(0,saved,False),(1,synthetic(saved,source),shifted)]
    with ProcessPoolExecutor(max_workers=2,mp_context=multiprocessing.get_context("fork")) as pool:
        list(pool.map(replay,samples))
    print("JOINT_BOOT_OK RF2000-X44 releaseProof=False")

def replay(sample):
    pid,bank,shifted=sample
    if shifted:
        from joint_rx import Shifted
        test=Shifted(replay_boot,bank,0,True)
    else:
        test=Trial(replay_boot,bank,0,True)
    test.execute()
    test.verify(pid)
    if shifted:
        test.sweep()

if __name__=="__main__":
    main()
