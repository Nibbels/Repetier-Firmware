"""X44 #2995, pause continuation versus an admitted subsequent Timer1.
Use the same three arguments and invocation classes as solo_tx_guard_entry.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_state as state
import solo_tx_guard_entry as guard

chain,dms = guard.chain,guard.dms
RESUME = {0xe7f4,0xe7f6}
PAUSED = {0x1d58a,0x1d58c}


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    op = partial(dms.axes.op,ins)
    # The predecessor checks the incoming pause byte 12 or 13 at
    # either continuation. No intervening IRQ can turn it into zero.
    assert state.PRUNE == PAUSED
    ctx = contexts[0x1d542,1]
    h = ctx['graph']
    first, = (u for u in h if u[0][0] == 0x1d58a)
    assert first[1] and {(v[0][0],v[1]) for v in h[first]} == {(0x1d58c,1)}
    span = nx.descendants(h,first) | {first}
    assert {u[0][0] for u in span if not h[u]} == {0x1d57c}
    assert nx.is_directed_acyclic_graph(h.subgraph(span))
    # After restoring SREG there are at least seven more open instructions
    # in the same foreground context, even when resuming directly at CLI.
    tail = (0x1d5ac,*range(0x1d568,0x1d57e,2))
    for p,q in zip(tail,tail[1:]):
        u, = (u for u in span if u[0][0] == p)
        assert u[1] and {v[0][0] for v in h[u]} == {q}
        assert op(p)[0] == ('rjmp' if p == 0x1d5ac else 'pop')
    assert op(0x1d5aa) == ('out','0x3f, r17')
    assert not nx.has_path(nx.restricted_view(h,[u for u in span if u[0][0]==tail[0]],[]),
                           first,next(u for u in span if u[0][0]==tail[-1]))
    calls = {ctx['calls'][u] for u in span if u in ctx['calls']}
    assert calls == {(0x2eeb0,0),(0x179aa,0)}
    pcs = {u[0][0] for u in span}
    visited = set()
    while calls:
        child = calls.pop()
        assert child in closed
        visited.add(child)
        c = contexts[child]
        pcs.update(u[0][0] for u in c['graph'])
        calls |= set(c['calls'].values()) - visited
    assert len(visited) == 4
    assert not {ins[p][1] for p in pcs} & {'st','std','xch','lac','las','lat'}
    assert {p for p in pcs if op(p)[0]=='sts' and op(p)[1].startswith('0x0a6a,')} == {0x1d5a6}
    assert [op(p) for p in (0x1d5a4,0x1d80a,0x1d5a6)] == [
        ('ldi','r24, 0x07'),('ldi','r24, 0x06'),('sts','0x0a6a, r24')]
    for p,pred in ((0x1d5a6,{0x1d5a4,0x1d80c}),(0x1d80c,{0x1d80a})):
        assert {v[0][0] for u in span if u[0][0]==p for v in h.pred[u]} == pred
    assert op(0x1d80c)[0]=='rjmp' and target(ins[0x1d80c][2]) == 0x1d5a6


def timer(g,start,ins,irq,archive):
    op = partial(dms.axes.op,ins)
    # state.validate already verifies that the old Timer1 can only write
    # 1 or 2 into the pause byte. Recheck the six nested vectors here.
    peers,_ = guard.wait.nested(ins,irq,archive)
    def protected(pcs):
        return {p for p in pcs if ins[p][1]=='sts' and
                int(op(p)[1].split(',')[0],16) in (0xaa2,0xa6a)}
    assert not protected(peers)
    assert protected({u[0] for u in g}) == {0x246e6,0x246f2,0x1a112}
    gates = chain.spacing.fresh.solo_adc_idle.FRESH | dms.axes.adc.MOVING | {0xe610:0xe61e}
    assert gates[0xe638] == 0xe63a and gates[0xe72e] == 0xe780 and gates[0xe8c0] == 0xe8c2
    assert op(0xe632) == op(0xe87e) == ('lds','r24, 0x0aa2')
    assert op(0xe636) == op(0xe882) == op(0xe72c) == op(0xe8be) == ('and','r24, r24')
    assert op(0xe728) == op(0xe8ba) == ('lds','r24, 0x0a6a')
    for pc,name,dest in ((0xe638,'brne',0xe63c),(0xe716,'breq',0xe780),(0xe72e,'breq',0xe780),
                         (0xe7c4,'brne',0xe7c8),(0xe884,'breq',0xe8ae),(0xe8c0,'brne',0xe8c4)):
        assert ins[pc][1] == name and irq['target'](ins[pc][2]) == dest
    mask = irq['admission_blocked_states'](g,ins)
    for positive,check,count in ((True,0xe72e,109),(False,0xe8c0,142)):
        # As in spacing and fresh, r12..15 govern both wait comparisons.
        # With zero remainder, the terminal byte read by e638 is still
        # zero at e884. The only possible nested services preserve it.
        rule = gates | ({0xe716:0xe718} if positive else
                        {0xe716:0xe780,0xe7c4:0xe7c6,0xe884:0xe8ae})
        view = nx.subgraph_view(g,filter_edge=lambda u,v:u[0]!=check and rule.get(u[0],v[0])==v[0])
        h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
        assert len(h) == count and nx.is_directed_acyclic_graph(h)
        end, = (u for u in h if not h[u])
        assert end[0] == check and {u[0] for u in h if u not in mask} == (
            set() if positive else {0xe7a4,0xe7a6,0xe7a8,0xe7ba})
        pcs = {u[0] for u in h}
        assert not protected(pcs)
        assert not {ins[p][1] for p in pcs} & {'st','std','xch','lac','las','lat'}
        assert {p for p in pcs if ins[p][1] not in ('push','cp','cpc') and
                op(p)[1].split(',')[0] in ('r1','r12','r13','r14','r15')} == {
                    0xe5c2,0xe6fe,0xe702,0xe706,0xe70a}
        loads = (0xe728,) if positive else (0xe87e,0xe8ba)
        for p in (0xe632,0xe638,0xe716,*loads):
            assert not nx.has_path(nx.restricted_view(h,[u for u in h if u[0]==p],[]),start,end)
    print('CMP_REPEAT_ENTRY',109,142,flush=True)
    return PAUSED


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert proof == PAUSED and proof.isdisjoint(adjusted)
    selected = {k:b for k,b in remaining.items() if k[1] in proof and k[0] in RESUME}
    assert RESUME.isdisjoint(dms.NULL)
    # The old Timer1 may still return after zero or one further opening.
    # Until selection seven, only foreground work can follow that RETI
    # within the assumed class. Keep all other services and their phases.
    def foreground_only(row,*args,**kwargs):
        yield tuple(row)
    with patch.object(chain,'walks',foreground_only):
        result = chain.check(selected,rows,prices,table,*fresh,costs,gap,pending,
                             allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
    assert not result
    rest = {k:b for k,b in remaining.items() if k not in selected}
    print('CMP_REPEAT',name,tx,first,len(selected),len(remaining),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def capture(*args):
        proofs.append(timer(*args,archive))
        return old_t(*args)
    def inspect(curves,*args):
        foreground(*args)
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',inspect):
        guard.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
