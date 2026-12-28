"""X44 #2995, DMS interruption by queued Z or E retry.
The three inputs and ownership assumptions are those of solo_tx_strain_revoke.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_retry as retry
import solo_tx_strain_revoke as prior

dms,chain = prior.dms,prior.chain
FIRST,STEP = retry.FIRST,retry.STEP
DIR = set(range(0xc63+3,0x168b,65))


def candidate(ins,irq):
    """The successful candidate branch returns the complement of Z."""
    op = partial(dms.axes.op,ins)
    target = lambda p:irq['target'](ins[p][2])
    assert len(DIR)==40
    # Pin all intervening register moves, the tail call at 2073a, and
    # both index calculations used in the seamless transition below.
    spans = ((0x206ba,0x2073a),(0x1ede6,0x1ee48),(0x20a2a,0x20a66),
             (0x2c7cc,0x2c87a),(0x30dca,0x30e52),(0x2d0fa,0x2d1b0),(0x28454,0x28488))
    code = {p:op(p) for p in sorted(ins) if any(a<=p<=b for a,b in spans)}
    assert sha256(str(code).encode()).hexdigest() == '8c6d274016cd1489e68e23be2b1949d5325f96d77331ea4d7b883a62e292e6ae'
    assert [op(p) for p in (0x206d4,0x206d8,0x206dc)] == [
        ('lds','r28, 0x168b'),('lds','r29, 0x168c'),('movw','r24, r28')]
    assert target(0x206e0)==0x20732 and target(0x2073a)==target(0x206e2)==0x1ede6
    assert target(0x1ee30)==0x20a2a and target(0x1ee36)==0x1edf6
    assert [op(p) for p in (0x1ee34,0x1edf6,0x20a2a,0x20a48,*range(0x20a58,0x20a68,2))] == [
        ('and','r24, r24'),('ldi','r24, 0x00'),('movw','r30, r24'),('ldd','r24, z+3'),
        ('bst','r24, 6'),('eor','r24, r24'),('bld','r24, 0'),('ldi','r25, 0x01'),
        ('eor','r24, r25'),('ret',''),('ldi','r24, 0x00'),('ret','')]


def timer(g,start,ins,irq,archive):
    """A clean DMS call keeps bit 6 clear through any number of Timer1s."""
    candidate(ins,irq)
    op = partial(dms.axes.op,ins)
    target = lambda p:irq['target'](ins[p][2])
    peers,_ = prior.wait.nested(ins,irq,archive)
    code = {u[0] for u in g}
    assert not prior.stores(ins,peers,DIR|{0x168d})
    assert prior.stores(ins,code,DIR|{0x168d})=={0x28460}
    # Queue element direction is at +3. Object-relative stores require
    # the usual typed ownership. The fifth Y+3 is a stack local.
    assert {p for p in code if op(p)[0]=='std' and op(p)[1].split(',')[0] in ('y+3','z+3')}=={
        0x16b38,0x1ec9a,0x2aafc,0x2c97a,0x2d644,0x2d782,0x2d948}
    assert [op(p) for p in (0x16b2e,0x16b30,0x1ec9a)] == [
        ('ldi','r30, 0x0f'),('ldi','r31, 0x07'),('std','z+3, r1')]
    assert [op(p) for p in (0x2aaf6,0x2aafc)] == [('in','r29, 0x3e'),('std','y+3, r22')]
    for p in (0x2c97a,0x2d644,0x2d782,0x2d948):
        assert op(p-4)==('ldd','r24, y+3') and op(p-2)[0]=='andi'
        assert op(p-2)[1].startswith('r24, ') and op(p)==('std','y+3, r24')

    # The sole possible pointer replacement without revocation is the
    # seamless path, proved in prior.timer. Check its successor argument.
    new = {u for u in g if u[0]==0x2d1a8}
    assert len(new)==8
    def omit(*pcs):
        return nx.restricted_view(g,[u for u in g if u[0] in pcs],[])
    assert op(0x2d18c)==('ldi','r22, 0x01') and op(0x2d18e)==('movw','r24, r28')
    assert op(0x2c97c)==('cpse','r22, r1') and target(0x2c97e)==0x2ca4e
    for p in (0x2d0fa,0x2d0fe,0x2d18c,0x2d190,0x28460,0x2d194):
        view = nx.subgraph_view(omit(p),filter_edge=lambda u,v:u[0]!=0x2c97c or
                               u[1][-1]!=0x2d194 or v[0]==0x2c97e)
        assert not new & nx.descendants(view,start),hex(p)
    assert target(0x2d0fa)==0x30dca and target(0x2d190)==0x2c970
    assert [op(p) for p in (0x2d0fe,0x2d1ae)]==[('movw','r14, r24'),('movw','r24, r14')]
    assert target(0x2d1b0)==0x2c7cc and target(0x2c86e)==0x1ede6
    assert op(0x2c872)==('cpse','r24, r1') and target(0x2c876)==0x1ebce
    assert op(0x30dde)==op(0x28456)==op(0x2d194)==('lds','r24, 0x168d')
    assert op(0x30de2)==op(0x2845a)==('cpi','r24, 0x27')
    assert target(0x30de4)==0x30e50 and target(0x2845c)==0x28486
    assert op(0x30de6)==op(0x2845e)==('subi','r24, 0xff')
    assert op(0x30e50)==op(0x28486)==('ldi','r24, 0x00')
    assert op(0x28460)==('sts','0x168d, r24')
    for index in range(40):
        successor = ((index-0xff)&255) if index<39 else 0
        pointer = (successor*0x41-0xf39d)&65535
        assert pointer==0xc63+65*((index+1)%40) and pointer+3 in DIR
    # r14:r15 carries the successor across the call to finishMove.
    saved = dms.retire.node(g,0x2d0fe)
    span = nx.descendants(g,saved) & set().union(*(
        nx.ancestors(g,u) for u in g if u[0]==0x2d1ae))
    assert not {u for u in span if u[1]==saved[1] and
                op(u[0])[1].split(',')[0] in ('r14','r15')}
    # A returned Timer1 must skip the revoke call, requiring a positive
    # continuesAtMinimum for the exact entry just made active.
    for p in (0x2d1b0,0x2c86e,0x2c872,0x2c874):
        view = omit(0x1ebe4,p)
        assert not new & nx.ancestors(view,dms.retire.node(g,0xe6a2))

    # From STEP, both Z retries test bit 6 of this same active slot
    # (solo_adc_z.check_slot, called by retry.bounds). Neither can be
    # reached via a pointer replacement earlier in this invocation.
    view = nx.subgraph_view(g,filter_edge=lambda u,v:dms.axes.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    before = nx.ancestors(h,dms.retire.node(h,0x313ce))
    assert not prior.stores(ins,{u[0] for u in before},{0x168b,0x168c})
    prices,_ = retry.bounds(g,start,ins,irq)
    assert prices['E']==(271,283,285)
    print('STRAIN_RETRY_TIMER',len(new),len(before),prices['E'],flush=True)
    return max(prices['E'])


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    e,revoked = proof
    assert costs[STEP]=={0:386} and costs[FIRST]=={1:561,2:563}
    assert inside[FIRST]==(175,177)
    candidates = {k:b for k,b in remaining.items() if k[0] in (FIRST,STEP) and k[1] in revoked}
    earlier = {STEP:{0:e},FIRST:{1:e+175,2:e+177}}
    rest = {k:b for k,b in remaining.items() if k not in candidates}
    for model,curves in ((costs,revoked),(earlier,table)):
        out = chain.check(candidates,rows,prices,curves,*fresh,model,gap,pending,
                          allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        for k,b in out.items():
            if b & candidates[k]:
                rest[k] = rest.get(k,0) | (b & candidates[k])
    print('STRAIN_RETRY',name,tx,first,len(candidates),len(remaining)-len(rest),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = prior.timer,prior.foreground
    clocks,proofs = [],[]
    def capture(*args):
        old_t(*args)
        clocks.append(timer(*args))
    def fg(*args):
        ins,_,contexts = args[:3]
        todo,seen = [dms.moving.sense.SERVICE],set()
        while todo:
            key = todo.pop()
            if key not in seen:
                seen.add(key)
                todo.extend(contexts[key]['calls'].values())
        pcs = {u[0][0] for key in seen for u in contexts[key]['graph']}
        assert not prior.stores(ins,pcs,DIR|{0x168d})
        proof = old_f(*args)
        proofs.append(proof)
        return proof
    def check(*args):
        e, = clocks
        revoked, = proofs
        qualify((e,revoked),*args,follow=follow)
    with patch.object(prior,'timer',capture),patch.object(prior,'foreground',fg):
        prior.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
