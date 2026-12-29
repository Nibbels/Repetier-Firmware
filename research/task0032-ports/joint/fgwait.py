"""X44 #2995. Checks on stationary foreground sections and Timer1.

The idle invariant starts with a valid empty queue, no current line and
no direct move. It is not a consequence of entering the Z wait by itself.
"""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_fault as fault
import solo_tx_fg_inhibit as inhibit


def idle_anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0xe87a,0xe886,0xe888,0xe8b6)]==[
        ('lds','r28, 0x0856'),('and','r28, r28'),('brne','.+2'),('cpse','r28, r1')]
    assert [op(p) for p in (0x313ce,0x313d2,0x313d6,0x313d8,0x313dc,0x313e0)]==[
        ('lds','r28, 0x168b'),('lds','r29, 0x168c'),('sbiw','r28, 0x00'),
        ('breq','.+2'),('lds','r24, 0x168f'),('cpse','r24, r1')]
    assert [op(p) for p in (0x2222c,0x22230,0x22232,0x22234,0x22236,0x22240,0x22242,
                             0x22244,0x22246,0x22254,0x22256,0x22258,0x2223e)]==[
        ('lds','r24, 0x0856'),('ldi','r25, 0xff'),('add','r25, r24'),
        ('cpi','r25, 0x03'),('brcc','.+8'),('ldi','r25, 0xfa'),('add','r25, r24'),
        ('cpi','r25, 0x02'),('brcc','.+12'),('subi','r24, 0x04'),('cpi','r24, 0x02'),
        ('brcc','.-28'),('ret','')]


def restricted(edges,vector,gates):
    seen,todo = set(),[(inhibit.irq.VECTORS[vector],())]
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        if u[0] in gates:
            assert gates[u[0]] in {v[0] for v in edges[u]}
        todo.extend(v for v in edges[u] if v[0]==gates.get(u[0],v[0]))
    return {u[0] for u in seen}


def idle_irq(archive,ins,code):
    """No IRQ starts motion or clears the E inhibit when already idle."""
    idle_anchors(ins)
    fault.reject_changes(idle_anchors,ins,{0xe87a:'r28, 0x0855',0xe886:'r28, r24',
        0x313d2:'r29, 0x168d',0x313d6:'r28, 0x01',0x313e0:'r24, r2',0x22230:'r25, 0x00',
        0x22240:'r25, 0x01',0x22254:'r24, 0x00',0x22258:'.-32'})
    h = inhibit.vectors(archive)
    inhibit.inhibited(ins,h)
    op = partial(fault.dms.axes.op,ins)
    # Include the stopBraking and queuedMotionMoving return through
    # e8ca. The direct-state snapshot is in r28 on *both* routes.
    todo = [u for u in h if u[0]==0xe886]
    seen = set()
    while todo:
        u = todo.pop()
        if u[0]==0xe87a or u in seen:
            continue
        assert h.pred[u] and len(seen)<42
        seen.add(u)
        todo.extend(h.pred[u])
    assert len(seen)==42
    assert {u[0] for u in seen if any(s in op(u[0])[1] for s in ('r28','r29','y'))}=={
        0xe886,0xe8b6}
    for p,q in ((0xe886,0xe888),(0x313ce,0x313d2),(0x313d2,0x313d6),
                (0x313d6,0x313d8),(0x313dc,0x313e0)):
        assert {v[0] for u in h if u[0]==q for v in h.pred[u]}=={p}

    gates = {0xe888:0xe88a,0x313d8:0x313dc,0x313e0:0x313e4}
    pcs = restricted(h,17,gates)
    assert gates.keys()<=pcs and 0x2ee72 in pcs
    for p in gates:
        assert 0x313c0 in restricted(h,17,{k:v for k,v in gates.items() if k!=p})
    assert 0x2ee72 not in restricted(h,17,gates|{0x2edb8:0x2edba})

    # vectors() has checked all indirect IRQ targets. Timer0 COMPB
    # can call stopDirectMove, but for state zero all tests take BRCC
    # (255 >= 3, 250 >= 2, 252 >= 2) straight to RET.
    addresses = {0x168b,0x168c,0x168f,0x856,0xa45}
    indirect = {p for p,t in inhibit.objects.expected().items() if addresses & t}
    assert indirect=={0x1ec90,0x2ca22}
    for vector in inhibit.irq.VECTORS:
        path = pcs
        if vector!=17:
            edges = {}
            path = inhibit.irq.audit(code,vector,edges=edges)[1]
            if vector==22:
                assert 0x2223a in path
                path = restricted(edges,22,{0x22236:0x22240,0x22246:0x22254,0x22258:0x2223e})
                assert {0x2222c,0x22236,0x22246,0x22258,0x2223e}<=path
        assert not indirect & path
        assert not {p for p in path if op(p)[0]=='sts'
                    and int(op(p)[1].split(',')[0],16) in addresses}
    return dict(idleTimer1PCs=len(pcs),inhibitBit=2)


def check_graph(archive,code,ins,irq,g,r,c):
    return dict(conditional=True,releaseProof=False,**idle_irq(archive,ins,code))


def check(archive,root):
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    with patch.object(fault,'check_graph',partial(check_graph,archive,code)):
        return fault.prepare(archive,root)


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(json.dumps(check(archive,root),sort_keys=True))
