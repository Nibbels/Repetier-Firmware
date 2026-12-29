"""X44 #2995, preceding successful inner queue slot and the next TOP.

Use before step_third_clock with step_grant_entry, step_terminal, step_retry
and the repeated-compare premises of step_clock. See step_prior_top.md.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import late, step_clock, step_retry, step_third_clock, timer

# Physical XYZ, primary XYZ timestamp, E booking, decrement, E interpolation.
MARKS = (0x2d65e,0x2d79e,0x2db20,0x2d694,0x2d7d0,0x2d938,0x2d450,0x2d94a,0x2d2cc)
SAMPLES = {0xe8fa:160,0xe83c:128}
INNER = {0x2d98a:0x2d98e,0x2d99e:0x2d9a2,0x2d9b6:0x2d9ba,0x2d9d0:0x2d9d2}
LEAD = {0x312b8:0x312ba,0x312be:0x312c2,0x312ce:0x312d2,
        0x312d6:0x312da,0x312de:0x312e2}


def anchors(ins,irq):
    op = partial(late.op,ins)
    assert [op(p) for p in MARKS]==[
        ('sbi','0x11, 0'),('sbi','0x11, 6'),('sbi','0x11, 3'),
        *[('lds','r16, 0x0084')]*3,('sts','0x0a35, r24'),('ldd','r24, y+60'),('sei','')]
    assert [op(p) for p in INNER]==[
        ('brne','.+2'),('brlt','.+2'),('cpse','r24, r1'),('breq','.+2')]
    assert [op(p) for p in LEAD]==[
        ('breq','.+96'),('cpse','r20, r1'),*[('cpse','r24, r1')]*3]
    assert [op(p) for p in (0x312b2,0x312ba,0x312ca,0x312d2,0x312da)]==[
        ('lds','r20, 0x0a44'),('lds','r20, 0x0a45'),('lds','r24, 0x0a45'),
        ('lds','r24, 0x0aa2'),('lds','r24, 0x0809')]
    assert [op(p) for p in (0x2d9a6,0x2d9b2,0x2d9bc,0x2d9d4)]==[
        ('call','0x312a8'),('call','0x30e54'),('call','0x2cc84'),('call','0x246cc')]
    # Both programs implement max(request, sampled TCNT1 + offset).
    for p,d in SAMPLES.items():
        low = 12 if d==160 else 18
        assert [op(p+i) for i in (0,4,8,10,12,14,16,18,20,24)]==[
            ('lds','r24, 0x0084'),('lds','r25, 0x0085'),
            ('subi',f'r24, 0x{256-d:02x}'),('sbci','r25, 0xff'),
            ('cp',f'r24, r{low}'),('cpc',f'r25, r{low+1}'),
            ('brcc','.+2'),('movw',f'r24, r{low}'),
            ('sts','0x0089, r25'),('sts','0x0088, r24')]
        assert irq['target'](ins[p+16][2])==p+20
    assert 65536-0xff80==128 and 65536-0xff60==160


def floors(h,first,pc):
    """Minimum through each marked PC, preserving its exact stack context."""
    head = nx.single_source_dijkstra_path_length(h,first)
    rev = h.reverse(copy=False)
    output = []
    for sample,guard in SAMPLES.items():
        starts = {u for u in head if pc[u]==sample}
        tail = nx.multi_source_dijkstra_path_length(rev,starts)
        prices = {}
        for u in head.keys()&tail.keys():
            p = pc[u]
            if p in MARKS:
                total = head[u]+tail[u]+timer.ENTRY+guard-4
                prices[p] = min(prices.get(p,total),total)
        output.append([prices[p] for p in MARKS])
    return output


def summary(regular,advance):
    top = min(min(row[:7]) for row in regular)
    active = min(row[7] for row in regular)
    lead = min(row[8] for row in advance)
    assert (top,active,lead)==(932,798,963)
    assert step_third_clock.PRE==312 and step_third_clock.WITH_B==929
    assert 312<active<=929<min(top,lead)
    quiet = step_third_clock.peers.gate.QUIET[0]
    assert quiet==582 and quiet+1+196+4==783<active
    return dict(top=top,active=active,advance=lead,quietLimit=783,
                regular=regular,withAdvance=advance,releaseProof=False)


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    image = timer.builds.inspect(Path(archive))
    assert image.info['archiveSha256']==timer.m.ARCHIVE and image.parts['elf']==timer.m.ELF
    timer.vectors(image.flash[:image.text_size])
    assert start[0]==timer.raw.VECTORS[17]==0xe5ba and timer.ENTRY==8
    anchors(ins,irq)
    step_retry.zpath_retry.timer_phase.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xe844:'r24, 0x81',0xe84e:'r24, r16',0xe902:'r24, 0x61',
        0xe912:'0x0089, r24',0x2d450:'0x0a36, r24',0x312b2:'r20, 0x0a45',
        0x2d9bc:'0x2cc86',0x2d9d4:'0x246ce'})
    gates = late.ready.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    # The five zero-return states are specific to the call returning
    # at 2d9c0. None can lead to successful rearming at 2d9d2.
    _,zeros = late.short_returns(h,ins,irq)
    assert len(zeros)==5
    rules = step_clock.NORMAL|{0xe716:0xe780,0xe884:0xe8ae}|INNER
    assert (rules|LEAD).items()<={(u[0],v[0]) for u,v in h.edges}
    rank = {u:i for i,u in enumerate(h)}
    pc = [u[0] for u in h]
    edges = [(rank[u],rank[v],late.cycles(ins,irq,u,v)) for u,v in h.edges
             if rules.get(u[0],v[0])==v[0]]
    def solve(lead,exclude):
        graph = nx.DiGraph()
        graph.add_weighted_edges_from((u,v,t) for u,v,t in edges
            if u not in exclude and lead.get(pc[u],pc[v])==pc[v])
        # Every marked path that returns has a final counter sample.
        # Selection of the earlier temporary TOP dominates the slot.
        begin = rank[start]
        stop, = (u for u in graph if pc[u]==0xe6a2)
        def cut(codes):
            return nx.restricted_view(graph,[u for u in graph if pc[u] in codes],[])
        assert all(pc[u] not in MARKS for u in nx.descendants(cut({0xe792}),begin))
        reached = nx.descendants(graph,begin)
        assert all(pc[u] not in MARKS for u in nx.ancestors(cut(SAMPLES),stop)&reached)
        return floors(graph,begin,pc)
    removed = {rank[u] for u in zeros}
    regular = solve({},removed)
    advance = solve(LEAD,removed)
    assert regular==[[936,932,994,939,935,939,932,798,886],
                     [1004,1000,1062,1007,1003,1007,1000,866,954]]
    assert min(min(row[:7]) for row in solve({},set()))==882
    return summary(regular,advance)


if __name__=='__main__':
    source,image = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(g,start,ins,irq,*_):
        print('STEP_PRIOR_TOP',linked(g,start,ins,irq,image),'releaseProof=False')
    step_retry.solo_tx_phase.run(source,image,follow=inspect)
