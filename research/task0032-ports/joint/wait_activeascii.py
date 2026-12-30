"""X44 #2995. Check every nonempty slice of each ASCII line and the N14 handoff."""
from functools import cache, partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeparse as p

d,gap,tx = p.d,p.gap,p.d.tx
HEAD,READERS = 0x36304,{0x3633c,0x36346,0x363e8,0x36408}
EXPECTED = ((4,8,28),(1026,6,104),(2,6,105),(292,8,1),
            (268,8,1),(2,6,400),(2,6,114),(3,6,110))


X_BITS = 0x41166667  # Linked AVR strtod("9.4"), one ULP above nearest.


def fields(n):
    flags,addr,value = EXPECTED[n]
    data = {0:struct.pack('<HH',flags,0),addr:struct.pack('<H',value)}
    if n==1:
        data[30] = struct.pack('<i',210)
    if n in (3,4):
        data[18 if n==3 else 10] = struct.pack('<f',.2) if n==3 else struct.pack('<I',X_BITS)
        data[26] = struct.pack('<f',300 if n==3 else 5880)
    if n==7:
        data[4] = struct.pack('<H',14)
    return data


def chunks(data):
    if not data.endswith(b'\n') or b'\n' in data[:-1] or not 1<len(data)<=14:
        raise ValueError('Expected one short LF-terminated line')
    return [(i,j) for i in range(len(data)) for j in range(i+1,len(data)+1)]


def cut(g,c):
    # Local main graph: calls return normally, edges lead to the
    # continuation. Check every branch up to the first readFromSerial.
    assert {q:c[q] for q in READERS}==dict.fromkeys(READERS,gap.PUMP)
    seen,ends,stack = set(),set(),set()
    def visit(pc):
        if pc in stack:
            raise ValueError('Outer cycle without input service')
        if pc in seen:
            return
        seen.add(pc)
        if pc in READERS:
            ends.add(pc)
            return
        assert g[pc]
        stack.add(pc)
        for q in g[pc]:
            visit(q)
        stack.remove(pc)
    visit(HEAD)
    assert ends==READERS
    assert c[0x364c2]==0x341e8 and g[0x364c2]=={0x364c6} and c[0x364c6]==0xf3c4
    return len(seen)


def prepare(img,line,i,slot,count):
    cpu = d.start(img)
    cpu.put(p.JOB,slot)
    cpu.put(p.Q+90,(slot-count)&1)
    cpu.put(p.SLOT,slot)
    cpu.put(p.COUNT,count)
    cpu.put(p.F,i)
    cpu.mem[p.F+5:p.F+5+i] = line[:i]
    # Exercise stale bytes of the free command object and both ring wraps.
    cpu.mem[p.Q+slot*45:p.Q+(slot+1)*45] = bytes([0xa5 if count else 0x5a])*45
    cpu.put(tx.HEAD,62)
    cpu.put(tx.TAIL,62)
    assert cpu.get(p.WAIT)==255 and not cpu.get(p.F+1,4)
    return cpu


def pump(cpu,cycles,tail,data):
    cpu.put(gap.RX_TAIL,tail)
    for k,b in enumerate(data):
        cpu.put(gap.RX+((tail+k)&255),b)
    cpu.put(gap.RX_HEAD,(tail+len(data))&255)
    cpu.events = []
    pos = cpu.get(tx.HEAD)
    cpu.call(gap.PUMP,cycles)
    return bytes(cpu.get(tx.RING+((pos+i)&63)) for i in range((cpu.get(tx.HEAD)-pos)&63))


def step(img,cycles,n,line,i,j,slot,count,extra=b''):
    last = j==len(line)
    assert last or not extra
    cpu = prepare(img,line,i,slot,count)
    base = 255 if slot else 56
    before = bytes(cpu.mem[p.Q:p.Q+90])
    out = pump(cpu,cycles,base,line[i:j]+extra)
    pcs = [u for u,t,f in cpu.trace]
    assert not {d.REQUEST,*d.WRITES}&set(pcs)
    assert [v for a,v,u,t in cpu.events if a==gap.RX_TAIL]==[(base+k+1)&255 for k in range(j-i)]
    assert cpu.get(gap.RX_TAIL)==(base+j-i)&255
    assert cpu.get(gap.RX_HEAD)==(base+j-i+len(extra))&255
    assert not any(cpu.get(k) for k in (p.F+1,p.F+2,p.F+3,p.F+4,d.ACK,d.PHASE,
                                        p.MODE,p.ADMIT,0x523,p.loss.LOSS,p.WAIT+1))
    assert cpu.get(p.WAIT)==255
    reset = last and n==7
    add = int(last and not reset)
    assert cpu.get(p.S,4)==cpu.get(p.S+4,4)==(14 if reset else 0)
    assert (cpu.get(p.SLOT),cpu.get(p.COUNT))==(slot^add,count+add)
    assert pcs.count(d.STAGE)==add
    assert out==(b'ok\r\n' if reset else gap.reply(0) if last else b'')
    keep = (1-slot)*45
    assert bytes(cpu.mem[p.Q+keep:p.Q+keep+45])==before[keep:keep+45]
    assert cpu.get(p.F)==(0 if last else j)
    if last:
        for off,want in fields(n).items():
            a = p.Q+slot*45+off
            assert bytes(cpu.mem[a:a+len(want)])==want,(n,off,want,cpu.mem[a:a+len(want)])
    else:
        assert cpu.mem[p.F+5:p.F+5+j]==line[:j]
        assert bytes(cpu.mem[p.Q:p.Q+90])==before
    return cpu


class Prefix(p.Byte):
    """Reuse the V2 dependency guards before the terminating LF only."""
    def check(self,line,i):
        assert 0<=i<len(line)-1
        self.steps = self.stages = 0
        self.flags,self.sreg = {7},128
        self.saved,self.written = {},set()
        self.sp = p.BASE
        self.r = p.Registers(self,line[i])
        self.put(p.F,i)
        self.put(p.WAIT,255)
        self.inputs = {p.F,p.F+3,p.WAIT}
        if i:
            self.mem[p.F+5:p.F+5+i] = line[:i]
            self.inputs.update({p.F+1,p.F+2,*range(p.F+5,p.F+5+i)})
        self.outputs = {p.F,p.F+5+i,p.F+1,p.F+2}
        try:
            self.run(p.BYTE)
        except p.Stop:
            pass
        regs = bytes(self.r)
        assert not self.saved and self.sp==p.BASE and not self.return_stack and self.flag(7)
        assert self.pc==p.MORE and not self.stages and 16 not in self.r.fixed
        assert int.from_bytes(regs[28:30],'little')==p.BASE and not {28,29}&self.r.fixed
        assert not any(regs[k] for k in (1,14,15))
        assert not self.get(p.F+1,4) and self.get(p.F)==i+1
        assert self.mem[p.F+5:p.F+6+i]==line[:i+1]


def clocks(lengths,late):
    if list(lengths)!=[4,10,5,13,14,5,5,12] or type(late) is not int or late<0:
        raise ValueError('Wrong ASCII batches or lag')
    ticks = [10000+(k-1)*640+late for k in (lengths[0],sum(lengths[1:]))]
    return dict(ticks=ticks,ms=list(map(p.age.millis,ticks)))


def empty(img,cycles,line,i):
    for ms in (200,201):
        cpu = prepare(img,line,i,0,0)
        cpu.put(d.NOW,ms,4)
        assert not pump(cpu,cycles,255,b'')
        assert (d.REQUEST in {pc for pc,t,f in cpu.trace})==(ms==201)
        assert (cpu.get(p.F),cpu.get(d.PHASE))==((i,0) if ms==200 else (0,4))


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    with patch.object(d.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = d.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    @cache
    def cycles(p,q):
        return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
    img = d.tx.w.cold_boot.linked.Image(archive,d.tx.w.image.BOARD)
    nodes = cut(g,c)
    pre,packets = p.loss.profile()
    lines = pre.splitlines(keepends=True)
    lengths = list(map(len,lines))
    assert lengths==[4,10,5,13,14,5,5,12]
    extra = b''.join(packets[:5])
    times = clocks(lengths,47523)
    assert times['ms']==[6,8]
    samples = 0
    for n,line in enumerate(lines):
        for i in range(len(line)-1):
            Prefix(img).check(line,i)
            empty(img,cycles,line,i+1)
        for i,j in chunks(line):
            for slot in (0,1):
                for count in (0,1):
                    step(img,cycles,n,line,i,j,slot,count)
                    samples += 1
    assert samples==1536
    for i in range(len(lines[-1])):
        for slot in (0,1):
            cpu = step(img,cycles,7,lines[-1],i,12,slot,0,extra)
            for k in range(5):
                if cpu.get(p.COUNT)==2:
                    d.consume(cpu,cycles)
                tail = cpu.get(gap.RX_TAIL)
                cpu.call(gap.PUMP,cycles)
                assert (cpu.get(gap.RX_TAIL)-tail)&255==22
                assert cpu.get(p.S,4)==cpu.get(p.S+4,4)==15+k
                assert not cpu.get(d.ACK) and not cpu.get(d.PHASE)
            assert cpu.get(gap.RX_HEAD)==cpu.get(gap.RX_TAIL)
    for i in range(12):
        cpu = prepare(img,lines[-1],i,1,2)
        assert not pump(cpu,cycles,255,lines[-1][i:])
        assert cpu.get(p.COUNT)==2 and cpu.get(p.F)==i and cpu.get(gap.RX_TAIL)==255
        d.consume(cpu,cycles)
        cpu.call(gap.PUMP,cycles)
        assert cpu.get(p.S,4)==cpu.get(p.S+4,4)==14 and cpu.get(p.COUNT)==1
        assert cpu.get(gap.RX_HEAD)==cpu.get(gap.RX_TAIL) and not cpu.get(d.ACK)
    return dict(archive=d.fault.m.ARCHIVE,lengths=lengths,samples=samples,outer=nodes,queued=len(extra),
                pending=len(lines[-1]),times=times,nonfinal=sum(lengths)-len(lines),x=hex(X_BITS),
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
