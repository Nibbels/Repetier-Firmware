"""X44 #2995, Z retry at publication, under solo_tx_dms_publish conditions."""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_dms_publish as prior
import solo_tx_reentry_clock as clock
import solo_tx_strain_retry as strain

chain,dms = prior.chain,prior.dms
stores = strain.prior.stores
IN,CLI = 0x92a8,0x92aa
PAIRS = {(strain.FIRST,IN),(strain.STEP,CLI)}


def stage(ins,target):
    op = partial(dms.axes.op,ins)
    assert [op(p) for p in (0x1ebec,0x1ebf0,0x1ebf4,0x1ebf6)]==[
        ('lds','r24, 0x043c'),('cpi','r24, 0x03'),('ldi','r24, 0x02'),('sts','0x043c, r24')]
    assert ins[0x1ebf2][1]=='brne' and target(ins[0x1ebf2][2])==0x1ebfa
    assert [op(p) for p in (IN,CLI,0x97be,0x97c4,0x92cc)]==[
        ('in','r17, 0x3f'),('cli',''),('ldi','r24, 0x00'),('and','r24, r24'),('out','0x3f, r17')]
    assert ins[0x97c6][1]=='brne' and target(ins[0x97c6][2])==0x97ca


def revoke(g,pc):
    # Every revocation reaches the stage test. On return 3 is impossible.
    expected = {0x1ebe4:{0x1ebe8},0x1ebe8:{0x1ebec},0x1ebec:{0x1ebf0},0x1ebf0:{0x1ebf2},
                0x1ebf2:{0x1ebf4,0x1ebfa},0x1ebf4:{0x1ebf6},0x1ebf6:{0x1ebfa}}
    seen = set()
    for u in g:
        if pc(u) in expected:
            assert {pc(v) for v in g[u]}==expected[pc(u)]
            seen.add(pc(u))
    assert seen==set(expected)


def timer(g,start,ins,irq,archive):
    # strain.timer proves that a clean observation at 91ec cannot reach
    # either Z retry, even after several Timer1s and seamless handovers.
    peers,_ = strain.prior.wait.nested(ins,irq,archive)
    assert not stores(ins,peers,{0x43c})
    assert stores(ins,{u[0] for u in g},{0x43c})=={0x1ebf6}
    revoke(g,lambda u:u[0])
    view = nx.subgraph_view(g,filter_edge=lambda u,v:dms.axes.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    # The retry inspected the active direction byte with bit 6 set.
    # Neither the active pointer nor this byte changes before the return.
    for p in (strain.retry.AGE,strain.retry.FLAG):
        u = dms.retire.node(h,p)
        tested = dms.retire.node(h,0x2d246)
        span = (nx.descendants(h,tested) & nx.ancestors(h,u)) | {u} | nx.descendants(h,u)
        assert not nx.has_path(nx.restricted_view(h,[tested],[]),start,u)
        assert all(ins[v[0]][1] not in ('st','std','xch','lac','las','lat') for v in span)
        assert not stores(ins,{v[0] for v in span},strain.DIR|{0x168b,0x168c,0x43c})
    print('DMS_STAGE_TIMER',len(peers),flush=True)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    stage(ins,target)
    for p,arg in ((0x1ebec,'r24, 0x043b'),(0x1ebf0,'r24, 0x02'),(0x1ebf4,'r24, 0x03'),
                  (0x97be,'r24, 0x01'),(0x97c4,'r23, r23')):
        w,m,_ = ins[p]
        try:
            stage(ins|{p:(w,m,arg)},target)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    pc = lambda u:u[0][0]
    sense = dms.moving.sense
    revoke(contexts[0x1ebce,0]['graph'],pc)
    # A failed first check revokes at 91e6. A positive first check sees
    # bit 6 clear. The Z retry therefore entails a revocation. No fresh
    # settlement can be published between 91ec and the second lock.
    c = contexts[sense.SERVICE]
    h = nx.DiGraph((pc(u),pc(v)) for u,v in c['graph'].edges)
    assert nx.has_path(h,0x91ec,IN) and not nx.has_path(nx.restricted_view(h,[0x91ec],[]),sense.SERVICE[0],IN)
    points = nx.descendants(h,0x91ec)&nx.ancestors(h,CLI)
    todo,seen = {k for u,k in c['calls'].items() if pc(u) in points},set()
    while todo:
        key = todo.pop()
        seen.add(key)
        ctx = contexts[key]
        assert not ctx['unknown']
        points.update(pc(v) for v in ctx['graph'])
        todo.update(set(ctx['calls'].values())-seen)
    assert not stores(ins,points,{0x43c}) and not points & set(sites)
    assert not stores(ins,points,strain.DIR|{0x168b,0x168c})
    # 97c0 has the short argument. candidate returns false on Z. This
    # forces the rejection at 1ee36 and 97c6; stage 3 cannot be revoked
    # a second time. No further restriction after the OUT at 92cc.
    forced = {0x206bc:0x206c4,0x206e0:0x20732,0x1ee36:0x1edf6,
              0x97c6:0x97c8,0x1ebf2:0x1ebfa}
    assert 0x97c0 in sense.SHORT
    assert all(set(h.pred[b])=={a} for a,b in ((0x97be,0x97c0),(0x97c0,0x97c4),(0x97c4,0x97c6)))
    def price(key,choices):
        @cache
        def walk(active,u):
            ctx = contexts[active]
            g = ctx['graph']
            p = pc(u)
            child = ctx['calls'].get(u)
            if p==0x92ce:
                assert child==(0x8b54,1) and u[1:] == (1,True)
                assert contexts[child]['entry'][1:]==(1,False)
                return cost(ins[p][1])
            assert p not in sites and (p==CLI or not u[1])
            if not g[u]:
                assert ins[p][1]=='ret'
                return cost('ret')
            charge=0
            if child:
                assert child in closed
                if active==key:
                    assert child=={0x97c0:sense.CONTEXT,0x92c8:(0x1ebce,0)}[p]
                charge=walk(child,contexts[child]['entry'])
            return charge+max(edge_cycles(ins,cost,target,u[0],v[0])+walk(active,v) for v in g[u]
                              if choices.get(p,pc(v))==pc(v))
        g = contexts[key]['graph']
        entry, = (u for u in g if pc(u)==IN)
        cli, = g[entry]
        assert pc(cli)==CLI and cli[1:]==entry[1:]==(1,False)
        assert edge_cycles(ins,cost,target,entry[0],cli[0])==1
        return walk(key,cli)
    for key in (sense.SERVICE,(0x1f5e2,1)):
        graph = contexts[key]['graph']
        assert {(pc(u),pc(v)) for u,v in graph.edges if pc(u) in h}==set(h.edges)
        rates = tuple(price(key,rule) for rule in ({0x206bc:0x206c4,0x206e0:0x20732},
                        {p:q for p,q in forced.items() if p!=0x1ebf2},forced))
        assert rates==(297,288,286),rates
    print('DMS_STAGE_FG',len(points),rates,'controls',5,flush=True)
    return rates


def qualify(proof,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    e,rates = proof
    assert e==285 and gap==13 and pending[0]==204
    group = {k:b for k,b in pairs.items() if k in PAIRS}
    def curves(value):
        row = (value,)+tuple(value+x for x in table[0x8b54][:6])
        return {CLI:row,IN:(1,)+tuple(x+1 for x in row[:6])}
    assert all(tuple(table[p])==v for p,v in curves(rates[0]).items())
    def evaluate(model,tab):
        out = chain.check(group,rows,prices,tab,*fresh,model,gap,pending,
            allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        return {k:b&group[k] for k,b in out.items() if b&group[k]}
    if group:
        assert inside[strain.FIRST]==(175,177)
        earlier = {strain.STEP:{0:e},strain.FIRST:{1:e+175,2:e+177}}
        assert not evaluate(earlier,table)
        # With one clock at IN before CLI the zero-wait entry cannot
        # preempt this lock. A positive wait uses all seven openings
        # before returning to it. Keep the existing reentry calculation.
        with patch.object(chain,'walks',partial(clock.profiles,chain.walks,kind='retry')):
            assert evaluate(costs,curves(rates[0]))==group
            missing = evaluate(costs,curves(rates[1]))
            assert sum(b.bit_count() for b in missing.values())==1
            assert not evaluate(costs,curves(rates[2]))
    rest = {k:b for k,b in pairs.items() if k not in group}
    print('DMS_STAGE',name,tx,first,[(hex(p),b.bit_count()) for (p,q),b in group.items()],
          chain.counts(rest),sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = strain.timer,dms.moving.foreground
    clocks,proofs = [],[]
    def capture(*args):
        clocks.append(old_t(*args))
        timer(*args)
        return clocks[0]
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        e, = clocks
        rates, = proofs
        qualify((e,rates),*args,follow=follow)
    with patch.object(strain,'timer',capture),patch.object(dms.moving,'foreground',fg):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
