"""X44 #2995, repeat old Timer1 stop and pause tests in the foreground.

Same three inputs as solo_tx_dms_tail. No change to Timer1 time budgets.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_dms_tail as tail

dms, chain = tail.dms, tail.chain
PRUNE = {0x1d58a,0x1d58c}
SHORT = {0x1d588,0x27452,0x27458,0x2745a,0x2745c}
CHECKED = {0xe7a8,0xe802,0xe8f4,0xe8f6,0xe8f8,0xec24,0xec26,
           0x28454,0x2ca4e,0x2d216,0x31464,0x31478,0x3147c}


def validate(g,start,ins,irq):
    from pwm_sample_state import SKIP
    op = lambda pc: dms.axes.op(ins,pc)
    def branch(pc,name,dest):
        assert ins[pc][1] == name and irq['target'](ins[pc][2]) == dest

    def stores(pcs,addr):
        return {p for p in pcs if ins[p][1] == 'sts' and op(p)[1].startswith(addr+',')}

    # Include the whole Timer1 graph, even potential intervening calls
    # outside the MOVING projection. No ISR can start stop braking or
    # turn a nonzero pause or nonzero terminal byte back into zero.
    seen,todo = set(),[4*v for v in (21,22,23,25,26,32)]
    while todo:
        pc = todo.pop()
        if pc in seen:
            continue
        seen.add(pc)
        width,name,args = ins[pc]
        if name in ('reti','ret'):
            continue
        assert name not in ('icall','eicall','ijmp','eijmp','xch','lac','las','lat')
        if name in ('call','rcall','jmp','rjmp') or name.startswith('br'):
            todo.append(irq['target'](args))
            if name in ('jmp','rjmp'):
                continue
        todo.append(pc+width)
        if name in SKIP:
            todo.append(pc+width+ins[pc+width][0])
    assert len(seen) == 1218
    for addr,writes in (('0x0a9d',set()),('0x0aa2',{0x246e6,0x246f2}),('0x0a6a',{0x1a112})):
        assert not stores(seen,addr) and stores({u[0] for u in g},addr) == writes
    def before(graph,p):
        return {v[0] for u in graph if u[0] == p for v in graph.pred[u]}
    for p,value in ((0x246e6,2),(0x246f2,1)):
        assert before(g,p) == {p-2} and op(p-2) == ('ldi',f'r24, 0x{value:02x}')
        assert op(p) == ('sts','0x0aa2, r24')
    assert before(g,0x1a112) == {0x1a10e,0x1a110}
    assert [op(p) for p in (0x1a10a,0x1a10c,0x1a110,0x1a112)] == [
        ('ldi','r24, 0x01'),('cpi','r29, 0x01'),('ldi','r24, 0x02'),('sts','0x0a6a, r24')]
    branch(0x1a10e,'brne',0x1a112)
    assert before(g,0x1a10e)=={0x1a10c} and before(g,0x1a10c)=={0x1a10a}

    # stopBraking iff phase 7 or 8 and terminal outside 1..6.
    assert [op(p) for p in (0x2ed92,0x2ed96,0x2ed9a,0x2ed9c,0x2eda0,0x2eda2,0x2eda4,0x2eda8)] == [
        ('lds','r25, 0x0a9d'),('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),
        ('subi','r25, 0x07'),('ldi','r24, 0x01'),('cpi','r25, 0x02'),('ldi','r24, 0x00')]
    branch(0x2ed9e,'brcs',0x2eda8)
    branch(0x2eda6,'brcs',0x2edaa)
    for p in (0xe8ae,0xece8,0x2745e):
        branch(p,'call',0x2ed92)
    assert op(0xe8ba)==op(0xecf0)==('lds','r24, 0x0a6a')
    assert op(0xe8be)==('and','r24, r24')
    assert op(0xe87e)==op(0xec28)==('lds','r24, 0x0aa2')
    assert op(0xe882)==('and','r24, r24') and op(0xec2c)==('cpse','r24, r1')
    branch(0xe884,'breq',0xe8ae)
    gates = dms.axes.adc.MOVING
    assert {p:gates[p] for p in (0xe8b2,0xe8c0,0xecec,0xecf4)} == {
        0xe8b2:0xe8b6,0xe8c0:0xe8c2,0xecec:0xecf0,0xecf4:0xecf8}
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    assert not nx.has_path(nx.restricted_view(h,[dms.retire.node(h,0xe8b2)],[]),
                           start,dms.retire.node(h,0xe8c0))
    assert before(h,0xecf4) == {0xecf0} and before(h,0xecf0) == {0xecec}
    # Avoid both complete tests. Any remaining visit to ec2c must have
    # read nonzero at e87e, so the CMP wait edge is impossible there.
    bypass = nx.restricted_view(h,[dms.retire.node(h,p) for p in (0xe8c0,0xecec)],[])
    nonzero = (dms.retire.node(h,0xe884),dms.retire.node(h,0xe886))
    assert not nx.has_path(nx.restricted_view(bypass,[],[nonzero]),start,dms.retire.node(h,0xec2c))
    wait = (dms.retire.node(h,0xec2c),dms.retire.node(h,0xec30))
    bypass = nx.restricted_view(bypass,[],[wait])
    sub = nx.DiGraph(bypass.subgraph(nx.descendants(bypass,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    rets = {u for u in sub if ins[u[0]][1] == 'reti'}
    distance = nx.multi_source_dijkstra_path_length(sub.reverse(copy=False),rets,
                                                    weight=lambda v,u,data:int(v not in blocked))
    sites = {u for u in h if u[-1] and any(ins[v[0]][1] != 'sei' for v in h.pred[u])}
    assert CHECKED <= {u[0] for u in sites}
    assert {(u[0],distance[u]) for u in sites if u in distance and
            u[0] in CHECKED|{0xe7f4,0xe7f6}} == {(0xe7a8,7),(0xe7f4,1),(0xe7f6,0)}
    print('FG_STATE_TIMER',len(CHECKED),flush=True)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = lambda pc: dms.axes.op(ins,pc)
    graph = contexts[0x1d542,1]['graph']
    path = (0x1d556,0x1d55a,0x1d55c,0x1d55e,0x1d57e,0x1d580,0x1d582,
            0x1d584,0x1d586,0x1d588,0x1d58a,0x1d58c)
    for p,q in zip(path,path[1:]):
        assert {v[0][0] for u in graph if u[0][0]==q for v in graph.pred[u]} == {p}
    assert op(path[0])==('lds','r24, 0x0a6a')
    assert all(ins[p][1] in ('cpi','brcc','brcs','breq') for p in path[1:7])
    assert op(0x1d584)==('subi','r24, 0x0c') and op(0x1d586)==('cpi','r24, 0x02')
    assert {v for v in range(256) if ((v-12)&255)<2} == {12,13}
    assert op(0x27462)==('and','r24, r24')
    gates = {0x27464:0x2748e,0x1d588:0x1d568}
    for p,name in ((0x27464,'breq'),(0x1d588,'brcc')):
        assert ins[p][1]==name and target(ins[p][2])==gates[p]
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result = {}
    def observe(edges,blocked,charges,limit):
        assert limit==7 and len(edges)==len(nodes)==107545
        @cache
        def walk(i,k):
            if k==0 and not blocked[i]:
                return 0
            pc,child,_ = nodes[i]
            return closed.get(child,0)+4*(pc in sites)+max(
                edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+walk(j,k-int(not blocked[i]))
                for j in edges[i] if gates.get(pc,nodes[j][0])==nodes[j][0])
        for p in SHORT|PRUNE:
            i, = (i for i,(pc,_,on) in enumerate(nodes) if on and pc == p)
            if p in SHORT:
                result[p] = tuple(walk(i,k) for k in range(1,8))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    assert result[0x1d588] == (2,4,6,8,10,12,14)
    assert max(map(max,result.values())) == 43
    print('FG_STATE_SHORT',[(hex(p),r) for p,r in sorted(result.items())],flush=True)
    return result


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def timer(*args):
        validate(*args)
        return old_t(*args)
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
              costs,inside,gap,pending):
        reduced, = proofs
        chosen = {k:b for k,b in remaining.items() if k[0] in CHECKED and k[1] in PRUNE|SHORT}
        # Only the returning histories change. The earlier analysis
        # covers the complete seven-selection prefix in the old Timer1.
        for cleared,entry in ((False,fresh),(True,(short,{}))):
            subset = {k:b for k,b in chosen.items() if (k[0] in dms.NULL)==cleared and k[1] in SHORT}
            caps = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in reduced.items()}
            assert not chain.check(subset,rows,prices,caps,*entry,costs,gap,pending,
                         allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        rest = {k:b for k,b in remaining.items() if k not in chosen}
        n = sum(q in PRUNE for p,q in chosen)
        print('FG_STATE',name,tx,first,n,len(chosen)-n,chain.counts(rest),
              sum(b.bit_count()for b in rest.values()),'releaseProof=False',flush=True)
        if (name,tx,first)==('broad',84,1):
            assert (len(remaining),n,len(chosen),len(rest)) == (721,17,59,662)
        if follow:
            follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    with patch.object(dms.moving,'timer',timer),patch.object(dms.moving,'foreground',fg):
        tail.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
