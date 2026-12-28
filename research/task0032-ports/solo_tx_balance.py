"""X44 #2995. Which Timer1 and IRQ writes can change E before the first A?
Standalone: same two inputs as solo_tx_phase. Called by solo_tx_balance_rx.
"""
from functools import partial
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx
import solo_irq_objects as objects
import solo_tx_final_e as service
import solo_tx_rearm as rearm

irq, phase = objects.irq, rearm.phase
FIELDS = {0xa35,0xa36,*range(0xa3e,0xa43)}
ORIGINS = {0xe7a8,0xe7f4,0xe7f6,0xe802,0xe8f4,0xe8f6,0xec24,0xec26,
           0x28454,0x2ca4e,0x2d216,0x31464,0x31478,0x3147c}


def targets(archive):
    # The Arduino ELF and HEX used by #2995 and #2997 are identical.
    # Require the actual program digest here, not the later ZIP metadata.
    from hashlib import sha256
    with ZipFile(archive) as z:
        elf, ihex = (z.read(irq.BOARD+'/build/Repetier.ino.'+k) for k in ('elf','hex'))
    assert [sha256(x).hexdigest() for x in (elf,ihex)] == list(irq.PINS[0][1:])
    objects.allocation(archive)
    code = elf[148:148+247316]
    stores = {}
    for v in irq.VECTORS:
        pcs = irq.audit(code,v)[1]
        indirect = objects.walk(code,v)
        assert all(t <= objects.expected()[pc] for pc,t in indirect.items())
        stores[v] = {pc for pc,t in indirect.items() if FIELDS & t}
        stores[v].update(p for p in pcs if irq.word(code,p)&0xfe0f == 0x9200 and
                         irq.word(code,p+2) in FIELDS)
    assert {v for v in stores if stores[v]} == {17,21} and len(stores[21]) == 23
    assert len(stores[17]) == 18 and {0x1ec96,0x1ec98} <= stores[17]
    return stores[17]


def distances(g, start, ins, tools, stores):
    view = nx.subgraph_view(g,filter_edge=lambda u,v: rearm.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = tools['admission_blocked_states'](g,ins)
    sources = {u for u in h if u[0] in ORIGINS and u[-1] and
               any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    assert len(h) == 30531 and len(sources) == 26 and {u[0] for u in sources} == ORIGINS
    goals = {u for u in h if u[0] in stores}
    assert stores-{u[0] for u in goals} == {0x28c4e,0x28c52}
    # Count open successors only. Never count the resumed instruction
    # itself or delayed admissions after SEI. A blocked store is free.
    assert goals <= blocked
    d = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),goals,
                                             weight=lambda v,u,data:int(v not in blocked))
    minimum = {p:min((d[u] for u in sources if u[0]==p and u in d), default=None)
               for p in ORIGINS}
    assert d[start]==34 and min(x for x in minimum.values() if x is not None)==30
    # Independent forward closure. Even on paths with arbitrary cycles,
    # no write is reached in the prefix needed by the seven selections.
    reached = set(sources) | {start}
    for depth in range(8):
        work = list(reached)
        while work:
            u = work.pop()
            for v in h[u]:
                if v in blocked and v not in reached:
                    reached.add(v)
                    work.append(v)
        assert reached.isdisjoint(goals)
        if depth<7:
            reached |= {v for u in reached for v in h[u]}
    assert len(reached)==4093
    print('BALANCE_DISTANCE',len(sources),d[start],len(reached),
          [(hex(p),minimum[p]) for p in sorted(ORIGINS)],flush=True)


def timer(archive,g,start,ins,tools,*extra):
    stores = targets(archive)
    distances(g,start,ins,tools,stores)
    # Check the branches which decide whether a pulse is possible even
    # when the first A comparison is allowed immediately.
    op = partial(service.revoke.drain.idle.operation,ins)
    for p,r,n,base in ((0xd948,24,4,0xa3e),(0xda18,24,2,0xa35),(0xda30,19,1,0xa42)):
        for i in range(n):
            assert op(p+4*i)==('lds',f'r{r+i}, 0x{base+i:04x}')
    assert [op(p) for p in (0xd958,0xd95a,0xd95c,0xda20,0xda26,0xda28,0xda2a,0xda2e,0xda34)]==[
        ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1'),('sbiw','r24, 0x00'),
        ('ldi','r18, 0x01'),('cp','r1, r24'),('cpc','r1, r25'),('ldi','r18, 0xff'),
        ('cpse','r19, r18')]
    for p,name,target in ((0xd95e,'brne',0xd962),(0xd960,'rjmp',0xda18),
                          (0xda22,'brne',0xda26),(0xda2c,'brlt',0xda30),(0xda36,'rjmp',0xdab8)):
        assert ins[p][1]==name and tools['target'](ins[p][2])==target
    result = service.service(ins,tools['cost'],tools['target'])
    assert result == (147,158,170,185,188)
    return result


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    root, archive = (Path(s).resolve() for s in sys.argv[1:])
    phase.run(root,archive,follow=partial(timer,archive))
