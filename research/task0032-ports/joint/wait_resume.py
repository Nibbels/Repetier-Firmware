"""X44 #2995, long request or positive remaining time before heater admission.

The T floors are inputs from the pair check. Require clear final flags,
ordinary register/stack ownership and the CTC rules of wait_deadline.
"""
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_deadline as d, wait_prefix as w

RESUME,LONG = 0xe7f6,0xe802
SPLIT,CHUNK = 0xff00,0x8000
# TX <= 84. Each row orders the two CLI origins as RESUME, LONG.
FLOORS = dict(recent1537=(1106,1100),broad1537=(1127,1121),
              recent1409=(1190,1184),broad1409=(1295,1289))


def first(delay,correction):
    """First TOP before max(TCNT1 + 128, ...). Zero disables correction."""
    assert 0<=delay<1<<32 and 0<=correction<1<<31
    base = delay if delay<SPLIT else CHUNK
    return min(base,correction) if correction else base


def remaining(delay,correction,sample):
    """Previous long commit with clear final tests and a valid add."""
    assert 0<=sample<=65535-128
    return max(0,delay-max(sample+128,first(delay,correction)))


def bound(pc,earliest,counter):
    """Sufficient live order and signed Z clock at selection of TX."""
    assert pc in (RESUME,LONG) and 0<=counter and 0<earliest
    need = counter+earliest+d.SKEW
    assert need<=CHUNK
    return dict(top=need,minOrder=need+int(pc==RESUME),maxAge=d.ticks(0)-need)


def limits():
    result = {}
    for i,pc in enumerate((RESUME,LONG)):
        path = 106-6*i
        rows = {}
        for name,values in FLOORS.items():
            t = values[i]
            c = d.NOMINAL-d.SKEW-t
            limit = bound(pc,t,c)
            assert limit['top']==3000 and limit['maxAge']==3002
            rows[name] = dict(earliest=t,tx=c,sample=c+d.TX_MIN+path,
                deadlineSample=c+d.TX_MIN+path+185,agePlusTx=c+limit['maxAge'],
                minOrderAtTxLimit=limit['minOrder'])
        result[hex(pc)] = rows
    return result


def split_history():
    """Previous split, current positive remainder and warm FIRST."""
    # Correction can only shorten the provisional chunk. Re-evaluate
    # the warm proof with the three extra local clocks before 0xe7f6.
    base = w.warm(693,10)
    total = base['fromFirst']+3
    assert total+w.s.BO_AGE<4096 and total-w.s.A<w.later.AFTER
    clock = 4+1+374+total
    minimum = remaining(SPLIT,0,61002)
    assert minimum==4150 and remaining(SPLIT,0,32640)==32512
    order = bound(RESUME,max(v[0] for v in FLOORS.values()),clock)
    assert (clock,order['top'],order['maxAge'])==(2843,4142,1860)
    assert order['minOrder']<=minimum
    return dict(previousSample=61002,remaining=minimum,fromFirst=total,
                tx=clock,**order)


def anchors(ins,irq):
    op = partial(d.slots.axes.op,ins)
    for p,r in ((0xe6fe,12),(0xe92e,12)):
        for i in range(4):
            addr = f'0x{0x4ff+i:04x}'
            assert op(p+4*i)==(('lds',f'r{r+i}, {addr}') if p==0xe6fe
                               else ('sts',f'{addr}, r{r+i}'))
    assert [op(p) for p in (0xe77a,0xe77c,0xe77e)]==[
        ('mov','r12, r1'),('mov','r13, r1'),('movw','r14, r12')]
    for p,target in ((0xe7ea,0x3109e),(0xe804,0x30f4e)):
        assert op(p)[0]=='call' and irq['target'](ins[p][2])==target
    assert [op(p) for p in range(0xe818,0xe822,2)]==[
        ('mov','r8, r1'),('ldi','r18, 0x80'),('mov','r9, r18'),
        ('mov','r10, r1'),('mov','r11, r1')]
    assert [op(p) for p in range(0xed1e,0xed26,2)]==[
        ('sbc' if i else 'sub',f'r{i+12}, r{i+24}') for i in range(4)]
    assert op(0xed26)[0]=='rjmp' and irq['target'](ins[0xed26][2])==0xe92e
    assert op(0xe436)==('in','r10, 0x3f') and op(0xe438)==('cli','')


def lead(h,start,sites,cost):
    """The remaining-time path does not use STEP's shorter entry."""
    origin, = (u for u in sites if u[0]==RESUME)
    graph = nx.DiGraph(h.subgraph(nx.ancestors(h,origin)|{origin}))
    def node(pc):
        v, = (u for u in graph if u[0]==pc)
        return v
    first = node(w.FIRST)
    assert nx.is_directed_acyclic_graph(graph)
    for pc in (0xe6fe,0xe702,0xe706,0xe70a,w.FIRST,0xe7c4):
        assert not nx.has_path(nx.restricted_view(graph,[node(pc)],[]),start,origin)
    assert [v[0] for v in graph[node(0xe7c4)]]==[0xe7c8]
    assert not nx.has_path(nx.restricted_view(graph,[node(w.STAMP)],[]),node(w.PULSE),origin)
    assert node(0xe7ea) in nx.ancestors(graph,node(w.PULSE))
    pre = graph.subgraph(nx.ancestors(graph,first)|{first})
    for u,v in pre.edges:
        pre[u][v]['ticks'] = cost(u,v)
    assert not sites & (set(pre)-{first})
    assert nx.dag_longest_path_length(pre,weight='ticks')+8==374
    corridor = w.later.corridor(graph,first,sites,{origin},cost)
    assert nx.dag_longest_path_length(corridor)==696
    assert nx.dag_longest_path_length(corridor,weight='unit')==10


def paths(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    gates = d.slots.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    sample, = (u for u in h if u[0]==0xe83c)
    lead(h,start,sites,cost)
    result = {}
    for i,pc in enumerate((RESUME,LONG)):
        origins = [u for u in sites if u[0]==pc]
        assert len(origins)==1+i
        for u in origins:
            prev, = h.pred[u]
            before, = h.pred[prev]
            assert prev in sites and before in sites
            assert (before[0],prev[0])==((0xe7f2,0xe7f4) if not i else (0xe8f4,0xe8f6))
            assert cost(before,prev)==1 and cost(prev,u)==1+i
            span = (nx.descendants(h,u)&nx.ancestors(h,sample))|{u,sample}
            assert span-blocked=={u}
            graph = nx.DiGraph(h.subgraph(span))
            for a,b in graph.edges:
                graph[a][b]['weight'] = cost(a,b)
            def low(a,b):
                return nx.shortest_path_length(graph,a,b,weight='weight')
            def latest(*omit):
                cut = nx.restricted_view(graph,[p for p in graph if p[0] in omit],[])
                scope = (nx.descendants(cut,u)&nx.ancestors(cut,sample))|{u,sample}
                return nx.dag_longest_path_length(cut.subgraph(scope))
            assert low(u,sample)==106-6*i
            assert min(low(u,v)+low(v,sample) for v in graph if v[0]==0x3108e)==291-6*i
            tail = [latest(*ban)+113 for ban in ((),(0x31090,),(0x31090,0xe818))]
            assert tail==[505-6*i,498-6*i,494-6*i]
            assert 84+tail[0]+128<min(row[i] for row in FLOORS.values())
        result[hex(pc)] = dict(old=tail[0],withoutFallback=tail[1],unsplit=tail[2],
            lastA=w.later.AFTER-(1+i),penultimateA=w.later.AFTER-(2+i)-max(w.s.B))
    return result


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins,irq)
    d.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xe6fe:'r12, 0x0500',0xe92e:'0x0501, r12',0xe81a:'r18, 0x81',
        0xed20:'r13, r26',0xe77e:'r14, r10'})
    common = d.linked(g,start,ins,irq,archive=archive)
    assert common['minTicks']==6002 and w.later.booking.history(ins,irq,g,start)==2321
    assert w.later.late_clock.timer3(ins,irq)==w.T3
    return dict(limits=limits(),prefix=split_history(),paths=paths(g,start,ins,irq),
                conditional=True,releaseProof=False)


if __name__=='__main__':
    source,image = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(g,start,ins,irq,*_):
        print('WAIT_RESUME',linked(g,start,ins,irq,image),flush=True)
    d.solo_tx_phase.run(source,image,follow=inspect)
