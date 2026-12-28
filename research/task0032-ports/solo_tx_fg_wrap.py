"""X44 #2995, two Timer3 synchronizations and the heater sample bits.
Use the same three inputs and assumptions as solo_tx_fg_terminal.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch
import networkx as nx
import solo_tx_fg_terminal as terminal

chain,dms=terminal.chain,terminal.dms
SYNC,SNAP=(0xd13e,0),(0xde4e,0)
START=(0xe432,0xe434,0xe436,0xe438,0x1f40e,0x1f412,0x1f414)


def transitions(ins,contexts,target):
    op=lambda p:dms.axes.op(ins,p)
    graph=contexts[SYNC]['graph']
    # Each call visits either all three continuous slot updates or
    # all three discontinuity masks. No other write changes these bytes.
    first=(0xd1ac,0xd22e)
    pcs={u[0][0]:u for u in graph}
    assert len(pcs)==len(graph) and not contexts[SYNC]['calls']
    bypass=nx.restricted_view(graph,[pcs[p] for p in first],[])
    assert all(graph[u] for u in nx.descendants(bypass,contexts[SYNC]['entry']))
    def apply(i,state,live):
        start,stop=(first[0]+20*i,first[0]+20*(i+1)) if live else (
            first[1]+10*i,first[1]+10*(i+1))
        addr=f'0x{0x88c+i:04x}'
        assert op(start)==('lds','r24, '+addr)
        p=start+4
        seen=set()
        while p!=stop:
            assert p not in seen
            seen.add(p)
            m,args=op(p)
            if m=='sts':
                assert args==addr+', r24' and p+4==stop
                q=p+4
            elif m=='rjmp':
                q=target(ins[p][2])
            else:
                r,arg=args.split(', ')
                assert r=='r24'
                b=int(arg,0)
                q=p+2
                if m=='sbrs':
                    if state&(1<<b):
                        q+=ins[q][0]
                elif m=='ori':
                    state|=b
                elif m=='andi':
                    state&=b
                else:
                    raise AssertionError((p,m))
            assert pcs[q] in graph[pcs[p]]
            p=q
        return state
    for i in range(3):
        for state in range(256):
            for live in (False,True):
                value=apply(i,state,live)
                for again in (False,True):
                    assert apply(i,value,again)&9==0
    assert {pc for pc in pcs if op(pc)[0]=='sts' and op(pc)[1].split(',')[0]
            in {'0x088c','0x088d','0x088e'}}=={0xd1bc,0xd1d0,0xd1e4,0xd234,0xd23e,0xd248}
    assert all(op(pc)[0] not in ('st','std','xch','lac','las','lat') for pc in pcs)
    print('FG_WRAP_BYTE',3*256*4,flush=True)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative,*,inspect=None):
    from pwm_sample_state import edge_cycles
    op=lambda p:dms.axes.op(ins,p)
    transitions(ins,contexts,target)
    assert [op(p) for p in (0xe3fc,0xe404,0xe46e,0xe470,0xe482,0xe484,0xe486,0xe488,0xe48a,0xe48c)]==[
        ('cpi','r24, 0x02'),('mov','r17, r24'),('ld','r24, x'),('cpse','r17, r24'),
        ('ld','r30, x'),('ldi','r31, 0x00'),('subi','r30, 0x74'),('sbci','r31, 0xf7'),
        ('ld','r24, z'),('sbrs','r24, 3')]
    assert op(0x1f40a)==('ldi','r31, 0x02') and op(0x1f40c)==('cp','r31, r11')
    assert ins[0x1f40e][1]=='brcc' and target(ins[0x1f40e][2])==0x1f412
    assert [op(p) for p in (0x1f420,0x1f422,0x1f472,0x1f474,0x1f476,0x1f478,0x1f47a)]==[
        ('mov','r14, r11'),('mov','r15, r1'),('movw','r30, r14'),('subi','r30, 0x74'),
        ('sbci','r31, 0xf7'),('ld','r24, z'),('sbrs','r24, 0')]
    for pc,dst in ((0xe478,0xde4e),(0x1f46a,0xde4e),(0xe48e,0xe454),(0x1f47c,0x1f4a2)):
        assert target(ins[pc][2])==dst
    assert {u[0][0] for c in contexts.values() for u,child in c['calls'].items()
            if child==SNAP}=={0xe478,0x1f46a}
    # A set flag observed at de66 persists to de72, as verified in
    # solo_tx_fg_lease. Only one new hardware wrap can occur in SNAP.
    assert closed[SNAP]<65536*256 and op(0xde84)==('sbis','0x18, 0')
    nodes=[(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    # The caller index and slot are valid through the masked snapshot.
    # Prove both address bounds and that the clock call dominates its test.
    for key,required,last in (((0xe3de,1),(0xe3fc,0xe3fe,0xe404,0xe438,0xe470,0xe478),0xe48c),
                              ((0x1f166,1),(0x1f40a,0x1f40c,0x1f40e,0x1f414,0x1f420,0x1f46a),0x1f47a)):
        ctx=contexts[key]
        h=ctx['graph']
        end,=(u for u in h if u[0][0]==last)
        chain=set(nx.ancestors(h,end))|{end}
        for pc in required:
            assert not nx.has_path(nx.restricted_view(h,[u for u in chain if u[0][0]==pc],[]),ctx['entry'],end)
        masked=chain&nx.descendants(h,next(u for u in h if u[0][0]==required[-1]))
        assert not any(u[1] for u in masked)
        assert not any(ins[u[0][0]][1] in ('st','sts','std','out','call','rcall') for u in masked)
    assert op(0xe46c)==op(0xe480)==('movw','r26, r14')
    assert ins[0xe3fe][1]=='brcc' and target(ins[0xe3fe][2])==0xe414
    assert target(ins[0xe472][2])==0xe454
    seen=[]
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        seen.append((edges,blocked))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    (edges,blocked),=seen
    starts={pc: [i for i,(p,c,on) in enumerate(nodes) if p==pc and on] for pc in START}
    assert all(starts.values())
    def solve(gates,fail):
        @cache
        def body(key):
            if key not in closed:
                return 0
            c=contexts[key]
            h=c['graph']
            @cache
            def walk(u):
                pc=u[0][0]
                if not fail and pc==0xdc16:
                    return None
                if not h[u]:
                    return cost(ins[pc][1])
                tails=[edge_cycles(ins,cost,target,u[0],v[0])+t
                       for v in h[u] if gates.get(pc,v[0][0])==v[0][0]
                       and (t:=walk(v)) is not None]
                if tails:
                    return body(c['calls'].get(u))+4*(pc in sites)+max(tails)
            return walk(c['entry'])

        @cache
        def step(i,k):
            if not k and not blocked[i]:
                return 0
            pc,child,on=nodes[i]
            return body(child)+4*(pc in sites)+max((
                edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+step(j,k-int(not blocked[i]))
                for j in edges[i] if gates.get(pc,nodes[j][0])==nodes[j][0]),
                default=cost(ins[pc][1]))
        return {p:tuple(max(step(i,k) for i in ii) for k in range(1,8))
                for p,ii in starts.items()}

    # A failed check at dc16 returns zero through dc1a. The caller
    # preserves it in r13 across d294 and skips the positive grant.
    common={0xde72:0xde74,0xde84:0xde86}
    def merge(cases):
        return {p:tuple(map(max,zip(*(r[p] for r in cases),strict=True))) for p in starts}
    failed=solve(common|{0xe45a:0xe454},True)
    base=merge((failed,solve(common,False)))
    # Only the two valid channels reach d252. r17 is callee-saved.
    assert op(0xd256)==('cpi','r24, 0x01') and ins[0xd258][1]=='brne'
    assert op(0xe4ec)==('cpi','r17, 0x01') and ins[0xe4ee][1]=='brne'
    one=common|{0xd258:0xd25a,0xe4ee:0xe4f0}
    single=[solve(one|choice,False)
            for choice in ({0xde54:0xde5a},{0xde66:0xde6a})]
    # If both tests run SYNC, neither bit in the previously reserved
    # slot can still be set. No intervening publication inside CLI.
    both=solve(common|{0xe48c:0xe48e,0x1f47a:0x1f47c},False)
    final=merge([failed,*single,both])
    # Deliberately keep dc16 open outside the heater caller.
    any_check=merge([solve(common|c,True) for c in
                      ({0xde54:0xde5a},{0xde66:0xde6a},{0x1f47a:0x1f47c})])
    for p in START:
        if p>=0x1f40e:
            final[p]=any_check[p]
        print('FG_WRAP_LIMIT',hex(p),*(x[p] for x in (base,final)),flush=True)
    assert (base[0xe438][0],final[0xe438][0])==(691,549)
    assert (base[0x1f414][0],final[0x1f414][0])==(462,395)
    assert all(all(a<=b for a,b in zip(final[p],base[p],strict=True)) for p in START)
    if inspect:
        inspect(solve,merge,common,one,failed)
    return final


def qualify(caps,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert adjusted.keys().isdisjoint(caps)
    refined={p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in caps.items()}
    active={p for p in caps if refined[p]!=tuple(table[p])}
    rest={k:b for k,b in remaining.items() if k[1] not in active}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        group={k:b for k,b in remaining.items() if (k[0] in dms.NULL)==empty and k[1] in active}
        result=chain.check(group,rows,prices,refined,*entry,costs,gap,pending,
                           allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        assert all(b & ~group[k]==0 for k,b in result.items())
        rest.update(result)
    if first==1:
        assert len(rest)=={('broad',84):594,('broad',74):546,('recent',84):474,('recent',74):424}[name,tx]
    print('FG_WRAP',name,tx,first,len(remaining),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table|refined,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)


def run(root,observer,archive,*,follow=None):
    old=dms.moving.foreground
    proofs=[]
    def inspect(curves,*args):
        proofs.append(foreground(*args))
        return old(curves,*args)
    def check(*args):
        caps,=proofs
        qualify(caps,*args,follow=follow)
    with patch.object(dms.moving,'foreground',inspect):
        terminal.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
