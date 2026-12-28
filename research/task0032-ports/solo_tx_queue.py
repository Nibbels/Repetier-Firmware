"""Re-run the general TX proof first, then compare two queued operating cases.

Arguments as for solo_tx_phase. No assumptions on the first COMPA release
beyond the previously verified priority at TX selection. The minimum
spacing to the second COMPA still requires the autonomous service premise.
"""
from functools import partial
from pathlib import Path
import sys
import networkx as nx

import solo_tx_edges as edges
import solo_tx_phase as phase

SIX = (0xe7a6,0xe7a8,0xec24,0xec26,0x2d328,0x2d32c)
# Explicit path conditions on the entire interrupted Timer1, including
# the prefix before TX. They are NOT constraints on an arbitrary image.
PRINT = {0xe888:0xe88a, 0xe8b2:0xe8b6, 0xe8b6:0xe8ba, 0xe8c0:0xe8c2,
         0xebf0:0xebf2, 0xecec:0xecf0, 0xecf4:0xecf8, 0x2d248:0x2d24a}
READY = {**PRINT, 0x310c4:0x310c8}
PRIMARY = {**PRINT, 0x2d354:0x2d356, 0x2d59c:0x2d5a0, 0x2d5b8:0x2d5bc}


def extend(choices, g, ins, irq, reverse, entries, forced, *, retire=False):
    from pwm_sample_state import operands

    def op(pc, name, *args):
        assert ins[pc][1]==name,hex(pc)
        if args:
            assert operands(ins[pc][2])==args,hex(pc)

    # In each of these paths the full delay reaches the already
    # verified comparison at e8f4 unchanged. Track only a complete,
    # non-interruptible fall-through from the FIRST LDI of the sequence.
    tail = [0xe8d0,*range(0xe8e4,0xe8f6,2)]
    op(0xe8d0,'rjmp')
    assert irq['target'](ins[0xe8d0][2])==0xe8e4
    paths = (
            (0x313e6,1000,0x313ee,(29,28)),
            (0x3142e,2000,0x313ee,(29,28)),
            (0x2dcd4,512,0x2d28e,(29,28,*range(17,7,-1))))
    if retire:
        paths += ((0x2d108,1000,0x2d04e,(29,28,*range(17,10,-1))),
                  (0x2d23a,1000,0x2d28e,(29,28,*range(17,7,-1))))
    for start,delay,epilogue,registers in paths:
        seq=list(range(start,start+8,2))
        for i,byte in enumerate(delay.to_bytes(4,'little')):
            op(seq[i],'ldi',f'r{22+i}',f'0x{byte:02x}')
        if start+8!=epilogue:
            seq.append(start+8)
            op(start+8,'rjmp')
            assert irq['target'](ins[start+8][2])==epilogue
        for i,reg in enumerate(registers):
            pc=epilogue+2*i
            op(pc,'pop',f'r{reg}')
            seq.append(pc)
        seq.append(seq[-1]+2)
        op(seq[-1],'ret')
        assert delay<3000 and not set(range(22,26)).intersection(registers)
        seq+=tail
        seeds=[u for u in reverse if u[0]==start and u[1][-1:]==(0xe8d0,)]
        assert seeds
        for u in seeds:
            entries.add(u)
            for pc in seq[:-1]:
                assert u[0]==pc and not u[-1] and u in g and len(g[u])==1
                assert forced.get(u,(0xe8f4,0xe8f8))==(0xe8f4,0xe8f8)
                forced[u]=(0xe8f4,0xe8f8)
                u,=g[u]
            assert u[0]==0xe8f4 and forced[u]==(0xe8f4,0xe8f8)

    # Pin every additional class condition to its actual test and edge.
    for pc in (0xe888,0xe8c0):
        op(pc,'brne')
    for pc,reg in ((0xe8b2,24),(0xe8b6,28),(0xebf0,24),(0xecec,24),(0xecf4,24)):
        op(pc,'cpse',f'r{reg}','r1')
    op(0x2d248,'sbrs','r18','6')
    op(0x310c0,'lds','r24','0x0673')
    op(0x310c4,'sbrs','r24','2')
    op(0x2d354,'sbrc','r24','4')
    for pc in (0x2d59c,0x2d5b8):
        op(pc,'sbrs','r27','7')
    for pc,dst in choices.items():
        states=[u for u in g if u[0]==pc]
        alternate=irq['target'](ins[pc][2]) if pc in (0xe888,0xe8c0) else pc+4
        assert states and dst in (pc+2,alternate)
        assert all({v[0] for v in g[u]}=={pc+2,alternate} for u in states)
    return choices


def reachable(g,root,ins,choices):
    # Recompute reachability independently of the suffix DP. Retain the
    # larger suffix bound over all call contexts for each surviving PC.
    def keep(u,v):
        return choices.get(u[0],v[0])==v[0]
    seen={root}
    todo=[root]
    while todo:
        u=todo.pop()
        for v in g[u]:
            if keep(u,v) and v not in seen:
                seen.add(v)
                todo.append(v)
    view=nx.subgraph_view(g,filter_edge=keep)
    assert seen==nx.descendants(view,root)|{root}
    assert len(seen)==(29501 if choices is READY else 30479)
    return {u[0] for u in seen if u[-1] and u[0]!=0xe7ba and
            any(v in seen and keep(v,u) and ins[v[0]][1]!='sei' for v in g.pred[u])}


def limit(rows,costs,expected,cut,latest,other=None):
    counts,boxes,by_pc=phase.classify(rows,costs)
    assert counts==expected
    if cut is None:
        assert {k for k,v in by_pc.items() if not phase.allowed(v,1)}==set(SIX)
        assert not phase.allowed(by_pc[0xec26],1170) and phase.allowed(by_pc[0xec26],1171)
        return
    assert max(min(b,o) for a,b,o in boxes)==cut-1
    assert {pc for pc,v in by_pc.items() if any(min(b,o)==cut-1 for a,b,o in v)}=={0x28454}
    common=phase.FULL
    reads=[]
    for pc,t in rows.items():
        mask,upper=phase.dynamic(t,costs,(1,cut,cut))
        assert mask==phase.FULL
        reads.append(upper)
        bits,_=phase.dynamic(t,costs,phase=True)
        assert bits==phase.allowed(by_pc[pc],1)
        common &= bits
    assert set(SIX)<=rows.keys()
    assert not phase.dynamic(rows[0x28454],costs,(1,cut-1,cut-1))[0]
    assert common==phase.allowed(boxes,1)
    assert common==phase.FULL ^ (phase.visible(2,cut-1)|phase.visible(4,cut-1))
    maxima=[max(r[i] for r in reads if len(r)>i) for i in range(max(map(len,reads)))]
    assert maxima==latest
    # Also charge every PC previously certified by the general entry proof.
    assert len(other)==2464
    for t in set(other.values()):
        mask,upper=phase.dynamic(t,costs,(1,cut,cut))
        assert mask==phase.FULL and not phase.failures(t,costs)
        reads.append(upper)
    all_maxima=[max(r[i] for r in reads if len(r)>i) for i in range(max(map(len,reads)))]
    assert all_maxima==latest
    print('QUEUE_TX',costs,counts,cut,common.bit_count(),maxima,
          [phase.allowed(by_pc[pc],1).bit_count() for pc in SIX],flush=True)


def check(g,root,ins,irq,gate,prior,passed):
    for choices in ({},READY,PRIMARY):
        current=edges.prefixes(g,ins,irq,prior,gate,refine=partial(extend,choices))
        possible=reachable(g,root,ins,choices) if choices else set(prior)
        assert possible<=prior.keys() and len(possible)==(2661 if choices else 4038)
        rows={pc:current[pc] for pc in possible-passed}
        assert len(rows)==(197 if choices else 347)
        other={pc:current[pc] for pc in possible & passed}
        if not choices:
            limit(rows,phase.LATCHED,[91,250,6],None,None)
            extra={pc for pc,t in rows.items()
                   if phase.dynamic(t,phase.LATCHED,phase=True)[0]==phase.FULL
                   and phase.dynamic(prior[pc],phase.LATCHED,phase=True)[0]!=phase.FULL}
            assert extra=={0x31398,0x313a8,0x313c8}
            # The two observed N240 TX sites in the 275 ms run already
            # pass the initial, less constrained test of the entry classes.
            assert {0x2ed9a,0x2d290}<=other.keys()
            assert phase.dynamic(rows[0xec12],phase.LATCHED,phase=True)[0] & (1<<(2950-1))
        elif choices is READY:
            limit(rows,phase.LATCHED,[85,112,0],1532,[1266,1354,1564],other)
        else:
            limit(rows,phase.BASE,[5,192,0],1564,[1253,1345,1596],other)
            limit(rows,phase.LATCHED,[76,121,0],1532,[1221,1313,1564],other)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean 1b16d032 checkout and Arduino archive #2995')
    phase.run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), follow=check)
