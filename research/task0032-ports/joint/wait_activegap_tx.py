"""X44 #2995. Mandatory foreground openings before the thermal renewal call."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeblock as w
import solo_qual_temperature as thermal

fault,local = w.fault,w.marker.local
START,FINISH,CALL,SAMPLE = 0x2b740,0x2ba12,0x2b84e,0x1f166
FIRST,LAST,SECOND = 0x2b798,0x1f170,0x1f1a4
PLAIN = set(('mov movw ld ldd st std ldi adiw sbiw subi sbci push dec in add cp '
             'cpc cpi brcc brne breq cpse rjmp ret eor inc').split())


def controls(g,lo,hi,required):
    assert hi in local(g,[lo])
    for p in required:
        assert hi not in local(g|{p:set()},[lo])


def windows(ins,irq,g,r,c):
    op = partial(fault.dms.axes.op,ins)
    def plain(p):
        assert op(p)[0] in PLAIN and irq['cost'](op(p)[0])<=5
    def linear(a,b):
        for p in range(a,b,2):
            assert g[p]=={p+2} and p not in c
            plain(p)
    linear(FIRST-2,CALL)
    linear(SAMPLE,0x1f192)
    assert c[CALL]==SAMPLE and g[CALL]=={CALL+4} and op(CALL)==('call','0x1f166')
    assert irq['cost']('call')==5 and len(range(FIRST,CALL+2,2))+len(range(SAMPLE,LAST+2,2))==98
    assert [op(p) for p in range(0x1f190,0x1f19a,2)]==[
        ('in','r0, 0x3f'),('cli',''),('out','0x3e, r29'),('out','0x3f, r0'),('out','0x3d, r28')]
    w.marker.chain(r,0x1f190,0x1f192,0x1f194,0x1f196,0x1f198,0x1f19a)
    # Both register loops have exactly eight trips. Drop the first five
    # instructions after the last stack-pointer store from the second window.
    linear(0x1f19a,0x1f1b2)
    linear(0x1f1b4,0x1f1c2)
    linear(0x1f1c4,0x1f1c8)
    assert [op(p) for p in range(0x1f1a0,0x1f1c4,2)]==[
        ('ldi','r24, 0x08'),('movw','r18, r28'),('subi','r18, 0xff'),('sbci','r19, 0xff'),
        ('movw','r6, r18'),('movw','r30, r18'),('mov','r18, r24'),('st','z+, r1'),
        ('dec','r18'),('brne','.-6'),('ldi','r25, 0x01'),('std','y+8, r25'),
        ('movw','r30, r6'),('movw','r26, r20'),('ld','r0, z+'),('st','x+, r0'),
        ('dec','r24'),('brne','.-8')]
    assert g[0x1f1b2]=={0x1f1ae,0x1f1b4} and g[0x1f1c2]=={0x1f1bc,0x1f1c4}
    assert c[0x1f1c8]==0x5650 and g[0x1f1c8]=={0x1f1cc} and op(0x1f1c8)==('call','0x5650')
    prefix = len(range(SECOND,0x1f1ca,2))+7*(3+4)
    assert prefix==68
    # All sensor kinds, both sides of each data-dependent branch.
    states = {(0x5650,0x1f1cc)}
    for _ in range(98-prefix):
        after = set()
        for p,ret in states:
            plain(p)
            assert p not in c
            if g[p]:
                after.update((q,ret) for q in g[p])
            else:
                assert ret and op(p)==('ret','')
                after.add((ret,0))
        states = after
    assert states and all(not ret for _,ret in states)


def prices(ins,g,c):
    """Shortest own paths. Charge at most one level of nested calls."""
    def minimum(lo,hi=None,nested=False):
        rows = local(g|({hi:set()} if hi else {}),[lo])-{hi}
        def cost(p,q,_):
            if q==-1:
                assert ins[p][1]=='ret'
                return 4
            base = w.x.lower(ins,(p,),(q,))
            return base+(minimum(c[p]) if nested and p in c else 0)
        graph = nx.DiGraph()
        graph.add_edges_from((p,q) for p in rows for q in (g[p] or {-1}))
        return nx.shortest_path_length(graph,lo,hi or -1,weight=cost)
    # Every returning sample crosses both loops. The shortest graph paths
    # included one trip each. Seven more taken trips add 5 and 7 clocks.
    controls(g,LAST,0x1f3ca,{0x1f1ae,0x1f1bc})
    assert {p for p in local(g,[SAMPLE]) if not g[p]}=={0x1f3ca}
    call = w.x.lower(ins,(CALL,),(CALL+4,))
    lead = minimum(0x2b796,CALL)+call+minimum(SAMPLE,LAST)
    post = (minimum(LAST),minimum(CALL+4,0x2b914),minimum(0x2b914,CALL),
            call,minimum(SAMPLE),minimum(CALL+4,FINISH))
    gap = (minimum(LAST,nested=True),7*(5+7),minimum(CALL+4,0x2b914,True),
           post[2],call,minimum(SAMPLE,SECOND))
    assert lead==157 and post==(212,52,104,4,222,79)
    assert gap==(238,84,142,104,4,50)
    return separation(lead,post,gap)


def separation(lead,post,gap):
    assert w.column.FRAME==640 and w.column.TX-w.column.WRITE==32
    assert sum(post)>640 and lead+sum(gap)>640 and sum(gap)+32>640
    return dict(toRenewal=sum(post),toSecond=lead+sum(gap),
                between=sum(gap),fromStore=sum(gap)+32)


def check(root,archive):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    code = fault.builds.inspect(archive).flash
    thermal.cursor(code,(None,g,r,c))
    assert c[FINISH]==0xef1c and r[START]=={0x70e0}
    controls(g,START,FINISH,{0x2b796,0x2b7b0,CALL,0x2b952,0x2b95a,0x2b95c})
    controls(g,START,0x2b95a,{0x2b796,0x2b7b0,CALL,0x2b952})
    controls(g,0x2b914,FINISH,{CALL,0x2b952,0x2b95a})
    assert FINISH not in local(g,g[FINISH])
    assert r[0x2b914]=={0x2b95a} and g[0x2b95a]=={0x2b914,0x2b95c}
    windows(ins,irq,g,r,c)
    assert w.ready(98)==dict(possible=97,tailBy=56695)
    return dict(archive=fault.m.ARCHIVE,own=prices(ins,g,c),opens=[hex(FIRST),hex(SECOND)],
                ready=2,busy=1,conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    root,archive = (Path(arg).resolve() for arg in sys.argv[1:])
    print('WAIT_ACTIVEGAP_TX',json.dumps(check(root,archive),sort_keys=True))
