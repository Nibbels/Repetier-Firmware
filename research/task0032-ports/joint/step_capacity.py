"""X44 #2995, E-capacity retry with the previous three NOPs occupied.

Use after step_clock, step_retry and progress on that image. Times are
from STEP through the old RETI. A prefix with COMPA is covered separately.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import late, ready_age, step_retry as s

# Rows: no nominal Z in this move, not due, due. Columns: no Advance,
# Advance positive E, Advance negative E. No filtering by estimated load.
HEAD = ((64,77,79),(86,99,101),(116,129,131))
ZERO,MARK = 140,154


def anchors(ins,irq):
    op = partial(late.op,ins)
    assert [op(p) for p in (0x2d246,0x2d248,0x2dc8e,0x2dc92,0x2dc96,0x2dc9a,0x2dc9e)]==[
        ('ldd','r18, y+3'),('sbrs','r18, 6'),('sbrs','r18, 7'),('lds','r24, 0x0a45'),
        ('cpse','r24, r1'),('lds','r24, 0x0a44'),('cpse','r24, r1')]
    for begin,ptr,reg in ((0x2d24c,0x690,12),(0x2dcb0,0x694,16)):
        assert [op(begin+i*4) for i in range(4)]==[
            ('lds',f'r{i+20}, 0x{ptr+i:04x}') for i in range(4)]
        assert [op(begin+16+i*2) for i in range(4)]==[
            ('ldd',f'r{i+24}, y+{reg+i}') for i in range(4)]
        assert [op(begin+24+i*2) for i in range(4)]==[
            ('cpc' if i else 'cp',f'r{i+20}, r{i+24}') for i in range(4)]
    assert [op(p) for p in (0x2dca2,0x2dca6,0x2dcaa,0x2d2a8,0x2d2ac,0x2d2b0,
                             0x2d2b4,0x2d2b8,0x2d2ba,0x2d2bc,0x2d2be)]==[
        ('lds','r24, 0x0a35'),('lds','r25, 0x0a36'),('or','r24, r25'),
        ('lds','r24, 0x0a35'),('lds','r25, 0x0a36'),('lds','r20, 0x0a37'),
        ('lds','r21, 0x0a38'),('sub','r24, r20'),('sbc','r25, r21'),
        ('andi','r18, 0x88'),('cpi','r18, 0x88')]
    for p,w in ((0x2d2c4,16383),(0x2d41c,-32765)):
        assert (op(p),op(p+2))==(('cpi',f'r24, 0x{w&255:02x}'),('sbci',f'r25, 0x{(w>>8)&255:02x}'))
    for p,name,q in ((0x2d26c,'brlt',0x2d270),(0x2d24a,'rjmp',0x2dc8e),
                     (0x2d26e,'rjmp',0x2dc8e),(0x2dcac,'brne',0x2dcb0),
                     (0x2dca0,'rjmp',0x2d2a8),(0x2d2c0,'breq',0x2d2c4),
                     (0x2d2c2,'rjmp',0x2d41c),(0x2d2c8,'brlt',0x2d2cc),
                     (0x2d420,'brlt',0x2d424),(0x2dcd0,'brlt',s.retry.E)):
        assert op(p)[0]==name and irq['target'](ins[p][2])==q


def bounds():
    """Exclude the flagged route exactly when a free Z check was required."""
    # The invariant -32767 <= q <= 16384 and 0 <= lead <= 16383
    # excludes wrap. A failed reservation leaves a nonzero balance.
    assert -32767+0>=-32768 and 16384+16383==32767
    assert -32766+16383==-16383 and 16383+0==16383
    assert max(map(max,HEAD))==131 and max(HEAD[1])==101
    zero = [[x+ZERO for x in row] for row in HEAD]
    marked = [[x+MARK for x in row] for row in HEAD[:2]]
    return dict(zero=zero,marked=marked)


def next_compare():
    """Earliest new TOP vs latest time available for a second match."""
    # Even a pending old flag must have arisen by the temporary TOP
    # write, before the NOPs. Thereafter the TCNT1 bound from step_clock
    # excludes TOP=61000 or a natural wrap before the final old sample.
    # Account for sample/visibility error on both sides.
    assert ready_age.BYTE==640 and 177+3*82+84<3*640-ready_age.LONG_RX
    top = 143+3*66+61+min(map(min,HEAD))+48+160-4
    # The marked new Timer1 wins at the first opportunity. Its own
    # temporary TOP cannot produce a further match by the flag test.
    available = 106+537+162+4-160
    assert available==649<top==670
    return top,available


def linked(g,start,ins,irq,archive):
    """Use on the same graph as step_retry.linked and ready_age.linked."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    from pwm_sample_state import edge_cycles
    anchors(ins,irq)
    s.zpath_retry.timer_phase.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0x2d248:'r18, 7',0x2d2b4:'r21, 0x0a37',0x2d2ba:'r25, r19',
        0x2d2be:'r18, 0x80',0x2d2c6:'r25, 0x3e',0x2d41c:'r24, 0x04'})
    code = s.pwmprice.timer.builds.inspect(archive).flash[:247316]
    for v,n in ((23,80),(25,66),(26,61)):
        irq_graph,_ = s.zpath_retry.timer_phase.irq_graph(code,v)
        begin, = (u for u in irq_graph if not irq_graph.pred[u])
        end, = (u for u in irq_graph if not irq_graph[u])
        assert ins[end[0]][1]=='reti'
        assert 8+nx.shortest_path_length(irq_graph,begin,end,
            weight=lambda u,v,d:late.cycles(ins,irq,u,v))+5==n
    assert ready_age.tx.pwm.order.B_MIN==232
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    node = partial(s.retry.retire.node,g)
    step,end = node(s.STEP),node(s.retry.E)
    h = g.subgraph((nx.descendants(g,step)&nx.ancestors(g,end))|{step,end})
    assert nx.is_directed_acyclic_graph(h)
    rows = {}
    for path in nx.all_simple_paths(h,step,end):
        pcs = {u[0] for u in path}
        z = 2 if 0x2d270 in pcs else 1 if 0x2d26c in pcs else 0
        e = 2 if 0x2d41c in pcs else 1 if 0x2d2a8 in pcs else 0
        assert {0x2d248,0x2dc8e,0x2dc9e,0x2dcd0}<=pcs
        assert (0x2d24a in pcs)==(z==0) and (0x2d26e in pcs)==(z==1)
        assert (0x2d278 in pcs)==(z==2) and 0x2d27c not in pcs
        assert (0x2dcac in pcs)==(e==0) and (0x2d2c4 in pcs)==(e==1)
        assert (z,e) not in rows
        edges = list(zip(path,path[1:]))
        price = sum(cost(u,v) for u,v in edges)
        assert price==sum(late.cycles(ins,irq,u,v) for u,v in edges)
        rows[z,e] = price
    assert rows=={(i,j):p for i,row in enumerate(HEAD) for j,p in enumerate(row)}
    # All nine cases return the same 512. Verify both suffix lengths
    # and the timer sample position, including the final RETI.
    for marked,amount in ((False,ZERO),(True,MARK)):
        d = 4 if marked else 2
        gates = {0xe8f4:0xe8f8,0xe916:0xe916+d,0xe920:0xe920+d}
        view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
        tail = view.subgraph(nx.descendants(view,end)|{end})
        stop, = (u for u in tail if not tail[u])
        sample, = (u for u in tail if u[0]==0xe8fa)
        assert stop[0]==0xe6a2 and nx.is_directed_acyclic_graph(tail)
        for path in nx.all_simple_paths(tail,end,stop):
            edges = list(zip(path,path[1:]))
            assert sum(late.cycles(ins,irq,u,v) for u,v in edges[:path.index(sample)])==48
            assert sum(cost(u,v) for u,v in edges)+5==amount
    assert MARK-48==106
    # The flag decision is before the first NOP, with both arms
    # reaching the same graph state. The reduction covers every slot.
    rules = s.joint.chain.fresh.solo_adc_idle.FRESH | {0xe610:0xe61e,0xe62c:0xe62e,0xe716:0xe718}
    view = nx.subgraph_view(g,filter_edge=lambda u,v:u[0]!=s.NOP and rules.get(u[0],v[0])==v[0])
    entry = view.subgraph(nx.descendants(view,start)|{start})
    first, = (u for u in entry if not entry[u])
    assert first[0]==s.NOP and nx.is_directed_acyclic_graph(entry)
    costs = []
    for path in nx.all_simple_paths(entry,start,first):
        pcs = {u[0] for u in path}
        assert {0xe792,0xe796,0xe7a0}<=pcs
        costs.append((10+sum(cost(u,v) for u,v in zip(path,path[1:])),0xe79c in pcs))
    assert [max(t for t,flag in costs if flag==b) for b in (False,True)]==[160,162]
    return dict(**bounds(),comparison=list(next_compare()),releaseProof=False)


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    result = []
    def inspect(g,start,ins,irq,*_):
        s.linked(g,start,ins,irq)
        result.append(linked(g,start,ins,irq,archive))
    s.solo_tx_phase.run(root,archive,follow=inspect)
    row, = result
    return row


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('step_capacity.py SOURCE 2995.zip with assertions')
    print('STEP_CAPACITY',check(*(Path(x).resolve() for x in sys.argv[1:])))
