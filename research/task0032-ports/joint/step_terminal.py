"""X44 #2995, carry terminal==0 back through three earlier opportunities.

Use after step_grant_entry on a MOVING execution that reaches STEP.
"""
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_grant_entry as entry

SITES = (0xe432,0xe434,0xe436,0xe438,0xf08a,0x2b4f6)
OTHER = (0x91e0,0x92aa,0x9338,0x93aa,0xdc9c,0xef26,0xf08c,0x1f414,0x277a0,0x2b4f8,0x32fe2)
OWNERS = {0x246e6:2,0x246f2:1}


def prior(rev,ins,pc,depth=3):
    """Single instructions with no stores, calls or returns in between."""
    safe = set('ldi cpse in eor breq rjmp sbrc sbrs lds'.split())
    paths = [(pc,)]
    for _ in range(depth):
        longer = []
        for chain in paths:
            assert rev[chain[-1]]
            for q in sorted(rev[chain[-1]]):
                assert ins[q][1] in safe
                longer.append((*chain,q))
        paths = longer
    return [[hex(p) for p in row[1:]] for row in paths]


def anchors(ins):
    op = partial(entry.late.op,ins)
    for p,v in OWNERS.items():
        assert op(p-2)==('ldi',f'r24, 0x{v:02x}')
        assert op(p)==('sts','0x0aa2, r24')
    assert op(0xe608)==op(0xe632)==('lds','r24, 0x0aa2')


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins)
    entry.uart.reject_changes(anchors,ins,{
        0x246e4:'r24, 0x00',0x246f0:'r24, 0x00',0x246f2:'0x0aa2, r25',0xe608:'r24, 0x0aa1'})
    op = partial(entry.late.op,ins)
    def writes(pc):
        return ins[pc][1]=='sts' and op(pc)[1].startswith('0x0aa2,')
    # Other nested vectors never write the byte. Timer1 writes 1 or 2.
    # Require the sole predecessor at every stack and register context.
    peers,_ = entry.wait.nested(ins,irq,archive)
    assert not any(writes(pc) for pc in peers)
    updates = [u for u in g if writes(u[0])]
    assert {u[0] for u in updates}==set(OWNERS)
    for u in updates:
        assert {v[0] for v in g.pred[u]}=={u[0]-2}
    image = entry.timer.builds.inspect(archive)
    assert image.info['archiveSha256']==entry.timer.m.ARCHIVE
    _,_,rev,_ = entry.timer.timer_wait.entry.fg.graph(image.flash[:image.text_size])
    before = {hex(pc):prior(rev,ins,pc) for pc in SITES}
    before.update({hex(pc):prior(rev,ins,pc,1) for pc in OTHER})
    assert all(before[hex(pc)]==[[hex(pc-2)]] and ins[pc-2][1]=='in' for pc in OTHER)
    return dict(predecessors=before,
                terminalWrites=sorted(OWNERS.values()),releaseProof=False)
