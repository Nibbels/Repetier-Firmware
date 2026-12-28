"""Linked X44 double. Run with the 1b16d032 checkout and a local double build.
Same pending-byte, priority, mask, object and timer assumptions as solo_guard.
"""
from collections import defaultdict
from functools import cache
from itertools import combinations, zip_longest
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_guard_paths as paths
import solo_guard_vectors as vectors
import solo_guard_wake as wake
from solo_split_run import IMAGES

LAYOUT = wake.WakeLayout(0x3c696, 0x35fec, 0x550a, 0xb894, 0x31bf0, 0x28b14, 0x1d7c8, 0x1dbd6, 8734)
ARM, DISABLE = 0x2f856, 0x321da
TESTS = ((0xdaf4, 4, 3), (0x2dcf6, 2, 1), (0x13c46, 2, 1))
CHOICES = {0xdbaa:0xdbac, 0xdbd4:0xdbd8, 0xdbd8:0xdbdc, 0xdbe2:0xdbe4,
           0xdeb6:0xdeb8, 0xdfb2:0xdfb6, 0xdfba:0xdfbe}
DEPTH = 6


def queue(g, entry, ins, irq):
    op = lambda pc: wake.axes.operation(ins, pc)
    for pc, dst in CHOICES.items():
        if pc in (0xdbaa, 0xdbe2):
            assert ins[pc][1] == 'brne' and dst == pc+2
        else:
            assert op(pc) == ('cpse', ('r28' if pc == 0xdbd8 else 'r24')+', r1')
            assert dst == pc+(2 if pc == 0xdeb6 else 4)
        src = [u for u in g if u[0] == pc]
        assert src and all({v[0] for v in g[u]} == {pc+2, pc+4} for u in src)
    assert op(0xdba8) == ('and','r28, r28') and op(0xdbe0) == ('and','r24, r24')
    for p in (0xdbd0, 0xdfae):
        assert ins[p][1] == 'call' and irq['target'](ins[p][2]) == 0x2f776
        assert 'PrintJob::stopBraking' in ins[p][2]
    for p in (0xdbdc, 0xdfb6):
        assert op(p) == ('lds','r24, 0x0a6a') and 'Printer::pause' in ins[p][2]
    assert op(0xdeb2) == ('lds','r24, 0x168f') and 'PrintLine::queue' in ins[0xdeb2][2]
    view = nx.subgraph_view(g, filter_edge=lambda u,v: CHOICES.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, entry) | {entry}))
    assert len(h) == 30616 and not any(u[0] == 0x13c46 for u in h)
    return h


def probes(g, ins, irq, mask):
    nodes = defaultdict(list)
    for u in g:
        nodes[u[0]].append(u)
    op = lambda pc: wake.axes.operation(ins, pc)
    bypass, busy = set(), set()
    for base, count, contexts in TESTS:
        assert op(base-2) == ('cli','')
        assert all(w[0] == base-2 for u in nodes[base] for w in g.pred[u])
        for p in range(base, base+14*count, 14):
            end = base+14*count
            assert op(p) == ('lds','r24, 0x00c0') and op(p+4) == ('sbrs','r24, 7')
            assert ins[p+6][1] == 'rjmp' and irq['target'](ins[p+6][2]) == end
            assert [op(p+x) for x in (8,10,12)] == [(m,'') for m in ('sei','nop','cli')]
            for pc, dst in ((p,{p+4}), (p+4,{p+6,p+8}), (p+6,{end}),
                            (p+8,{p+10}), (p+10,{p+12}), (p+12,{p+14})):
                assert len(nodes[pc]) == contexts
                for u in nodes[pc]:
                    assert {v[0] for v in g[u]} == dst
                    assert (u not in mask) == (pc == p+12)
                    assert all(p <= w[0] < pc or (pc == p and w[0] == p-2) for w in g.pred[u])
            bypass.add(p+6)
            busy.add(p+12)
    assert {pc+6 for pc in nodes if op(pc) == ('lds','r24, 0x00c0')} == bypass
    # At the dedicated E window an enabled, pending A outranks TX.
    seq = (0xda94,0xda96,0xda9a,0xda9e,0xdaa2,0xdaa4,0xdaa6)
    assert [op(p) for p in seq] == [
        ('cli',''),('lds','r0, 0x006e'),('sbrs','r0, 1'),('sbis','0x15, 1'),
        ('sei',''),('nop',''),('cli','')]
    for pc in (0xda9c,0xdaa0):
        assert ins[pc][1] == 'rjmp' and irq['target'](ins[pc][2]) == 0xdaa8
    for p,q in zip(seq,seq[1:]):
        assert {v[0] for u in nodes[q] for v in g.pred[u]} == {p}
    assert {pc for pc in nodes if ins[pc][1] == 'sts' and op(pc)[1].startswith('0x006e,')} == {ARM,DISABLE}
    for pc, prior in ((ARM,('ori','r19, 0x02')), (DISABLE,('andi','r18, 0xfd'))):
        assert op(pc-2) == prior and all({w[0] for w in g.pred[u]} == {pc-2} for u in nodes[pc])
    return bypass, busy | {0xdaa6}


def origins(h, ins, busy):
    # Include uncertain I-bit restores. Only suppress a known higher priority
    # service or the first instruction after an unconditional SEI.
    return {u for u in h if u[-1] and u[0] not in busy
            and any(ins[v[0]][1] != 'sei' for v in h.pred[u])}


def rearm(h, mask):
    starts = {u for u in h if u[0] == ARM}
    assert all(not u[-1] for u in starts)
    # Detect every pair of enables reachable within the prefix. Require
    # even a potentially early admission to be absent in between.
    todo = [(u,0,False,u[1][-1]) for u in starts]
    seen, pairs = set(), set()
    while todo:
        key = todo.pop()
        if key in seen:
            continue
        seen.add(key)
        u,n,opened,start = key
        for v in h[u]:
            k = n + int(v not in mask)
            if k >= DEPTH:
                continue
            if v in starts:
                assert not opened
                pairs.add((start,v[1][-1]))
            todo.append((v,k,opened or bool(v[-1]),start))
    return len(starts), pairs


def profiles(h, ins, irq, mask, bypass, starts, *, cold=True):
    from pwm_sample_state import edge_cycles
    def dominates(a,b):
        return all(x >= y for x,y in zip(a,b,strict=True))

    @cache
    def walk(u,k):
        if not h[u]:
            assert ins[u[0]][1] == 'reti'
            return [(None,())]
        res = {}
        for v in h[u]:
            if v[0] in bypass or (cold and u[0] == 0x1dc16 and v[0] != 0x1dc2a):
                continue
            t = edge_cycles(ins,irq['cost'],irq['target'],u,v)
            pre = (t,) if v not in mask else ()
            suffix = [(None,())] if len(pre) == k else walk(v,k-len(pre))
            for arm,seq in suffix:
                candidate = pre + tuple(t+x for x in seq)
                first = 0 if u[0] == ARM else None if arm is None else arm+len(pre)
                items = res.setdefault((first,len(candidate)),[])
                if not any(dominates(b,candidate) for b in items):
                    items[:] = [b for b in items if not dominates(candidate,b)]
                    items.append(candidate)
        assert res
        return [(j,b) for (j,length),items in res.items() for b in items]

    rows = {u:walk(u,DEPTH) for u in starts}
    walk.cache_clear()
    return rows


@cache
def bound(arm,seq):
    """Exclusive Timer1 times at guaranteed admissions until the first gap."""
    readings = [0]*len(seq)
    end = 0

    def visit(i,a,r):
        nonlocal end
        if i >= len(seq):
            return False
        t = 84+seq[i]+248*a+82*r
        if t >= 1532 or t+33 >= (r+2)*640:
            return False
        if not a or (a == 1 and arm is not None and i >= arm):
            if not visit(i+1,a+1,r):
                return False
        readings[r] = max(readings[r], t+33)
        end = max(end, t+82)
        return t+82 < (r+1)*640 or visit(i+1,a,r+1)

    passed = visit(0,0,0)
    # Independent enumeration also checks maxima, including placements of
    # A beyond an earlier gap. Count two only if the latter could follow ARM.
    highest = [0]*len(seq)
    finish = 0
    def order(indices):
        nonlocal finish
        paid, reads = 84, 0
        for i,slot in enumerate(seq):
            t = slot+paid
            if t >= 1532:
                return False
            if i in indices:
                paid += 248
                continue
            if t+33 >= (reads+2)*640:
                return False
            highest[reads] = max(highest[reads], t+33)
            paid += 82
            finish = max(finish,slot+paid)
            reads += 1
            if slot+paid < reads*640:
                return True
        return False

    assert passed == all(order(indices) for indices in placements(arm,seq))
    if passed:
        assert (readings,end) == (highest,finish)
        return tuple(readings),end
    return None


def placements(arm,seq):
    return (indices for m in range(3) for indices in combinations(range(len(seq)),m)
            if m < 2 or (arm is not None and indices[1] >= arm))


def verify(g,entry,ins,irq,mask,bypass,busy):
    h = queue(g,entry,ins,irq)
    starts = origins(h,ins,busy)
    assert (len(starts),len({u[0] for u in starts})) == (17757,2653)
    assert rearm(h,mask) == (13,{(0x2de42,0x2dee2)})
    rows = profiles(h,ins,irq,mask,bypass,starts)
    unique = {item for group in rows.values() for item in group}
    assert len(unique) == 583
    orders = sum(1 for arg in unique for indices in placements(*arg))
    assert orders == 4178
    results = [bound(*arg) for arg in unique]
    assert all(results)
    peaks = tuple(max(values) for values in zip_longest(*(r for r,t in results),fillvalue=0))
    end = max(t for r,t in results)
    print('SPLIT_QUEUE',len(starts),2653,len(unique),orders,peaks,end,'releaseProof=False',flush=True)
    assert peaks == (1235,1328,1411,0,0,0) and end == 1460
    # Without the induction on Z, or without the minimum selection index
    # of the second A, the respective coarse bounds must still fail.
    cases = {u for u in starts if u[0] in (0xda94,0xdeea,0xdeec)}
    raw = profiles(h,ins,irq,mask,bypass,cases,cold=False)
    assert {u[0] for u,items in raw.items() if not all(bound(*arg) for arg in items)} == {u[0] for u in cases}
    early = {u[0] for u,items in rows.items() for arm,seq in items
             if arm is not None and not bound(0,seq)}
    assert early == {0x2dcf0,0x2dcf4}
    print('SPLIT_CONTROLS',len(cases),len(early),flush=True)


def run(root,folder,*,follow=None):
    with patch.dict(vectors.IMAGES,{IMAGES['double'][0]:IMAGES['double'][2]}):
        price = vectors.verify(root,folder)
    assert price == dict(A=248,O=85,R=82,T=84,read=33)
    wake.initial(folder,LAYOUT)
    # Bind the actual ELF and annotated listing using the existing inventory.
    graph,irq = paths.linked(root,folder,38351)
    g,entry,ins = graph
    wake.owners(g,ins,irq,LAYOUT)
    mask = irq['admission_blocked_states'](g,ins)
    bypass,busy = probes(g,ins,irq,mask)
    verify(g,entry,ins,irq,mask,bypass,busy)
    if follow is not None:
        follow(g,entry,ins,irq,mask,bypass,busy)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
