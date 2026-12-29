"""X44 #2995, linked heater grant interrupted by Timer1, TX and two RX.

Prepared register, SRAM, clock and wire state. Stop at the first RX gap.
"""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from itertools import product
from types import SimpleNamespace
import json
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_tx as tx, wait_window, wait_train

base = tx.w
BEGIN,CLI,GAP = 0xe3de,0xe438,0xe414
STATUS,ENABLE,UDR = tx.A,tx.B,tx.UDR
SAMPLES = {'current':(0x1f,1000,True),'previous':(0x7f,64536,True),
           'stale':(0x7f,60000,False)}
RX = (0x4e,0x32)
THREE = (*RX,0x33)
COSTS = ((321,368,334,381),(329,341,380,392))


def receiver(root):
    path = root/'tools/task0032'
    base.verify(path/'usart_rx.py','4eb88df4fe3226a78f9b1a6d5496667b11301493a38a959b5c99c96032cdfb8c')
    base.verify(path/'uart_fifo2.py','1ac4add4aaf11d1c48a2a988e99059d619fc7c00fc10ed5b13fc572a49730137')
    sys.path.insert(0,str(path))
    try:
        cls = runpy.run_path(str(path/'usart_rx.py'))['UsartRx']
        assert Path(sys.modules['uart_fifo2'].__file__).resolve()==(path/'uart_fifo2.py').resolve()
        return cls
    finally:
        del sys.path[0]


def stream(rx,offset):
    # Local epoch 640 at the final UDRE selection. No older RX pending.
    return rx([(t-608,t,b) for i,b in enumerate(THREE)
               for t in (640+offset+i*640,)])


def selection(path,due):
    assert path[-2:]==[(0xe436,39),(CLI,40)] and path[-3][0] in (0xe432,0xe434)
    assert next((step for step in path if step[1]>=due),None)==(CLI,due)


def clocks(timer,origin,end):
    # Fixed Timer0 state at function entry. COMPA stays disabled.
    dev = timer(8,64,0,213,(0,0))
    dev.advance(origin)
    overflow,compare = dev.due(1)-origin,dev.due(4)-origin
    assert compare==overflow+64 and overflow>max(1531,end)
    assert wait_window.g.f.chain.COMMON & (1<<(overflow-1))
    dev.advance(origin+end)
    assert not dev.flags
    return overflow,compare


def core(cls):
    class Grant(cls):
        incoming = RX
        deadlines = (7000,7000)
        entry_counter = 0
        due = 40

        def read(self,a):
            if a in (0x94,0x124):
                assert not self.in_timer
                self.put(a,2000+self.cy//256,2)
                if self.visited[-1][0]==0xe4d4:
                    assert a==0x94 and self.renew is None
                    self.renew = self.get(a,2)
            if a==STATUS:
                assert not self.in_timer and self.visited[-1][0]==0x29f7c
                t = 640+self.cy-self.origin
                self.rx.assert_stable_status_head(t,t+1)
                return self.rx.status(t,tx_status=self.get(STATUS))
            if a==UDR:
                assert not self.in_timer and self.visited[-1][0]==0x29f80
                assert len(self.reads)<len(self.incoming)
                i = len(self.reads)
                self.reads.append(self.cy+1-self.origin)
                t = 640+self.cy-self.origin
                b = self.rx.begin_read(t,t+1)
                assert b==self.incoming[i]
                return b
            return super().read(a)

        def write(self,a,v):
            if a==0x38:
                v = self.get(a)&~v
            super().write(a,v)

        def boundary(self,pc):
            if self.in_timer:
                return super().boundary(pc)
            if self.target==CLI:
                assert self.flag(7) and self.get(0x6f)==2 and self.get(0x88,2)==3000
                assert self.get(STATUS)==0 and self.get(ENABLE)==0xb8
                self.put(0x84,(3001-self.due+self.cy)%3001,2)
                if self.cy>=self.due:
                    self.put(0x36,2)
                assert bool(self.get(0x36)&2)==(pc==CLI)
            if pc==self.target:
                raise base.cold_boot.Done
            self.visited.append((pc,self.cy))

        def execute(self,end):
            self.visited,self.target = [],end
            try:
                self.run(self.pc)
            except base.cold_boot.Done:
                pass
            assert self.pc==end and self.visited
            return self.visited+[(end,self.cy)]

        def prepare(self,ch,mask,kind,duration):
            state,stamp,_ = SAMPLES[kind]
            self.setflag(7,True)
            self.renew = None
            self.uart(duration,63)
            self.put(0x6f,2)
            self.put(0x88,3000,2)
            self.put(0x36,0)
            self.put(0x46,213)
            self.put(0x48,0)
            self.put(0x6e,5)
            self.put(0x880+2*ch,2048,2)
            self.put(0x87d+ch,1)
            self.put(0x4bd,1)
            self.put(0x88f,1)
            self.put(0x7c3,1)
            self.put(0x4d6,1)
            self.put(0x128,9000,2)
            self.put(0x71,2*mask)
            self.put(0x4fe,mask)
            self.put(0x17d6,0xd39a6c51 if mask else 0,4)
            for i in range(2):
                self.put(0x7ec+i,(mask>>i&1)*91)
                self.put(0x98+2*i,self.deadlines[i],2)
            self.sp -= 3
            self.put(self.sp+1,ch)
            self.put(self.sp+2,stamp,2)
            self.setpair(20,self.sp+1)
            self.put(0x88c+ch,state)
            self.put(0x886+2*ch,stamp,2)
            self.r[22],self.r[24] = 144,ch
            self.pushreturn(base.RETURN)
            self.pc = BEGIN

        def receive(self):
            assert self.get(ENABLE)&128 and self.flag(7)
            saved = self.context()
            self.rx.advance(640+self.cy-self.origin)
            assert self.rx.pending and self.rx.pending_read is None
            pc,t = self.pc,self.cy
            self.setflag(7,False)
            self.pushreturn(pc)
            self.cy += 5
            self.pc = 4*25
            path = self.execute(pc)
            assert self.context()==saved and self.reads[-1]==t-self.origin+33
            assert path[1]==(0x29f64,t+8) and path[-2][0]==0x29faa
            assert self.cy-t<=82
            return path

        def grant(self,ch,mask,kind,own):
            fresh = SAMPLES[kind][-1]
            assert self.flag(7) and self.get(0x809)==0 and self.get(0xaa2)==0
            assert self.get(0x7ec+ch)==(144 if fresh else 91*(mask>>ch&1))
            assert self.get(0x7ec+1-ch)==91*(mask>>(1-ch)&1)
            assert self.get(0x71)==2*(mask|(int(fresh)<<ch))
            assert self.get(0x88c+ch)==SAMPLES[kind][0]&0xa5
            assert self.get(0x4fe)==mask|(int(fresh)<<ch)
            assert self.get(0x17d6,4)==(0xd39a6c51 if mask or fresh else 0)
            assert self.get(0x98+2*(1-ch),2)==self.deadlines[1-ch]
            if fresh:
                assert own==COSTS[ch][mask] and self.renew is not None
                assert self.get(0x98+2*ch,2)==self.renew+12500
            else:
                assert own<COSTS[ch][mask] and self.renew is None
                assert self.get(0x98+2*ch,2)==self.deadlines[ch]

        def publication(self,duration):
            assert self.get(tx.FLAGS)==(128 if duration==78 else 0)
            count = 0 if duration==78 else 2
            assert self.get(0x626)==count and self.get(0x627)==0
            assert tuple(self.mem[0x526:0x526+count])==RX[:count]
            return count

        def opening(self,name,duration,ch,mask,kind,rx,offset):
            assert duration in base.GAPS and ch in (0,1) and 0<=mask<=3
            self.prepare(ch,mask,kind,duration)
            paths = [self.execute(CLI)]
            selection(paths[0],self.due)
            assert self.get(0x84,2)==self.entry_counter==0 and self.get(0x36)==2
            self.put(0x36,0)
            before = bytes(self.mem)
            self.uart(duration,63)
            assert before==bytes(self.mem)
            start = self.cy
            row = self.run_case(name,duration,resume=True)
            self.origin = start+self.start_tx
            assert self.cy==self.origin+duration+row['old'] and row['top']==3000
            assert row['counter']==self.start_tx<=1817 and row['clock']+row['counter']<=4819
            assert row['pending']==(duration!=61)
            # UART status is only sampled by the later RX. Materialize
            # RXC then. No earlier UCSR0A or UDR0 read may observe it.
            assert 1<=offset<=duration
            self.rx = stream(rx,offset)
            self.rx.advance(640+duration)
            assert self.rx.pending and len(self.rx.fifo)==1
            self.reads = []
            at = self.cy
            paths.append(self.execute(GAP))
            own = self.cy-at
            self.grant(ch,mask,kind,own)
            return paths,row,own

        def replay(self,name,duration,ch,mask,kind,rx,offset=1):
            paths,row,own = self.opening(name,duration,ch,mask,kind,rx,offset)
            first = self.cy-self.origin
            assert first<1179 and first>=640+duration
            paths.append(self.receive())
            paths.append(self.execute(GAP+2))
            second = self.cy-self.origin
            assert second<1179 and paths[-1][0][0]==GAP and self.cy-paths[-1][0][1]==2
            paths.append(self.receive())
            end = self.cy-self.origin
            assert self.reads==[first+33,second+33] and end<1280
            count = self.publication(duration)
            self.rx.advance(640+end)
            assert not self.rx.pending and not self.rx.dropped and not self.rx.dor
            assert [r['readComplete']-640 for r in self.rx.reads]==self.reads
            assert self.rx.max_fifo==2 and self.rx.shift is None and self.flag(7)
            assert all(not r['status'] for r in self.rx.reads)
            assert self.get(0x6e)==5 and self.get(0x48)==0 and self.get(0x6f)==2
            assert end+row['counter']<2996 and self.get(0x36)&2==0
            return paths,dict(own=own,old=row['old'],counter=row['counter'],clock=row['clock'],
                              first=first,second=second,reads=self.reads,end=end,published=count)
    return Grant


def frame_checks(rx,duration,row):
    assert duration in base.GAPS
    assert 640+duration<=row['first']<row['second']<1179
    assert row['reads']==[row['first']+33,row['second']+33]
    assert row['reads'][1]<row['end']<1280
    for delay in range(1,duration+1):
        wire = stream(rx,delay)
        for i,first in enumerate((row['first'],row['second'])):
            wire.advance(640+first)
            assert wire.pending and wire.fifo[0]['value']==RX[i]
            read = 640+row['reads'][i]
            assert wire.begin_read(read-1,read)==RX[i]
        wire.advance(640+row['end'])
        assert not wire.pending and wire.shift is None and not wire.dropped
        assert wire.max_fifo==2 and len(wire.reads)==2 and not wire.dor
        assert all(not r['status'] for r in wire.reads)
    return duration


def run(inputs,rx,timer,cls,names):
    _,img,ins,irq,edge = inputs
    verify = wait_train.verify_tx if cls is wait_train.Train else tx.verify_tx
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    trace,used = sha256(),set()
    tested = frames = discarded = 0
    worst = {}
    kind_counts = {k:0 for k in SAMPLES}
    grant = core(cls)
    for name,duration,ch,mask,kind in product(names,base.GAPS,range(2),range(4),SAMPLES):
        cpu = grant(img)
        paths,row = cpu.replay(name,duration,ch,mask,kind,rx)
        # Timer1 and its nested vectors use coordinates relative to its entry.
        view = SimpleNamespace(**(vars(cpu)|dict(cy=cpu.start_tx+duration+row['old'])))
        verify(view,ins,irq,edge)
        row['overflow'],row['compB'] = clocks(timer,cpu.origin,row['end'])
        for path in paths:
            for (p,t),(q,u) in zip(path,path[1:]):
                assert u-t==cycles(p,q),(hex(p),hex(q),u-t,cycles(p,q))
        frames += frame_checks(rx,duration,row)
        # Keep the order and local time coordinates of each linked path.
        seq = paths+[cpu.trace,getattr(cpu,'prior_trace',[]),cpu.tx_trace]
        used.update(pc for path in seq for pc,at in path)
        trace.update(json.dumps([name,duration,ch,mask,kind,row,seq,cpu.edges,cpu.minsp],
                                separators=(',',':'),sort_keys=True).encode()+b'\n')
        trace.update(bytes(cpu.r)+bytes(cpu.mem))
        tested += 1
        discarded += int(row['published']==0)
        kind_counts[kind] += 1
        if row['end']>worst.get('end',0):
            worst = dict(name=name,tx=duration,channel=ch,mask=mask,sample=kind,**row)
    assert tested==96*len(names) and 4*discarded==tested
    assert (worst['old'],worst['tx'],worst['own'])==(611,84,392)
    assert worst['reads']==[1120,1204] and worst['end']==1253
    assert worst['end']<wait_window.pulse()['secondReturn']
    code = sha256()
    for pc in sorted(used):
        code.update(pc.to_bytes(4,'little')+img.flash[pc:pc+ins[pc][0]])
    return dict(trace=trace.hexdigest(),instructions=len(used),opcodes=code.hexdigest(),
                prepared=True,modeledUDRE=True,runHistory=False,releaseProof=False,
                conditional=True,firstGapOnly=True,physicalAcceptance=False,
                cases=tested,firstOffsets=frames,resync=discarded,worst=worst,samples=kind_counts)


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions')
    root,archive = Path(root).resolve(),Path(archive).resolve()
    inputs = tx.inputs(root,archive)
    return evaluate(root,inputs)


def evaluate(root,inputs):
    _,img,ins,_,_ = inputs
    base.verify(root/'Repetier/HAL.cpp','854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5')
    path = root/'tools/task0032/avr_peripherals.py'
    base.verify(path,wait_window.c.TIMER)
    timer = runpy.run_path(str(path))['NormalTimer']
    rx = receiver(root)
    assert img.find('HAL::setHeaterDuty')==BEGIN
    assert img.find('__vector_26')==0x29ef0 and img.find('__vector_17')==0xe5ba
    assert img.find('__vector_25')==0x29f64 and img.addr('UsbSerial::rx_')==0x526
    assert ins[0x29f88][1]=='andi' and ins[0x29f88][2].lower().startswith('r24,0x1c')
    single = run(inputs,rx,timer,tx.Nested,tuple(wait_train.OWN)+('steady','reverse'))
    double = run(inputs,rx,timer,wait_train.Train,tuple(wait_train.OWN))
    assert single['firstOffsets']==42768 and double['firstOffsets']==28512
    assert double['worst']['counter']==674 and double['worst']['clock']==-585
    return dict(single=single,double=double)


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('wait_grant_trace.py SOURCE 2995.zip with assertions')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
