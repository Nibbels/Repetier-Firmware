"""X44 #2995, foreground transport fault and relative direct motion.
Use the three inputs and hypotheses of solo_tx_combined.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
from solo_tx_combined import chain,dms
import solo_tx_fg_terminal as terminal

FAULT = {0x70f8,0x70fa}
DIRECT = {0x26b4c:1,0x26b4e:0,0x164bc:1,0x164be:0}
RELATIVE,UI = 0x26c1e,0x166fc


def timer(g,start,ins,irq):
    op = partial(dms.axes.op,ins)
    # The terminal writers and their constants are checked in fg_state.
    # Inspect the old interrupt without the regular MOVING restrictions.
    assert [op(p) for p in (0xe608,0xe60c,0xe60e)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06')]
    assert op(0xe610)[0]=='brcc' and irq['target'](ins[0xe610][2])==0xe61e
    for p,q in ((0xe608,0xe60c),(0xe60c,0xe60e),(0xe60e,0xe610)):
        assert {v[0] for u in g if u[0]==q for v in g.pred[u]}=={p}
    h = nx.subgraph_view(g,filter_edge=lambda u,v:u[0]!=0xe610 or v[0]==0xe612)
    reached = nx.descendants(h,start)|{start}
    assert len(reached)==87 and {u[0] for u in reached if not h[u]}=={0xe6a2}
    assert reached<=irq['admission_blocked_states'](g,ins)
    assert {u[0] for u in reached if op(u[0])[0] in ('st','std','sts')}=={
        0xdb50,0xdb54,0xdb60,0xdb62,0xdb64,0xe618}
    assert all(not op(u[0])[1].startswith('0x0aa2,') for u in reached)
    # scan_arm.timer identifies 2223a as the sole possible direct-state
    # update by other vectors, and verifies both regular Timer1 entries.
    assert [op(p) for p in (0x22234,0x22238,0x2223a)]==[
        ('cpi','r25, 0x03'),('ldi','r24, 0x03'),('sts','0x0856, r24')]
    assert all(0<=(value-1)%256<3 for value in (1,2,3))
    print('TRANSPORT_TIMER',len(reached),flush=True)


def predicates(ins,target):
    op = partial(dms.axes.op,ins)
    assert [op(p) for p in (0x70f0,0x70f4,0x70f8,0x70fa)]==[
        ('lds','r24, 0x0aa2'),('cpi','r24, 0x01'),('in','r28, 0x3f'),('cli','')]
    assert op(0x70f6)[0]=='brne' and target(ins[0x70f6][2])==0x7106
    assert [op(p) for p in (0x26b4c,0x26b4e,0x26c1c,RELATIVE,0x26c22)]==[
        ('in','r17, 0x3f'),('cli',''),('ldi','r24, 0x01'),('sts','0x0856, r24'),('out','0x3f, r17')]

    assert [op(p) for p in (0x164bc,0x164be,0x166fa,UI,0x16700,0x16702)]==[
        ('std','y+24, r19'),('cli',''),('ldi','r24, 0x02'),('sts','0x0856, r24'),
        ('ldd','r12, y+24'),('out','0x3f, r12')]


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    predicates(ins,target)
    for pc,arg in ((0x70f4,'r24, 0x00'),(0x26c1c,'r24, 0x00'),(RELATIVE,'0x0857, r24'),
                   (0x166fa,'r24, 0x00'),(UI,'0x0857, r24')):
        w,m,_ = ins[pc]
        try:
            predicates(ins|{pc:(w,m,arg)},target)
        except AssertionError:
            continue
        raise AssertionError(('unnoticed changed gate',hex(pc)))
    print('TRANSPORT_CONTROLS',5,flush=True)
    # Both linked copies test terminal==1 before the interrupted PC.
    assert {key for key,c in contexts.items() for u in c['graph'] if u[0][0] in FAULT}=={
        (0x70ea,1),(0x9df2,1)}
    for key in ((0x70ea,1),(0x9df2,1)):
        h = contexts[key]['graph']
        for p,q in ((0x70f0,0x70f4),(0x70f4,0x70f6),(0x70f6,0x70f8),(0x70f8,0x70fa)):
            assert {v[0][0] for u in h if u[0][0]==q for v in h.pred[u]}=={p}
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        def pc(i):
            return nodes[i][0]
        def index(p):
            i, = (i for i in range(len(nodes)) if pc(i)==p)
            return i
        assert not any(blocked[index(p)] for p in DIRECT)
        def check(prefix,cli,arm,after,first):
            assert set(edges[index(prefix)])=={index(cli)}
            seen = set()
            def visit(i):
                if i in seen or not blocked[i]:
                    return
                seen.add(i)
                assert edges[i]
                for j in edges[i]:
                    visit(j)
            for i in edges[index(cli)]:
                visit(i)
            # The write is masked and the only preceding instruction
            # loads the constant. No later stores through seven openings.
            assert index(arm) in seen
            assert {i for i in seen if index(arm) in edges[i]}=={index(arm-2)}
            i = index(arm)
            for p in (*after,*range(first,first+16,2)):
                i, = edges[i]
                assert pc(i)==p
                if p>=first:
                    assert ins[p][1] in ('mov','ldi','movw','adiw','eor','inc','ldd')
                if p>first:
                    assert not blocked[i]
        check(0x26b4c,0x26b4e,RELATIVE,(0x26c22,),0x26c24)
        check(0x164bc,0x164be,UI,(0x16700,0x16702),0x16704)
        @cache
        def avoid(i,k,level):
            if not k and not blocked[i]:
                return 0
            p,child,_ = nodes[i]
            if p in (RELATIVE,UI):
                # This is the first masked section after the CLI,
                # not another visit reached after an earlier release.
                assert level==-1
                return None
            assert edges[i]
            take = int(not blocked[i])
            options = [edge_cycles(ins,cost,target,(p,),(pc(j),))+t for j in edges[i]
                       if (t:=avoid(j,k-take,level-take)) is not None]
            if options:
                return closed.get(child,0)+4*(p in sites)+max(options)
        result.append({p:tuple(avoid(index(p),k,n) for k in range(1,8)) for p,n in DIRECT.items()})
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    proof, = result
    assert proof=={0x26b4c:(1,39,41,42,46,48,50),0x26b4e:(38,40,41,45,47,49,51),
                   0x164bc:(2,88,90,92,94,96,97),0x164be:(86,88,90,92,94,95,96)}
    print('RELATIVE_REJECT',proof,flush=True)
    return proof


def qualify(proof,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert DIRECT.keys().isdisjoint(adjusted)
    rest = {k:b for k,b in pairs.items() if k[1] not in FAULT and k[1] not in DIRECT}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        for p,limit in DIRECT.items():
            group = {k:b for k,b in pairs.items() if k[1]==p and (k[0] in dms.NULL)==empty}
            if not group:
                continue
            def check(curves):
                answer = chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                    allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
                for k,v in answer.items():
                    if v & group[k]:
                        rest[k] = rest.get(k,0) | (v & group[k])
            check(proof)
            with patch.object(chain,'walks',partial(terminal.limited,limit=limit)):
                check(table)
    assert all(not b & ~pairs[k] for k,b in rest.items())
    print('TRANSPORT_RX',name,tx,first,len(pairs)-len(rest),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    import solo_tx_reentry_clock as prior
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def capture(*args):
        timer(*args)
        return old_t(*args)
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',fg):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
