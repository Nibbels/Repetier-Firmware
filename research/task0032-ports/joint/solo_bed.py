"""RF2000-X44 #2995, offline dual heater PWM and serial/motion replay."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_bed_bank as bank
from solo_endpoint_print import Print,solo_route

raw=solo_route.cold_boot.linked.CPU.write
PAUSES=(0,0,8_000_000,4_000_000,0)
BATCHES=(b'G28\n',b'M104 S210\nM140 S60\n',
         b'M105\nG1 Z0.2 F300\nG1 X12 E0.5 F2400\n',
         b'M114\nM400\nM114\n',b'M140 S0\nM104 S0\n')


class Bed(Print):
    def __init__(self,*args):
        super().__init__(*args)
        self.configure()

    def configure(self):
        self.batches=BATCHES
        self.next_disp=[1,3,6,9,11]
        self.x10=[]
        self.bedgrants=[]
        self.controllers=[]
        self.offers=[]
        self.temps=[]
        self.txs=[]
        self.expiry=1<<60

    def send(self):
        idle=PAUSES[self.idx]
        super().send()
        if idle:
            self.host=[(t+idle,b) for t,b in self.host]
            t,line=self.sender[-1]
            self.sender[-1]=(t+idle,line)

    def advance_t3(self):
        self.t3.advance(self.cy-self.epochs[3])
        assert not self.mem[0x71]&self.t3.flags&6

    def deadline(self,mask):
        assert mask in (0,2,4,6) and not self.t3.flags&mask
        self.expiry=min((self.t3.due(b)+self.epochs[3] for b in (2,4) if b&mask),default=1<<60)

    def write(self,a,v):
        if a in (0x25,0x2e):
            if a==0x2e:
                assert not v&32   # X39 stays low
                bit,enable,values,grants=4,4,self.x10,self.bedgrants
            else:
                bit,enable,values,grants=16,2,self.x4,self.grants
            if (self.mem[a]^v)&bit:
                assert self.started
                if v&bit:
                    self.advance_t3()
                    assert self.irq[-1][0]==22 and self.mem[a-1]&bit
                    assert self.mem[0x71]&enable and grants
                values.append((self.cy,bool(v&bit)))
            return raw(self,a,v)
        if self.t3 is not None:
            if a in (0x98,0x9a):
                self.advance_t3()
                i=(a-0x98)//2
                top=self.mem[a+1]*256+v
                assert top==(self.t3reads[-1][1]+12500)&65535
                self.t3.write_ocr(i,top,self.cy-self.epochs[3])
                (self.bedgrants if i else self.grants).append((self.cy,top))
                self.deadline(self.mem[0x71])
                return raw(self,a,v)
            if a==0x71:
                self.advance_t3()
                self.deadline(v)
                self.mask.append((self.cy,v))
                return raw(self,a,v)
            if a==0x38:
                assert not self.mem[0x71]&v&6
                self.t3.clear(v,self.cy-self.epochs[3],'W1C')
                return
        super().write(a,v)

    def boundary(self,pc):
        if self.cy>=self.expiry:
            raise AssertionError('Timer3 expiry outside this model')
        t=self.cy
        act=super().boundary(pc)
        if self.idx>=2:
            if act and self.pc==26*4:
                self.txs.append((t,pc,self.irq[0][0]))
            if not act and pc in (0x2b740,0xe3de,0xe438):
                count=(self.mem[0x66a]-self.mem[0x66b])%64
                if pc==0x2b740:
                    self.controllers.append((t,count))
                elif pc==0xe3de:
                    self.offers.append((t,count,self.r[24],self.r[22]))
                else:
                    self.temps.append((t,count,self.mem[0x71],self.mem[0x168f],self.mem[0x6e]))
        return act

    def check_power(self):
        super().check_power()
        assert self.x10 and self.bedgrants and not self.mem[0x2e]&4
        assert self.commands[2]<self.x10[0][0]<self.x10[-1][0] and not self.x10[-1][1]
        assert self.expiry==1<<60 and any(mask==6 for _,mask in self.mask)

    def record(self,ee):
        trace=super().record(ee)
        trace.update(mode='bed',x10=self.x10,bedGrants=self.bedgrants,
                     controllers=self.controllers,offers=self.offers,temperatures=self.temps,txSelections=self.txs)
        return trace


if __name__=='__main__':
    bank.launch(*(Path(a).resolve() for a in sys.argv[1:]),Bed)
