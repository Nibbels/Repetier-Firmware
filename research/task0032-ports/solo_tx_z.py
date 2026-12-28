"""X44 #2995, TX at the queue gates. After solo_adc_z.py and solo_tx_queue.py."""
from pathlib import Path
import sys

import networkx as nx

import solo_adc_z as z
from solo_tx_edges import FAST, ACTIVE, IDLE

adc = z.adc
queue = adc.queue
FIRST, SECOND = 0xe7a8,0xec26
X = {0x2d354:0x2d356,0x2d59c:0x2d5a0,0x2d5b8:0x2d5bc}
Y = {0x2d35e:0x2d362,0x2d392:0x2d396,0x2d3ae:0x2d3b2}
Z = {0x2d802:0x2d806}
E = {0x2dc8e:0x2dc92}
PURE = {0x2d354:0x2d358,0x2d35e:0x2d360,0x2d802:0x2d804,0x2dbfa:0x2dbfc}
READY = {0x310c4:0x310c8}


def slot(h,first,ins,irq):
    """The first slot test found null on every history visiting ec26."""
    def node(pc):
        u, = (u for u in h if u[0]==pc)
        return u
    load,empty,site,later = map(node,(0xebe0,0xec0e,SECOND,0x313d8))
    assert {u[0] for u in h.pred[empty]}=={0xebea}
    assert not nx.has_path(nx.restricted_view(h,[empty],[]),first,site)
    assert not nx.has_path(h,later,site)
    assert nx.has_path(h,site,later)
    assert not nx.has_path(nx.restricted_view(h,[node(0x313ce)],[]),site,later)
    assert not nx.has_path(nx.restricted_view(h,[node(0x313d2)],[]),site,later)
    for pc,name,args in ((0xebe0,'lds','r24, 0x168b'),(0xebe4,'lds','r25, 0x168c'),
                         (0xebe8,'or','r24, r25')):
        assert z.phase.operation(ins,pc)==(name,args)
        assert not nx.has_path(nx.restricted_view(h,[node(pc)],[]),first,site)
    assert ins[0xebea][1]=='breq' and irq['target'](ins[0xebea][2])==0xec0e
    assert {u[0] for u in h[later]}=={0x313da,0x313dc}
    between = nx.descendants(h,load) & nx.ancestors(h,later)
    assert len(between)==674
    for u in between:
        op,arg=z.phase.operation(ins,u[0])
        assert op not in ('st','std','xch','lac','las','lat')
        if op=='sts':
            assert not arg.startswith(('0x168b,','0x168c,'))


def price(h,site,costs,blocked,reverse,entries,forced):
    """The same admission recurrence and fresh bound as solo_tx_edges."""
    start, = (u for u in h if u[0]==site)
    relevant = nx.descendants(h,start) | {start}
    order = [u for u in reverse if u in relevant]
    arcs = {u:[(v,costs[u,v]) for v in h[u]] for u in relevant}
    assert all(arcs[u] or u in blocked for u in relevant)
    last = dict.fromkeys(relevant,0)
    row=[]
    for k in range(7):
        fresh=max([FAST[k]]+[FAST[j]+p[k-j] for j in range(k+1) for p in (ACTIVE,IDLE)])
        now = {u:last[u] for u in relevant if u not in blocked}
        marked = {}
        def step(u):
            return max((c+now[v] for v,c in arcs[u]),default=5+fresh)
        for u in order:
            if u in forced:
                test,child=forced[u]
                marked[u]=max(c+(marked[v] if forced.get(v)==forced[u] else now[v])
                              for v,c in arcs[u] if u[0]!=test or v[0]==child)
            now[u]=marked[u] if u in entries else step(u)
        last={u:now[u] if u in blocked else step(u) for u in relevant}
        row.append(last[start])
    return tuple(row)


def prefixes(g,ins,irq,prior,gate):
    from pwm_sample_state import edge_cycles
    assert int(gate['exclusiveRecheckInstructions'][-1],16)==0xe7ba
    z.nested(ins,irq)
    first, = (u for u in g if u[0]==adc.OPEN)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,first) | {first}))
    slot(h,first,ins,irq)
    retry = {u for u in h if u[0] in z.RETRY}
    test = z.check_slot(h,first,ins,irq,retry)
    blocked=irq['admission_blocked_states'](g,ins)
    reverse=list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    entries,forced=queue.edges.implications(g,ins,irq,reverse)
    queue.extend(adc.MOVING,g,ins,irq,reverse,entries,forced)
    costs={(u,v):edge_cycles(ins,irq['cost'],irq['target'],u,v) for u,v in h.edges}
    assert {ins[u[0]][1] for u in h if not h[u]}=={'reti'}
    def bound(graph,pc):
        row=price(graph,pc,costs,blocked,reverse,entries,forced)
        assert all(t<=p for t,p in zip(row,prior[pc],strict=True))
        return row

    null = h.copy()
    null.remove_edges_from([(u,v) for u,v in h.edges if u[0]==0x313d8 and v[0]==0x313da])
    second=bound(null,SECOND)
    print('TX_Z_NULL',second,flush=True)
    again = z.through_retry(h,retry)
    other, = (v for v in again[test] if v[0]==0x30fc0)
    again.remove_edge(test,other)
    rows=[bound(again,FIRST)]
    print('TX_Z_RETRY',rows[0],flush=True)

    # Only non-retry executions need one of the conditions below.
    h.remove_nodes_from(retry)
    assert {ins[u[0]][1] for u in h if not h[u]}=={'reti'}
    for pc,name,args in ((0x2d35e,'sbrs','r24, 5'),(0x2d392,'sbrs','r27, 7'),
                         (0x2d3ae,'sbrs','r27, 7'),(0x2d802,'sbrs','r24, 6'),
                         (0x2dc8e,'sbrs','r18, 7'),(0x2dbf8,'andi','r24, 0x30')):
        assert z.phase.operation(ins,pc)==(name,args)
    assert ins[0x2dbfa][1]=='brne' and irq['target'](ins[0x2dbfa][2])==0x2dbfe
    for name,ch in zip(('X','Y','Z','E','pure','ready'),(X,Y,Z,E,PURE,READY),strict=True):
        remove=[(u,v) for u,v in h.edges if ch.get(u[0],v[0])!=v[0]]
        assert {u[0] for u,v in remove}==set(ch)
        h.remove_edges_from(remove)
        assert all(h[u] for u,v in remove)
        row=bound(h,FIRST)
        rows.append(row)
        print('TX_Z',name,row,flush=True)
        h.add_edges_from(remove)
    result={FIRST:tuple(map(max,zip(*rows,strict=True))),SECOND:second}
    assert rows[0]==(175,746,752,758,923,1006,1433)
    assert rows[1:6]==[(619,638,685,796,879,1306,1325)]*5
    assert rows[6]==(619,789,800,802,879,1306,1325)
    assert result=={FIRST:(619,789,800,802,923,1306,1433),
                    SECOND:(827,833,839,1004,1087,1514,1520)}
    print('TX_Z_TOTAL',{hex(k):v for k,v in result.items()},flush=True)
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    def inspect(g,start,ins,irq,gate,prior,passed):
        prefixes(g,ins,irq,prior,gate)
    queue.phase.run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), follow=inspect)
