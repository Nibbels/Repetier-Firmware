"""Audit the local UDRIE0 scheduling trial. Supply 1b16d032 checkout and defer or front build."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from unittest.mock import patch
import networkx as nx
import solo_guard_paths as paths
import solo_guard_vectors as vectors
from solo_guard_axes import operation

IMAGE = ('ee284468c76e5e27b061201ee98acb4f99a07abc2a4e92b19bdb45cfc008bfac',247332,
         '07dc679b3a260dc94f801653200aa2955711f6209090d48c30c8b1c988905fed')
FRONT = ('681f480393567ef45ffc8811dd4c2e26915be16222f20eaa522ec7006cc37506',247360,
         'a4b56e78155c6d5398cd1d535b5bc5ccb47a2db543490413bdad5e39a5382a0d')
IMAGES = {'defer':IMAGE, 'front':FRONT}


def handlers(ins,irq,front):
    from pwm_sample_state import SKIP
    # Foreground, TX itself and Timer1 cannot execute during these vectors.
    # Require valid data objects and indices for the indirect stores.
    assert irq['target'](ins[128][2]) == irq['target'](ins[132][2])
    todo = [4*v for v in (21,22,23,25,32)]
    seen, stores = set(), set()
    while todo:
        pc = todo.pop()
        if pc in seen:
            continue
        seen.add(pc)
        w,m,a = ins[pc]
        assert m not in ('icall','eicall','ijmp','eijmp','xch','lac','las','lat','sei')
        if m in ('ret','reti'):
            continue
        if m in ('jmp','rjmp','call','rcall') or m.startswith('br'):
            todo.append(irq['target'](a))
            if m in ('jmp','rjmp'):
                continue
        if m in SKIP:
            todo.append(pc+w+ins[pc+w][0])
        if m == 'sts':
            assert not a.lower().startswith('0x00c1,')
        if m in ('st','std'):
            stores.add(pc)
        todo.append(pc+w)
    assert len(seen) == 1169
    expected = {0x1294c,0x1294e,0x12a66,0x12a68,0x12d68,0x12d6a,0x12d86,
                0x12d88,0x12f6c,0x12f7e,0x12fd8,0x12fda,0x12fee,0x12ff0,
                0x12ff2,0x12ff4,0x12ffe,0x13224,0x13226,0x13238,0x17952}
    assert stores == (expected if front else {0x25b42,0x25b44,0x25c5c,0x25c5e,0x25f5e,0x25f60,0x25f7c,
                      0x25f7e,0x26162,0x26174,0x261ce,0x261d0,0x261e4,0x261e6,
                      0x261e8,0x261ea,0x261f4,0x2641a,0x2641c,0x2642e,0x2ab2c})
    print('DEFER_IRQ',len(seen),len(stores),flush=True)


def addresses(front):
    return (0x136c2,0x136ca,0x1386c) if front else (0x2689c,0x268a4,0x26a46)


def audit(g,entry,ins,irq,front):
    read,low,restore = addresses(front)
    op = lambda pc: operation(ins,pc)
    def states(pc):
        return {u for u in g if u[0] == pc}
    seq = (read,read+4,read+6,low)
    assert [op(p) for p in seq] == [
        ('lds','r28, 0x00c1'),('mov','r24, r28'),('andi','r24, 0xdf'),('sts','0x00c1, r24')]
    assert all(len(states(p)) == 1 for p in seq)
    for p,q in zip(seq,seq[1:]):
        assert set.union(*(set(g.pred[u]) for u in states(q))) == states(p)
    assert all(not u[-1] for p in seq for u in states(p))
    assert op(restore) == ('sts','0x00c1, r28')
    writes = {u for u in g if ins[u[0]][1] == 'sts' and op(u[0])[1].startswith('0x00c1,')}
    ends = states(restore)
    assert len(ends) == 3 and writes == ends | states(low)
    assert {u[0] for u in g if not g[u]} == ({0x135a8} if front else {0x2679e})
    assert all(op(u[0])[0] == 'reti' for u in g if not g[u])
    start, = states(low)
    opened = {u for u in g if u[-1]}
    before = opened & nx.descendants(nx.restricted_view(g,[start],[]),entry)
    if front:
        assert len(before) == 6 and {u[0] for u in before} == {
            0x136a8,0x136aa,0x136ac,0x136ae,0x136be,0x136c0}
    else:
        assert not before
    assert all(not u[-1] and not (opened & nx.descendants(g,u)) for u in ends)
    assert not any(not g[u] for u in nx.descendants(nx.restricted_view(g,ends,[]),start))
    # Verify r28 from the ANDI through each masked restore. Model a
    # zero-displacement RCALL as three bytes of temporary stack space.
    todo = [(start,True,())]
    seen, restored = set(), set()
    peak = 0
    while todo:
        u,live,saved = todo.pop()
        if (u,live,saved) in seen:
            continue
        seen.add((u,live,saved))
        m,a = op(u[0])
        r = a.split(', ')[0]
        if u in ends:
            assert live and not saved
            restored.add(u)
            continue
        assert g[u]
        if m == 'rcall':
            assert a == '.+0'
            saved += (False,)*3
        elif m == 'push':
            saved += (r == 'r28' and live,)
        elif m == 'pop':
            assert saved
            if r == 'r28':
                live = saved[-1]
            saved = saved[:-1]
        elif (m not in irq['NO_WRITE'] and r == 'r28' and not m.startswith('br')) or \
                re.search(r'(?:^|, )(?:y\+|-y)(?:,|$)',a):
            live = False
        assert live or True in saved
        peak = max(peak,len(saved))
        todo.extend((v,live,saved) for v in g[u])
    assert restored == ends and (len(seen),peak) == (38011-int(front),51)
    eligible = {u for u in opened-before if any(ins[v[0]][1] != 'sei' for v in g.pred[u])}
    assert (len(eligible),len({u[0] for u in eligible})) == (21313-2*front,4039-2*front)
    print('DEFER_CONTROL',len(seen),len(eligible),4039-2*front,len(ends),flush=True)


def run(root,folder,*,follow=None):
    digest = sha256((folder/paths.BOARD/'build/Repetier.ino.hex').read_bytes()).hexdigest()
    name, = (k for k,v in IMAGES.items() if v[0] == digest)
    front = name == 'front'
    read,low,restore = addresses(front)
    with patch.dict(vectors.IMAGES,{digest:IMAGES[name][2]},clear=True):
        assert vectors.verify(root,folder)['T'] == 84
    (g,entry,ins),irq = paths.linked(root,folder,38273 if front else 38261)
    handlers(ins,irq,front)
    audit(g,entry,ins,irq,front)
    for pc,a in ((read,'r28, 0x00c0'),(read+6,'r24, 0xef'),(restore,'0x00c1, r24'),
                 (0x387ee if front else 0x36fd4,'r27')):
        w,m,_ = ins[pc]
        try:
            audit(g,entry,ins|{pc:(w,m,a)},irq,front)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation',hex(pc)))
    print('DEFER_CONTROLS',name,4,'releaseProof=False')
    if follow is not None:
        assert front
        follow(g,entry,ins,irq)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
