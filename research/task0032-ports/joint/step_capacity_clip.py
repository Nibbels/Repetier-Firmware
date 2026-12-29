"""X44 #2995, Advance admission with bounded work between openings.

A two-layer graph computes the shortest productive slot when clocks after
a chosen cap have weight zero. Use after the signed owner and timer checks.
"""
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_idle as idle
from joint import step_capacity_flow as f

FIRST,BASE = 0xe7a4,0x2d450
PREFIX,GAP = 118,216
PERIOD = 38*64+4-48+GAP
# Minimum inner slot and additional work at each base. The last slot
# on an E line incurs one discount of 54 regardless of its booking.
COST = {'X':(1045,46),'XYZ':(970,0),'any':(855,46)}
PARTIAL = max(h+c for h,c in COST.values()) + f.LAST + max(h for h,c in COST.values())


def layers(h,blocked,end,*,gap=GAP,prefix=PREFIX):
    """Either pay actual costs or pay the cap at the next opening."""
    out = nx.DiGraph()
    for u,v,w in h.edges(data='cycles'):
        assert 0<w<=gap
        out.add_edge((u,False),(v,False),cost=w)
        if u in blocked or v in blocked:
            out.add_edge((u,u in blocked),(v,v in blocked),cost=0 if v in blocked else gap)
    assert end in blocked and 0<prefix<gap
    out.add_edge((end,False),'done',cost=5)
    out.add_edge((end,True),'done',cost=gap-prefix)
    return out


def slots(g,start,ins,irq,blocked,x,inner):
    axes = f.density.axes
    motion = axes.queue.PRIMARY | {0x2d35e:0x2d360,0x2d802:0x2d804,
                                  0x2dbfa:0x2dbfe} if x else axes.adc.MOVING
    gates = motion | idle.FRESH | {
        0x2dc8e:0x2dc92,0x2dc96:0x2dc9a,0x2dc9e:0x2dca0,0x2d332:0x2d336,
        0x2d33a:0x2d33e,0x2d342:0x2d346,0x2d34a:0x2d34e,
        0x3151e:0x31520,0x3152a:0x3152c,0x31544:0x31546,0x2dc10:0x2dc14,
        0x312b8:0x312ba,0x312be:0x312c2,0x312ce:0x312d2,0x312d6:0x312da,
        0x312de:0x312e2,0x2d9b6:0x2d9ba,0x2d98a:0x2d98e}
    if inner:
        gates[0x2d99e] = 0x2d9a2
    assert gates.items()<={(u[0],v[0]) for u,v in g.edges}
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    end, = (u for u in h if not h[u])
    assert end[0]==0xe6a2 and ins[end[0]][1]=='reti' and irq['cost']('reti')==5
    first, = (u for u in h if u[0]==FIRST)
    assert first not in blocked and ins[FIRST][1]=='nop'
    cut = {u for u in h if u[0]==f.MARKS[-1]}
    assert cut and not cut & nx.descendants(nx.restricted_view(h,[first],[]),start)
    assert all(not cut & nx.descendants(h,u) for u in cut)
    length = lambda u,v,_:f.late.cycles(ins,irq,u,v)
    assert nx.shortest_path_length(h,start,first,weight=length)==PREFIX
    part = set().union(*(nx.descendants(h,u)|nx.ancestors(h,u)|{u} for u in cut))
    h = nx.DiGraph(h.subgraph(part & (nx.descendants(h,first)|{first})))
    for u,v in h.edges:
        h[u][v]['cycles'] = length(u,v,None)
    a = layers(h,blocked,end)
    head = nx.single_source_dijkstra_path_length(a,(first,False),weight='cost')
    tail = nx.single_source_dijkstra_path_length(a.reverse(copy=False),'done',weight='cost')
    def through(pcs):
        return PREFIX+min(head[u]+tail[u] for u in head.keys() & tail.keys()
                          if u!='done' and u[0][0] in pcs)
    plain = through(f.MARKS[-1:])
    booked = through({BASE})
    discount = 0 if inner else f.LAST
    key = 'X' if x else 'any'
    assert (plain+discount,booked-plain)==COST[key]
    if not x:
        marker = through(f.MARKS[:-1])
        assert (marker+discount,0)==COST['XYZ']
        return [plain,booked,marker]
    return [plain,booked]


def credit(key,n,e):
    if key not in COST or type(n) is not int or type(e) is not int or n<1 or abs(e)>n:
        raise ValueError('Require a known geometry, positive slots and signed integer E')
    h,c = COST[key]
    return h*n+c*abs(e)-f.LAST if e else 0


def allowance(key,n,e):
    """Whole-line ECMP cap in 2^-23. A negative value fails even at zero."""
    work = credit(key,n,e)
    return min(f.UNIT,work*f.UNIT//(PERIOD*abs(e))-f.UNIT) if e else f.UNIT


def excess(values,repeat):
    """Maximum deficit of consecutive complete lines, possibly empty."""
    if repeat and sum(values)>0:
        raise ValueError('Positive drift over repeated lines')
    peak = current = 0
    for _ in range(1+repeat):
        for d in values:
            current = max(0,current+d)
            peak = max(peak,current)
    return peak


def bound(lines,*,repeat=False):
    """Return U+ and U- with -L-U- <= q <= U+. Check capacity separately."""
    if type(repeat) is not bool:
        raise ValueError('Require Boolean repetition')
    rows = []
    for key,n,e,r in lines:
        if type(r) is not int or not 0<=r<=f.UNIT:
            raise ValueError('Invalid ECMP cap')
        work = credit(key,n,e)
        if e:
            rows.append((work,e,r))
    def side(sign):
        rates = [r for _,e,r in rows if e*sign>0]
        if not rates:
            return 0
        # The last booking may not have supplied any work yet. All other
        # bookings use the net full-line deficit plus a partial-line bound.
        values = [PERIOD*(sign*e*f.UNIT+max(0,sign*e)*r)-work*f.UNIT
                  for work,e,r in rows]
        units = (PERIOD+f.FIRST+PARTIAL)*f.UNIT+PERIOD*max(rates)+excess(values,repeat)
        return 1+f.ceil(units,f.UNIT*PERIOD)
    return side(1),side(-1)


def examples():
    assert PERIOD==2604 and PARTIAL==2190
    rows = {}
    for key,a,b in (('X',3,5),('XYZ',3,6),('any',4,7)):
        cases = []
        for n,r in ((a,f.AUTO),(b,f.UNIT)):
            assert allowance(key,n-1,1)<r<=allowance(key,n,1)
            u,v = bound([(key,n,1,r)],repeat=True)
            assert v==0 and u==(11 if r==f.AUTO else 12)
            cases.append([n,allowance(key,n,1),u])
        rows[key] = cases
    assert credit('X',5,1)-2*PERIOD==9
    rows['mixed'] = bound([('XYZ',28,4,f.AUTO),('any',12,-12,f.AUTO),
                           ('X',320,8,f.AUTO)],repeat=True)
    return rows


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    f.linked(g,start,ins,irq,archive)
    # PULSE sample through RETI is 48 clocks. All of these have weight
    # zero in the capped Timer1 work measure.
    assert f.timer_phase.arm.clocks(ins,irq)==(2321,2577)
    assert 37*64+1-2321==48
    blocked = irq['admission_blocked_states'](g,ins)
    costs = [slots(g,start,ins,irq,blocked,x,inner) for x in (False,True)
             for inner in (False,True)]
    return dict(costs=costs,bounds=examples(),releaseProof=False)


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    result = []
    def inspect(g,start,ins,irq,*_):
        result.append(linked(g,start,ins,irq,archive))
    f.density.reserve.phase.run(root,archive,follow=inspect)
    row, = result
    return row


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('step_capacity_clip.py SOURCE 2995.zip with assertions')
    print('STEP_CLIP',check(*(Path(x).resolve() for x in sys.argv[1:])))
