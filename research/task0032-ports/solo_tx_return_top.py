"""Verify the Timer1 programming cut for solo_tx_return_window (two inputs).
Supply a clean 1b16d032 checkout and #2995, with assertions enabled.
"""
from pathlib import Path
import sys
import networkx as nx
import solo_tx_return_window as window

arm = window.joint.previous


def verify(g,start,ins,irq,*args):
    gates = arm.rearm.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    assert len(h)==30531
    op = lambda p:arm.arm.idle.operation(ins,p)
    install = (0xe784,0xe786,0xe78a,0xe78c,0xe78e,0xe792,0xe7a0)
    assert [op(p) for p in install]==[
        ('andi','r24, 0xfd'),('sts','0x006f, r24'),('ldi','r24, 0x48'),
        ('ldi','r25, 0xee'),('sts','0x0089, r25'),('sts','0x0088, r24'),('sei','')]
    assert 0xee48==61000
    origins = {u for u in h if u[-1] and u[0] in window.TICKS
               and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    assert {u[0] for u in origins}==window.TICKS.keys()
    # Check every incoming path, including all instances of retireFront.
    dominates = nx.immediate_dominators(h,start)
    for u in origins:
        path = []
        while u!=start:
            path.append(u[0])
            u = dominates[u]
        assert [p for p in reversed(path) if p in install]==list(install)
    for a,b in zip(install[:5],install[1:6]):
        node, = (u for u in h if u[0]==a)
        assert [v[0] for v in h[node]]==[b]

    # The same two unsigned MAX sequences as in the multi-entry audit.
    assert window.chain.spacing.tail(h,origins,ins,irq)==13
    entry, = (u for u in h if u[0]==0xe7a0)
    post = nx.descendants(h,entry)|{entry}
    def writes(u):
        m,args = op(u[0])
        return (m=='sts' and args.split(',')[0] in
                ('0x0036','0x0080','0x0081','0x0084','0x0085','0x0088','0x0089')
                or m=='out' and args.startswith('0x16,'))
    assert {u[0] for u in post if writes(u)}=={0xe850,0xe854,0xe90e,0xe912}
    assert not any(writes(u) for o in origins for u in nx.ancestors(h,o) & post)
    commits = {u for u in post if u[0] in (0xe854,0xe912)}
    assert {u[0] for u in commits}=={0xe854,0xe912}
    assert len(commits)==4 and len(origins)==9
    # In a j=0 return there is no optional admission hidden in the tail.
    blocked = irq['admission_blocked_states'](g,ins)
    counts = {}
    for u in origins:
        assert op(u[0])==('cli','')
        masked = h.subgraph((blocked & post)|{u})
        reach = nx.descendants(masked,u)
        ends = {v for v in reach if ins[v[0]][1]=='reti'}
        for v in ends:
            assert all(not w[-1] for w in reach & nx.ancestors(masked,v))
        counts[u[0]] = counts.get(u[0],0) + bool(ends)
    assert counts=={0xe7f6:1,0xe802:2,0xec26:1,0x28454:3},counts
    for u in commits:
        assert nx.descendants(h,u).isdisjoint(commits)
        assert not any(v[-1] for v in nx.descendants(h,u))
    print('RETURN_TOP',len(origins),len(post),sorted(hex(u[0]) for u in commits),
          'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    arm.rearm.phase.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=verify)
