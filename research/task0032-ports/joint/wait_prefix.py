"""X44 #2995, from Timer1 selection or a nested A-RETI to TX at the Z test.

Arbitrary TX offer. Use the warm PWM grid and autonomous A including
the prehistory as specified in wait_prefix.md. No claim about later rearm.
"""
from functools import partial
from itertools import product
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import later, ready_age as s, step_grant_entry as entry

FIRST,PULSE,STAMP = entry.FIRST,0x311e8,0x31248
TARGETS = (0xec24,0xec26)
T3 = 111
SHORT = 201


def clear_phases(span):
    """Both flags clear at FIRST. Exclude even a new match exactly at FIRST."""
    assert 0<=span<4096
    mask = later.recheck.cache.paths.chain.COMMON
    return sum(1<<(p-1) for p in range(1,16385) if mask & (1<<(p-1))
               and min(4096-(1+(p+63)%4096),16384-p)>span)


def warm(own,k):
    """No RX age or initial offer constraint. k includes a possible A at e7ba."""
    assert 9<=k<=10 and own<=693
    assert (s.A,s.O,max(s.B),s.R,later.AFTER)==(231,85,837,82,2321)
    # Stop before the first repeated A/B/O. Pay all preceding slots
    # including up to one Timer3. Any repeat would violate its spacing.
    assert s.R<=84<=s.O<T3<s.A<max(s.B)
    age = own+max(s.B)+T3+s.O+(k-4)*84
    total = age+s.A
    assert age<later.AFTER and total+s.BO_AGE<4096<16384
    return dict(fromFirst=total,afterA=age,nextA=later.AFTER-age,
                clearPhases=clear_phases(total).bit_count())


def counts(own,k,rx_age,timer3):
    """No B/O service from FIRST to TX. Charge previous TX once per write."""
    assert 0<=rx_age<=s.LONG_RX and 0<=timer3<=1
    for a,h,r,n in product(range(2),range(timer3+1),range(k+1),range(k+1)):
        if a+h+r+n>k:
            continue
        elapsed = own+s.A*a+T3*h+s.R*r+later.tx_charge(n)
        if n and elapsed<later.WRITE+(n-1)*later.BYTE:
            continue
        if elapsed+84+rx_age<r*later.BYTE:
            continue
        yield a,h,r,n,elapsed


def quiet(own,k,tail,rx_age,timer3):
    rows = list(counts(own,k,rx_age,timer3))
    total = max(t for *_,t in rows)
    age = max(t-s.A for a,_,_,_,t in rows if a)
    # If A was selected at ec14 or later, all later services are at
    # ec1e..ec24. Two previous TX there cannot feed the chosen TX.
    slots = k-6
    assert slots*(T3+1)<later.WRITE+later.BYTE
    def suffix(h,r,n):
        tx = int(n>0)
        return tail+T3*h+84*tx+s.R*min(r,slots-h-tx)
    late = max(suffix(h,r,n) for a,h,r,n,_ in rows if a)
    return dict(fromFirst=total,afterA=age,nextA=later.AFTER-age,
                afterAFromEC14=late,nextAFromEC14=later.AFTER-late)


def limits(pc,pulse):
    assert pc in TARGETS
    own,k = later.PREFIX[pc]
    own -= 0 if pulse else 117
    tail = own-68
    return dict(own=own,openings=k,warm=warm(own,k),
                noBO=quiet(own,k,tail,SHORT,1),
                noBOT3=quiet(own,k,tail,SHORT,0),
                backlog=quiet(own,k,tail,s.LONG_RX,0))


def anchors(ins):
    op = partial(later.late.op,ins)
    assert op(PULSE)==('sbi','0x11, 3')
    assert all(op(STAMP+4*i)==('sts',f'0x{0x208+i:04x}, r{20+i}') for i in range(4))
    assert [op(p) for p in (0xec14,0xec1a,0xec1c,0xec24,0xec26)]==[
        ('cli',''),('sei',''),('nop',''),('nop',''),('cli','')]


def paths(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    gates = entry.late.ready.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    reachable = nx.descendants(view,start)|{start}
    def node(pc,graph=g):
        v, = (u for u in graph if u[0]==pc)
        return v
    def prefix(end):
        graph = nx.DiGraph(view.subgraph((nx.ancestors(view,end)|{end}) & reachable))
        assert nx.is_directed_acyclic_graph(graph)
        cut = nx.subgraph_view(graph,filter_edge=lambda u,v:u[0] not in entry.TESTS)
        return graph,cut.subgraph(nx.descendants(cut,start)|{start})
    first,end = map(node,(FIRST,0xec26))
    _,step = prefix(node(entry.STEP))
    h,pre = prefix(end)
    assert not {u[0] for u in h} & {0x2ee10,0x2ee6a,0x2ee6e,0x2ee72}
    pulse,stamp = node(PULSE,h),node(STAMP,h)
    # Reuse the zero terminal/direct and zero remaining-time argument
    # only if its entire graph through both tests is unchanged here.
    assert step.nodes==pre.nodes and step.edges==pre.edges
    assert not nx.has_path(nx.restricted_view(h,[first],[]),start,end)
    assert not nx.has_path(nx.restricted_view(h,[pulse],[]),start,stamp)
    assert not nx.has_path(nx.restricted_view(h,[stamp],[]),pulse,end)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    result = {}
    for pc in TARGETS:
        target = node(pc)
        assert not nx.has_path(nx.restricted_view(h,[first],[]),start,target)
        result[hex(pc)] = {}
        for actual,name in ((True,'pulse'),(False,'noPulse')):
            graph = h if actual else nx.restricted_view(h,[pulse],[])
            slots = later.corridor(graph,first,sites,{target},cost)
            middle = 621 if actual else 504
            expected = [(FIRST,0xe7a6,1),(0xe7a6,0xe7a8,1),(0xe7a8,0xe7ba,9),
                        (0xe7a8,0xec12,63),(0xe7ba,0xec12,56),(0xec12,0xec14,1),
                        (0xec14,0xec1e,middle)]
            expected += [(p,p+2,1) for p in range(0xec1e,pc,2)]
            assert sorted((u[0],v[0],d) for u,v,d in slots.edges(data='weight'))==expected
            row = limits(pc,actual)
            assert nx.dag_longest_path_length(slots)==row['own']
            assert nx.dag_longest_path_length(slots,weight='unit')==row['openings']
            result[hex(pc)][name] = row
    return result


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins)
    entry.uart.reject_changes(anchors,ins,{PULSE:'0x11, 2',STAMP:'0x0207, r20'})
    ahead = entry.linked(g,start,ins,irq,archive)
    assert ahead==dict(first=196,clear=170,terminal=0)
    assert later.booking.history(ins,irq,g,start)==later.AFTER
    assert later.late.transmitter(ins,irq)==(34,32) and 8+34==later.WRITE
    assert later.late_clock.timer3(ins,irq)==T3
    for p in (0xdc5e,0xdc62,0xdc64,0xdc66):
        states = [u for u in g if u[0]==p]
        assert states and not any(u[-1] for u in states)
    later.txring.marker.verify(ins,irq['target'])
    return dict(paths(g,start,ins,irq),entry=ahead,conditional=True,releaseProof=False)


if __name__=='__main__':
    source,image = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(g,start,ins,irq,*_):
        print('WAIT_PREFIX',linked(g,start,ins,irq,image),flush=True)
    entry.late.ready.phase.run(source,image,follow=inspect)
