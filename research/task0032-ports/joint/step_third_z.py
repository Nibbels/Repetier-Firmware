"""X44 #2995, signed Z clock at a STEP reached after a first ready THIRD.

Use with step_third and the validated MOVING, terminal and CTC assumptions.
E capacity and a clear e796 test in the old Timer1 are separate premises.
"""
from collections import defaultdict
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_clock, step_third as h

s = h.step_retry
z = s.zpath_retry
MAX = (1<<24)-1
STAMP = {0x2db76:24,0x31248:20}
SITES = (0xe438,0xf08c,0x2b4f8)
SAMPLE = 0x2d270


def account(age,top,skip):
    """The saved state at e632, for one compare since the last edge."""
    assert -65535<=age<=MAX and 0<=top<=65535
    return age if skip else min(MAX,age+top+1)


def required(phase,*,early_a=False):
    """Minimum sum of TOP+1 credits after the most recent phase store."""
    assert 0<=phase<=65535
    return max(0,phase-(127 if early_a else 6))


def anchors(ins,irq):
    op = partial(s.retry.slots.axes.op,ins)
    def jump(pc,name,dst):
        assert op(pc)[0]==name and irq['target'](ins[pc][2])==dst
    def load(r,address):
        return 'lds',f'r{r}, 0x{address:04x}'
    def store(address,r):
        return 'sts',f'0x{address:04x}, r{r}'
    def line(p,q,items):
        assert [op(pc) for pc in sorted(k for k in ins if p<=k<q)]==items
    assert op(0xe5c2)==('eor','r1, r1')
    line(0xe61e,0xe62c,[load(18,0x88),load(19,0x89),load(24,0x20c),('and','r24, r24')])
    jump(0xe62c,'breq',0xe6a4)
    assert op(0xe62e)==store(0x20c,1)
    line(0xe6a4,0xe6be,[*(load(24+i,0x208+i) for i in range(4)),
         ('cpi','r24, 0xff'),('ldi','r16, 0xff'),('cpc','r25, r16'),
         ('cpc','r26, r16'),('cpc','r27, r1')])
    jump(0xe6be,'brne',0xe6c2)
    jump(0xe6c0,'rjmp',0xe632)
    line(0xe6c2,0xe6d8,[('add','r24, r18'),('adc','r25, r19'),('adc','r26, r1'),
         ('adc','r27, r1'),('adiw','r24, 0x01'),('adc','r26, r1'),('adc','r27, r1'),
         ('sbiw','r24, 0x00'),('cpc','r26, r1'),('ldi','r17, 0x01'),('cpc','r27, r17')])
    jump(0xe6d8,'brlt',0xe6e2)
    line(0xe6da,0xe6f2,[*(('ldi',f'r{r}, 0xff') for r in range(24,27)),
         ('ldi','r27, 0x00'),*(store(0x208+i,24+i) for i in range(4))])
    jump(0xe6f2,'rjmp',0xe632)
    for p,r in STAMP.items():
        tc = [load(r,0x84),load(r+1,0x85)]
        line(p-44,p-28,[*tc,('in','r18, 0x16'),('mov','r19, r18'),
             ('andi','r19, 0x02'),('sbrs','r18, 1')])
        jump(p-28,'rjmp',p-18)
        line(p-26,p+18,[*tc,('ldi',f'r{r+3}, 0x00'),('ldi',f'r{r+2}, 0x00'),
             *(('com',f'r{k}') for k in (r+3,r+2,r+1)),('neg',f'r{r}'),
             *(('sbci',f'r{k}, 0xff') for k in (r+1,r+2,r+3)),
             *(store(0x208+i,r+i) for i in range(4)),('and','r19, r19')])
        jump(p+18,'breq',p+26)
        k = 24 if r==24 else 18
        line(p+20,p+26,[('ldi',f'r{k}, 0x01'),store(0x20c,k)])
    # Motion timer clamps, temporary TOP and both final flag tests.
    z.anchors(ins,irq)
    for p,r,lo in ((0xe83c,18,0x80),(0xe8fa,12,0x60)):
        line(p,p+16,[load(24,0x84),load(25,0x85),('subi',f'r24, 0x{lo:02x}'),
             ('sbci','r25, 0xff'),('cp',f'r24, r{r}'),('cpc',f'r25, r{r+1}')])
        jump(p+16,'brcc',p+20)
        line(p+18,p+30,[('movw',f'r24, r{r}'),store(0x89,25),store(0x88,24),
             ('sbis','0x16, 1')])
        jump(p+30,'rjmp',p+38)
        k = 18 if p==0xe83c else 24
        line(p+32,p+40,[('ldi',f'r{k}, 0x01'),store(0x20c,k),('sbis','0x16, 1')])
    assert op(0xe796)==op(0x2d278)==('sbis','0x16, 1')
    jump(0xe798,'rjmp',0xe7a0)
    assert op(0xe79a)==('ldi','r24, 0x01') and op(0xe79c)==store(0x20c,24)
    line(SAMPLE,0x2d278,[load(12,0x84),load(13,0x85)])
    jump(0x2d27a,'rjmp',0x2dc5e)
    line(0x2dc5e,0x2dc8a,[*(load(8+i,0x208+i) for i in range(4)),
         *(('ldi',f'r{22+i}, 0x{v:02x}') for i,v in enumerate((0,2,0,0))),
         *(('sbc' if i else 'sub',f'r{22+i}, r{8+i}') for i in range(4)),
         ('mov','r15, r1'),('mov','r14, r1'),
         *(('cpc' if i else 'cp',f'r{12+i}, r{22+i}') for i in range(4))])
    jump(0x2dc8a,'brge',0x2dc8e)


def writers(graph,start,blocked,ins):
    """Check all four bytes and the incoming control edges at every copy."""
    op = partial(s.retry.slots.axes.op,ins)
    prev,stores = defaultdict(set),defaultdict(set)
    for u in graph:
        p = u[0]
        prev[p].update(v[0] for v in graph.pred[u])
        name,args = op(p)
        if name in ('out','sbi','cbi','sts'):
            address = int(args.split(',')[0],16)+(0 if name=='sts' else 32)
            stores[address].add(p)
    for i in range(4):
        assert stores[0x208+i]=={p+4*i for p in (0xe6e2,*STAMP)}
    assert stores[0x20c]=={0xe62e,0xe79c,0xe85e,0xe91c,0x2db8c,0x3125e}
    assert stores[0x88]=={0xe792,0xe854,0xe912} and stores[0x89]=={p-4 for p in stores[0x88]}
    assert not any(stores[p] for p in (0x84,0x85,0x36))
    masked = {u[0] for u in graph if u not in blocked}
    def chain(a,b,source,extra=None):
        for pc in sorted(p for p in ins if a<=p<=b):
            previous = set() if pc!=a and ins[source][1]=='rjmp' else {source}
            assert prev[pc]==(previous|(extra or {}).get(pc,set())) and pc not in masked,hex(pc)
            source = pc
    chain(0xe61e,0xe632,0xe610,{0xe632:{0xe6c0,0xe6f2}})
    chain(0xe6a4,0xe6f2,0xe62c,{0xe6c2:{0xe6be},0xe6e2:{0xe6d8}})
    chain(0xe796,0xe79c,0xe792,{0xe79a:{0xe796}})
    for p in STAMP:
        chain(p-44,p+22,p-48,{p-26:{p-30},p-18:{p-28}})
    for p in (0xe83c,0xe8fa):
        chain(p,p+38,p-2,{p+20:{p+16},p+32:{p+28},p+38:{p+30}})
    chain(SAMPLE,0x2d27a,0x2d26c)
    chain(0x2dc5e,0x2dc8c,0x2d27a)
    end, = (u for u in graph if not graph[u])
    assert end[0]==0xe6a2
    for pcs in ({0xe5c2},{0xe61e},{0xe632},{0xe796},{0xe862,0xe920}):
        rest = nx.restricted_view(graph,[u for u in graph if u[0] in pcs],[])
        assert not nx.has_path(rest,start,end)
    # From a clear second test neither the phase nor the marker can
    # change again until the next regular vector.
    for u in graph:
        if u[0] in (0xe862,0xe920):
            assert not ({v[0] for v in nx.descendants(graph,u)} & (stores[0x20c]|stores[0x208]))
    # No phase store is possible on the two short paths from THIRD.
    step = s.retry.retire.node(graph,s.STEP)
    third = s.retry.retire.node(graph,h.THIRD)
    assert not {u[0] for u in nx.ancestors(graph,third)} & STAMP.keys()
    pre = nx.single_source_dijkstra_path_length(graph,third,weight=lambda a,b,d:int(a not in blocked))
    post = nx.single_source_dijkstra_path_length(graph.reverse(copy=False),step,
                                                weight=lambda a,b,d:int(b not in blocked))
    assert min(pre[u]+post[u] for u in graph if u[0] in STAMP and u in pre and u in post)==8
    return step,end


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    from pwm_sample_state import edge_cycles
    anchors(ins,irq)
    z.timer_phase.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xe6ca:'r24, 0x02',0xe6d4:'r17, 0x02',0x2db6e:'r25',0x31240:'r21',
        0x2d270:'r12, 0x0085',0x2dc70:'r23, 0x01',0x2dc82:'r12, r23'})
    build = z.timer.builds.inspect(archive)
    assert build.info['archiveSha256']==z.timer.m.ARCHIVE and build.parts['elf']==z.timer.m.ELF
    assert b'00800208 00000005 D ZMotion::physicalClock_' in build.symbols.splitlines()
    assert build.flash[build.text_size+8:build.text_size+13]==bytes((255,255,255,0,0))
    rules = s.retry.slots.axes.adc.MOVING | step_clock.NORMAL
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    graph = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    assert len(graph)==30483
    blocked = irq['admission_blocked_states'](g,ins)
    step,end = writers(graph,start,blocked,ins)
    node = partial(s.retry.retire.node,graph)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def low(a,b):
        return nx.shortest_path_length(graph,a,b,weight=lambda u,v,d:cost(u,v))
    assert low(start,node(s.NOP))==118 and low(node(s.NOP),step)==143
    assert low(step,node(SAMPLE))==46 and low(step,end)==190
    # The wire projection requires A by TX+175 in every failing
    # order. On either Z retry there is no intervening A from STEP
    # to RETI. A later selection would be strictly after clock 259.
    assert 61+low(node(h.THIRD),step)+low(step,end)+5==397>84+175
    for p in (s.retry.AGE,s.retry.FLAG):
        retry = node(p)
        head = (nx.descendants(graph,step)&nx.ancestors(graph,retry))|{retry}
        tail = nx.descendants(graph,retry)
        assert node(SAMPLE) in head and end in tail and (head|tail)<=blocked
        assert not nx.has_path(nx.restricted_view(graph,[node(SAMPLE)],[]),step,retry)
    # The first offer has two earlier services. Two RX cannot fit.
    assert 2+2*h.s.R+84<2*h.s.BYTE-h.s.LONG_RX
    for v,n in ((21,121),(22,232),(23,80),(25,66),(26,61)):
        irq_graph,_ = z.timer_phase.irq_graph(build.flash[:build.text_size],v)
        a, = (u for u in irq_graph if not irq_graph.pred[u])
        b, = (u for u in irq_graph if not irq_graph[u])
        assert ins[b[0]][1]=='reti'
        assert 8+nx.shortest_path_length(irq_graph,a,b,weight=lambda u,v,d:cost(u,v))+5==n
    assert z.timer.ENTRY==8
    return bounds()


def bounds():
    low = 8+118+143+46+66+80+61-4
    high = h.CLOCK+84+177+231+82+52+4
    assert (low,high)==(518,2410) and high<61000
    assert low+121==639 and 512-low==-6 and 512-639==-127
    assert -65535+1>-(1<<31) and MAX+65536<1<<31
    assert -0xffffff<512-MAX<512+65535<1<<31
    return dict(sample=low,withA=low+121,upper=high,age=512-low,ageWithA=512-low-121,
                credits=required(65535),creditsWithA=required(65535,early_a=True),
                conditional=True,releaseProof=False)
