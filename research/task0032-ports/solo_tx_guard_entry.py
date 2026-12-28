"""X44 #2995, guard admission before the interrupted foreground.
Same three inputs and assumptions as solo_tx_cmp_wait, valid MoveQueue.
"""
from functools import cache, partial
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_cmp_wait as wait

chain, dms = wait.chain, wait.dms
GUARD = {0x242ec,0x242ee,0x242f0}
RESUME = {0xe7f4,0xe7f6}
WATCH = {0x856,0x168b,0x168c,0x168f} | set(range(0x46a,0x472))


def stores(ins,pcs):
    return {p for p in pcs if ins[p][1]=='sts' and
            int(dms.axes.op(ins,p)[1].split(',')[0],16) in WATCH}


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    op = partial(dms.axes.op,ins)
    key = 0x23f46,1
    owner = contexts[key]
    assert {k for k,c in contexts.items() for u in c['graph'] if u[1] and u[0][0] in GUARD} == {key}
    def at(c,p):
        u, = (u for u in c['graph'] if u[0][0]==p)
        return u
    def must(c,end,way):
        h = c['graph']
        assert nx.has_path(h,c['entry'],end)
        for pc in way:
            assert not nx.has_path(nx.restricted_view(h,[at(c,pc)],[]),c['entry'],end)
    a = at(owner,0x2402a)
    assert owner['calls'][a] == (0x2368e,1)
    assert op(0x2402e) == ('cpse','r24, r1') and op(0x24030)[0]=='rjmp'
    assert {v[0][0] for v in owner['graph'].pred[at(owner,0x24030)]}=={0x2402e}
    for pc in GUARD:
        must(owner,at(owner,pc),(0x2402a,0x2402e,0x24030))
    predicate = contexts[owner['calls'][a]]
    h = predicate['graph']
    assert {u[0][0] for u in h if not h[u]} == {0x23724,0x38804}
    assert [op(p) for p in range(0x2371c,0x23726,2)] == [
        ('ldi','r24, 0x00'),('pop','r28'),('pop','r17'),('pop','r16'),('ret','')]
    must(predicate,at(predicate,0x23724),(0x2371c,))
    last = at(predicate,0x38804)
    must(predicate,last,(0x236f6,0x236fa,0x236fe,0x23702,0x23706,0x387ca,0x387cc,0x38802))
    for load,addr in ((0x236f6,'0x168f'),(0x236fe,'0x0856')):
        assert op(load)==('lds','r24, '+addr) and op(load+4)==('cpse','r24, r1')
        assert {v[0][0] for v in h[at(predicate,load+6)]} == {0x2371c}
    # The only nonzero return is the locked all-zero test.
    assert [op(p) for p in (0x387cc,0x387e4,0x387f6,0x387fe,0x38800,0x38802)] == [
        ('cli',''),('brne','.+26'),('ldi','r24, 0x01'),('breq','.+2'),
        ('ldi','r24, 0x00'),('out','0x3f, r25')]
    body = {p:op(p) for p in sorted(ins) if 0x236f6<=p<=0x2374e or 0x387ca<=p<=0x38804}
    assert sha256(str(body).encode()).hexdigest() == 'bc372785b0acb1e61a19bef6d44bcf9c18997ea922a378fd3978944e6eaee191'
    # All intervening foreground instructions, including math library
    # calls. Object-relative stores must keep their usual ownership.
    seen,pcs = set(),set()
    def visit(c,span):
        assert not c['unknown']
        for u in span:
            pcs.add(u[0][0])
            child = c['calls'].get(u)
            if child and child not in seen:
                seen.add(child)
                visit(contexts[child],contexts[child]['graph'])
    visit(predicate,nx.descendants(h,at(predicate,0x236f6)) & nx.ancestors(h,last))
    f = owner['graph']
    visit(owner,nx.descendants(f,a) & (nx.ancestors(f,at(owner,0x242f0)) | {at(owner,0x242f0)}))
    assert (len(seen),len(pcs)) == (29,1053) and not stores(ins,pcs)
    assert not any(u[1] for u in h if 0x387ce<=u[0][0]<=0x38802)
    print('GUARD_FG',len(seen),len(pcs),flush=True)


def timer(g,start,ins,irq,slots,archive):
    op = partial(dms.axes.op,ins)
    peers,_ = wait.nested(ins,irq,archive)
    # stopDirectMove changes only states 1..7. With state 0 all
    # three unsigned offset tests fail (255, 250 and 252).
    assert stores(ins,peers)=={0x2223a}
    assert [op(p) for p in (0x2222c,0x22230,0x22234,0x22240,0x22244,0x22254,0x22256)] == [
        ('lds','r24, 0x0856'),('ldi','r25, 0xff'),('cpi','r25, 0x03'),('ldi','r25, 0xfa'),
        ('cpi','r25, 0x02'),('subi','r24, 0x04'),('cpi','r24, 0x02')]
    # Interrupts cannot publish a new queue element. With zero direct
    # command and no active entry, neither the pause nor the terminal
    # path can dispatch a move. Zero correction remains zero.
    assert stores(ins,{u[0] for u in g}) & {p for p in ins if ins[p][1]=='sts' and
            op(p)[1].startswith('0x168f,')} == {0x28480}
    assert [op(p) for p in (0x2847a,0x2847e,0x28480)] == [
        ('lds','r24, 0x168f'),('subi','r24, 0x01'),('sts','0x168f, r24')]
    rules = {0xe888:0xe88a,0xe8b6:0xe8ba,0xe8ca:0xe886,0x30ebe:0x30ed4,
             0xebea:0xec0e,0xebf0:0xebf4,0x310f0:0x310f2,0xec84:0xec86,0x30f8e:0x30f90}
    spans = ((0x2222c,0x2225c),(0xe87a,0xe8d0),(0xebe0,0xebf4),(0xec28,0xec86),(0x30eb0,0x30ed8),
             (0x30f66,0x30f8e),(0x310c8,0x310f0))
    code = {p:op(p) for p in sorted(ins) if any(lo<=p<=hi for lo,hi in spans)}
    assert sha256(str(code).encode()).hexdigest() == '46f1dd8f18a122103544baa50e2bf4f5dfab2280892fa3738b6c56e88475e504'
    def cut(choices,exclude=()):
        view = nx.subgraph_view(g,filter_node=lambda u:u[0] not in exclude,
                                filter_edge=lambda u,v:choices.get(u[0],v[0])==v[0])
        return nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    # Inductive step for any number of intervening Timer1 invocations.
    full = cut(rules)
    assert all(ins[u[0]][1]=='reti' for u in full if not full[u])
    assert not stores(ins,{u[0] for u in full})
    assert rules.keys() <= {u[0] for u in full}
    # In MOVING, 0xebf0 requires a populated queue. Neither direction
    # there is now possible. Keep TX sites even on incomplete paths.
    assert dms.axes.adc.MOVING[0xebf0] == 0xebf2
    h = cut(rules | dms.axes.adc.MOVING,{0xebf0})
    assert {u[0] for u in h if not h[u] and ins[u[0]][1]!='reti'}=={0xebec}
    assert (len(full),len(h)) == (1205,1024)
    mask = irq['admission_blocked_states'](g,ins)
    @cache
    def early(u):
        if not h[u]:
            return 0 if ins[u[0]][1]=='reti' else 8
        return min(int(v not in mask)+early(v) for v in h[u])
    candidates = {u[0] for u in h if u not in mask and early(u)<7}
    assert all(early(u)>=7 for u in h if u[0]==0xe7a8)
    print('GUARD_TIMER',len(full),len(h),len(candidates),flush=True)
    return candidates,{p:slots['settled'][p][1] for p in RESUME}


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    candidates,settled = proof
    selected = {k:b for k,b in remaining.items() if k[1] in GUARD}
    group = {k:b for k,b in selected.items() if k[0] in candidates}
    assert {p for p,q in group} <= RESUME and GUARD.isdisjoint(adjusted)
    check = chain.check(group,rows,prices,table,*fresh,settled,gap,pending,
                        allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
    assert not check
    rest = {k:b for k,b in remaining.items() if k not in selected}
    print('GUARD_ENTRY',name,tx,first,len(selected),len(group),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def capture(*args):
        data = old_t(*args)
        proofs.append(timer(*args,data[0],archive))
        return data
    def fg(curves,*args):
        foreground(*args)
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',fg):
        wait.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
