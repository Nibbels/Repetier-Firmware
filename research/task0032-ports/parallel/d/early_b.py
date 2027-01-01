"""X44 #3000 / #1436, linked warm interval with a single early COMPB.

This is a prepared slice. The two clocks, Z, host and temperature inputs
are explicit. A preceding print establishing their conjunction is absent.
"""
from functools import lru_cache
import json
from pathlib import Path
import runpy
import struct
import sys

from parallel.d import early_b_window as timing, first_e, first_e_arm
from joint import wait_ack as ack, solo_host_frames

base = ack.g.base
CPU = base.cold_boot.linked.CPU
CALL, RETURN = 0x9ed4, 0x9ed8
H, WIRE, N = 13265, 1546, 33627
B = H + 641
T0, T3 = 36236, 10331524
ORIGIN = (T0//64 + 65 + 629*256)*64 + (N+3)*4096 - B


def bflag(i):
    """1-based service number since Timer0 was enabled."""
    return ORIGIN + B + (i-N-4)*4096


def millis(t):
    return divmod((t//64 - T0//64)//256 * 128, 125)


def stamp(t):
    return (t//256 - T3//256) % 65536


def wire():
    limit, packets = solo_host_frames.make('buffer')
    frames = packets[58-15:63-15]
    assert limit == len(frames) == 5
    assert [len(frame) for frame in frames] == [7,19,19,19,19]
    assert frames[0].hex() == '83003a006927a9'
    return b''.join(frames)


class Stop(Exception):
    pass


class Trial(ack.Controller):
    active = False

    def prepare(self, dev, stream, defer, order, gap):
        # Linked updateTempControlVars initializes both controllers.
        self.setup('steady')
        self.active = True
        self.defer = defer
        self.cy = 0
        self.setflag(7, True)
        self.setpair(28, 0)
        self.pushreturn(base.RETURN)
        self.stack, self.trace, self.services, self.tops = [], [], [], []
        self.uart(0,0)
        self.match = H % 3001
        self.cost, rx, timer, adc = dev
        self.rx = rx([(t-608,t,b) for i,b in enumerate(stream)
                      for t in (WIRE+(i+1)*640+(gap if i>=21 else 0),)],
                     peripheral_first=order)
        assert self.get(0x626,2) == self.get(0x629) == 0
        # GPIO, unblocked motor, Z limits and pending correction.
        for a,v in ((0x21,0x54),(0x22,0x44),(0x107,1),(0x108,1),(0x30,8),
                    (0x10a,2),(0x10b,0),(0x6e,5),(0x47,158),(0x48,0),(0x6f,2),
                    (0x672,12),(0x673,12),(0x78b,1),(0x487,1),(0x488,1),(0x20d,142)):
            self.put(a,v)
        for pin in (0x23,0x100,0x103,0x109,0x32):
            self.put(pin,255)
        for pin,mask in ((0x25,16),(0x2e,4)):
            self.put(pin,mask)
            self.put(pin-1,mask)
        for a,v in ((0x88,3000),(0x484,320),(0x482,1664)):
            self.put(a,v,2)
        for a,v in ((0x45e,716),(0x462,717),(0x47e,256000),
                    (0x46a,-2),(0x46e,-1),(0x208,2507)):
            self.put(a,v,4)
        assert not self.get(0x168f)
        self.put(0xa35+4,0)
        self.put(0xa35+5,36,4)
        self.put(0xa35+13,-1)
        self.put(0xa35+15,1)
        assert self.get(0xa35,4) == self.get(0xa35+9,4) == 0

        # Project the O, B and /256 clocks. The T5 offset is an input.
        ms,rem = millis(ORIGIN)
        self.put(0x4a9,ms,4)
        self.put(0x4a8,rem)
        self.timer = timer(8,64,ORIGIN%64,(ORIGIN//64-T0//64)%256,(158,0))
        assert self.timer.due(4) == bflag(N+1)-ORIGIN == 1618
        assert N == 391*86+1 and N%96 == 27 and N%125 == 2
        for a,v in ((0x4fb,N*2),(0x4f7,N),(0x4f4,N%39),(0x200,62-N%125),
                    (0x4fe,0),(0x4d1,1),(0x4d0,1),(0x4d7,1),(0x4cd,N%96)):
            self.put(a,v)
        self.put(0x4f5,N%391,2)
        self.put(0x4ce,N%96*107,2)
        self.put(0x4f1,stamp(bflag(33600)+214),2)
        self.adc = adc(5,inputs={13:107,15:977,12:977})
        assert ORIGIN-bflag(N) > 192+14*128
        self.adc.start, self.adc.control = None, 0x97
        self.adc.result, self.adc.result_channel = 107, 13
        for i,raw in enumerate((428,3908,3908)):
            f = 33600-64+32*i
            self.put(0x880+2*i,raw,2)
            self.put(0x871+4*i,millis(bflag(f))[0],4)
            self.put(0x87d+i,1)
            self.put(0x886+2*i,stamp(bflag(f-32)+212),2)
            self.put(0x88c+i,3)
        # Separate active /256 epochs and ample remaining deadlines.
        c = stamp(ORIGIN)
        for a,v in ((0x98,c+6280),(0x9a,c+6330),(0x128,c-44+6340)):
            self.put(a,v,2)
        for i,(a,temp,setpoint,duty) in enumerate(((0x2be,190,210,250),
                                                   (0x358,22.95833396911621,60,255))):
            self.put(0x7ec+i,duty)
            self.put(0x4f8+i,duty & 254)
            self.put(a+4,(428,3908)[i],2)
            self.put(a+14,ms-99+i,4)
            self.put(a+54,2)
            self.put(0x890+i*5,millis(bflag(33216-64+32*i))[0],4)
            self.put(0x894+i*5,2)
            self.put(a+55,ms-2000,4)
            self.mem[a+6:a+14] = struct.pack('<ff',temp,setpoint)
            for off in (46,59):
                self.mem[a+off:a+off+4] = struct.pack('<f',temp)

    def read(self,a):
        if not self.active:
            return super().read(a)
        if a == 0x84:
            self.put(a,(self.cy-H)%3001,2)
        if a in (0x94,0x124):
            self.put(a,stamp(ORIGIN+self.cy)-(44 if a==0x124 else 0),2)
        if a in (0x35,0x46,0x47,0x48):
            self.timer.advance(self.cy)
            self.put(0x35,self.timer.flags)
            self.put(0x46,self.timer.counter)
            assert self.timer.ocr == [self.get(0x47),self.get(0x48)]
        if 0x78 <= a <= 0x7c:
            return self.adc.read(a,self.cy,self.cy+1)
        if a == 0xc0:
            self.rx.assert_stable_status_head(self.cy,self.cy+1)
            return self.rx.status(self.cy)
        if a == 0xc6:
            return self.rx.begin_read(self.cy,self.cy+1)
        return CPU.read(self,a)

    def write(self,a,v):
        if not self.active:
            return super().write(a,v)
        assert a not in (0x44,0x45,0x46,0x47,0x6e,0x80,0x81,0x84,0x85,0xc6,0xc1)
        if 0x78 <= a <= 0x7c:
            self.adc.write(a,v,self.cy)
        if a == 0x48:
            assert v == (self.get(a)+64)%256
            self.timer.write_ocr(1,v,self.cy)
        if a in (0x36,0x38,0x3a):
            v = self.get(a) & ~v
        CPU.write(self,a,v)
        if a == 0x88:
            top = self.get(a,2)
            assert (self.cy-H)%3001 < top and top in (3000,61000)
            self.tops.append(top)
        if a in (0x98,0x9a,0x128):
            now = stamp(ORIGIN+self.cy)-(44 if a==0x128 else 0)
            assert 12490 < self.get(a,2)-now <= 12500

    def choose(self):
        if self.get(0x36) & self.get(0x6f) & 2:
            self.put(0x36,0)
            return 17
        flags = self.timer.flags & self.get(0x6e)
        for bit,n in ((2,21),(4,22),(1,23)):
            if flags & bit:
                self.timer.clear(bit,self.cy+5,'vector')
                return n
        if self.rx.pending and self.get(0xc1)&128:
            return 25

    def boundary(self,pc):
        if not self.active:
            return super().boundary(pc)
        t = self.cy
        assert t < 34000 and 0 < stamp(ORIGIN+t)-44 < 65535
        self.timer.advance(t)
        self.rx.advance(t)
        if t >= self.match:
            assert self.get(0x88,2)==3000 and not self.get(0x36)&2
            self.put(0x36,2)
            self.match += 3001
        if self.trace:
            p,u = self.trace[-1]
            _,op,args,_ = self.img.code[p]
            if t==u and p==pc and p in (68,84,88,92,100):
                return False
            assert t-u == self.cost(p,pc)
            if op == 'reti':
                n,s,resume,saved = self.stack.pop()
                assert pc==resume and saved==self.context()
                self.services.append((n,s,t-s,pc))
            if pc == RETURN:
                assert op == 'ret' and not self.stack
                raise Stop
            restoring = op=='out' and int(args[0],0)==0x3f
            if self.flag(7) and op not in ('sei','reti') and not (self.defer and restoring):
                n = self.choose()
                if n:
                    self.stack.append((n,t,pc,self.context()))
                    self.setflag(7,False)
                    self.pushreturn(pc)
                    self.cy += 5
                    self.pc = 4*n
                    self.trace.append((self.pc,self.cy))
                    return True
        self.trace.append((pc,t))

    def measure(self, dev, stream, defer, order, gap):
        self.prepare(dev,stream,defer,order,gap)
        try:
            self.run(CALL)
        except Stop:
            pass
        assert self.pc == RETURN
        return self.report(stream,defer,order,gap)

    def report(self,stream,defer,order,gap):
        # No foreground parsing in this interval. Verify every completed
        # service through return, including the later ADC publication.
        t1 = [row for row in self.services if row[0]==17]
        assert self.tops == [61000,3000]*len(t1)
        assert [row[1:3] for row in t1[:5]] == [
            (1262,1377),(4262,1033),(7263,1115),(10264,1115),(H,1033)]
        assert t1[4][3] == 0xe438 and (0xec26,H+440) in self.trace
        assert (0xe438,H+1033) in self.trace
        assert not self.edges and self.get(0x46e,4,True)==-1 and self.get(0x20d)==142
        assert self.get(0x45e,4)==716 and not self.get(0x168f)
        assert self.timer.events[4] == list(range(1618,self.cy+1,4096))
        assert self.timer.events[1] == [1554,17938]
        assert not self.timer.coalesced[1] and not self.timer.coalesced[4]
        assert [r['channel'] for r in self.adc.reads] == [13]*5+[15]*3
        assert not self.adc.lost_locked and not self.adc.start_ties
        assert self.get(0x71)==6 and self.get(0x7ec,2)==0xfffa
        assert not any(self.get(a) for a in (0x4fe,0x809,0x4d0))
        assert self.get(0x98,2) < self.get(0x9a,2) <= self.get(0x128,2)+44
        assert self.get(0x98,2) > stamp(ORIGIN)+12500

        selected = [(n,s-H,c) for n,s,c,_ in self.services if H<=s<=H+1750]
        grant = 379+2*defer
        assert selected == [(17,0,1033),(22,1033+grant,333),(25,1368+grant,82)]
        reads = self.rx.reads
        assert all(r['readComplete']-r['complete'] < 1280 for r in reads[:18])
        assert reads[17]['readComplete'] == 13099 < H and reads[18]['complete']==H+441
        elapsed = reads[18]['readComplete']-H-440
        assert elapsed == timing.window(593,grant,333)['read']
        loss = timing.fourth(elapsed,1,gap,order)
        assert self.rx.dropped == ([(H+1753+gap,20)] if loss else [])
        assert [r['id'] for r in reads if r['status']] == ([21] if loss else [])
        assert all(r['status']==(8 if loss and r['id']==21 else 0) for r in reads)
        assert self.get(0x629)==8*loss
        head = self.get(0x626,2)
        assert head == (20 if loss else len(reads))
        assert self.mem[0x526:0x526+head] == stream[:head]
        assert (self.cy,len(reads)) == ((30813,44) if loss else (32558,48))
        assert [r['id'] for r in reads] == [
            i for i in range(len(reads)+loss) if i!=20 or not loss]
        assert stream[20]==0 and stream[18]==24
        assert all(r['readComplete']-r['complete'] < 1280 for r in reads[19:])
        return dict(defer=defer, peripheralFirst=order, gap=gap, age=elapsed-1,
                    loss=loss, head=head, returned=self.cy, reads=len(reads),
                    maxOverflow=max(r['cycle']-r['firstPending']
                                    for r in self.timer.clears if r['bit']==1))


class Settled(Trial):
    """Same clocks and receiver, change only Z and let the prefix move."""
    def prepare(self,*args):
        super().prepare(*args)
        for a,v in ((0x46a,0),(0x46e,0),(0x45e,717),(0x208,2000000)):
            self.put(a,v,4)
        self.put(0x20d,15)

    def report(self,stream,defer,order,gap):
        assert gap==0 and not self.rx.dropped and not self.get(0x629)
        assert not self.edges and self.get(0x45e,4)==717
        assert self.get(0x626,2)==len(self.rx.reads)==35
        assert self.mem[0x526:0x526+35]==stream[:35]
        assert self.get(0x71)==6 and self.get(0x7ec,2)==0xfffa
        peak = max(r['readComplete']-r['complete'] for r in self.rx.reads)
        assert peak==354 and self.cy==24447
        assert next(t for p,t in self.trace if p==0xe438)==11379
        return dict(peak=peak,returned=self.cy,reads=len(self.rx.reads))


def peripherals(root):
    for name,pin in base.FILES.items():
        base.verify(root/name,pin)
    periph = root/'tools/task0032/avr_peripherals.py'
    base.verify(periph,'1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636')
    hardware = runpy.run_path(str(periph))
    tools = root/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        base.verify(tools/(name+'.py'),pin)
    sys.path.insert(0,str(tools))
    try:
        irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
        for name in set(first_e_arm.TOOLS)-{'irq-mask-cfg','pwm_sample_state'}:
            assert Path(sys.modules[name].__file__).resolve()==tools/(name+'.py')
    finally:
        del sys.path[0]
    edge = runpy.run_path(str(root/'tools/task0034/pwm_sample_state.py'))['edge_cycles']
    return irq,edge,ack.g.receiver(root),hardware['NormalTimer'],hardware['WarmAdc']


def check(root,*images):
    if not __debug__:
        raise ValueError('enable assertions')
    first_e.bind(images)
    irq,edge,*hardware = peripherals(Path(root).resolve())
    stream = wire()
    reference = base.cold_boot.linked.Image(images[0],first_e.BOARD)
    results = []
    for i,path in enumerate(images,2):
        img = ack.pair.read(path,i,reference)
        ins = {p:(n,op,','.join(args)+' ; '+c) for p,(n,op,args,c) in img.code.items()}
        img.code = ack.pair.Instructions(img,reference)
        @lru_cache(None)
        def cost(i,j):
            return edge(ins,irq['cost'],irq['target'],(i,),(j,))
        dev = (cost,*hardware)
        rows = [Trial(img).measure(dev,stream,d,o,gap)
                for d in (True,False) for o in (True,False)
                for gap in (0,26+2*d,27+2*d,28+2*d)]
        assert sum(row['loss'] for row in rows) == 10
        controls = [Settled(img).measure(dev,stream,d,o,0)
                    for d in (True,False) for o in (True,False)]
        assert controls == [controls[0]]*4
        results.append((rows,sorted(img.code.used),controls[0]))
    assert results[0] == results[1]
    assert ORIGIN+WIRE == 148082040
    assert H+441 == WIRE+19*640
    return dict(prepared=results[0][0],fetched=len(results[0][1]),settled=results[0][2],
                runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
