"""X44 #2995, foreground drain results and both possible startTimer calls.
Use the same inputs and assumptions as solo_tx_fg_disarm.
"""
from functools import cache, partial
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_fg_disarm as prior
from solo_tx_fg_start import ARM, CLEAR, DRAIN

chain,dms = prior.chain,prior.dms
CLI = {0x13ace,0x28262,0x2745c}
START = CLI | {0x13acc,0x28260,0x27452,0x27458,0x2745a,0x1d588,0x1d58a,0x1d58c}
# CALL -> (decision PC, successor if drain returned 1).
TESTS = {0x13af8:(0x13afe,0x13b00),0x282cc:(0x282d2,0x282d4),
         0x274b8:(0x274bc,0x274be),0x1d58e:(0x1d594,0x1d596)}


def bodies(ins,contexts,closed,sites,cost,target):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    code = {p:op(p) for p in sorted(ins) if 0x2edac<=p<=0x2eeee}
    assert sha256(str(code).encode()).hexdigest() == 'fb29a1f2fdc04c060e28b9a088b0b49e05a2f69be8f94f92dbceb4c18aa2c655'
    # CLEAR passes the same updated word that DRAIN reloads; the first
    # ARM cannot write that word, nor any of its own precondition bytes.
    assert [op(p) for p in (0x2ee9c,0x2eea0,0x2eebc,0x2eec0,0x2eedc)] == [
        ('sts','0x0a36, r25'),('sts','0x0a35, r24'),('lds','r28, 0x0a35'),
        ('lds','r29, 0x0a36'),('movw','r24, r28')]
    assert [op(p) for p in (0x2eec4,0x2eec6,0x2eeca,0x2eecc,0x2eee2,0x2eee4,0x2eee8)] == [
        ('ldi','r24, 0x01'),('sbiw','r28, 0x00'),('ldi','r24, 0x00'),
        ('sts','0x0a43, r24'),('ldi','r24, 0x01'),('or','r28, r29'),('ldi','r24, 0x00')]
    assert [op(p) for p in (0x2ee06,0x2ee0a,0x2ee72)] == [
        ('lds','r24, 0x0a43'),('and','r24, r24'),('sts','0x006e, r19')]
    for key in (ARM,CLEAR,DRAIN):
        assert key in closed and all(not u[1] for u in contexts[key]['graph'])
    assert not {p for p in code if op(p)[0] in ('st','std','las','lac','lat','xch')}
    assert {p for p in code if op(p)[0]=='sts' and int(op(p)[1].split(',')[0],16) in
            {0x6e,0x809,0xaa2,0xa35,0xa36,0xa43,0xa45,*range(0xa3a,0xa3e)}} == {
                0x2ee72,0x2ee9c,0x2eea0,0x2eecc}
    def prices(gates):
        new = {}
        for key in (ARM,CLEAR,DRAIN):
            c = contexts[key]
            h = c['graph']
            @cache
            def walk(u):
                pc = u[0][0]
                if not h[u]:
                    assert ins[pc][1] == 'ret'
                    return cost('ret')
                tails = [edge_cycles(ins,cost,target,u[0],v[0])+t for v in h[u]
                         if gates.get(pc,v[0][0])==v[0][0] and (t:=walk(v)) is not None]
                if tails:
                    return max(tails)+4*(pc in sites)+(new[c['calls'][u]] if u in c['calls'] else 0)
            new[key] = walk(c['entry'])
        return tuple(new.values())
    assert prices({0x2ee72:-1}) == (58,86,192)
    yes = {0x2edb0:0x2edb2,0x2eec8:0x2eeca,0x2eed2:0x2eee2,0x2eee6:0x2eeea}
    # With a residual, the second ARM (when disabled) sees draining=1.
    # From 0x2ede6 its only exit avoiding rearm needs draining=0. The
    # first ARM must also have returned earlier: the guards are identical
    # and entering it implies the second call via the still-clear OCIE0A.
    no = {0x2edb0:0x2edb4,0x2ede6:-1,0x2eec8:0x2eecc,0x2eed2:0x2eed4,0x2eee6:0x2eee8}
    enabled = {0x2eea8:0x2eeae,0x2eed8:0x2eeda}
    assert prices({0x2ee0c:0x2ee0e,0x2ee72:-1})[0] == 36
    assert prices(yes) == (11,39,78) and prices(no) == (36,64,148)
    caps = {(ok,on):prices(gates | (enabled if on else {}))[2]
            for ok,gates in ((True,yes),(False,no)) for on in (False,True)}
    print('FG_DRAIN_BODIES',caps,flush=True)
    return caps


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    caps = bodies(ins,contexts,closed,sites,cost,target)
    op = partial(dms.axes.op,ins)
    for p,(q,dest) in TESTS.items():
        assert op(p) == ('call','0x2eeb0')
        if p==0x274b8:
            assert q==p+4 and op(q)==('cpse','r24, r1') and dest==q+2
        else:
            assert q==p+6 and op(q-2)==('and','r24, r24') and op(q)[0]=='breq' and dest==q+2
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    assert {p for p,child,on in nodes if child==DRAIN} == TESTS.keys() | {0xa046}
    assert {child for p,child,on in nodes if p==0x274e8} == {(0x1ec84,0)}
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        decision = {}
        for i,(p,child,on) in enumerate(nodes):
            if p not in TESTS:
                continue
            assert child == DRAIN and blocked[i]
            q,dest = TESTS[p]
            j = i
            for pc in range(p+4,q+1,2):
                j, = edges[j]
                assert blocked[j] and nodes[j][:2] == (pc,None)
            other = q+4 if p==0x274b8 else target(ins[q][2])
            assert {nodes[v][0] for v in edges[j]} == {dest,other}
            decision[j] = dest
        assert {i for i,(p,c,on) in enumerate(nodes) if p in dict(TESTS.values())} == decision.keys()
        # Defer the call price until its result is tested in the same
        # closed section. No path may leave or enter the sequence early.
        for i,(p,child,on) in enumerate(nodes):
            for j in edges[i]:
                q = nodes[j][0]
                if j in decision:
                    assert p == (q-4 if q==0x274bc else q-2)
                if q in (0x13afc,0x282d0,0x1d592):
                    assert p == q-4
        @cache
        def walk(i,k,on):
            if not k and not blocked[i]:
                return 0
            p,child,_ = nodes[i]
            if on and p==0x274e8:
                return None
            if not edges[i]:
                return cost(ins[p][1])
            tails = []
            for j in edges[i]:
                t = walk(j,k-int(not blocked[i]),on and blocked[j])
                if t is not None:
                    extra = caps[nodes[j][0]==decision[i],on] if i in decision else 0
                    tails.append(extra+edge_cycles(ins,cost,target,(p,),(nodes[j][0],))+t)
            if tails:
                body = 0 if p in TESTS else closed.get(child,0)
                return body+4*(p in sites)+max(tails)
        def curves(pcs,on):
            rows = {}
            for p in pcs:
                ii = [i for i,(pc,_,active) in enumerate(nodes) if pc==p and active]
                assert ii and (not on or all(not blocked[i] for i in ii))
                if on:
                    assert op(p)==('cli','')
                rows[p] = tuple(max(t for i in ii if (t:=walk(i,k,on)) is not None) for k in range(1,8))
            return rows
        result.append((curves(START,False),curves(CLI,True)))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    (all_rows,on_rows), = result
    assert [all_rows[p][0] for p in (0x13ace,0x28262,0x2745c,0x1d58c)] == [168,164,426,215]
    print('FG_DRAIN_ROWS',[(hex(p),all_rows[p],on_rows[p]) for p in sorted(CLI)],flush=True)
    return all_rows,on_rows


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    all_rows,on_rows = proof
    assert START.isdisjoint(adjusted)
    selected = {k:b for k,b in remaining.items() if k[1] in START}
    rest = {k:b for k,b in remaining.items() if k not in selected}
    def lower(data):
        return {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in data.items()}
    curves,enabled = lower(all_rows),lower(on_rows)
    for empty,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in selected.items() if (k[0] in dms.NULL)==empty}
        direct = {k:b for k,b in group.items() if k[1] in CLI and k[0] in prior.terminal.DIRECT
                  and costs[k[0]].keys()=={0}}
        # No preceding opening for direct CLI. If OCIE0A was already
        # clear, or the masked code clears it via 0x274e8, defer A as
        # proved in fg_disarm. Otherwise both ARM tests see it set.
        for pairs,data,a in ((group.keys()-direct.keys(),curves,first),
                             (direct,enabled,first),(direct,curves,2531)):
            out = chain.check(pairs,rows,prices,data,*entry,costs,gap,pending,
                              allowed=partial(dms.pref.allowed,tx=tx,earliest=a),prefixes=inside)
            for k,b in out.items():
                if b & selected[k]:
                    rest[k] = rest.get(k,0) | (b & selected[k])
    assert all(b and not b & ~remaining[k] for k,b in rest.items())
    print('FG_DRAIN',name,tx,first,len(selected),len(remaining)-len(rest),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table|curves,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_f = dms.moving.foreground
    proofs = []
    def inspect(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'foreground',inspect):
        prior.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
