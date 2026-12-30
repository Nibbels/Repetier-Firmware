"""X44 #2995. Mandatory foreground work before the first queue publication."""
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeascii as ascii_job, wait_rxorigin as origin, wait_rxstop as stop

p,w = ascii_job.p,origin.w
EXEC,PUBLISH,SP = 0x341e8,0x22ed6,0x21ef
LINE = b'G1 Z0.2 F300\n'
# Exactly the global bytes read before any write, plus the panel jog ledger.
SEED = {
    0x20e: "ff",
    0x27e: "950ad73b950ad73bcdcc4c3aa10e6a3b0000204164000000803f",
    0x313: "00001041",
    0x34e: "0000803f",
    0x44c: "00",
    0x476: "00000000",
    0x47e: "00e80300",
    0x487: "01",
    0x489: "48611843486118430000a04400008c43",
    0x4c4: "0000",
    0x50b: "00f40100",
    0x6ae: "00",
    0x6b1: "e7880000d591000000",
    0x6c0: "0000000000000000000000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000",
    0x6ff: "00000000000000000000000000004041",
    0x7c3: "01",
    0x7ca: "00000000000000000000000000000000",
    0x800: "039a99993e00005041",
    0x907: "00",
    0xa39: "00",
    0xa5a: "00000000",
    0xa62: "00000000",
    0xa9d: "00",
    0xaa2: "000a00",
    0x168e: "0a00",
}


def memory():
    return {start+i:b for start,s in SEED.items() for i,b in enumerate(bytes.fromhex(s))}


def check(mem,sp):
    row = stop.snapshot(mem)
    if sp!=SP or not all(mem[i]==b for i,b in memory().items()):
        raise ValueError('Different planner or stack state')
    return dict(**row,stack=sp,plannerBytes=len(memory())-1,jog=mem[0x20e])


def replay(*args):
    shift = stop.shift
    snapshots = []
    class Check(shift.win.watch.Pause):
        def boundary(self,pc):
            if self.cy==shift.MARK:
                assert pc==self.pc==self.at_loop==0x36304 and self.idx==1
                assert not self.skip and self.moment and self.cy-self.moment>240000
                assert not self.irq and len(self.commands)==1 and len(self.reads)==4
                snapshots.append(check(bytes(self.mem),self.sp))
                raise shift.Finished
            return super().boundary(pc)
    try:
        shift.win.simulate(*args,None,Check)
    except shift.Finished:
        row, = snapshots
        return row
    raise AssertionError('No grant boundary')


PARSE,PARSED = 0x5110,0xf964


class Registers(bytearray):
    """Call-clobbered data may be saved but never consumed."""
    def __init__(self,cpu,command):
        super().__init__(32)
        self.cpu = cpu
        self[24:26] = command.to_bytes(2,'little')
        self.fixed = {1,24,25}

    def __getitem__(self,k):
        cpu = self.cpu
        for i in p.keys(k):
            if i in self.fixed:
                continue
            if cpu.op=='push':
                cpu.saved[cpu.sp] = i
            else:
                assert cpu.op=='eor' and cpu.args[0]==cpu.args[1],(hex(cpu.at),i)
        return super().__getitem__(k)

    def __setitem__(self,k,v):
        if hasattr(self,'fixed'):
            cpu = self.cpu
            for i in p.keys(k):
                if cpu.op=='pop' and cpu.sp in cpu.saved:
                    assert cpu.saved.pop(cpu.sp)==i
                    self.fixed.discard(i)
                else:
                    self.fixed.add(i)
        super().__setitem__(k,v)


class Trace(p.gap.boot.boot_cpu()):
    def boundary(self,pc):
        self.trace.append((pc,self.cy))
        if pc==self.stop:
            raise p.Stop
        self.at = pc
        _,self.op,self.args,_ = self.img.code[pc]
        assert self.op not in ('reti','icall','eicall','ijmp')
        if self.op=='elpm':
            assert pc in (0x3c302,0x3c304) and 0x5b in self.written
        if self.op=='eijmp':
            assert pc==0x3c308 and self.mem[0x5c]==0

    def flag(self,i):
        assert i in self.flags or (i==0 and self.op=='inc'),(hex(self.at),i)
        return super().flag(i)

    def setflag(self,i,v):
        self.flags.add(i)
        super().setflag(i,v)

    def read(self,addr):
        if addr in (0x5d,0x5e,0x5f):
            self.special.add(addr)
        elif addr not in self.written:
            assert addr in self.inputs,(hex(self.at),hex(addr))
            self.seen.add(addr)
        assert addr not in self.saved
        return super().read(addr)

    def write(self,addr,value):
        assert addr not in self.saved and (addr>=0x200 or addr in (0x5b,0x5d,0x5e,0x5f))
        self.written.add(addr)
        if addr==0x5f: self.flags={7}
        super().write(addr,value)

    def push(self,v):
        self.written.add(self.sp)
        super().push(v)

    def pop(self):
        assert self.sp+1 in self.written
        v = super().pop(); self.written.remove(self.sp); return v

    def part(self,start,stop,command,inputs,sp=SP):
        self.stop,self.sp,self.sreg = stop,sp,128
        self.flags,self.special = {7},set()
        self.trace,self.saved,self.written = [],{},set()
        self.seen,self.inputs = set(),inputs
        self.r = Registers(self,command)
        for addr,b in inputs.items():
            self.put(addr,b)
        self.pushreturn(PARSED if start==PARSE else 0x364c6)
        try:
            self.run(start)
        except p.Stop:
            pass
        assert self.pc==stop
        return self.cy


def fields(command):
    return {command+off+i:b for off,data in ascii_job.fields(3).items()
            for i,b in enumerate(data)}


def sample(img,slot,cost):
    command = p.Q+45*slot
    line = {p.F+5+i:b for i,b in enumerate(LINE[:-1]+b'\0')}
    a = Trace(img)
    ca = a.part(PARSE,PARSED,command,line|{p.WAIT+1:0})
    assert all(a.get(k)==b for k,b in fields(command).items())
    assert a.r[24]==1 and not a.saved and not a.return_stack
    b = Trace(img)
    cb = b.part(EXEC,PUBLISH,command,fields(command)|memory())
    assert {k for k in b.seen if k<p.Q}==memory().keys()-{0x20e}
    assert [pc for pc,t in b.trace if pc in (0x17056,0x34616,0x22664,0x22e9c,PUBLISH)]==[
        0x34616,0x22664,0x22e9c,PUBLISH]
    for cpu in (a,b):
        for (u,s),(v,t) in zip(cpu.trace,cpu.trace[1:]):
            assert cost((u,),(v,))==t-s,(hex(u),hex(v))
    assert img.addr('__bss_end')==0x17d5
    # readFrame may have different outer callers. Include even the last
    # 48 depths for which this small frame would overlap .bss.
    for sp in range(0x17d4,0x2200):
        c = Trace(img)
        assert c.part(PARSE,PARSED,command,line|{p.WAIT+1:0},sp)==ca
        assert c.trace==a.trace and not c.saved and c.sp==sp and c.minsp==sp-48
        assert all(c.get(k)==v for k,v in fields(command).items())
    return ca,cb


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x50a0,'ldi r16, 0x00','out 0x3c, r16')
    row(0xf95a,'cpse r20, r1','rjmp .+74','movw r24, r18','call 0x5110')
    row(0x364c0,'movw r24, r16','call 0x341e8','call 0xf3c4')
    row(0x9e62,'lds r24, 0x020e','cpi r24, 0xff','breq .+4','call 0x22276')
    row(0xebf8,'lds r24, 0x0a39','and r24, r24','brne .+2','rjmp .+248',
        'lds r24, 0x0a39','subi r24, 0x01','sts 0x0a39, r24')
    row(0x1607a,'ldi r24, 0x01','sts 0x06cc, r24')
    row(0x16688,'sts 0x020e, r17')
    row(0x166c6,'sts 0x020e, r24')
    row(0x7130,'ldi r24, 0x02','sts 0x0aa2, r24')
    row(0x29fca,'st z, r18','sts 0x0626, r24')
    row(0x22ed4,'ldi r24, 0x01','call 0x17056')


def owners(ins,g,r,c,code,idle):
    op = partial(w.fault.dms.axes.op,ins)
    f = stop.grant.front
    direct = f.d
    anchors(ins)
    w.batch.anchors(ins)
    p.loss.anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x50a2:'0x3c, r17',0x9e66:'r24, 0xfe',
        0xf960:'0x5112',0x1607a:'r24, 0x00',0x364c0:'r24, r18',0xebfe:'.+4',
        0x29fcc:'0x0627, r24'})
    assert r[EXEC]=={0x364c2} and r[PARSE]=={0xf960} and r[0x1607c]=={0x1607a}
    assert {m:direct.dispatch(op,g,m) for m in (104,105)}=={104:0xb040,105:0xbe10}
    assert r[0x342ee]=={0x342ec}
    top = w.batch.marker.local(g,[direct.HEAD])
    assert 0x364c2 in top and not any(op(k)[0] in ('push','pop') or
        op(k)[0]=='out' and op(k)[1].startswith(('0x3d,','0x3e,')) for k in top)
    # No earlier G, no held jog, no terminal. M dispatch and normal
    # foreground cuts as in wait_rxfront, feature bit as in wait_rxstop.
    skip = f.ack.NORMAL|f.MOTION|f.HOT|f.PAUSE|f.FAILURE|{0x342ee,0x16688,0x166c6,0x9e6a,0x7132}
    fg = f.ack.paths((ins,g|{0x9f64:{0x9f6e}},r,c),{direct.HEAD,0xb040,0xbe10},skip)
    assert len(fg)==27387 and {PARSE,EXEC,0x1607c,0x9e62}<=fg
    assert not {0x17056,0x22586,0x22276,0x36534,0x36ec0}&fg
    assert {u[0] for u in idle if u[0] in (0xebf8,0xec08)}=={0xebf8,0xec08}
    assert (memory()[0x6cc],memory()[0xa39],memory()[0x20e])==(1,0,255)
    for pc,prior in [(0xebfc,0xebf8),(0xebfe,0xebfc),(0xec02,0xebfe),
                     (0xec06,0xec02),(0xec08,0xec06)]:
        assert {v[0] for u in idle if u[0]==pc for v in idle.pred[u]}=={prior}
    irq = {u[0] for u in idle}
    for v in (22,23,25,26):
        irq.update(stop.tick.phase.timer.raw.audit(code,v)[1])
    live = memory().keys()
    assert not any(live&targets for targets in w.batch.marker.objects.expected().values())
    def writes(pcs):
        return {k:int(op(k)[1].split(',')[0],16) for k in pcs if op(k)[0]=='sts'
                and int(op(k)[1].split(',')[0],16) in live|{0x5c}}
    assert writes(fg)=={0x1607c:0x6cc} and writes(irq)=={0xec08:0xa39}
    assert not any(op(k)[0]=='out' and op(k)[1].startswith('0x3c,') for k in fg|irq)
    return len(fg)


def prices(ins,irq,code,cost,idle):
    def shortest(graph,through=None):
        start, = (u for u in graph if not graph.pred[u])
        end, = (u for u in graph if not graph[u])
        assert ins[end[0]][1]=='reti'
        points = [start,end]
        if through is not None:
            node, = (u for u in graph if u[0]==through)
            points.insert(1,node)
        return w.ADMIT+w.RETI+sum(nx.shortest_path_length(graph,u,v,weight=lambda a,b,d:cost(a,b))
                                   for u,v in zip(points,points[1:]))
    b,_ = w.work.phase.irq_graph(code,22)
    rx,_ = w.work.phase.irq_graph(code,25)
    assert irq['cost']('reti')==w.RETI==5 and w.ADMIT==8
    # A previously delivered RX has stored its byte. Exclude both error exits.
    values = shortest(idle),shortest(b),shortest(rx,0x29fca)
    assert values==(499,232,82) and shortest(rx)==66
    return values


def floor(i,own,timer,compb,rx):
    """Exclusive horizon for a first late read at zero-based index i."""
    poll = origin.t.b.poll
    if type(i) is not int or not 0<=i<64:
        raise ValueError('Expected byte index 0..63')
    t = origin.t
    rows = poll.calendar(i)
    limit = rows['through']
    lf = poll.ENDS[27]
    base = lf+own
    flags = [t.START+k*t.PERIOD for k in range(6,11)]
    assert flags[0]>lf and flags[-1]+2667<base
    bound = base
    steps = []
    while bound<=limit:
        # Count only complete services with strict earlier witnesses.
        assert poll.ENDS[i]>flags[-1]+2667
        old = [k for k in range(27,i) if poll.ENDS[k]+poll.LIMIT+t.RX-t.READ<bound]
        b = [v for v in rows['b'] if v['flag']>lf and v['before'] and v['before'][0] in old]
        later = base+len(flags)*timer+len(b)*compb+len(old)*rx
        if later<=bound:
            raise ValueError('Insufficient required work')
        steps.append([len(flags),len(b),len(old),later])
        bound = later
    return steps


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Active assertions required')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    def cost(u,v):
        # A merged taken/fallthrough edge has the cheaper price here.
        width,op,arg = ins[u[0]]
        if op.startswith('br') and op!='break' and irq['target'](arg)==u[0]+width:
            return 1
        return edge_cycles(ins,irq['cost'],irq['target'],u,v)
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = p.d.tx.w.cold_boot.linked.Image(archive,p.d.tx.w.image.BOARD)
    h,_ = w.work.phase.irq_graph(code,17)
    idle = w.restrict(h,w.ORIGIN,'idle')
    count = owners(ins,g,r,c,code,idle)
    mins = prices(ins,irq,code,cost,idle)
    t = origin.t
    poll = t.b.poll
    assert t.wall()['reti']==2667 and t.RX==82 and t.READ==33 and poll.SPAN==41599
    lines = p.loss.profile()[0].splitlines(keepends=True)
    assert lines[3]==LINE and sum(map(len,lines[1:4]))==28
    assert b''.join(lines[1:])==poll.host.before_reset()[0].batches[1]
    for ms,(pin,_) in poll.host.actual.PINS.items():
        data = poll.host.actual.load(traces/f'pause-{ms}.json',pin)
        assert poll.seed(data)['origin']==stop.shift.MARK+10000
    work = [sample(img,slot,cost) for slot in (0,1)]
    assert work==[(2648,15271)]*2
    rows = [floor(i,sum(work[0]),*mins) for i in range(64)]
    assert rows==[[]]*53+[[[5,4,26,40754]]]*9+[[[5,4,26,40754],[5,5,35,41724]]]*2
    return dict(build=2995,memory=stop.PIN,plannerBytes=len(memory())-1,paths=count,
                lf=poll.ENDS[27],work=work[0],minimum=mins,last=rows[-1],positions=len(rows),
                through=poll.SPAN,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    capture = sys.argv[1:2]==['replay']
    action = replay if capture else run
    args = sys.argv[2:] if capture else sys.argv[1:]
    print('WAIT_RXENQUEUE',json.dumps(action(*(Path(s).resolve() for s in args)),sort_keys=True))
