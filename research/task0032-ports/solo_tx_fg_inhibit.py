"""X44 #2995, disabled E comparison before the strain stop.
Use the inputs and existing invocation conditions of solo_tx_combined.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import solo_irq_objects as objects
import solo_tx_combined as prior
import solo_tx_fg_balance as fg
import solo_tx_fg_terminal as terminal
from solo_tx_fg_terminal import foreground as terminal_limits

chain,dms,irq = prior.chain,prior.dms,objects.irq
SITES = {0x3306c,0x33070,0x33072}


def vectors(archive):
    with ZipFile(archive) as z:
        elf = z.read(irq.BOARD+'/build/Repetier.ino.elf')
    assert sha256(elf).hexdigest()==irq.PINS[0][1]
    code = elf[148:148+247316]
    objects.allocation(archive)
    for vector in irq.VECTORS:
        edges = {}
        pcs = irq.audit(code,vector,edges=edges)[1]
        indirect = objects.walk(code,vector)
        assert all(t<=objects.expected()[p] for p,t in indirect.items())
        def writers(a):
            return {p for p,t in indirect.items() if a in t} | {
                p for p in pcs if irq.word(code,p)&0xfe0f==0x9200 and irq.word(code,p+2)==a}
        assert writers(0xa45)==({0x313c0,0x1ec90} if vector==17 else set())
        assert writers(0x6e)=={17:{0x1ec6e,0x2ee72},21:{0xd9de,0xdaf8}}.get(vector,set())
        if vector==17:
            h = nx.DiGraph(edges)
    return h


def inhibited(ins,h):
    op = partial(dms.axes.op,ins)
    # The only Timer1 updates OR further reasons or clear bit 2.
    assert [op(p) for p in (0x313ba,0x313be,0x313c0)]==[
        ('lds','r24, 0x0a45'),('andi','r24, 0xfb'),('sts','0x0a45, r24')]
    assert [op(p) for p in (0x1ec8c,0x1ec8e,0x1ec90)]==[
        ('ldd','r25, z+16'),('or','r24, r25'),('std','z+16, r24')]
    assert [op(p) for p in (0x2edb4,0x2edb8)]==[('lds','r18, 0x0a45'),('cpse','r18, r1')]
    for p,q in ((0x313ba,0x313be),(0x313be,0x313c0),(0x1ec8c,0x1ec8e),
                (0x1ec8e,0x1ec90),(0x2edb4,0x2edb8)):
        assert {v[0] for u in h if u[0]==q for v in h.pred[u]}=={p}
    root = irq.VECTORS[17],()
    arms = {u for u in h if u[0]==0x2ee72}
    assert arms and arms<=nx.descendants(h,root)
    stopped = nx.subgraph_view(h,filter_edge=lambda u,v:u[0]!=0x2edb8 or v[0]==0x2edba)
    assert arms.isdisjoint(nx.descendants(stopped,root))


def argument(ins,contexts,target):
    op = partial(dms.axes.op,ins)
    assert op(0x32fee)==('ldi','r24, 0x08') and target(ins[0x32ff0][2])==0x1ec84
    assert [op(p) for p in (0x1ec84,0x1ec86)]==[('push','r28'),('push','r29')]
    kill = contexts[0x1ec84,0]
    h,u = kill['graph'],kill['entry']
    for pc in range(0x1ec84,0x1ec92,2):
        assert u[0][0]==pc and not u[1]
        u, = h[u]
    assert 0xa35+16==0xa45


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    fg.masked(ins,contexts,closed,target)
    argument(ins,contexts,target)
    op = partial(dms.axes.op,ins)
    assert {k for k,c in contexts.items() for u in c['graph'] if u[0][0] in SITES}=={(0x32a56,1)}
    c = contexts[0x32a56,1]
    h = c['graph']
    entry, = (u for u in h if u[0][0]==0x32ff0)
    load, = h.pred[entry]
    assert load[0][0]==0x32fee and not load[1] and not entry[1]
    assert c['calls'][entry]==(0x1ec84,0)
    bypass = nx.restricted_view(h,[entry],[])
    section = set()
    for p in SITES:
        end, = (u for u in h if u[0][0]==p)
        assert end[1] and nx.has_path(h,entry,end) and not nx.has_path(bypass,c['entry'],end)
        section.update(nx.ancestors(bypass,end))
    calls = {k for u,k in c['calls'].items() if u in section}
    assert calls=={(0x16ae4,0),(0x30eb0,0),(0x2ed92,0)}
    for k in calls:
        assert k in closed and not contexts[k]['calls']
        section.update(contexts[k]['graph'])
    pcs = {u[0][0] for u in section}
    assert not any(ins[p][1] in ('st','std','xch','lac','las','lat') for p in pcs)
    assert {int(op(p)[1].split(',')[0],16) for p in pcs if ins[p][1]=='sts'}==set(range(0xa8d,0xa91))
    assert len(pcs)==132
    print('INHIBIT_BEFORE',len(pcs),flush=True)
    return terminal_limits(ins,labels,contexts,closed,sites,cost,target,cumulative)[0]


def controls(ins,h,contexts,target):
    for pc,arg in ((0x313be,'r24, 0xf7'),(0x1ec8e,'r24, r23'),(0x2edb4,'r18, 0x0a44')):
        w,m,old = ins[pc]
        try:
            inhibited(ins|{pc:(w,m,arg)},h)
        except AssertionError:
            continue
        raise AssertionError(('accepted broken inhibit',hex(pc)))
    w,m,_ = ins[0x32fee]
    try:
        argument(ins|{0x32fee:(w,m,'r24, 0x00')},contexts,target)
    except AssertionError:
        print('INHIBIT_CONTROLS',4,flush=True)
        return
    raise AssertionError('accepted missing foreground inhibit')


def qualify(no_terminal,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert SITES.isdisjoint(adjusted)
    rest = {k:b for k,b in pairs.items() if k[1] not in SITES}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        for p in SITES:
            group = {k:b for k,b in pairs.items() if k[1]==p and (k[0] in dms.NULL)==empty}
            if not group:
                continue
            def check(curves):
                answer = chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                    allowed=partial(dms.pref.allowed,tx=tx,earliest=2531),prefixes=inside)
                for k,v in answer.items():
                    if v & group[k]:
                        rest[k] = rest.get(k,0) | (v & group[k])
            if p==0x3306c:
                check(table)
            else:
                check(no_terminal)
                with patch.object(chain,'walks',partial(terminal.limited,limit=terminal.LEVEL[p])):
                    check(table)
    assert all(not b & ~pairs[k] for k,b in rest.items())
    print('INHIBIT_RX',name,tx,first,len(pairs)-len(rest),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    h = vectors(archive)
    old = dms.moving.foreground
    proofs = []
    def capture(curves,*args):
        inhibited(args[0],h)
        controls(args[0],h,args[2],args[6])
        proofs.append(foreground(*args))
        return old(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'foreground',capture):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
