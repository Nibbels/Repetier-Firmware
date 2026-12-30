"""X44 #2995. Byte induction for the actual V2 stream, starting after N14.

Use the pinned linked interpreter. Reject any read of unprovided entry
state, including stale command fields, caller scratch registers and flags.
A transition ends at the loop decrement or the readFrame epilogue.
"""
from copy import copy
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activepartial as age

d,loss = age.d,age.loss
gap = d.gap
S,F,Q = gap.SERIAL,gap.FRAME,gap.QUEUE
WAIT,MODE,ADMIT,JOB,TERM = S+16,gap.MODE,0x4ea,0xa9d,0xaa2
SLOT,COUNT = Q+91,Q+92
BYTE,MORE,END = 0xf670,0xf692,0xf512
BASE = 0x2100
FRAME = set(range(F,F+5+22))
LINES = {*range(S,S+8),WAIT,WAIT+1}
ACK = {*range(d.ACK-4,d.ACK+1),*range(0x4df,0x4e3)}


def fields(packet):
    """The live GCode fields. Unused bytes in either slot may be arbitrary."""
    if len(packet)==22:
        parts = [(0,packet[:6]),(8,packet[6:12]),(22,packet[12:20])]
    elif len(packet) in (10,14):
        parts = [(0,packet[:8]),(30,packet[8:-2])]
    else:
        raise ValueError('Unexpected packet size')
    return {start+i:b for start,data in parts for i,b in enumerate(data)}


def keys(k):
    return range(k.start,k.stop) if isinstance(k,slice) else (k,)


class Registers(bytearray):
    """Fixed registers, relocatable Y, and single-use forwards inside millis."""
    def __init__(self,cpu,b):
        super().__init__(32)
        self.cpu = cpu
        self[22] = b
        self[28:30] = BASE.to_bytes(2,'little')
        self.fixed = {1,14,15,17,22}
        self.forward = {}

    def __getitem__(self,k):
        cpu = self.cpu
        for i in keys(k):
            if i in self.fixed:
                continue
            if i in self.forward:
                assert cpu.at==self.forward[i],(hex(cpu.at),i)
            else:
                assert i in (28,29) and cpu.op in ('push','adiw','sbiw','ldd','std'),(hex(cpu.at),i)
                if cpu.op=='push':
                    cpu.saved[cpu.sp] = i
        return super().__getitem__(k)

    def __setitem__(self,k,v):
        if hasattr(self,'fixed'):
            cpu = self.cpu
            for i in keys(k):
                self.forward.pop(i,None)
                if cpu.op=='pop' and cpu.sp in cpu.saved:
                    assert cpu.saved.pop(cpu.sp)==i
                    self.fixed.discard(i)
                elif cpu.relative:
                    assert i in (28,29) and i not in self.fixed
                elif cpu.at==0x8b54 or 0x8b58<=cpu.at<=0x8b64:
                    self.fixed.discard(i)
                    self.forward[i] = 0x8b68 if i==18 else 0x36e6c+4*(i-22)
                else:
                    self.fixed.add(i)
        super().__setitem__(k,v)


class Stop(Exception):
    pass


class Byte(gap.boot.boot_cpu()):
    def boundary(self,pc):
        if pc in (MORE,END):
            raise Stop
        assert (pc==BYTE)==(self.steps==0)
        assert pc not in (gap.STORE,gap.READ,gap.PUMP,d.REQUEST) and pc not in d.WRITES
        self.steps += 1
        self.at = pc
        _,self.op,args,_ = self.img.code[pc]
        assert self.op not in ('eijmp','eicall','elpm','reti')
        self.relative = self.op in ('adiw','sbiw') and args[0]=='r28'
        if self.op=='std':
            assert args[1] not in ('r28','r29')
        if pc==d.STAGE:
            self.stages += 1

    def flag(self,i):
        assert i in self.flags,(hex(self.at),i)
        return super().flag(i)

    def setflag(self,i,v):
        if self.relative:
            self.flags.discard(i)
        else:
            self.flags.add(i)
        super().setflag(i,v)

    def ptr(self,operand):
        addr = super().ptr(operand)
        if operand.startswith('Y') and 28 not in self.r.fixed:
            assert 29 not in self.r.fixed and BASE<addr<=BASE+71
        return addr

    def read(self,a):
        assert not 0x4df<=a<=0x4e2
        if a==0x5f:
            assert self.at==0x8b54
        else:
            assert a in self.inputs or a in self.written,(hex(self.at),hex(a))
            if a>=BASE:
                assert self.op=='ldd' and 28 not in self.r.fixed
        return super().read(a)

    def write(self,a,v):
        if a==0x5f:
            assert self.at==0x8b68
        elif a>BASE:
            assert a<=BASE+71 and self.op=='std' and 28 not in self.r.fixed
        else:
            assert a in self.outputs,(hex(self.at),hex(a))
        self.written.add(a)
        super().write(a,v)

    def pop(self):
        assert self.sp<BASE
        return super().pop()

    def step(self,line,data,i,slot=0,count=0,job=0):
        """One byte. No reliance on the contents of the preceding stack."""
        last = i+1==len(data)
        self.steps = self.stages = 0
        self.flags,self.sreg = {7},128
        self.saved,self.written = {},set()
        self.sp = BASE
        self.r = Registers(self,data[i])
        self.put(F,i)
        self.put(WAIT,255)
        self.inputs = {F,F+3,WAIT}
        if i:
            self.put(F+1,len(data) if i>=4 else 0)
            self.put(F+2,1)
            self.mem[F+5:F+5+i] = data[:i]
            self.inputs.update({F+1,F+2,*range(F+5,F+5+i)})
        self.outputs = {F,F+5+i}
        if i==0:
            self.outputs.update({F+1,F+2})
        if i==3:
            self.outputs.add(F+1)
        if last:
            dest = Q+45*slot
            command = {dest+j:b for j,b in fields(data).items()}
            self.inputs.update({*range(S,S+8),d.PHASE,d.ACK,0x523,loss.LOSS,
                                TERM,JOB,SLOT,COUNT,*range(d.NOW,d.NOW+4)})
            self.outputs.update({*LINES,*ACK,*command,SLOT,COUNT,MODE,ADMIT,F+4})
            self.put(S,line-1,4)
            self.put(S+4,line-1,4)
            self.put(SLOT,slot)
            self.put(COUNT,count)
            self.put(JOB,job)
            assert all(not self.get(a) for a in (d.PHASE,d.ACK,TERM,0x523,loss.LOSS))
        assert not self.get(F+3) and not self.get(F+4)
        try:
            self.run(BYTE)
        except Stop:
            pass
        regs = bytes(self.r)
        assert not self.saved and self.sp==BASE and not self.return_stack and self.flag(7)
        assert int.from_bytes(regs[28:30],'little')==BASE and not {28,29}&self.r.fixed
        assert self.pc==(END if last else MORE) and self.stages==int(last)
        assert self.mem[F+5:F+6+i]==data[:i+1] and F+5+i in self.written
        assert self.get(F)==(0 if last else i+1)
        assert self.get(F+1)==(len(data) if i>=3 else 0) and self.get(F+2)==1
        assert not self.get(F+3) and not self.get(F+4)
        if not last:
            assert self.written==self.outputs and not any(regs[j] for j in (1,14,15))
            assert 16 not in self.r.fixed
        else:
            admit = int(job<6)
            assert self.get(S,4)==self.get(S+4,4)==self.get(d.ACK-4,4)==line
            assert self.get(WAIT)==255 and self.get(WAIT+1)==self.get(d.ACK)==1
            assert self.get(MODE)==2*admit and not self.get(ADMIT)
            assert self.get(SLOT)==(slot^admit) and self.get(COUNT)==count+admit
            assert {*LINES,*ACK,*command,MODE,ADMIT}<=self.written
            assert all(self.get(a)==b for a,b in command.items())


def cases(img):
    pre,packets = loss.profile()
    assert pre.endswith(b'N14 M110*22\n') and packets==gap.PACKETS
    more = done = 0
    for n,data in enumerate(packets,15):
        for i in range(len(data)-1):
            Byte(img).step(n,data,i)
            more += 1
        for slot in (0,1):
            for count in (0,1):
                for job in range(14):
                    Byte(img).step(n,data,len(data)-1,slot,count,job)
                    done += 1
    assert (more,done)==(5407,14504)
    return dict(nonfinal=more,final=done,profileBytes=more+len(packets),packets=len(packets),
                splitBits=more,jobPhases=14)


def anchors(ins):
    op = partial(d.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0xf4cc,'in r28, 0x3d','in r29, 0x3e','subi r28, 0x47','sbc r29, r1',
        'in r0, 0x3f','cli ','out 0x3e, r29','out 0x3f, r0','out 0x3d, r28')
    row(0xf4f8,'lds r24, 0x16ec','cpi r24, 0x02','brcs .+66','ldi r24, 0x01',
        'ldi r25, 0x00','call 0xf40c','rjmp .+8')
    row(0xf552,'sts 0x0728, r1')
    row(0xf602,'sts 0x04cb, r1','lds r15, 0x0720','ldi r20, 0x03','cpse r15, r20','rjmp .+12')
    row(0xf61c,'mov r14, r1','ldi r16, 0x7f','eor r13, r13','inc r13','ldi r19, 0x1e',
        'mov r12, r19','lds r17, 0x0629','andi r17, 0x7f','breq .+2','rjmp .-288',
        'ldi r21, 0x03','cpse r15, r21','rjmp .+12')
    row(0xf662,'lds r24, 0x04ca','and r24, r24','breq .+6','subi r24, 0x01','sts 0x04ca, r24')
    row(MORE,'subi r16, 0x01','brne .-110','rjmp .-390')
    row(0xd6b4,'movw r24, r28','adiw r24, 0x01','call 0x33c1e')
    row(0xf76e,'ldi r24, 0x24','ldi r25, 0x07','call 0x33c1e')
    row(0xf3c4,'lds r24, 0x16ec','and r24, r24','breq .+24','lds r24, 0x16ea',
        'subi r24, 0xff','cpi r24, 0x02','breq .+16','sts 0x16ea, r24','lds r24, 0x16ec',
        'subi r24, 0x01','sts 0x16ec, r24','ret ','sts 0x16ea, r1','rjmp .-18')


def linked(img,code,ins,irq,g,r,c):
    graph = None,g,r,c
    anchors(ins)
    d.fault.reject_changes(anchors,ins,{0xf4d0:'r28, 0x46',0xf4fc:'r24, 0x03',0xf606:'r15, 0x0721',
        0xf61c:'r14, r0',0xf61e:'r16, 0x10',0xf62c:'r17, 0xff',0xf668:'.+4',0xf694:'.-108',
        0xd6b4:'r24, r26',0xf770:'r25, 0x08',0xf3de:'r24, 0x02'})
    age.anchors(ins)
    first = d.first(code,ins,graph)
    assert first['requestSites']==5 and not first['doubleStage']
    assert r[0x33c1e]=={0xd6b8,0xf772}
    d.chain(r,0xd6b4,0xd6b6,0xd6b8)
    d.chain(r,0xf65e,0xf662,0xf666,0xf668)
    assert r[BYTE]=={0xf668,0xf66c} and r[0xf628]=={0xf626,0xf694}
    assert g[0xf694]=={0xf628,0xf696} and g[0xf64e]=={0xf650,0xf652}
    assert r[0xf5a4]=={0xf598,0xf5a0}
    d.chain(r,0xf5a4,0xf5a6,0xf5a8,0xf5aa,0xf5ac,0xf5b0,0xf5b2)
    # Reuse the nonterminal, phase-zero exclusions in first(). Check
    # every direct writer including those in helpers and IRQs.
    outside = d.reach(graph,d.direct.HEAD,{gap.READ,0x103b6,0x103f4,0xff68,0x104aa})
    pre = d.reach(graph,gap.READ,{BYTE,0xf5b2})
    assert not {0x1068c,0x1069e,0x2a100,d.REQUEST,d.STAGE,gap.STORE}&outside
    assert {d.REQUEST,d.STAGE,gap.PUMP,0xf772}.isdisjoint(pre)
    assert {0xf65e,0xf552,0xf628}<=pre
    for gate in (0xf4f8,0xf552,0xf602,0xf61e,0xf628,0xf644,gap.STORE):
        assert BYTE not in d.reach(graph,gap.READ,{gate,0xf5b2})
    watched = FRAME|LINES|{MODE,ADMIT,SLOT,COUNT}
    op = partial(d.fault.dms.axes.op,ins)
    stores = {p for p in ins if op(p)[0]=='sts' and int(op(p)[1].split(',')[0],16) in watched}
    assert stores&outside=={0xf3e0} and stores&pre=={0xf552}
    vectors = d.marker.objects.irq
    irqStores = stores|d.marker.writes(op,ins,JOB)
    assert all(not (irqStores&set(vectors.audit(code,v)[1])) for v in vectors.VECTORS)
    assert all(not ((watched|{JOB})&targets) for targets in d.marker.objects.expected().values())
    # No further bytes after a successful frame.
    assert not {BYTE,gap.STORE,d.REQUEST,d.STAGE}&d.reach(graph,END,set())
    return controls(img,ins,irq,r)


def controls(img,ins,irq,r):
    from pwm_sample_state import edge_cycles
    @cache
    def cycles(p,q):
        return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
    a,b,c = gap.PACKETS[:3]
    def fresh():
        cpu = d.start(img)
        for frame in loss.profile()[0].splitlines(keepends=True):
            d.feed(cpu,cycles,frame)
            d.consume(cpu,cycles)
        assert cpu.get(S,4)==cpu.get(S+4,4)==14 and cpu.get(WAIT)==255
        assert all(not cpu.get(z) for z in (F,F+3,F+4,d.ACK,d.PHASE,ADMIT))
        return cpu
    # Damage a checksum, then skip the expected line with a valid checksum.
    sites = []
    for data,site in ((a[:-1]+bytes([a[-1]^1]),0x1033c),(b,0xfa3e)):
        cpu = fresh()
        d.feed(cpu,cycles,data)
        assert [p for p,t,f in cpu.trace if p in r[d.REQUEST]]==[site]
        assert (cpu.get(d.PHASE),cpu.get(d.PHASE+1),cpu.get(S,4),cpu.get(COUNT))==(4,1,14,0)
        sites.append(hex(site))
    cpu = fresh()
    cpu.put(gap.RX_HEAD,254)
    cpu.put(gap.RX_TAIL,254)
    assert not d.feed(cpu,cycles,a[:3]) and cpu.get(F)==3
    assert not d.feed(cpu,cycles,a[3:4]) and cpu.get(F)==4
    start = cpu.get(gap.RX_TAIL)
    for i,x in enumerate(a[4:]+b+c):
        cpu.put(gap.RX+start+i,x)
    cpu.put(gap.RX_HEAD,start+len(a[4:]+b+c))
    for line,count in ((15,1),(16,2),(16,2),(17,2)):
        if line==17:
            d.consume(cpu,cycles)
        cpu.call(gap.PUMP,cycles)
        assert cpu.get(S,4)==line and cpu.get(COUNT)==count
        assert cpu.get(gap.RX_TAIL)==start-4+(line-14)*22
        assert not cpu.get(F) and not cpu.get(d.PHASE)
    # New dependencies on a live RX head, old frame data or remaining
    # budget, and a bad checked-stream publication must all be rejected.
    changes = {BYTE:('r24','0x0626'),0xf704:('r25','0x0729'),
               0xf76c:('r20','r16'),0x102d8:('0x04DE','r1')}
    bad = copy(img)
    for pc,args in changes.items():
        width,opcode,_,comment = img.code[pc]
        bad.code = img.code|{pc:(width,opcode,args,comment)}
        try:
            Byte(bad).step(15,a,len(a)-1 if pc==0x102d8 else 0)
        except AssertionError:
            continue
        raise AssertionError(('accepted byte dependency',hex(pc)))
    return dict(bad=sites,fullQueue=True,mixedWrap=True,mutants=len(changes)+11)


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    build = d.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = d.tx.w.cold_boot.linked.Image(archive,d.tx.w.image.BOARD)
    with patch.object(d.fault,'check_graph',partial(linked,img,code)):
        tests = d.fault.prepare(archive,root)
    return dict(archive=d.fault.m.ARCHIVE,pair=['0xe802','0x27812'],controls=tests,**cases(img),
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_activeparse.py SOURCE ARDUINO_2995_ZIP')
    print('WAIT_ACTIVEPARSE',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
