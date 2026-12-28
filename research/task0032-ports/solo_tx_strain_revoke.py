"""X44 #2995, DMS revocation on loss of the active queue pointer.
Inputs and assumptions of solo_tx_fg_stop. No new operating exclusions.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_cmp_wait as wait
import solo_tx_fg_stop as stop

chain,dms = stop.chain,stop.dms
WATCH = {0x168b,0x168c,0x438,0x439}
ORIGINS = {0x9336,0x9338,0x93a8,0x93aa,0x9d1c,0x9d1e,0x9dde}


def stores(ins,pcs,addresses=WATCH):
    return {p for p in pcs if ins[p][1]=='sts' and
            int(dms.axes.op(ins,p)[1].split(',')[0],16) in addresses}


def timer(g,start,ins,irq,archive):
    """Inductive step across a *complete* Timer1, also outside MOVING."""
    op = partial(dms.axes.op,ins)
    peers,_ = wait.nested(ins,irq,archive)
    assert not stores(ins,peers)
    clear = {0x28472,0x28476,0x31426,0x3142a}
    assert stores(ins,{u[0] for u in g}) == clear | {
        0x2d1a4,0x2d1a8,0x31404,0x31408,0x1ebd8,0x1ebe4}
    # Reuse the two matching reads of stepsRemaining and dir. There
    # are two entry states at the first test, merging at its third PC.
    end = dms.retire.node(g,0x2d236)
    prefix = nx.ancestors(g,end) | {end}
    entries = {u for u in prefix if u[0]==0x31490}
    assert len(entries)==2 and not nx.has_path(nx.restricted_view(g,entries,[]),start,end)
    for u in entries:
        assert not nx.descendants(g,u) & entries
        dms.retire.repeated(g.subgraph(prefix-(entries-{u})),start,ins,irq)

    # The three direct-move calls to finishMove pass queued=false in
    # r22. None of them can retire a queued move.
    direct = {0xe8a4,0x28908,0x29908}
    def before(p):
        return {v[0] for u in g if u[0]==p for v in g.pred[u]}
    # Timer1 also enters revocation through the original 0x0438 test.
    assert [before(p) for p in (0x1ebd2,0x1ebd4,0x1ebd6,0x1ebd8,0x1ebdc,0x1ebe0,0x1ebe2,0x1ebe4)] == [
        {0x1ebce},{0x1ebd2},{0x1ebd4},{0x1ebd6},{0x1ebd4,0x1ebd8},{0x1ebdc},{0x1ebe0},{0x1ebe2}]
    for ret in direct:
        assert [op(p) for p in range(ret-10,ret-4,2)] == [
            ('ldi','r22, 0x00'),('ldi','r24, 0x16'),('ldi','r25, 0x08')]
        assert all(before(p)=={p-2} for p in range(ret-8,ret-2,2))
        assert op(ret-4)[0]=='call' and irq['target'](ins[ret-4][2])==0x2c970
    assert [op(p) for p in range(0x2c970,0x2c97e,2)] == [
        ('push','r28'),('push','r29'),('movw','r28, r24'),('ldd','r24, y+3'),
        ('andi','r24, 0x0f'),('std','y+3, r24'),('cpse','r22, r1')]
    assert all(before(p)=={p-2} for p in range(0x2c972,0x2c97e,2))

    # Initially active. The queue entry reads this pointer before any
    # Timer1 writes to it. Exclude only the null arm of this test.
    assert [op(p) for p in (0x313ce,0x313d2,0x313d6)] == [
        ('lds','r28, 0x168b'),('lds','r29, 0x168c'),('sbiw','r28, 0x00')]
    assert [before(p) for p in (0x313d2,0x313d6,0x313d8)]==[{0x313ce},{0x313d2},{0x313d6}]
    assert ins[0x313d8][1]=='breq' and irq['target'](ins[0x313d8][2])==0x313dc
    for u in g:
        if u[0]==0x313d8:
            assert not stores(ins,{v[0] for v in nx.ancestors(g,u)},{0x168b,0x168c})

    def possible(u,v):
        if u[0]==0x2c97c and u[1][-1] in direct:
            return v[0]==0x2c980
        return u[0]!=0x313d8 or v[0]!=0x313dc
    h = nx.subgraph_view(g,filter_node=lambda u:u[0] not in (0x2d236,0x1ebe4),filter_edge=possible)
    live = nx.descendants(h,start) | {start}
    # Without a revoke the only possible clear is in the seamless
    # transition. Every return after this clear has stored a new active
    # pointer at 0x2d1a4/0x2d1a8, 0x0c63+65*index, never zero.
    writes = {u for u in live if u[0] in clear}
    assert {u[0] for u in writes}=={0x28472,0x28476}
    assert {u[1] for u in writes}=={(0xe8d0,0x2d194,0x2ca52)}
    assert stores(ins,{u[0] for u in live},{0x168b,0x168c})=={0x28472,0x28476,0x2d1a4,0x2d1a8}
    cut = nx.restricted_view(h,[u for u in live if u[0]==0x2d1a8],[])
    for u in writes:
        assert not any(ins[v[0]][1]=='reti' for v in nx.descendants(cut,u))
    path = (0x2d194,*range(0x2d198,0x2d1a6,2),0x2d1a8)
    assert [op(p) for p in path] == [
        ('lds','r24, 0x168d'),('ldi','r31, 0x41'),('mul','r24, r31'),('movw','r24, r0'),
        ('eor','r1, r1'),('subi','r24, 0x9d'),('sbci','r25, 0xf3'),
        ('sts','0x168c, r25'),('sts','0x168b, r24')]
    assert all(before(b)=={a} for a,b in zip(path,path[1:]))
    assert 0<0xc63+65*255<65536
    print('STRAIN_ACTIVE',len(g),len(live),len(writes),flush=True)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    """From the first readiness test until the three later locked tests."""
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    sense = dms.moving.sense
    def graph(key):
        return nx.DiGraph((u[0][0],v[0][0]) for u,v in contexts[key]['graph'].edges)
    c,h = contexts[sense.SERVICE],graph(sense.SERVICE)
    assert nx.is_directed_acyclic_graph(h)
    def path(g,points):
        for a,b in zip(points,points[1:]):
            assert set(g.pred[b])=={a}
    def body(pcs,expected):
        assert [op(p) for p in pcs]==expected
    def locked(points):
        assert all(not u[1] for u in c['graph'] if u[0][0] in points)

    # Revocation leaves observation idle (0) or revoked (3), and sets both
    # low bits of evidence. A failed initial check always takes this path.
    revoke = graph((0x1ebce,0))
    assert {tuple(t) for t in nx.all_simple_paths(revoke,0x1ebce,0x1ebe4)} == {
        (0x1ebce,0x1ebd2,0x1ebd4,*branch,0x1ebdc,0x1ebe0,0x1ebe2,0x1ebe4)
        for branch in ((),(0x1ebd6,0x1ebd8))}
    body((0x1ebce,0x1ebd2,0x1ebd6,0x1ebd8,0x1ebe2,0x1ebe4),[
        ('lds','r24, 0x0438'),('and','r24, r24'),('ldi','r24, 0x03'),
        ('sts','0x0438, r24'),('ori','r24, 0x03'),('sts','0x0439, r24')])
    assert op(0x1ebd4)[0]=='breq' and target(ins[0x1ebd4][2])==0x1ebdc
    assert not nx.has_path(nx.restricted_view(revoke,[0x1ebe4],[]),0x1ebce,0x1ebfa)
    calls = {u[0][0]:key for u,key in c['calls'].items()}
    assert calls[0x91e6]==(0x1ebce,0) and calls[0x9460]==sense.CONTEXT
    assert not nx.has_path(nx.restricted_view(h,[0x91e6,0x9468],[]),0x91e0,0x91ec)
    path(h,[0x9460,0x9464,0x9466,0x9468])
    assert op(0x9464)==('mov','r13, r24') and op(0x9466)==('and','r24, r24')
    assert set(h[0x946a])=={0x91e6}
    assert not nx.has_path(nx.restricted_view(h,[0x91e0],[]),sense.SERVICE[0],0x91ec)
    assert op(0x91e0)[0]=='cli' and op(0x9468)[0]=='brne' and target(ins[0x9468][2])==0x946c
    locked(nx.descendants(h,0x91e0) & nx.ancestors(h,0x91f2))
    # With a null pointer, queuedMotionMoving is false (solo_tx_dms_null).
    # All other branches before its call return false as well.
    ctx = graph(sense.CONTEXT)
    assert not nx.has_path(nx.restricted_view(ctx,[0x2065e,0x206b2],[]),0x2064a,0x20730)
    assert not nx.has_path(nx.restricted_view(ctx,[0x206b2],[]),0x2064a,0x1ee48)
    assert set(nx.descendants(ctx,0x2065e))=={0x20660,*range(0x20728,0x20732,2)}
    assert op(0x2065e)==('ldi','r24, 0x00')
    assert all(op(p)[0]=='pop' and op(p)[1]!='r24' for p in range(0x20728,0x20730,2))
    assert op(0x206b2)[0]=='call' and target(ins[0x206b2][2])==sense.MOVING[0]
    assert op(0x206b8)[0]=='breq' and target(ins[0x206b8][2])==0x2065e

    # Active or revoked at 91ec. No foreground pointer writer. The ANDI
    # preserves both dirty bits, and only collecting (1) may become prepared.
    seen,pcs = set(),set()
    def visit(key,points):
        source = contexts[key]
        assert not source['unknown']
        pcs.update(points)
        for u,child in source['calls'].items():
            if u[0][0] in points and child not in seen:
                seen.add(child)
                visit(child,{v[0][0] for v in contexts[child]['graph']})
    for p in ORIGINS:
        assert nx.has_path(h,0x91ec,p)
        assert not nx.has_path(nx.restricted_view(h,[0x91ec],[]),sense.SERVICE[0],p)
    visit(sense.SERVICE,nx.descendants(h,0x91ec) & nx.ancestors(h,0x93aa) | {0x93aa})
    assert ORIGINS <= pcs and not pcs & set(sites)
    assert stores(ins,pcs)=={0x9372,0x937a,0x9bee,0x9d2c,0x1ebd8,0x1ebe4}
    path(h,[0x936c,0x9370,0x9372])
    body((0x936c,0x9370,0x9372),[
        ('lds','r25, 0x0439'),('andi','r25, 0xe3'),('sts','0x0439, r25')])
    assert op(0x937a)==op(0x9d2c)==('sts','0x0438, r1')
    path(h,[0x9be4,0x9be8,0x9bea,0x9bec,0x9bee])
    body((0x9be4,0x9be8,0x9bec,0x9bee),[
        ('lds','r25, 0x0438'),('cpi','r25, 0x01'),('ldi','r25, 0x02'),('sts','0x0438, r25')])
    assert op(0x9bea)[0]=='brne' and target(ins[0x9bea][2])==0x9bf2
    locked({0x936c,0x9370,0x9372,0x9be4,0x9be8,0x9bea,0x9bec,0x9bee})

    # For null active pointer, the 3 later tests must fail. Keep the
    # bypass before 0x933e, all subsequent masks and every interrupt.
    forced = {0x9344:0x9346,0x9d36:0x9d38,0x93b2:0x93b4}
    for a,b,t in ((0x933e,0x9342,0x9344),(0x93ac,0x93b0,0x93b2)):
        path(h,[a,b,t])
        body((a,b),[('lds','r24, 0x0439'),('andi','r24, 0x03')])
    path(h,[0x9d28,0x9d2c,0x9d30,0x9d34,0x9d36])
    body((0x9d28,0x9d30,0x9d34),[
        ('lds','r18, 0x0438'),('sts','0x043a, r1'),('cpi','r18, 0x02')])
    for p,dst in forced.items():
        assert op(p)[0]=='breq' and dst==p+2 and dst in h[p]
    locked(set(forced))
    assert not nx.has_path(nx.restricted_view(h,[0x9338],[]),0x91ec,0x9344)
    assert not nx.has_path(nx.restricted_view(h,[0x9d1e],[]),0x91ec,0x9d36)
    assert not nx.has_path(nx.restricted_view(h,[0x93aa],[]),0x91ec,0x93b2)

    # Both remaining paths from the validity CLI return zero in r24.
    # No intervening instruction or IRQ changes the restored value.
    cut = nx.restricted_view(h,[],[(0x9344,0x9348)])
    assert {tuple(t) for t in nx.all_simple_paths(cut,0x9338,0x936c)} == {
        (0x9338,0x933a,0x933c,*part,0x936c) for part in
        ((),(0x933e,0x9342,0x9344,0x9346,0x97da,0x97dc))}
    assert op(0x933a)==('and','r24, r24') and op(0x933c)[0]=='breq'
    assert op(0x97da)==('ldi','r24, 0x00')
    assert op(0x9376)==op(0x9384)==('cpse','r24, r1')
    assert not any('r24' in op(p)[1] for p in nx.descendants(h,0x936c) & nx.ancestors(h,0x9384)
                   if p!=0x9376)
    forced.update({0x9376:0x937a,0x9384:0x9388})

    @cache
    def walk(u,k):
        p = u[0][0]
        if not k and u[1] and not u[2]:
            return 0
        child = c['calls'].get(u)
        assert p not in sites and (child is None or child in closed), (hex(p), child)
        return closed.get(child,0) + max(
            edge_cycles(ins,cost,target,u[0],v[0]) + walk(v,k-int(u[1] and not u[2]))
            for v in c['graph'][u] if forced.get(p,v[0][0])==v[0][0])
    result = {}
    for p in sorted(ORIGINS):
        u, = (u for u in c['graph'] if u[0][0]==p and u[1])
        result[p] = tuple(walk(u,k) for k in range(1,8))
    assert (len(seen),len(pcs))==(52,2857)
    assert [result[p][0] for p in (0x9338,0x93aa,0x9d1e)]==[26,44,39]
    print('STRAIN_REVOKED',len(seen),len(pcs),[(hex(p),v)for p,v in result.items()],flush=True)
    return result


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    sub = {k:b for k,b in remaining.items() if k[0] in dms.NULL and k[1] in proof}
    reduced = {q:tuple(map(min,zip(steps,adjusted[q],strict=True))) for q,steps in proof.items()}
    new = chain.check(sub,rows,prices,reduced,short,{},costs,gap,pending,
                      allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
    assert not new
    rest = {k:b for k,b in remaining.items() if k not in sub}
    print('STRAIN_REVOKE',name,tx,first,len(sub),len(new),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted|reduced,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def capture(*args):
        timer(*args,archive)
        return old_t(*args)
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',fg):
        stop.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
