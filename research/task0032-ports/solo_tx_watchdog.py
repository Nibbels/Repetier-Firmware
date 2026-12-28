"""Couple the watchdog branch to the same lease result. Solo X44 #2995.
Use the three inputs of solo_tx_fg_stop and enable assertions.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_fg_stop as prior

chain,dms = prior.chain,prior.dms
START = (0xef22,0xef24,0xef26)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    # The locked watchdog can only clear the two requests via the
    # failure call. In that case the cookie test must see failure too.
    lease = (0xdbba,0)
    feed = (0xef1c,1)
    def callees(key):
        return {u[0][0]:k for u,k in contexts[key]['calls'].items()}
    assert callees(feed)=={0xef40:lease,0xef7c:(0xef10,0),0xef9c:(0xd294,0),
                           0xefd2:(0xd294,0),0xf014:(0x7146,0)}
    assert callees(lease)=={0xdc16:(0xdb4e,0)}
    assert [op(p) for p in (0xdb4e,0xdb50,0xf00c,0xf010,0xf012)]==[
        ('ldi','r24, 0x01'),('sts','0x0809, r24'),('lds','r24, 0x0809'),
        ('cpse','r24, r1'),('rjmp','.-22')]
    assert target(ins[0xf012][2])==0xeffe
    assert [op(p) for p in (0xdbd2,0xdbf4,0xef5a,0xef66)]==[
        ('lds',f'r25, 0x{a:04x}') for a in (0x7ec,0x7ed,0x7ec,0x7ed)]
    assert [op(p)for p in (0xdbd6,0xdbf8)]==[('and','r25, r25')]*2
    for p,q in ((0xdbd8,0xdbf4),(0xdbfa,0xdc1c),(0xefe4,0xf00c)):
        assert op(p)[0]=='breq' and target(ins[p][2])==q
    assert [op(p) for p in (0xef5e,0xef60,0xef64,0xef6a,0xef6c,0xef6e,0xef70,0xef88,0xefe2)]==[
        ('ldi','r24, 0x01'),('cpse','r25, r1'),('ldi','r24, 0x00'),('ldi','r28, 0x00'),
        ('cpse','r25, r1'),('ldi','r28, 0x02'),('or','r28, r24'),('cpse','r28, r1'),('and','r28, r28')]
    assert op(0xef62)[0]=='rjmp' and target(ins[0xef62][2])==0xef66
    assert op(0xef26)==('cli','') and op(0xf000)==('out','0x3f, r16')
    for key in (feed,lease,(0xef10,0),(0xd294,0)):
        for u in contexts[key]['graph']:
            p = u[0][0]
            m,arg = op(p)
            if key==feed and (p<0xef28 or 0xf000<p<0xf00c):
                continue
            assert not u[1]
            assert m not in ('st','std','xch','lac','las','lat','sei')
            if m=='sts':
                assert int(arg.split(',')[0],16) not in (0x809,0x7ec,0x7ed)
            if key in ((0xef10,0),(0xd294,0)):
                assert 'r28' not in arg and m not in ('call','rcall')
    assert not any('r28' in op(p)[1] for p in ins if 0xef72<=p<=0xefe2
                   and p not in (0xef76,0xef78,0xef88,0xefe2))
    assert {u[0][0]for u in contexts[feed]['graph'] if u[1]} == {
         0xef1c,0xef1e,0xef20,0xef22,0xef24,0xef26,0xf002,0xf004,0xf006,0xf008,0xf00a}
    assert [op(p) for p in (0xef76,0xef78,0xef88,0xefe2)] == [
        ('and','r24, r28'),('cpse','r24, r28'),('cpse','r28, r1'),('and','r28, r28')]
    # Enumerate exact branch charges in checkHeaterLeases.
    @cache
    def check(mode,key):
        if key not in closed:
            return 0
        c = contexts[key]
        graph = c['graph']
        fixed = {0xdbd8:0xdbf4,0xdbfa:0xdc1c} if mode=='idle' else {}
        @cache
        def walk(u):
            p = u[0][0]
            if p==0xdc16 and mode in ('idle','live'):
                return None
            if not graph[u]:
                assert op(p)[0]=='ret'
                return cost('ret')
            options = [edge_cycles(ins,cost,target,u[0],v[0])+t for v in graph[u]
                       if fixed.get(p,v[0][0])==v[0][0] and (t:=walk(v)) is not None]
            if options:
                return max(options)+check(mode,c['calls'].get(u))+4*(p in sites)
        return walk(c['entry'])
    results=[]
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        def solve(mode):
            fixed = {'failed':{0xf010:0xf012},'live':{0xef88:0xef8a,0xefe4:0xefe6}}.get(mode,{})
            body = check(mode,lease)
            @cache
            def walk(i,k):
                p,child,_ = nodes[i]
                if not k and not blocked[i]:
                    return 0
                sub = check(mode,child)
                tails=[edge_cycles(ins,cost,target,(p,),(nodes[j][0],))+t for j in edges[i]
                        if fixed.get(p,nodes[j][0])==nodes[j][0]
                        and (t:=walk(j,k-int(not blocked[i]))) is not None]
                if tails:
                    return max(tails)+sub+4*(p in sites)
                assert edges[i]
            rows={}
            for p in START:
                i, = (i for i,(q,_,on) in enumerate(nodes) if on and q==p)
                rows[p]=tuple(walk(i,k)for k in range(1,8))
            print('WD_LEASE',mode,body,rows[0xef26],flush=True)
            return rows
        raw,*modes = map(solve,('raw','failed','idle','live'))
        results.append((raw,{p:tuple(map(max,zip(*(r[p]for r in modes),strict=True)))for p in START}))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    (raw,rows), = results
    assert raw[0xef26]==(311,313,315,317,322,324,325)
    assert rows=={0xef26:(263,265,267,269,274,276,277),
                  0xef24:(1,264,266,268,270,275,277),0xef22:(2,3,266,268,270,272,277)}
    return rows


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert set(proof).isdisjoint(adjusted)
    table = table | {p:tuple(map(min,zip(table[p],r,strict=True)))for p,r in proof.items()}
    rest = {k:b for k,b in remaining.items() if k[1] not in proof}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        selected = {k for k in remaining if k[1] in proof and (k[0] in dms.NULL)==empty}
        result = chain.check(selected,rows,prices,table,*entry,costs,gap,pending,
                    allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        rest.update({k:b & remaining[k] for k,b in result.items() if b & remaining[k]})
    print('WD_RX',name,tx,first,chain.counts(rest),sum(b.bit_count() for b in rest.values()),
          'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    original = dms.moving.foreground
    proofs = []
    def capture(curves,*args):
        proofs.append(foreground(*args))
        return original(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'foreground',capture):
        prior.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
