"""X44 #2995. Bounded progress in both blocking TX waits before 0x711a."""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_marker as marker, wait_column as column, wait_job_e as x

fault,tx = marker.fault,column.tx
boot = tx.w.cold_boot
FAIL,BYTE,LINE = 0x523,0x2a076,0x2b09a
TAIL,SHORT,LIMIT = 46,293,4096
MIXED,WIDE = (231,740,85),(262,850,87)


def demand(t,prices=MIXED,long=None):
    """wait_column mixed, with explicit A, B and overflow surcharges."""
    ticks,calls = column.demand(t,'mixed')
    n,a,b,o = 2+t//3001,2+t//2470,2+t//4096,2+t//16384
    assert calls==n+a+b+o+4+t//640
    assert ticks==1570*n+146+231*a+691*b+85*o+82*(4+t//640)
    if prices not in (MIXED,WIDE):
        raise ValueError('Unreviewed prices')
    ticks += sum(k*(v-u) for k,v,u in zip((a,b,o),prices,(231,691,85),strict=True))
    if long is not None:
        ticks -= max(0,n-long)*(1570-SHORT)
    return ticks,calls,n


def prefix(own,prices=MIXED,long=None):
    """Fixed point through a given foreground duration, with no TX."""
    if type(own) is not int or own<0 or long is not None and (type(long) is not int or long<0):
        raise ValueError('Bad prefix')
    t = own
    while True:
        ticks,calls,n = demand(t,prices,long)
        if t==own+ticks:
            return t,calls,n
        assert t<own+ticks<10000000
        t = own+ticks


def ready(slots,width=5,openings=3):
    """Every long Timer1 must consume nested services at its open sites."""
    if (type(slots) is not int or not 1<=slots<=100 or type(width) is not int or
            not 1<=width<=5 or openings not in (3,14)):
        raise ValueError('Bad opening window')
    t,_,limit = prefix(slots*width)
    covered = []
    for k in range(limit+1):
        _,calls,n = prefix(slots*width,long=k)
        if k<=n:
            covered.append(calls-openings*k)
    return dict(possible=max(covered),tailBy=t+TAIL if slots>max(covered) else None)


def backlog(prices=MIXED):
    """Continuous open instructions of at most five clocks. UDR may start full."""
    t = column.FRAME+1
    while True:
        ticks,calls,_ = demand(t,prices)
        # One instruction straddling +640 (or starting at the tie).
        # Each later start requires a separate higher-priority service.
        end = column.FRAME+5*(calls+1)+ticks
        if end<t:
            return dict(selectionBy=t-1,tailBy=t-1+TAIL,otherCalls=calls)
        assert end<10000000
        t = end+1


def timer(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    nodes = nx.descendants(g.subgraph(blocked),start)|{start}
    end, = (u for u in g if not g[u])
    assert len(nodes)==282 and end[0]==0xe6a2
    cost = {start:8}
    for u in nx.topological_sort(g.subgraph(nodes)):
        for v in g[u]:
            cost[v] = max(cost.get(v,0),cost[u]+edge(u,v))
    assert cost[end]+irq['cost']('reti')==SHORT
    u, = set(cost)-nodes
    for pc in (0xe7a4,0xe7a6,0xe7a8):
        assert u[0]==pc and u not in blocked
        u, = g[u]
    assert x.motion(g,start,ins,irq)['openings']==14
    return SHORT


def linked(img,ins,irq,g,r,c):
    op = partial(fault.dms.axes.op,ins)
    assert img.addr('UsbSerial::blockingTxFailed_')==FAIL
    assert marker.writes(op,ins,FAIL)=={0x2a08c,0x2a104,0x2b0ac}
    assert [op(p) for p in (0x2a104,0x7110,0x711a,0xf152,0xf156)]==[
        ('sts','0x0523, r1'),('call','0xf152'),('call','0x2780a'),
        ('lds','r24, 0x0523'),('cpse','r24, r1')]
    with redirect_stdout(sys.stderr):
        marker.txring.publish(img.flash,(None,g,r,c))
        marker.solo_tx_marker.verify(ins,irq['target'])
    assert r[0x2b066]=={0x276c4,0x2770c} and c[0x2b090]==c[0x2b0c0]==0x2a04a
    for lo,hi in ((0x2b066,0x2b0d0),(0x2a04a,0x2a05a),(0x67f2,0x6810),(0x6810,0x6830),
                  (0x276ac,0x276c8),(0x276f4,0x27710)):
        assert all(lo<=q<hi for p in range(lo+2,hi,2) for q in r.get(p,()))
    assert img.flash[0x2b07c:0x2b0b0].hex()==(
        '20912305211116c0209129062f7791f4c62f7c010f942550d82f00e010e1dc17c8f40fb607fe03c00150110959f481e080932305')
    assert img.flash[0x2b0c0:0x2b0d0].hex()=='0f942550d81711f000e010e1d82fe5cf'
    from pwm_sample_state import edge_cycles
    for price in (74,78,84):
        cpu = tx.Nested(img)
        cpu.run_case('negative',price)
        tx.verify_tx(cpu,ins,irq,edge_cycles)
        seq = dict(cpu.tx_trace)
        assert [seq[p]-cpu.start_tx for p in (0x29f40,0x29f44,0x29f48)]==[42,44,TAIL]


class Wait(boot.boot_cpu()):
    """Inject only observed tail changes. No time credit for these tests."""
    def boundary(self,pc):
        if pc in (0x2a092,0x2b0d0,0x2a090,0x2b0b0,0x276c4,0x2770c,0x276b8,0x27700):
            raise boot.Done
        if pc in (BYTE,LINE):
            self.rounds += 1
        if self.rounds in (1,2):
            self.trace.append((pc,self.cy,self.flag(7)))
        if pc==self.sample and self.rounds in self.progress:
            self.put(tx.TAIL,(self.get(tx.TAIL)+1)&63)

    def visit(self,pc,progress=()):
        self.trace,self.rounds,self.progress = [],0,progress
        self.sample = BYTE if pc==0x2a05a else 0x2a04a
        try:
            self.run(pc,limit=160000)
        except boot.Done:
            pass
        return self.pc

    def trial(self,line,count,on,progress=(),free=0):
        self.setflag(7,on)
        self.r[22] = count
        self.put(tx.HEAD,62-free)
        self.put(tx.TAIL,63)
        self.put(tx.B,0xb8)
        end = self.visit(0x2b066 if line else 0x2a05a,progress)
        failed = self.get(FAIL)
        assert end==((0x2b0b0 if line else 0x2a090) if failed else (0x2b0d0 if line else 0x2a092))
        return failed,self.rounds


def controls(img,ins,irq):
    from pwm_sample_state import edge_cycles
    # Both linked finish() calls must veto overflow before passing size.
    for start,call in ((0x276ac,0x276c4),(0x276f4,0x2770c)):
        for size in range(256):
            c = Wait(img)
            c.r[28],c.r[29] = 0,28
            c.put(0x1c40,size)
            c.put(0x1c41,1)
            assert c.visit(start)==(call if size<=61 else call-12)
            if size<=61:
                assert c.r[22]==size+2
    rows = {}
    for line,pc,width,slots in ((False,BYTE,11,7),(True,LINE,32,18)):
        for on,n in ((False,1),(True,LIMIT)):
            c = Wait(img)
            assert c.trial(line,1,on)==(1,n)
        trace = c.trace[:slots+1]
        assert trace[0][0]==trace[-1][0]==pc and trace[-1][1]-trace[0][1]==width
        assert len(list(column.ack.eligible(img,trace)))==slots
        for u,v in zip(trace,trace[1:]):
            cost = edge_cycles(ins,irq['cost'],irq['target'],u,v)
            assert v[1]-u[1]==cost<=5
        assert 64*width>column.FRAME and 64+100+1<LIMIT
        for mode,prices in (('mixed740',MIXED),('wide',WIDE)):
            ticks,calls,_ = prefix(100*width,prices)
            assert calls<100*slots
            rows[hex(pc)+'-'+mode] = [100*slots,calls,ticks]
    assert Wait(img).trial(False,1,True,(4096,))==(0,4096)
    assert Wait(img).trial(True,63,True,(4095,8190),61)==(0,8191)
    assert Wait(img).trial(True,63,True,(4095,),61)==(1,8191)
    assert Wait(img).trial(True,63,True,(4096,),62)==(1,4096)
    return rows


def check(root,archive):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    img = boot.linked.Image(archive,x.BOARD)
    linked(img,ins,irq,g,r,c)
    rows = controls(img,ins,irq)
    def observe(graph,start,ops):
        seen.append(timer(graph,start,ops,irq))
        return irq['timer1_exclusion'](graph,start,ops)
    seen = []
    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,timer1_exclusion=observe):
        vectors = irq['inventory'](z,x.BOARD,constant_pwm=True)
        assert all(not vectors[v]['interruptOpenSites'] for v in vectors if v!=17)
    assert seen==[SHORT]
    return dict(archive=fault.m.ARCHIVE,loops=rows,mixed740=backlog(),wide=backlog(WIDE),
                ready=ready(98),readyX=ready(25,openings=14),conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    root,archive = (Path(arg).resolve() for arg in sys.argv[1:])
    print('WAIT_ACTIVEBLOCK',json.dumps(check(root,archive),sort_keys=True))
