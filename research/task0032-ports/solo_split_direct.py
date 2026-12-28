"""X44 double, full Timer1 TX graph. Arguments as in solo_split_paths."""
from itertools import zip_longest
from pathlib import Path
import sys

import networkx as nx
import solo_split_paths as paths

OWNER = {0xdc22:0xdc66}
NORMAL = {0x13958:0x1395c,0x1396e:0x1395c,0x14bb4:0x14bb6}
GUARDED = {0x1499a:0x1499c}


def stop(ins,op,target,pred):
    # No stale read of a running phase when the foreground resumes.
    assert pred[0xa130] == {0xa170,0xd520,0x13422,0x17208,0x284f2}
    seen, todo = set(), [0xa130]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        m,a = op(p)
        if m == 'cli':
            continue
        assert pred[p] and m in ('brcc ldi sbic subi rjmp sbiw sub call sbc cpc cpse sbrc '
                                 'brne or breq lds cpi cp sts and movw brcs sbis').split()
        if m == 'call':
            assert target(p) in (0xa130,0x23682,0x287a0,0xb57a,0x25414)
        if m == 'sts':
            assert int(a.split(',')[0],0) >= 0x200
        todo.extend(pred[p])
    assert len(seen) == 214
    assert {p for p in seen if op(p)[0]=='cli'} == {0xa166,0xd438,0x133e0,0x16e7a,0x284b4}
    for lo,hi in ((0xb57a,0xb590),(0x287a0,0x287bc),(0x3213a,0x32166)):
        for p in range(lo,hi+1,2):
            if p not in ins:
                continue
            m,a = op(p)
            assert m in 'ori brne sts ldi ret breq and lds andi cpi mov movw ld ldd subi brcs'.split()
            if m.startswith('br'):
                assert p < target(p) <= hi
            if m == 'sts':
                assert int(a.split(',')[0],0) >= 0x200
            if lo == 0x3213a:
                assert a.startswith(('r24,','0x04')) or m.startswith('br') or m == 'ret'
        assert op(hi) == ('ret','')
    # Straight-line routines preserving the saved (clear) I bit. The only
    # subroutine below 0x25414 uses r24 and no SREG write.
    saves = ((18,0x23682,0x23696),(16,0x25424,0x25484),(17,0x25428,0x2544c))
    for lo,hi in ((0x23682,0x23698),(0x25414,0x25496)):
        for p in range(lo,hi,2):
            if p not in ins:
                continue
            m,a = op(p)
            assert m in 'lds std ldi out call st pop in cli push'.split()
            if m == 'call':
                assert target(p) == 0x3213a
            if m == 'out':
                assert p in (0x23696,0x2544c,0x25484)
            for reg,first,last in saves:
                if first < p < last:
                    assert not a.startswith(f'r{reg},') and (m,a) != ('pop',f'r{reg}')
        assert op(hi) == ('ret','')
    for reg,first,last in saves:
        assert op(first) == ('in',f'r{reg}, 0x3f') and op(last) == ('out',f'0x3f, r{reg}')

    # Only an input 6 or 7 can produce 8 or 9. Remaining writes give 3 or 10.
    assert [op(p) if not op(p)[0].startswith(('br','rjmp')) else (op(p)[0],target(p))
            for p in range(0xa130,0xa162,2) if p in ins] == [
        ('lds','r24, 0x0856'),('ldi','r25, 0xff'),('add','r25, r24'),('cpi','r25, 0x03'),
        ('brcc',0xa144),('ldi','r24, 0x03'),('sts','0x0856, r24'),('ret',''),
        ('ldi','r25, 0xfa'),('add','r25, r24'),('cpi','r25, 0x02'),('brcc',0xa158),
        ('cpi','r24, 0x06'),('breq',0xa154),('ldi','r24, 0x09'),('rjmp',0xa13e),
        ('ldi','r24, 0x08'),('rjmp',0xa13e),('subi','r24, 0x04'),('cpi','r24, 0x02'),
        ('brcc',0xa142),('ldi','r24, 0x0a'),('rjmp',0xa13e)]
    assert all(pred[p] and all(0xa130 <= q <= 0xa160 for q in pred[p])
               for p in range(0xa134,0xa162,2) if p in ins)


def view(g,rule):
    return nx.subgraph_view(g,filter_edge=lambda u,v: rule.get(u[0],v[0]) == v[0])


def verify_owner(g,entry,ins,irq):
    pred = paths.wake.predecessors(ins,irq)
    op = lambda p: paths.wake.axes.operation(ins,p)
    target = lambda p: irq['target'](ins[p][2])
    stop(ins,op,target,pred)
    def writes(addr):
        return {p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith(addr+',')}
    task,owner = writes('0x0856'),writes('0x078b')
    assert 0x4a8 <= 0x78b < 0x856 < 0x17d5  # BSS clear in wake.owners
    assert owner == {0xdc2a,0xdd00,0x1dfdc,0x2d24c}
    assert task == {0xa13e,0xb532,0xc346,0xdcf6,0x1886a,0x1f47a,0x27932,0x366a4,0x3679a,0x36a72}
    zeros = {0xb532,0x366a4,0x3679a}
    assert all(op(p)==('sts','0x0856, '+('r1' if p in zeros else 'r24')) for p in task)
    assert all(op(p)==('sts','0x078b, r24') for p in owner)
    for p,k in ((0xc346,1),(0x1886a,2),(0x1f47a,4),(0x27932,1),
                (0xdc2a,255),(0xdd00,255),(0x1dfdc,1),(0x2d24c,1)):
        assert pred[p]=={p-2} and op(p-2)==('ldi',f'r24, 0x{k:02x}')
    assert pred[0x36a72]=={0x36a70,0x36b56,0x36b5a} and pred[0xdcf6]=={0xdcf4,0xde58}
    for p,k in ((0x36a70,10),(0x36b52,5),(0x36b58,4),(0xdcf4,7),(0xde56,6)):
        assert op(p)==('ldi',f'r24, 0x{k:02x}')
    assert op(0x36b54)==('cpse','r3, r1') and pred[0x36b54]=={0x36b52}
    for p in (0x36b56,0x36b5a,0xde58):
        assert pred[p]=={p-2} and op(p)[0]=='rjmp'

    # Only Timer1 can publish running or change the direction owner.
    seen, todo = set(), list(owner|{0xdcf6})
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        assert pred[p] or p == 4*17
        todo.extend(pred[p])
    assert 4*17 in seen and {u[0] for u in g} & (task|owner) == owner|{0xdcf6}
    # A new running phase necessarily publishes Direct before any opening.
    for u in (u for u in g if u[0]==0xdcf6):
        blocked = nx.subgraph_view(g,filter_node=lambda v:v[0]!=0xdd00)
        before = nx.descendants(blocked,u)
        assert len(before)==18 and not any(v[-1] or not g[v] for v in before|{u})
        assert {v[0] for v in nx.descendants(g,u)} & (task|owner) == {0xdd00}

    # Running on entry stays nonzero even under stop. The optional queue
    # predicate returns zero for owner=Direct, so no queue writer is reached.
    node = lambda p: next(u for u in g if u[0]==p)
    start,check = node(0xdb9c),node(0xdc22)
    assert all(sum(u[0]==p for u in g)==1 for p in (0xdb9c,0xdc22))
    assert not ({u[0] for u in nx.ancestors(g,check)} & (task|owner))
    span = nx.descendants(g,start) & nx.ancestors(g,check)
    assert len(span)==101 and not any(u[-1] for u in span|{start,check})
    assert op(0xdb9c)==('lds','r28, 0x0856') and op(0xdbd8)==('cpse','r28, r1')
    assert op(0xdba8)==('and','r28, r28') and pred[0xdbaa]=={0xdba8}
    stable(span,op,{0xdbd8,0xdba8})
    assert op(0xdbe6)==('call','0x1d9c6')
    assert [op(p) for p in (0x1d9d6,0x1d9da,0x1d9ea,0x1d9ec,0x1d9ee,0xdbea)] == [
        ('lds','r24, 0x078b'),('cpi','r24, 0x01'),('ldi','r24, 0x00'),
        ('out','0x3f, r25'),('ret',''),('and','r24, r24')]
    assert op(0x1d9d4)[0]=='breq' and target(0x1d9d4)==0x1d9ea
    assert op(0x1d9dc)[0]=='brne' and target(0x1d9dc)==0x1d9ea
    assert pred[0x1d9ec]=={0x1d9ea,0x1d9e8} and pred[0xdbec]=={0xdbea}
    assert op(0xdbec)[0]=='breq' and target(0xdbec)==0xdba8
    for p,q in ((0x1d9c6,0x1d9d4),(0x1d9d4,0x1d9dc),(0x1d9ec,0x1d9ee),
                (0xdbe6,0xdbec),(0xdbb2,0xdbb8),(0xdbf4,0xdbfc),(0xdc0c,0xdc12),
                (0xdc14,0xdc1a),(0xdc1c,0xdc22)):
        while p<q:
            nxt = p+ins[p][0]
            assert pred[nxt]=={p}
            p = nxt
        assert p==q
    assert {v[0] for v in g[node(0x1d9ee)]}=={0xdbea}
    active = view(g,{0xdbd8:0xdbda,0xdbaa:0xdbae,0xdbec:0xdba8})
    assert not ({u[0] for u in nx.descendants(active,entry)} & {0x1dfdc,0x2d24c})

    # Reach the owner comparison only through filters removing phase
    # zero, ten, 1..3, five and four, all in this same masked interval.
    assert [op(p) for p in (0xdbb2,0xdbf4,0xdc0c,0xdc14)]==[('lds','r24, 0x0856')]*4
    assert [op(p) for p in (0xdbb6,0xdbf8,0xdbfa,0xdc10,0xdc18,0xdc1c,0xdc20)]==[
        ('cpi','r24, 0x0a'),('subi','r24, 0x01'),('cpi','r24, 0x03'),('cpi','r24, 0x05'),
        ('cpi','r24, 0x04'),('lds','r24, 0x078b'),('cpi','r24, 0xff')]
    for p,m,q in ((0xdbaa,'brne',0xdbae),(0xdbb8,'brne',0xdbf4),(0xdbfc,'brcc',0xdc0c),
                  (0xdc12,'breq',0xdc14),(0xdc1a,'breq',0xdc1c)):
        assert op(p)[0]==m and (target(p)==q if m!='breq' else target(p)==0xdc6c)
        without = nx.subgraph_view(g,filter_edge=lambda u,v:(u[0],v[0])!=(p,q))
        assert not nx.has_path(without,entry,check)
    assert op(0xdc22)[0]=='breq' and target(0xdc22)==0xdc66


def stable(span,op,expected):
    assert {u[0] for u in span if 'r28' in op(u[0])[1]}==expected
    for u in span:
        m,a = op(u[0])
        assert m not in ('ld','st') or ('-y' not in a and 'y+' not in a)


def verify_guard(g,entry,ins,irq):
    op = lambda p: paths.wake.axes.operation(ins,p)
    pred = paths.wake.predecessors(ins,irq)
    starts = {u for u in g if u[0]==0x13948}
    tests = {u for u in g if u[0] in NORMAL|GUARDED}
    assert (len(starts),len(tests))==(2,7)
    assert op(0x13944)==('lds','r28, 0x0817') and op(0x13948)==('andi','r28, 0x60')
    assert pred[0x13948]=={0x13944}
    assert not tests & nx.descendants(nx.restricted_view(g,starts,[]),entry)
    before = set.union(*(nx.ancestors(g,v) for v in tests))
    for u in starts:
        after = nx.descendants(g,u)
        assert not starts & after and len(before & after)==1336
        stable(before & after,op,{0x13958,0x1396c,0x139b4,0x13ade,0x14bb2})
    assert op(0x139b4)[0]==op(0x13ade)[0]=='cpi'
    for p in (0x13958,0x1499a):
        assert op(p)==('cpse','r28, r1') and ins[p+2][0]==2
    for p,m,t in ((0x1396e,'breq',0x1395c),(0x14bb4,'brne',0x14bba)):
        assert pred[p]=={p-2} and op(p-2)==('and','r28, r28')
        assert op(p)[0]==m and irq['target'](ins[p][2])==t
    # Also check ABI zero for the two CPSEs and the dispatch test.
    todo = [u for u in g if u[0] in (0xdbd8,0x13958,0x1499a)]
    seen = set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        m,a = op(u[0])
        if (m,a)==('eor','r1, r1'):
            continue
        assert not m.startswith(('mul','fmul')) and (not a.startswith('r1,') or m in ('cp','cpc'))
        assert not (m=='movw' and a.startswith('r0,')) and (m,a)!=('pop','r1')
        assert g.pred[u]
        todo.extend(g.pred[u])


def verify(g,entry,ins,irq,mask,bypass,busy):
    verify_owner(g,entry,ins,irq)
    verify_guard(g,entry,ins,irq)
    for check,pc,m,a in ((verify_owner,0xa166,'sei',''),(verify_owner,0xa148,'cpi','r25, 0x03'),
                         (verify_owner,0xdcfe,'ldi','r24, 0x01'),(verify_guard,0x1396c,'eor','r28, r28')):
        try:
            check(g,entry,ins|{pc:(2,m,a)},irq)
        except AssertionError:
            continue
        raise AssertionError(hex(pc))
    starts = paths.origins(g,ins,busy)
    assert (len(starts),len({u[0] for u in starts}))==(21296,4030)
    assert paths.origins(g,ins,busy-{0xdaa6})-starts == {u for u in g if u[0]==0xdaa6}
    assert paths.rearm(g,mask)==(19,{(0x2de42,0x2dee2)})
    raw = paths.profiles(g,ins,irq,mask,bypass,starts)
    def failed(rows):
        return [(u,arg) for u,items in rows.items() for arg in items if paths.bound(*arg) is None]
    bad = failed(raw)
    cases = {u for u,arg in bad}
    assert len(bad)==3 and len(cases)==2 and {u[0] for u in cases}=={0xda92,0xda94}
    def split(rule):
        return paths.profiles(view(g,rule),ins,irq,mask,bypass,cases)
    for rule in (OWNER,NORMAL,GUARDED):
        assert [u[0] for u,arg in failed(split(rule))]==[0xda94]
    unique = {item for u,items in raw.items() if u not in cases for item in items}
    for mode in (NORMAL,GUARDED):
        groups = split(OWNER|mode)
        assert set(groups)==cases and not failed(groups)
        unique.update(item for items in groups.values() for item in items)
    orders = sum(1 for arg in unique for indices in paths.placements(*arg))
    assert (len(unique),orders)==(795,5893)
    results = [paths.bound(*arg) for arg in unique]
    assert all(results)
    peaks = tuple(max(col) for col in zip_longest(*(r for r,t in results),fillvalue=0))
    end = max(t for r,t in results)
    assert (peaks,end)==((1244,1328,1411,0,0,0),1460)
    print('SPLIT_DIRECT',len(starts),4030,len(unique),orders,peaks,end,'releaseProof=False',flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
