"""X44 #2995. Output-independent bound on vector 26 selections from X986."""
from collections import defaultdict
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import late, wait_activeblock as block, wait_activecredit as ack, wait_xdrain as drain
from joint import wait_rxsettle as base, wait_rxlatercuts as cut, wait_rxcruisegrid as grid
import solo_auto_ticket as ticket
import solo_qual_xzports as ports

fault,marker,v = block.fault,block.marker,cut.v
PIN = '5dd361a7728a66852aec0dc7feaa2db3a9675b258d195d39972a33a914809208'
BEGIN,STOP = 3195133,3576538
FRAME = 16*(3+1)*(1+8+1)
FULL,EMPTY = 84,61
DIRECT = {0xc0:{0x2a0d4},0xc1:{0x29f18,0x2a040,0x2a0c8,0x35aa2},0xc2:{0x2a0e4},
          0xc4:{0x2a0de},0xc5:{0x2a0d8},0xc6:{0x29f3c},
          0x66a:{0x2a02a,0x2a09e,0x2a0f4},0x66b:{0x29f44,0x2a0f0}}
INDIRECT = {0x2a0d2,0x2a10a}


def budget(t):
    """Charge the full cost of every selection in [dispatcher, dispatcher+t)."""
    if type(t) is not int or t<0:
        raise ValueError('Expected a non-negative integer duration')
    # One partial frame at entry, two hardware slots at exit. At most one
    # last nonempty ISR can still have its UDR store beyond the right edge.
    writes = 3+t//FRAME
    full = writes+1
    published = writes+63
    # A prior enable allows one initial empty selection. Even if all head
    # stores publish one byte, the second empty requires another UDR store.
    empty = writes+1
    return dict(duration=t,writes=writes,published=published,byPublication=full+published+1,
                full=full,empty=empty,tx=full+empty,clocks=FULL*full+EMPTY*empty)


def closure():
    # Rotate the old tail to zero. A valid capacity observation may be
    # followed by any number of retirements up to the old occupancy.
    histories = 0
    for q in range(64):
        for n in range(1,64-q):
            for retired in range(q+1):
                assert n<=((retired-q-1)&63)
                head = (q+n)&63
                assert 1<=((head-retired)&63)==q+n-retired<=63
                histories += 1
    # Overapproximate all actions after an empty RETI and before the next
    # UDR store. Allow even a delayed enable at any positive occupancy.
    seen,todo = set(),[(0,False)]
    while todo:
        q,on = todo.pop()
        if (q,on) in seen:
            continue
        seen.add((q,on))
        assert not on or q
        if q and not on:
            todo.append((q,True))
        todo.extend((k,on) for k in range(q+1,64))
    assert len(seen)==127 and histories==43680
    return dict(histories=histories,withoutWrite=len(seen))


def anchors(ins,irq):
    assert late.transmitter(ins,irq)==(34,32)
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x2a0d4,0x2a0d8,0x2a0dc,0x2a0de,0x2a0e2,0x2a0e4)]==[
        ('sts','0x00c0, r1'),('sts','0x00c5, r1'),('ldi','r24, 0x03'),
        ('sts','0x00c4, r24'),('ldi','r24, 0x06'),('sts','0x00c2, r24')]
    assert FRAME==drain.FRAME==640
    direct = defaultdict(set)
    for p in ins:
        if ins[p][1]=='sts':
            a = int(op(p)[1].split(',')[0],16)
            if a in DIRECT:
                direct[a].add(p)
    assert direct==DIRECT


def ownership(code,graph):
    # Fixed port accesses in the X44 foreground inventory and exact IRQ
    # indirect destinations. Include the two indirect initialization stores.
    assert {a:set(s) for a,s in ports.IO.items() if a in DIRECT}=={0xc1:INDIRECT}
    assert INDIRECT<=ports.fixed(code,graph)
    sites = INDIRECT.union(*DIRECT.values())
    dispatch = ticket.reachable(graph,0x36304,set())
    assert sites&dispatch=={0x2a02a,0x2a09e,0x2a040,0x2a0c8}
    indirect = defaultdict(set)
    for n in marker.objects.irq.VECTORS:
        pcs = marker.objects.irq.audit(code,n)[1]
        assert sites&set(pcs)==({0x29f18,0x29f3c,0x29f44} if n==26 else set())
        for p,targets in marker.objects.walk(code,n).items():
            indirect[p].update(targets)
    assert indirect==marker.objects.expected()
    assert not any(DIRECT.keys()&s for s in indirect.values())
    return dict(direct=sorted(DIRECT[0xc1]),indirect=sorted(INDIRECT),arms=sorted(sites&dispatch&DIRECT[0xc1]))


def paths(img,ins,irq,code):
    """Cover every vector 26 path from dispatch to RETI, including marker wrap."""
    from pwm_sample_state import edge_cycles
    edges = {}
    marker.objects.irq.audit(code,26,edges=edges)
    root = marker.objects.irq.VECTORS[26],()
    todo,complete = [(root,)],set()
    while todo:
        path = todo.pop()
        if not edges[path[-1]]:
            assert path[-1]==(0x29f30,())
            complete.add(tuple(p for p,stack in path))
        for child in edges[path[-1]]:
            assert child not in path
            todo.append(path+(child,))
    costs = [EMPTY,74,78,FULL]
    for cost in costs:
        cpu = block.tx.Nested(img)
        cpu.run_case('negative',cost)
        block.tx.verify_tx(cpu,ins,irq,edge_cycles)
        seq = tuple(p for p,t in cpu.tx_trace[1:])
        assert seq in complete
        complete.remove(seq)
        if cost==EMPTY:
            assert 0x29f18 in seq and 0x29f3c not in seq and not cpu.writes_tx
        else:
            assert 0x29f18 not in seq and seq.index(0x29f3c)<seq.index(0x29f44)
            assert len(cpu.writes_tx)==1
    assert not complete
    return costs


def linked(root,archive):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    anchors(ins,irq)
    fault.reject_changes(lambda table:anchors(table,irq),ins,{
        0x2a0dc:'r24, 0x02',0x2a0e2:'r24, 0x04',0x2a108:'r24, 0xb8',
        0x29f16:'r24, 0xff',0x2a03e:'r24, 0x10',0x2a0c2:'r24, r18',0x2a104:'0x00c1, r1'})
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    graph = fault.fg.graph(code)
    assert graph[1:]==(g,r,c)
    owners = ownership(code,graph)
    img = block.tx.w.cold_boot.linked.Image(archive,block.tx.w.image.BOARD)
    ack.stamp.match(img.flash)
    ack.anchors(ins)
    block.linked(img,ins,irq,g,r,c)
    for lo,hi in ((0x29fd2,0x2a04a),(0x2a05a,0x2a0ce)):
        assert all(lo<=q<hi for p in range(lo+2,hi,2) for q in r.get(p,()))
    marker.chain(r,0x2a02a,0x2a02e,0x2a032,0x2a036,0x2a03a,0x2a03c,0x2a03e,0x2a040)
    marker.chain(r,0x2a09e,0x2a0a2,0x2a0a6,0x2a0aa,0x2a0ac,0x2a0ae,0x2a0b2,
                 0x2a0b6,0x2a0ba,0x2a0be,0x2a0c2,0x2a0c4,0x2a0c6,0x2a0c8)
    return dict(owners=owners,prices=paths(img,ins,irq,code),**drain.publication(img))


def observed(traces):
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = [(s-v.C,e-s) for _,s,e in data['rows']['26'] if e>v.C+BEGIN and s<v.C+STOP]
        assert [d for _,d in times]==[74]*7+[61]
        checks.append([times[0][0],times[-1][0],len(times),sum(d for _,d in times)])
    assert checks==[[3258971,3262853,8,579]]*4
    return checks[0]


def run(root,archive,traces,later):
    if not __debug__:
        raise ValueError('Enable assertions')
    b = base.load('LATERCUTS',later.read_bytes(),PIN)['brake']
    assert b['steps']==986 and b['at']==BEGIN and b['memory']==cut.ROWS[BEGIN][-1] and b['off']
    assert cut.cut.date(27761)==STOP==grid.END+1
    bound = budget(STOP-BEGIN)
    assert bound['tx']<=bound['byPublication']<=1800
    return dict(build=2995,start=BEGIN,before=STOP,frame=FRAME,bound=bound,
                graph=linked(root,archive),ring=closure(),observed=observed(traces),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXBRAKETX',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
