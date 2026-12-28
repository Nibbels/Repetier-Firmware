"""X44 #2995, masked heater revocations and stale Timer3 flags.

Same three inputs as solo_tx_fg_state. No regular ADC lead required
for the broad case. Both channels may still fail their lease check.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_fg_state as state

dms,chain = state.dms,state.chain


def foreground(curves,ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = lambda pc: dms.axes.op(ins,pc)
    def branch(pc,name,dest):
        assert ins[pc][1]==name and target(ins[pc][2])==dest
    # The original revoke check validates both calls, channel
    # preservation and the zero written by the first call.
    for p,q in ((0xdc2c,0xdc36),(0xdc80,0xdc90),(0xdc84,0xdc94)):
        branch(p,'breq',q)
    branch(0xdc32,'brne',0xdc36)
    assert [op(p) for p in (0xdc2a,0xdc30,0xdc7e,0xdc82)] == [
        ('and','r24, r24'),('cpi','r24, 0x01'),('and','r29, r29'),('cpi','r29, 0x01')]
    branch(0xdc16,'call',0xdb4e)
    assert [op(p) for p in (0xdb4e,0xdb50,0xdbc2,0xdbc6)] == [
        ('ldi','r24, 0x01'),('sts','0x0809, r24'),('lds','r25, 0x0809'),('cpse','r25, r1')]
    assert {pc for pc in ins if ins[pc][1]=='sts' and op(pc)[1].startswith('0x0809,')}=={0xdb50,0xd900}
    for key in ((0xdc98,0),(0xdc98,1),(0x2b444,0)):
        c = contexts[key]
        for pc,child in ((0xdca0,0xdc1e),(0xdca6,0xdc1e)):
            assert {k for u,k in c['calls'].items() if u[0][0]==pc} == {(child,0)}
        for p,q in ((0xdc9c,0xdc9e),(0xdc9e,0xdca0),(0xdca0,0xdca4),(0xdca4,0xdca6)):
            h = c['graph']
            u, = (u for u in h if u[0][0]==q)
            assert not u[1] and {v[0][0] for v in h.pred[u]} == {p}
    # solo_adc_wrap checks the masked snapshot and acknowledgement in
    # every sync. A pending initial flag and one more wrap are allowed.
    assert op(0xde66)==op(0xde72)==('sbic','0x18, 0')
    assert op(0xde84)==('sbis','0x18, 0')
    branch(0xde68,'rjmp',0xde72)
    branch(0xde74,'call',0xd13e)
    assert closed[0xde4e,0] < 65536*256
    assert {key for key,c in contexts.items() if any(u[0][0] in (0xdca0,0xdca6)
            for u in c['graph'])} == {(0xdc98,0),(0xdc98,1),(0x2b444,0)}
    assert all(not u[1] for c in contexts.values() for u in c['graph']
               if u[0][0] in (0xdca0,0xdca4,0xdca6))
    assert ins[0xdc1c][1]=='ret' and ins[0xdb68][1]=='ret'
    assert all(ins[p][1] not in ('jmp','rjmp','call','rcall','brne','breq')
               for p in ins if 0xdb4e <= p < 0xdb68)
    assert [op(p) for p in (0xe43e,0xe458,0xdc1a)] == [
        ('mov','r13, r24'),('and','r13, r13'),('ldi','r24, 0x00')]
    branch(0xe43a,'call',0xdbba)
    branch(0xe448,'call',0xd294)
    branch(0xe45a,'breq',0xe454)
    assert not any('r13' in op(u[0][0])[1] for u in contexts[0xd294,0]['graph'])

    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    source = []
    def observe(edges,blocked,charge,limit):
        assert len(edges) == len(nodes) == 107545 and limit==7
        source.append((edges,blocked))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    (edges,blocked), = source

    # Refine only the caller groups containing the affected masks.
    starts = {}
    for i,(p,_,on) in enumerate(nodes):
        if on and p in curves and max(curves[p]) >= 280:
            starts.setdefault(p,[]).append(i)

    def solve(refine):
        @cache
        def body(key,mode=0):
            if key not in closed:
                return 0
            c = contexts[key]
            h = c['graph']
            gate = {0xde72:0xde74,0xde84:0xde86} if refine else {}
            if mode in (1,2):
                gate.update({0xdc2c:0xdc36,0xdc80:0xdc90})
            if mode in (3,4):
                gate.update({0xdc2c:0xdc2e,0xdc32:0xdc34,0xdc80:0xdc82,0xdc84:0xdc94,
                             0xdbd8:0xdbf4})
            if mode == 3:
                gate[0xdbc6] = 0xdbc8

            @cache
            def walk(u):
                pc = u[0][0]
                if mode in (2,5) and pc==0xdc16:
                    return None
                if not h[u]:
                    return cost(ins[pc][1])
                tails = [edge_cycles(ins,cost,target,u[0],v[0])+t
                         for v in h[u] if gate.get(pc,v[0][0])==v[0][0]
                         and (t:=walk(v)) is not None]
                if tails:
                    return price(pc,c['calls'].get(u),mode)+4*(pc in sites)+max(tails)

            t = walk(c['entry'])
            assert t is not None
            return t

        def price(pc,child,mode=0):
            if refine and pc in (0xdca0,0xdca6):
                # The calls bracket no opening. Charge the first at its
                # maximum, then the remaining part of the joint cap.
                first = body(child,1)
                both = max(first+body(child,3),body(child,2)+body(child,4))
                assert (first,both)==(157,280)
                return first if pc==0xdca0 else both-first
            return body(child,mode)

        @cache
        def step(i,k,failed=False):
            if not k and not blocked[i]:
                return 0
            pc,child,_ = nodes[i]
            def advance(t,latch):
                return t+4*(pc in sites)+max((
                    edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+
                    step(j,k-int(not blocked[i]),latch and pc!=0xe45a)
                    for j in edges[i] if not (latch and pc==0xe45a) or nodes[j][0]==0xe454),
                    default=cost(ins[pc][1]))
            if refine and pc==0xe43a:
                return max(advance(body(child,5),False),advance(body(child),True))
            return advance(price(pc,child),failed)

        result = {p:tuple(max(step(i,k) for i in ii) for k in range(1,8)) for p,ii in starts.items()}
        print('FG_LEASE_CAP',refine,len(result),body((0xde4e,0)),body((0xdc98,0)),
              result[0xe438],result[0x1f414],flush=True)
        return result

    raw,alt = solve(False),solve(True)
    assert all(raw[p]==tuple(curves[p]) for p in raw)
    assert len(raw) == 279 and all(max(x-y for x,y in zip(r,raw[p]))<=0 for p,r in alt.items())
    changed = {p:r for p,r in alt.items() if r!=raw[p]}
    assert len(changed) == 90
    assert [changed[p][0] for p in (0xdc9c,0xf08c,0x2b4f8,0xe438,0x1f414)]==[296,457,457,691,462]
    return changed


def run(root,observer,archive,*,follow=None):
    old = dms.moving.foreground
    proofs = []
    def inspect(*args):
        proofs.append(foreground(*args))
        return old(*args)
    def check(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
              costs,inside,gap,pending):
        reduced, = proofs
        assert adjusted.keys().isdisjoint(reduced)
        caps = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in reduced.items()}
        changed = {p for p,r in caps.items() if r!=tuple(table[p])}
        rest = {k:b for k,b in remaining.items() if k[1] not in changed}
        for cleared,entry in ((False,fresh),(True,(short,{}))):
            subset = {k:b for k,b in remaining.items() if (k[0] in dms.NULL)==cleared and k[1] in changed}
            current = chain.check(subset,rows,prices,caps,*entry,costs,gap,pending,
                         allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
            assert all(b & ~remaining[k]==0 for k,b in current.items())
            rest.update(current)
        print('FG_LEASE',name,tx,first,len(changed),chain.counts(rest),
              sum(b.bit_count()for b in rest.values()),'releaseProof=False',flush=True)
        if (name,tx,first)==('broad',84,1):
            assert (len(remaining),len(rest)) == (662,650)
        if follow:
            follow(name,tx,first,rest,table|caps,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    with patch.object(dms.moving,'foreground',inspect):
        state.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
