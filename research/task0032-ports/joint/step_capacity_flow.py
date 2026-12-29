"""X44 #2995, signed E admission with nominal XYZ and mixed densities.

Apply the existing Advance service premises at I=36. A successful primary
slot and an E pulse cannot occupy the processor at the same time.
"""
from functools import partial
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_e_density as density
from joint import late, timer, timer_phase

UNIT,AUTO = 1<<23,419431
FIRST,PERIOD,PULSE = 19585,6666,208
WORK = PERIOD-PULSE
XYZ,ANY = 989,855
LAST = 54
# A physical X/Y/Z rise, or the primary Z time capture after a
# nominal step. The weaker row needs only the slot decrement.
MARKS = (0x2d65e,0x2d79e,0x2db20,0x2d938,0x2d94a)


def pulse(code,ins,irq):
    graph,_ = timer_phase.irq_graph(code,21)
    first, = (u for u in graph if not graph.pred[u])
    end, = (u for u in graph if not graph[u])
    rise, = (u for u in graph if u[0]==0xda44)
    assert ins[end[0]][1]=='reti'
    op = partial(late.op,ins)
    assert [op(p) for p in (0xda44,0xda4a,0xda4c)]==[
        ('sbi','0x02, 4'),('ldi','r18, 0x08'),('dec','r18')]
    assert op(0xda4e)[0]=='brne' and irq['target'](ins[0xda4e][2])==0xda4c
    d = lambda a,b:nx.shortest_path_length(graph,a,b,weight=lambda u,v,_:late.cycles(ins,irq,u,v))
    assert d(first,rise)==105 and d(rise,end)==77
    # Shortest path uses one pass, the binary always takes eight.
    chain = [0xda44,0xda46,0xda48,0xda4a,0xda4c,0xda4e]
    for pc,q in zip(chain,chain[1:]):
        assert set(graph[pc,()])=={(q,())}
    assert set(graph[0xda4e,()])=={(0xda4c,()),(0xda50,())}
    assert (op(0xda50),op(0xda52))==(('nop',''),('cbi','0x02, 4'))
    assert d(first,rise)+d(rise,end)+5+7*3==PULSE


def slots(g,start,ins,irq):
    """As in solo_e_density, leaving all three nominal axes free."""
    op = partial(late.op,ins)
    assert [op(p) for p in MARKS]==[
        ('sbi','0x11, 0'),('sbi','0x11, 6'),('sbi','0x11, 3'),
        ('lds','r16, 0x0084'),('ldd','r24, y+60')]
    assert [op(p) for p in (0x2d98a,0x2d99e,0x2d9b6,0x2dc10)]==[
        ('brne','.+2'),('brlt','.+2'),('cpse','r24, r1'),('cpse','r24, r1')]
    # E booked in the active move, healthy and enabled, no overtravel,
    # no pause, direct takeover or braking. Interior slots stay active.
    admission = {0x2dc8e:0x2dc92,0x2dc96:0x2dc9a,0x2dc9e:0x2dca0,0x2d332:0x2d336,
                 0x2d33a:0x2d33e,0x2d342:0x2d346,0x2d34a:0x2d34e,
                 0x3151e:0x31520,0x3152a:0x3152c,0x31544:0x31546}
    continued = {0x2dc10:0x2dc14,0x312b8:0x312ba,0x312be:0x312c2,
                 0x312ce:0x312d2,0x312d6:0x312da,0x312de:0x312e2,
                 0x2d9b6:0x2d9ba,0x2d98a:0x2d98e}
    gates = density.axes.adc.MOVING | admission | continued
    assert {0x2d248,0x2d354,0x2d35e,0x2d802}.isdisjoint(gates)
    active = {0x2d99e:0x2d9a2}
    assert (gates|active).items()<={(u[0],v[0]) for u,v in g.edges}
    rows = []
    for choices in (gates,gates|active):
        view = nx.subgraph_view(g,filter_edge=lambda u,v:choices.get(u[0],v[0])==v[0])
        h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
        end, = (u for u in h if not h[u])
        assert end[0]==0xe6a2 and ins[end[0]][1]=='reti' and irq['cost']('reti')==5
        for u,v in h.edges:
            h[u][v]['ticks'] = late.cycles(ins,irq,u,v)
        head = nx.single_source_dijkstra_path_length(h,start,weight='ticks')
        tail = nx.single_source_dijkstra_path_length(h.reverse(copy=False),end,weight='ticks')
        assert len(tail)==len(h)
        reached = {u for u in h if u[0]==0x2d94a}
        assert all(not reached&nx.descendants(h,u) for u in reached)
        rows.append([5+min(head[u]+tail[u] for u in h if u[0]==p) for p in MARKS])
    assert rows==[[939,935,997,942,801],[993,989,1051,996,855]]
    assert min(rows[1][:-1])==XYZ and min(rows[1])==ANY
    assert all(x-y==LAST for x,y in zip(*rows[::-1],strict=True))
    return rows


def ceil(a,b):
    return -(-a//b)


def unlimited(h,n,ratio):
    """All lines with at least n slots per E base, arbitrary signs."""
    if not all(type(v) is int for v in (h,n,ratio)) or (
            h not in (XYZ,ANY) or not 1<=n or not 0<=ratio<=UNIT):
        raise ValueError('Invalid geometry or ratio')
    spacing = n*h-LAST
    slope = spacing*UNIT-WORK*(UNIT+ratio)
    if slope<=0:
        raise ValueError('Density outside the decreasing bound')
    peak = 0
    k = 0
    while True:
        k += 1
        # The first partial slot need not supply any wall time.
        paid = max(0,(k-1)*spacing-h)
        owed = k+ceil(k*ratio,UNIT)
        peak = max(peak,1+owed-max(0,ceil(paid-FIRST,WORK)))
        # Every longer window has x strictly below this real bound.
        if (2*WORK+spacing+h+FIRST)*UNIT-k*slope <= (peak+1)*WORK*UNIT:
            return dict(slots=n,ratio=ratio,work=spacing,checked=k,upper=peak)


def charges(lines):
    """One tuple per scheduled slot with a base. Empty lines earn zero."""
    for h,n,e,rate in lines:
        if not all(type(v) is int for v in (h,n,e,rate)) or (
                h not in (XYZ,ANY) or not 0<=rate<=UNIT or n<1 or abs(e)>n):
            raise ValueError('Require integer slot clocks, slots, signed E and ECMP ceiling')
        count = abs(e)
        for j in range(count):
            width = (j+1)*n//count-j*n//count
            yield h,1 if e>0 else -1,rate,h*width-LAST*(j+1==count)


def weighted(lines,*,repeat=False):
    """Bound signed E debt in linear time over a finite or periodic profile."""
    if type(repeat) is not bool:
        raise ValueError('Require a Boolean repetition option')
    rows = list(charges(lines))
    if not rows:
        return (0,0)
    def bound(sign):
        # x=q or x=-q-L. The signed fractional ECMP contributes
        # at most the cap on same-direction bookings, zero otherwise.
        if not any(s==sign for _,s,_,_ in rows):
            return 0
        work = [((UNIT+r if s==sign else -UNIT)*WORK,h*UNIT,gap*UNIT)
                for h,s,r,gap in rows]
        if repeat and sum(a-w for a,h,w in work)>0:
            raise ValueError('Positive drift in repeated E profile')
        peak = 0
        active = None
        for _ in range(1+repeat):
            for a,h,w in work:
                # A window starts at this booking, or extends a previous
                # window. The start surcharge cancels its own whole slot.
                active = a+(h if active is None else max(h,active))
                peak = max(peak,active)
                active -= w
        # The ECMP carry on any interval costs strictly less than one.
        return 1+(peak+FIRST*UNIT+(UNIT-1)*WORK)//(UNIT*WORK)
    return bound(1),bound(-1)


def profiles():
    rows = {}
    for name,profile,total in density.reserve.profiles():
        assert len(profile)==256
        assert (sum(n for n,_,_ in profile),sum(e for _,e,_ in profile))==total
        rows[name] = [list(weighted([(h,n,e,AUTO) for n,e,_ in profile],repeat=True))
                      for h in (XYZ,ANY)]
    assert rows=={'mixed':[[6,0],[7,0]],'short':[[6,0],[6,0]]}
    # Signed, mixed-density controls. These are geometry examples, not
    # claims about the path already taken by the machine or the replay.
    rows['alternating'] = list(weighted([(XYZ,28,4,AUTO),(ANY,12,-12,AUTO),
                                         (ANY,320,8,AUTO)],repeat=True))
    return rows


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    density.reserve.linked(g,start,ins,irq)
    with ZipFile(archive) as z:
        _,charges = density.book.timing(z)
    assert (charges['first'],charges['block'])==(FIRST,PERIOD)
    pulse(build.flash[:build.text_size],ins,irq)
    rows = slots(g,start,ins,irq)
    cases = [unlimited(h,n,rate) for h,k in ((XYZ,7),(ANY,8))
             for n,rate in ((k,AUTO),(2*k,UNIT))]
    assert [row['upper'] for row in cases]==[5,5,6,5]
    return dict(costs=rows,pulse=PULSE,work=WORK,limits=cases,releaseProof=False)


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    result = []
    def inspect(g,start,ins,irq,*_):
        result.append(linked(g,start,ins,irq,archive))
    density.reserve.phase.run(root,archive,follow=inspect)
    row, = result
    saved = sys.path[:]
    try:
        sys.path.insert(0,str(root/'research/task0044-lookahead'))
        row['profiles'] = profiles()
    finally:
        sys.path[:] = saved
    return row


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('step_capacity_flow.py SOURCE 2995.zip with assertions')
    print('STEP_FLOW',check(*(Path(x).resolve() for x in sys.argv[1:])))
