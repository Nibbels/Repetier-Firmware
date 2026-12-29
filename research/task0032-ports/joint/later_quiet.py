"""X44 #2995. Bound A when B may also follow it between two TX selections."""
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_cooldown as cooldown
from joint import later_pwm as pwm

again,later = pwm.again,pwm.later
WAIT,WARM,RESUME,LONG = again.WAIT,again.WARM,again.RESUME,again.LONG
QUIET = {0x310f0:0x310f2,0x1feb2:0x1fecc,0x31108:0x31114,0xec84:0xec86}
OWN = {WAIT:174,RESUME:177,WARM:326}
TAIL = {WARM:[0,5,7,8,10,11,13,162],LONG:[0,2,3,4,5,6,7,8]}
BYTE = later.BYTE
MIN_RX = 66


def equality(h,ins,irq,blocked):
    """Both paths in stepSlowedZCompensation see equal 32-bit Z values."""
    op = partial(later.late.op,ins)
    target = irq['target']
    def chain(path):
        # No jump into the middle of a load/compare or return.
        for pc,prev in zip(path[1:],path):
            points = [u for u in h if u[0]==pc]
            assert points and set(points)<=blocked
            assert {v[0] for u in points for v in h.pred[u]}=={prev}
    for base,r in ((0x310c8,8),(0x1fe8a,20)):
        reads = list(range(base,base+32,4))
        delta = list(range(base+32,base+42,2))
        assert [op(p) for p in reads]==[
            ('lds',f'r{i+reg}, 0x{addr+i:04x}') for reg,addr in ((r,0x46a),(24,0x46e)) for i in range(4)]
        assert [op(p) for p in delta[:-1]]==[
            ('sbc' if i else 'sub',f'r{i+r}, r{i+24}') for i in range(4)]
        chain(reads+delta)
    assert [op(p) for p in (0x310f0,0x31102,0x1feb2,0x1fecc,0x1fece,0x31106,0x31108)]==[
        ('brne','.+54'),('call','0x1fe8a'),('breq','.+24'),('ldi','r24, 0x00'),
        ('ret',''),('and','r24, r24'),('breq','.+10')]
    chain([0x31102,0x1fe8a])
    chain([0x1feb2,0x1fecc,0x1fece,0x31106,0x31108])
    assert [target(ins[p][2]) for p in (0x31102,0x1feb2,0x31108)]==[0x1fe8a,0x1fecc,0x31114]
    assert [op(p) for p in range(0x31114,0x31128,2)]==[
        *(('pop',f'r{r}') for r in (28,*range(15,7,-1))),('ret','')]
    for u in h:
        if u[0] in (0x1fece,0x31126):
            v, = h[u]
            assert v[0]==u[1][-1] and u[1][:-1]==v[1]


def linked(g,start,ins,irq,archive):
    """Reuse the checked moving graph, the sender and the common PWM raster."""
    from pwm_sample_state import edge_cycles
    code = later.recheck.cache.builds.inspect(archive).flash[:247316]
    assert cooldown.closure(code)==((0,36,40),2470)
    assert cooldown.sample(code)==101 and later.txready.GAP==2470
    again.timer.vectors(code)
    a,_ = later.timer_phase.irq_graph(code,21)
    # When a previous Timer3 service latched 0809, d934 cannot skip.
    # Prove the no-pulse premise of balance.cap on the full IRQ graph.
    gated = nx.subgraph_view(a,filter_edge=lambda u,v:u[0]!=0xd934 or v[0]==0xd936)
    first, = (u for u in a if not a.pred[u])
    pcs = {u[0] for u in nx.descendants(gated,first)}
    assert {0xd930,0xd934,0xd936}<=pcs and not pcs & {0xda26,0xda44}
    rx,_ = later.timer_phase.irq_graph(code,25)
    source, = (u for u in rx if not rx.pred[u])
    end, = (u for u in rx if not rx[u])
    assert ins[end[0]][1]=='reti'
    assert 8+nx.shortest_path_length(rx,source,end,
        weight=lambda u,v,d:later.late.cycles(ins,irq,u,v))+5==MIN_RX
    assert later.late.transmitter(ins,irq)==(34,32) and later.WRITE==42
    op = partial(later.late.op,ins)
    assert [op(p) for p in (0x310f0,0x310fa,0x310fe,0x31100,0xec84)]==[
        ('brne','.+54'),('lds','r24, 0x0487'),('and','r24, r24'),
        ('breq','.+18'),('brne','.+2')]
    gates = later.txready.adc.MOVING | QUIET
    for p,q in QUIET.items():
        assert {v[0] for u in g if u[0]==p for v in g[u]}=={p+2,irq['target'](ins[p][2])}
        assert q in (p+2,irq['target'](ins[p][2]))
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    equality(h,ins,irq,blocked)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    first, = (u for u in h if u[0]==later.ENTRY)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    # At retireFront use the full prefix only in the warm-up context.
    # Other contexts can contain loops and need the bounded suffix below.
    own = {}
    for pc in OWN:
        end, = (u for u in sites if u[0]==pc and (pc!=WARM or 0x31468 in u[1]))
        sub = h.subgraph(nx.ancestors(h,end)|{end})
        assert first in sub and nx.is_directed_acyclic_graph(sub)
        assert not nx.has_path(nx.restricted_view(sub,[first],[]),start,end)
        dist = {first:0}
        for u in nx.topological_sort(sub):
            if u!=first and (pred:=[v for v in sub.pred[u] if v in dist]):
                dist[u] = max(dist[v]+cost(v,u) for v in pred)
        own[pc] = dist[end]
    tails = later.suffixes(h,first,sites,blocked,cost,depth=7)
    assert own==OWN and {p:tails[p] for p in TAIL}==TAIL
    return dict(own={hex(p):t for p,t in own.items()},tail={hex(p):tails[p] for p in TAIL},
                fromSelection=later.txready.GAP+again.timer.ENTRY,minimumRX=MIN_RX)


def deadline(own,price,*,sync=False,third=False):
    """Only one previous TX in this interval. Close the RX count from above."""
    assert own in OWN.values() and price in (74,84)
    grid = 850 if sync else 695
    assert max(later.booking.heat.PROOF['heat'][1])==695>=584+87
    assert max(850,739+87,808)==850
    rest = own+grid+111*third
    # From the first TX through the target, before 4032 at most
    # two A and seven R. This first envelope cannot reach a second A.
    assert rest+84+2*233+7*82<4032
    assert rest+233+7*82<later.txready.GAP
    r = 7
    while True:
        t = 84+233+rest+r*82
        upper = (t+price-1)//BYTE
        if upper>=r:
            return dict(elapsed=t,rx=r,earliestA=later.AFTER-rest-r*82)
        r = upper


def suffix(pc,price,top):
    """No Timer3 or B synchronization. The final A precedes B."""
    assert price in (74,84) and 0<top<=2681
    r = (top+price-1)//BYTE
    assert r<=4
    t = TAIL[pc]
    # Either every mandatory slot after A served a senior, or start
    # again at the LAST mandatory slot where nobody was selected.
    busy = t[1+2+r]+695+82*r
    assert busy+price<1+2*BYTE
    # At that idle slot no priority flag was waiting. At most one
    # later RX can precede the target. Entry costs are 8, not 10.
    one = t[3]+695-2+82
    both = t[4]+584-2+87+82
    before = later.WRITE+BYTE-1
    # The first A starts no earlier than 74 plus one resumed instruction.
    # The 2470 from cooldown omits all eight entry and vector clocks.
    gap = later.txready.GAP+again.timer.ENTRY+75-before-max(one,both)
    return dict(afterBusy=later.AFTER-busy,afterIdle=gap,
                earliestA=min(later.AFTER-busy,gap))
