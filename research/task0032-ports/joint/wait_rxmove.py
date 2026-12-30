"""X44 #2995. Mandatory N15 work before the first warmup, with quiet queue at C."""
from functools import partial
from pathlib import Path
import json
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxenqueue as eq, wait_rxv2 as v2, wait_activesize as size

p,w = eq.p,eq.w
START,STOP,FRAME = 0x34604,0x229dc,0x21a4
M,C = 120232375,v2.C
COUNT,LF = v2.COUNT*5,v2.FIRST+(v2.COUNT-1)*v2.FRAME

# Pinned planner bytes as in wait_rxenqueue. At C the prior two G1s
# have changed the Cartesian targets and advanced the queue write index.
ADDRS = {
    0x27e:'950ad73b950ad73bcdcc4c3aa10e6a3b',
    0x294:'0000803f',
    0x2ba:'0000a041',
    0x30b:'00001643',
    0x317:'a769c641',
    0x34e:'0000803f',
    0x476:'00000000',
    0x47e:'00e80300',
    0x489:'48611843486118430000a04400008c43',
    0x4c4:'0000',
    0x503:'da7c0300',
    0x513:'da7c0300',
    0x51f:'80a21900',
    0x6b1:'e7880000d5910000',
    0x6c0:'980500000000000000010000',
    0x6ff:'00000000000000000000000000004041',
    0x7ca:'00000000000000000000000000000000',
    0x801:'9a99993e00005041',
    0x89a:'a102',
    0xa39:'00',
    0xa5a:'00000000',
    0xa62:'00000000',
    0xa9d:'00',
    0xaa2:'00',
    0x168e:'0000',
}


def memory():
    return {start+i:b for start,s in ADDRS.items() for i,b in enumerate(bytes.fromhex(s))}


def check(mem,sp,initial=eq.check):
    row = initial(mem,sp)
    live = memory().keys()-{*range(0x6c0,0x6cc),0x168e}
    if not all(mem[i]==memory()[i] for i in live):
        raise ValueError('Different planner settings')
    return dict(**row,retained=len(live))


def replay(*args):
    with patch.object(eq,'check',check):
        return eq.replay(*args)


def draft(extrude):
    packet = p.gap.PACKETS[0]
    assert len(packet)==v2.COUNT and packet==v2.host.credit.host().packets[0]
    x,e,f = struct.unpack('<fff',packet[8:20])
    assert x==size.f32(.2) and e==size.f32(.0125) and f==5880
    assert size.f32(f*100*size.f32(.00016666666))==98
    return struct.pack('<ffff',x,0,.2,e if extrude else 0)+bytes(32)


class Planner(eq.Trace):
    def execute(self,slot,extrude):
        if type(slot) is not int or not 0<=slot<40 or type(extrude) is not bool:
            raise ValueError('Bad queue or E case')
        self.stop,self.sp,self.sreg = STOP,FRAME,128
        self.flags,self.special = {7},set()
        self.trace,self.saved,self.written = [],{},set()
        self.seen,self.inputs = set(),memory()
        self.inputs[0x168e] = slot
        self.inputs.update({FRAME+1+i:b for i,b in enumerate(draft(extrude))})
        self.r = eq.Registers(self,0)
        self.op = None
        self.r.fixed = {1,14,16,17,18,19,28,29}
        self.r[14] = 1
        self.r[16:20] = struct.pack('<f',98)
        self.r[28:30] = FRAME.to_bytes(2,'little')
        for addr,b in self.inputs.items():
            self.put(addr,b)
        try:
            self.run(START)
        except p.Stop:
            pass
        assert self.pc==STOP and not {0x168e,0x168f}&self.written
        assert [u for u,_ in self.trace if u in {
            0x34616,0x22586,0x22664,0x22684,0x22d32,0x22df6,0x22e3a,0x17056,
            0x23114,size.PUBLISH,size.REPEAT}]==[
            0x34616,0x22586,0x22664,0x22684,0x22d32,0x22d32,0x22d32,0x22df6,0x22e3a]
        return self.cy


def work(img,cost):
    class Last(p.Byte):
        def boundary(self,pc):
            self.trace.append((pc,self.cy))
            super().boundary(pc)
    def verify(cpu):
        for (u,s),(v,t) in zip(cpu.trace,cpu.trace[1:]):
            assert cost((u,),(v,))==t-s,(hex(u),hex(v))
    costs = set()
    for job in range(6):
        for slot in (0,1):
            parser = Last(img)
            parser.trace = []
            parser.step(15,p.gap.PACKETS[0],21,slot,0,job)
            costs.add(parser.cy)
            assert parser.cy==1280+slot
            verify(parser)
    rows = []
    for extrude in (False,True):
        prices = []
        for slot in range(40):
            cpu = Planner(img)
            prices.append(cpu.execute(slot,extrude))
            verify(cpu)
        rows.append([min(prices),max(prices)])
    assert rows==[[12866,12869],[14893,14896]]
    return min(costs),rows


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x23112,'ldi r24, 0x46','sts 0x0a39, r24')
    row(0x22664,'lds r24, 0x168f','lds r16, 0x168e','cpse r24, r1','rjmp .+1448',
        'lds r24, 0x0a39','cpse r24, r1','rjmp .+1440')
    row(0x22680,'brne .+2','rjmp .+1428','ldi r24, 0x04','cpi r16, 0x27')
    row(0x1e68e,'lds r25, 0x0a9d','ldi r24, 0x01','cpi r25, 0x07',
        'brcc .+6','ldi r24, 0x00','ret ')
    row(eq.EXEC,*(f'push r{k}' for k in (*range(4,18),28,29)),
        'in r28, 0x3d','in r29, 0x3e','sbiw r28, 0x38')
    assert FRAME==eq.SP-3-16-56
    row(START,'mov r9, r1','mov r8, r1','eor r10, r10','inc r10','mov r12, r1',
        'ldi r20, 0x01','ldi r22, 0x00','movw r24, r28','adiw r24, 0x01','call 0x22586')
    assert w.batch.marker.writes(op,ins,0xa39)=={0xec08,0x23114}


def owners(ins,g,r,c,code,idle):
    op = partial(w.fault.dms.axes.op,ins)
    eq.anchors(ins)
    size.anchors(ins)
    size.paths(g,r,c)
    anchors(ins)
    w.batch.anchors(ins)
    w.anchors(ins)
    assert r[eq.EXEC]=={0x364c2} and r[START]=={0x34600,0x34602}
    assert all(r[k]=={k-2} for k in range(START+2,0x34618,2))
    for pc in (0xebf8,0xebfe,0xecda,0xe816,0xe83a):
        view = nx.subgraph_view(idle,filter_node=lambda u:u[0]!=pc)
        assert not nx.has_path(view,w.START,w.END)
    pcs = {u[0] for u in idle}
    for v in (22,23,25,26):
        pcs.update(eq.stop.tick.phase.timer.raw.audit(code,v)[1])
    live = memory().keys()
    assert not any(live&targets for targets in w.batch.marker.objects.expected().values())
    assert {k for k in pcs if op(k)[0]=='sts' and
            int(op(k)[1].split(',')[0],16) in live|{0x5c}}=={0xec08}


def relaxed(data):
    a,z = data['states'][3:5]
    assert (a['at'],z['at'])==(M,C)
    for t in (a,z):
        assert t['commands']==7 and t['edges']==10704 and t['xyz']==[1432,0,256]
        assert t['xy']==[1432,0,1432,0] and t['z']==[256,256,0,0,0]
        assert t['e']==t['queued']==t['lines']==t['terminal']==t['loss']==0
    before = [s for s in data['rows']['17'] if s[0]<M]
    rows = [s for s in data['rows']['17'] if M<=s[0]<C]
    assert before[-1][-1]<M and rows[0][0]-before[-1][0]==3001 and len(rows)==81
    assert all(f<=s<e<min(C,f+1000) for f,s,e in rows)
    assert all(b[0]==a[0]+3001 for a,b in zip(rows,rows[1:]))
    regular = len(rows)-3
    assert regular>=70 and rows[-1][0]+3001-C==2127
    return dict(first=rows[0][0],last=rows[-1][0],regular=regular,relax=0)


def floor(index,base,bprice,rprice):
    """First late read at index. Count only complete services with strict witnesses."""
    if type(index) is not int or not 0<=index<COUNT:
        raise ValueError('Bad packet byte')
    ends = [v2.FIRST+v2.FRAME*k for k in range(index+1)]
    limit = ends[-1]+v2.poll.LIMIT
    bound = base
    steps = []
    while bound<=limit:
        old = [t for t in ends[v2.COUNT:-1] if t+v2.poll.LIMIT+v2.RX-v2.READ<bound]
        flags = range(v2.BP,ends[-1],v2.poll.GRID)
        b = [f for f in flags if f>LF and any(f<t<=f+v2.FRAME for t in old)]
        later = base+len(b)*bprice+len(old)*rprice
        if later<=bound:
            break
        steps.append([len(b),len(old),later])
        bound = later
    return bound,steps


def checks(base,bprice,rprice):
    rows = [floor(i,base,bprice,rprice) for i in range(COUNT)]
    open_ = [i for i,(bound,_) in enumerate(rows)
             if bound<=v2.FIRST+i*v2.FRAME+v2.poll.LIMIT]
    return dict(closed=min(open_),through=min(rows[i][0] for i in open_)-1,last=rows[-1][1])


def run(root,archive,sources,traces):
    files = w.job.sense.sources(sources)
    size.sources(files)
    order = partial(w.job.mesh.ordered,files)
    order('ExtrusionOutput.h','void postponeRelaxation() { relaxTicks_ = 70; }',
          'if (relaxTicks_) {','--relaxTicks_;','volatile uint8_t relaxTicks_ = 0;')
    order('HAL.cpp','const uint32_t correction = StepExecutor::correctionDeadline();',
          'CompareDeadline::firstTop(delay, correction);','CompareDeadline::remaining(delay, actual,',
          'ISR(TIMER1_COMPA_vect)','uint32_t remaining = stepperWait;','OCR1A = 61000;',
          'delay = remaining - 1U;','Printer::extrusionOutput.onIdleTick();',
          'setMotionTimer(delay, remaining != 0);')
    order('StepExecutor.cpp','StepExecutor::correctionDeadline()',
          'if (Printer::zMotion.correctionSettledLocked()) return 0;')
    order('CompareDeadline.h','longThreshold = 65280;','longChunk = 32768;',
          'nominalTop < longThreshold ? uint16_t(nominalTop) : longChunk;',
          'if (pending)','nominalTop > programmedTop ? nominalTop - programmedTop : 0;')
    order('Motion.cpp','const bool warmup = !queue.count() && Printer::extrusionOutput.relaxDelayElapsed() && pathOptimize;',
          'MoveQueue::warmupLines;','MotionPlanner::prepareCheckedMove(', 'if (warmup) PrintLine::publishWarmup();')
    order('MotionPlanner.cpp','maxSteps=64;', 'return n>=2 && n<=maxSteps;',
          'void MotionPlanner::recordSupply(', '|| !ShortRun::accepts(n)', 'supply.count=0;')
    cuts = [relaxed(v2.host.actual.load(traces/f'pause-{ms}.json',pin))
            for ms,(pin,_) in v2.host.actual.PINS.items()]
    assert len(cuts)==4 and all(x==cuts[0] for x in cuts)
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    def cost(u,v):
        width,op,arg = ins[u[0]]
        if op.startswith('br') and op!='break' and irq['target'](arg)==u[0]+width:
            return 1
        return edge_cycles(ins,irq['cost'],irq['target'],u,v)
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    timer,_ = w.work.phase.irq_graph(code,17)
    base = w.restrict(timer,w.BASE,'idle')
    view = nx.subgraph_view(base,filter_edge=lambda u,v:v2.ZERO.get(u[0],v[0])==v[0])
    idle = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert len(idle)==599 and {u for u in idle if not idle[u]}=={w.END}
    owners(ins,g,r,c,code,idle)
    _,b,rx = eq.prices(ins,irq,code,cost,idle)
    img = p.d.tx.w.cold_boot.linked.Image(archive,p.d.tx.w.image.BOARD)
    last,planner = work(img,cost)
    first = LF+rx+last+min(row[0] for row in planner)
    result = checks(first,b,rx)
    assert first==38308 and result==dict(closed=46,through=41203,
        last=[[3,20,40644],[4,23,41122],[4,24,41204]])
    return dict(build=2995,seed=eq.stop.PIN,cut=cuts[0],lf=LF,parser=last,planner=planner,
                first=first,minimum=[b,rx],**result,conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    capture = sys.argv[1:2]==['replay']
    action = replay if capture else run
    args = sys.argv[2:] if capture else sys.argv[1:]
    print('WAIT_RXMOVE',json.dumps(action(*(Path(s).resolve() for s in args)),sort_keys=True))
