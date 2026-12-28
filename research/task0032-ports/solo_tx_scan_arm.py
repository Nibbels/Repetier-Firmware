"""X44 #2995, split failed admission and new direct Z ownership.
Use the three inputs of solo_tx_fg_stop. New Timer1 calls must
belong to the same regular invocation class as in solo_tx_spacing.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_cmp_wait as wait
import solo_tx_fg_stop as prior
import solo_tx_fg_terminal as terminal

chain,dms = prior.chain,prior.dms
ARM = 0x32964
LEVEL = {0x32622:2,0x32624:1,0x32626:0}


def timer(g,start,ins,irq,archive):
    op = partial(dms.axes.op,ins)
    peers,_ = wait.nested(ins,irq,archive)
    def writes(pcs):
        return {p for p in pcs if ins[p][1]=='sts' and op(p)[1].startswith('0x0856,')}
    assert writes(peers)=={0x2223a}
    assert [op(p) for p in (0x2222c,0x22230,0x22232,0x22234,0x22240,0x22242,0x22244,
                             0x22254,0x22256,0x2225a,0x2223a)]==[
        ('lds','r24, 0x0856'),('ldi','r25, 0xff'),('add','r25, r24'),('cpi','r25, 0x03'),
        ('ldi','r25, 0xfa'),('add','r25, r24'),('cpi','r25, 0x02'),('subi','r24, 0x04'),
        ('cpi','r24, 0x02'),('ldi','r24, 0x0a'),('sts','0x0856, r24')]
    for p,q in ((0x22236,0x22240),(0x22246,0x22254),(0x22258,0x2223e),(0x2225c,0x2223a)):
        assert op(p)[0]==('rjmp' if p==0x2225c else 'brcc') and irq['target'](ins[p][2])==q
    for value in (4,10):
        assert (value-1)%256>=3 and (value-6)%256>=2
        assert (value if (value-4)%256>=2 else 10)==10

    # A new regular entry must see direct==0 on either branch of the
    # remainder test. On the zero branch the load is after the first
    # admissions, so include all other vectors in the invariant.
    assert [op(p) for p in (0xe720,0xe724,0xe87a,0xe8b6,0xe886)]==[
        ('lds','r24, 0x0856'),('cpse','r24, r1'),('lds','r28, 0x0856'),
        ('cpse','r28, r1'),('and','r28, r28')]
    gates = {**chain.fresh.solo_adc_idle.FRESH,0xe610:0xe61e,**dms.axes.adc.MOVING}
    assert gates[0xe724]==0xe728 and gates[0xe8b6]==0xe8ba and gates[0xe888]==0xe88a
    # Both register comparisons are checked by pending_entry. Split
    # the complete invocation as in solo_tx_chain, not just at e716.
    for positive,split,tests in (
            (True,{0xe716:0xe718,0xe7c4:0xe7c8},{0xe724}),
            (False,{0xe716:0xe780,0xe7c4:0xe7c6},{0xe8b6,0xe888})):
        choices = gates | split
        view = nx.subgraph_view(g,filter_edge=lambda u,v:u[0] not in tests and
                                  choices.get(u[0],v[0])==v[0])
        h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
        assert nx.is_directed_acyclic_graph(h)
        assert {u[0] for u in h if not h[u]}==tests
        assert not writes({u[0]for u in h})
        load = dms.retire.node(h,0xe720 if positive else 0xe87a)
        assert not {u[0] for u in nx.descendants(nx.restricted_view(h,[load],[]),start)} & tests
        for u in nx.descendants(h,load):
            if u[0] not in tests and not positive:
                assert 'r28' not in op(u[0])[1] or u[0]==0xe886
        print('SCAN_ENTRY',positive,len(h),flush=True)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    assert [op(p) for p in (*LEVEL,0x32962,ARM,0x32968,0x3296a,0x3296e,0x32970)]==[
        ('std','y+4, r21'),('in','r17, 0x3f'),('cli',''),('ldi','r24, 0x04'),
        ('sts','0x0856, r24'),('out','0x3f, r17'),('lds','r24, 0x0856'),
        ('and','r24, r24'),('brne','.+2')]
    assert target(ins[0x32970][2])==0x32974
    assert {k for k,c in contexts.items() for u in c['graph'] if u[1] and u[0][0] in LEVEL}=={(0x32250,1),(0xd70e,1),(0x32982,1)}
    nodes=[(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result=[]
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        def pc(i):
            return nodes[i][0]
        def indices(p):
            return [i for i in range(len(nodes)) if pc(i)==p and nodes[i][2]]
        for p,q in ((0x32622,0x32624),(0x32624,0x32626)):
            assert len(indices(p))==3 and all(not blocked[i] and {pc(j)for j in edges[i]}=={q}for i in indices(p))
        assert not any(blocked[i]for i in indices(0x32626))
        opened=set()
        seen=set()
        def visit(i):
            if i in seen:
                return
            seen.add(i)
            if not blocked[i]:
                opened.add(pc(i))
                return
            assert edges[i]
            for j in edges[i]:
                visit(j)
        for begin in indices(0x32626):
            for i in edges[begin]:
                visit(i)
        arms=[i for i in seen if pc(i)==ARM]
        assert len(arms)==3 and {pc(i) for i in seen if set(arms) & set(edges[i])}=={0x32962}
        assert {pc(j)for i in arms for j in edges[i]}=={0x32968}
        # If armed, 4 and its stopped form 10 both take the branch.
        # Count the LDS after SREG as delayed. The second callee push
        # still provides a seventh guaranteed opening.
        route=(0x3296a,0x3296e,0x32970,0x32974,0x32976,0x32978,0x9df2,0x9df4)
        assert [op(p)[0]for p in route[3:]]==['ldi','ldi','call','push','push']
        assert target(ins[0x32978][2])==0x9df2
        assert not any(blocked[i]for p in route[1:]for i in indices(p))
        at = set(arms)
        for p in (0x32968,*route):
            assert all(edges[i] for i in at)
            assert all(pc(i)==0x32970 or pc(j)!=0x32972 for i in at for j in edges[i])
            at = {j for i in at for j in edges[i] if pc(j)!=0x32972}
            assert at and {pc(i)for i in at}=={p}
        @cache
        def body(key):
            if key not in closed:
                return 0
            c=contexts[key]
            h=c['graph']
            @cache
            def span(u):
                p=u[0][0]
                if not h[u]:
                    return cost(ins[p][1])
                return body(c['calls'].get(u))+4*(p in sites)+max(
                    edge_cycles(ins,cost,target,u[0],v[0])+span(v)for v in h[u])
            return span(c['entry'])
        @cache
        def walk(i,k):
            if not k and not blocked[i]:
                return 0
            p,child,on=nodes[i]
            if p==ARM:
                return None
            tails=[edge_cycles(ins,cost,target,(p,),(pc(j),))+t for j in edges[i]
                   if (t:=walk(j,k-int(not blocked[i]))) is not None]
            if tails:
                return max(tails)+body(child)+4*(p in sites)
            assert edges[i]
        rows={p:tuple(max(walk(i,k)for i in indices(p)) for k in range(1,8)) for p in LEVEL}
        print('SCAN_REJECT',len(seen),sorted(map(hex,opened)),rows,flush=True)
        result.append(rows)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    proof,=result
    assert proof=={0x32622:(2,3,161,163,164,174,176),
                   0x32624:(1,159,161,162,172,174,175),0x32626:(158,160,161,171,173,174,176)}
    return proof


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert set(LEVEL).isdisjoint(adjusted)
    rest = {k:b for k,b in remaining.items() if k[1] not in LEVEL}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        for p,limit in LEVEL.items():
            group = {k:b for k,b in remaining.items() if k[1]==p and (k[0] in dms.NULL)==empty}
            def check(curves):
                result=chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                    allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
                for k,v in result.items():
                    if v & group[k]:
                        rest[k]=rest.get(k,0) | (v & group[k])
            check(proof)
            with patch.object(chain,'walks',partial(terminal.limited,limit=limit)):
                check(table)
    print('SCAN_ARM',name,tx,first,len(remaining)-len(rest),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),
          [(hex(p),hex(q)) for p,q in sorted(rest) if q in LEVEL],'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs=[]
    def capture(*args):
        timer(*args,archive)
        return old_t(*args)
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',fg):
        prior.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
