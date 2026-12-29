"""X44 #2995, duration to the first NOP of an old Timer1 reaching STEP.

Requires the same MOVING gates, nested register and object invariants as
the first TX proof. The shorter entry excludes the call at 0xe604.
"""
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_uart as uart
import solo_tx_cmp_wait as wait
from joint import late, timer

FIRST,STEP = late.ready.ENTRY,late.ready.STEP
TESTS = (0xe888,0xe8c0)


def anchors(ins,irq):
    op = partial(late.op,ins)
    for p,name,q in ((0xe602,'breq',0xe608),(0xe604,'call',0xdb4e),
                     (0xe638,'brne',0xe63c),(0xe6f4,'call',0xe582),
                     (0xe58a,'breq',0xe590),(0xe58e,'brne',0xe5b6),
                     (0xe6fa,'brne',0xe6fe),(0xe716,'breq',0xe780),
                     (0xe718,'call',0x2ed92),(0xe8ae,'call',0x2ed92),
                     (0xe72e,'breq',0xe780),(0xe7c4,'brne',0xe7c8),
                     (0xe884,'breq',0xe8ae),(0xe8c0,'brne',0xe8c4),
                     (0xe888,'brne',0xe88c),(0x2224e,'rjmp',0x2223a),
                     (0x22252,'rjmp',0x2223a),(0x2225c,'rjmp',0x2223a)):
        assert op(p)[0]==name and irq['target'](ins[p][2])==q
    assert [op(p) for p in (0xe632,0xe636,0xe6f8,0xe582,0xe586,0xe588,
                             0xe58c,0xe5b6,0xe5b8)]==[
        ('lds','r24, 0x0aa2'),('and','r24, r24'),('and','r24, r24'),
        ('lds','r24, 0x0856'),('andi','r24, 0xfd'),('cpi','r24, 0x04'),
        ('cpi','r24, 0x08'),('ldi','r24, 0x00'),('ret','')]
    assert [op(p) for p in (0xe720,0xe724,0xe71c,0xe87a,0xe886,0xe8b6,0xe5c2)]==[
        ('lds','r24, 0x0856'),('cpse','r24, r1'),('cpse','r24, r1'),
        ('lds','r28, 0x0856'),('and','r28, r28'),('cpse','r28, r1'),('eor','r1, r1')]
    assert [op(p) for p in (0x2ed92,0x2ed96,0xe87e,0xe882,0xe8b2)]==[
        ('lds','r25, 0x0a9d'),('lds','r24, 0x0aa2'),('lds','r24, 0x0aa2'),
        ('and','r24, r24'),('cpse','r24, r1')]
    assert op(0xe728)==op(0xe8ba)==('lds','r24, 0x0a6a')
    assert op(0xe72c)==op(0xe8be)==('and','r24, r24')
    assert all(op(p)[0] in ('subi','cpi','brcs','ldi','ret')
               for p in range(0x2ed9a,0x2edac,2))
    for base in (0xe70e,0xe7bc):
        assert [op(base+2*i) for i in range(4)]==[
            ('cpc' if i else 'cp',f'r{i+12}, r1') for i in range(4)]
    assert [op(p) for p in (0xdb5c,0xdb5e,0xdb60,0xdb62)]==[
        ('ldi','r30, 0xec'),('ldi','r31, 0x07'),('st','z, r1'),('std','z+1, r1')]
    assert op(0x2223a)==('sts','0x0856, r24')
    assert [op(p) for p in (0x22238,0x2224c,0x22250,0x2225a)]==[
        ('ldi',f'r24, 0x{v:02x}') for v in (3,9,8,10)]


def linked(g,start,ins,irq,archive):
    from pwm_sample_state import edge_cycles
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins,irq)
    uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xe632:'r24, 0x0aa1',0xe582:'r24, 0x0857',0xe5b6:'r24, 0x01',
        0xe720:'r25, 0x0856',0xe728:'r24, 0x0a69',0xe7c0:'r13, r1',
        0xe87a:'r28, 0x0855',0xe8b6:'r28, r2',0x2225a:'r24, 0x00'})
    op = partial(late.op,ins)
    gates = late.ready.adc.MOVING
    assert (gates[0xe888],gates[0xe8b6])==(0xe88a,0xe8ba)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    step, = (u for u in g if u[0]==STEP)
    scope = (nx.ancestors(view,step)|{step}) & (nx.descendants(view,start)|{start})
    graph = nx.DiGraph(view.subgraph(scope))
    assert nx.is_directed_acyclic_graph(graph)
    cut = nx.subgraph_view(graph,filter_edge=lambda u,v:u[0] not in TESTS)
    h = nx.DiGraph(cut.subgraph(nx.descendants(cut,start)|{start}))
    assert {u[0] for u in h if not h[u]}==set(TESTS)
    pcs = {u[0] for u in h}

    def node(pc):
        u, = (v for v in h if v[0]==pc)
        return u

    def through(begin,end,p):
        assert nx.has_path(h,begin,end)
        assert not nx.has_path(nx.restricted_view(h,[node(p)],[]),begin,end)

    # Every arrival sees direct==0. A nested stopDirectMove may change
    # a nonzero state to another nonzero state, never to zero.
    peers,_ = wait.nested(ins,irq,archive)
    def stores(address,points):
        return {p for p in points if ins[p][1]=='sts' and op(p)[1].startswith(address+',')}
    assert stores('0x0856',peers)=={0x2223a} and not stores('0x0856',pcs)
    assert all(not stores(a,peers|pcs) for a in ('0x0aa2','0x0a9d','0x0a6a'))
    assert {p for p in pcs if ins[p][1] in ('st','std','xch','lac','las','lat')}=={0xdb60,0xdb62}
    for pc in (0x22238,0x2224c,0x22250,0x2225a):
        assert pc in peers
    assert {p for p in peers if ins[p][1] in ('call','rcall','jmp','rjmp')
            or ins[p][1].startswith('br') if irq['target'](ins[p][2])==0x2223a}=={
                0x2224e,0x22252,0x2225c}
    load = node(0xe87a)
    for end in map(node,TESTS):
        through(start,end,0xe87a)
    assert all('r28' not in op(u[0])[1] or u[0] in (0xe886,0xe8b6)
               for u in nx.descendants(h,load))
    # With direct==0 the mechanical retreat query returns zero. Its
    # failure exits before STEP. Thus the old job byte must have been zero.
    first = node(FIRST)
    for p in (0xe632,0xe638,0xe716):
        through(start,first,p)
    through(node(0xe63c),first,0xe582)
    assert {v[0] for v in h[node(0xe6fa)]}=={0xe6fe}
    assert [v[0] for v in h[node(0xe5b8)]]==[0xe6f8]
    # The same zero terminal byte forces the second stopBraking query
    # and both tests of direct and pause. The MOVING edges require all
    # three to be clear. Every read at the earlier query agrees.
    assert gates[0xe8b2]==0xe8b6 and gates[0xe8c0]==0xe8c2
    for p in (0xe87e,0xe884):
        through(load,node(0xe888),p)
    for p in (0xe8ae,0xe8b2,0xe8b6,0xe8ba):
        through(load,node(0xe8c0),p)
    assert [u[0] for u in h[node(0xe884)] if u[0]!=0xe886]==[0xe8ae]
    # Therefore e730 cannot call suspendQueuedEnergy to cancel an
    # earlier positive wait. Both CP chains see the same word.
    through(first,load,0xe7c4)
    assert [v[0] for v in h[node(0xe7c4)]]==[0xe7c6]
    assert {p for p in pcs if ins[p][1] not in ('push','cp','cpc') and
            op(p)[1].split(',')[0] in ('r1','r12','r13','r14','r15')}=={
                0xe5c2,0xe6fe,0xe702,0xe706,0xe70a,0xe77a,0xe77c,0xe77e}
    for p in (0xe77a,0xe77c,0xe77e):
        through(start,node(p),0xe730)
    assert {u[0] for u in h.pred[node(0xe730)]}=={0xe71e,0xe726,0xe72e}
    assert [v[0] for v in h[node(0xe71c)] if v[0]!=0xe71e]==[0xe720]
    assert [v[0] for v in h[node(0xe724)] if v[0]!=0xe726]==[0xe728]
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def latest(*omit):
        ticks = {start:timer.ENTRY}
        for v in nx.topological_sort(h):
            if v==start or v[0] in omit:
                continue
            terms = [ticks[u]+cost(u,v) for u in h.pred[v] if u in ticks]
            if terms:
                ticks[v] = max(terms)
        return ticks[first]
    assert timer.ENTRY==8 and latest()==374 and latest(0xe718)==239
    all_paths = latest(0xe718,0xe63c)
    clear = latest(0xe718,0xe63c,0xe604)
    assert (all_paths,clear)==(196,170)
    return dict(first=all_paths,clear=clear,terminal=0)


if __name__=='__main__':
    source,image = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(g,start,ins,irq,*_):
        print('STEP_ENTRY',linked(g,start,ins,irq,image),'releaseProof=False')
    late.ready.phase.run(source,image,follow=inspect)
