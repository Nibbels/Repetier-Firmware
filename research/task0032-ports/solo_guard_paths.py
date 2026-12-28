"""X44 local RX experiments, from nested TX to a gap inside old Timer1.
Supply clean 1b16d032 checkout and a first or four build. Assertions required.
"""
from functools import cache
from itertools import combinations
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import networkx as nx
from solo_cruise_inventory import Local, BOARD
from solo_guard_run import IMAGES
from solo_guard_vectors import verify


def audit(g,entry,ins,irq,name,price,*,queue=False):
    from pwm_sample_state import edge_cycles
    base,n={'first':(0xbdd6,3),'four':(0x26904,4)}[name]
    mask=irq['admission_blocked_states'](g,ins)
    def op(pc):
        size,m,args=ins[pc]
        return size,m,args.split(';')[0].strip().lower()
    nodes={}
    for u in g:
        nodes.setdefault(u[0],[]).append(u)
    checks=set(range(base,base+14*n,14))
    drop={p+6 for p in checks}
    guard={p+12 for p in checks}
    # Each positive RXC test leads directly to one admission. Only a
    # handler with priority over TX can intervene. Only RX consumes UDR.
    # A missing byte ends this proof at the first gap.
    for p in sorted(checks):
        assert op(p)==(4,'lds','r24, 0x00c0')
        assert op(p+4)==(2,'sbrs','r24, 7')
        assert ins[p+6][1]=='rjmp' and irq['target'](ins[p+6][2])==base+14*n
        assert [op(p+x) for x in (8,10,12)]==[(2,m,'') for m in ('sei','nop','cli')]
        for pc,offsets in ((p,[4]),(p+4,[6,8]),(p+6,[base+14*n-p]),
                           (p+8,[10]),(p+10,[12]),(p+12,[14])):
            assert len(nodes[pc])==3
            for u in nodes[pc]:
                assert {v[0] for v in g[u]}=={p+x for x in offsets}
                assert (u not in mask)==(pc==p+12)
                if pc!=base:
                    assert all(p<=w[0]<pc or (pc==p and w[0]==pc-2) for w in g.pred[u])
    assert op(base-2)==(2,'cli','')
    assert all(w[0]==base-2 for u in nodes[base] for w in g.pred[u])
    # Include every potentially open context, even a possible delayed
    # SREG restore. SEI's first successor cannot be selected.
    orig={u for u in g if u[-1] and u[0] not in guard
          and any(ins[v[0]][1]!='sei' for v in g.pred[u])}
    ancestors=set().union(*(nx.ancestors(g,b) for b in nodes[base]))
    assert orig<=ancestors
    if queue:
        assert name=='four'
        orig={u for u in orig if u[0]!=0x268b6}
    assert (len(orig),len({u[0] for u in orig}))==((17757,2653) if queue else (21297,4031))
    arm,stop={'first':(0x1ae36,0x33a82),'four':(0x1e0e8,0x39ada)}[name]
    assert {pc for pc in nodes if ins[pc][1]=='sts' and op(pc)[2].startswith('0x006e,')}=={arm,stop}
    for pc,prior in ((arm,(2,'ori','r19, 0x02')),(stop,(2,'andi','r18, 0xfd'))):
        assert op(pc-2)==prior and all({w[0] for w in g.pred[u]}=={pc-2} for u in nodes[pc])
    limit=5
    def dominates(a,b):
        return all(x>=y for x,y in zip(a,b,strict=True))
    @cache
    def walk(u,k):
        # Keep distinct counts before the tests, allowing a final RETI
        # before slot five. Never extend a short path in the foreground.
        if not g[u]:
            assert ins[u[0]][1]=='reti'
            return [(0,False,())]
        res={}
        for v in g[u]:
            if v[0] in drop:
                continue
            t=edge_cycles(ins,irq['cost'],irq['target'],u,v)
            pre=(t,) if v not in mask else ()
            for j,restart,seq in ([(0,False,())] if len(pre)==k else walk(v,k-len(pre))):
                candidate=pre+tuple(t+x for x in seq)
                count=j+int(bool(pre) and v[0] not in guard)
                key=count,restart or u[0]==arm,len(candidate)
                items=res.setdefault(key,[])
                if not any(dominates(b,candidate) for b in items):
                    items[:]=[b for b in items if not dominates(candidate,b)]
                    items.append(candidate)
        assert res
        return [(j,restart,b) for (j,restart,length),items in res.items() for b in items]

    paths={u:walk(u,limit) for u in orig}
    assert all(len(s)==min(limit,n+j) for rows in paths.values() for j,restart,s in rows)
    # A hypothetical A can displace an RX even at time zero. With
    # one (or two) A admissions, enumerate every such event order.
    @cache
    def bound(seq,budget):
        readings=[0]*4
        end=0
        def visit(i,a,r):
            nonlocal end
            if i>=len(seq):
                return False
            t=price['T']+seq[i]+price['A']*a+price['R']*r
            if t>=1532 or t+price['read']>=(r+2)*640:
                return False
            if a<budget and not visit(i+1,a+1,r):
                return False
            readings[r]=max(readings[r],t+price['read'])
            if t+price['R']<(r+1)*640:
                end=max(end,t+price['R'])
                return True
            return visit(i+1,a,r+1)
        result=(tuple(readings),end) if visit(0,0,0) else None
        # Independently enumerate fixed A positions, including a late A
        # after an already sufficient gap. Reject equality at a deadline.
        def order(indices):
            paid,reads=84,0
            for i,slot in enumerate(seq):
                t=slot+paid
                if t>=1532:
                    return False
                if i in indices:
                    paid+=248
                else:
                    if t+33>=640*(reads+2):
                        return False
                    paid+=82
                    reads+=1
                    if slot+paid<640*reads:
                        return True
            return False
        assert (result is not None)==all(order(indices) for m in range(1+budget)
                                         for indices in combinations(range(len(seq)),m))
        return result

    for j in range(3):
        q={u:[s for i,restart,s in rows if j==i] for u,rows in paths.items() if any(i==j for i,restart,s in rows)}
        peak=max(s[-1] for rows in q.values() for s in rows)
        assert (len(q),len({u[0] for u in q}),peak)==((
            (11,7,437),(12,9,456),(13,10,450)) if queue else (
            (20,13,803 if n==3 else 810),(30,24,805 if n==3 else 812),(31,25,806)))[j]
        print(name,'EARLY',j,len(q),len({u[0] for u in q}),peak)
    # 'restart' permits a second A anywhere if old Timer1 may
    # write OCIE0A before the last modeled selection. No fresh
    # Timer1 or foreground extension is needed on a passing path.
    residue={}
    for model in ('single','double','restart'):
        bad,early=set(),set()
        ok=[]
        for u,rows in paths.items():
            for j,restart,s in rows:
                result=bound(s,{'single':1,'double':2,'restart':1+restart}[model])
                if result is None:
                    bad.add(u[0])
                    if j<=2:
                        early.add(u[0])
                elif j<=2:
                    ok.append((*result[0],result[1]))
        expect={'single':((15,2),(15,0)),'double':((101,15),(95,4)),
                'restart':((21,3),(21,0))}
        residue[model]=bad
        if not queue:
            assert (len(bad),len(early))==expect[model][n-3]
        else:
            assert (len(bad),len(early))=={'single':(5,0),'double':(32,0),'restart':(7,0)}[model]
        if not queue and n==4 and model=='restart':
            assert tuple(map(max,zip(*ok)))==(1161,1250,1339,0,1388)
        print(name,'CUT',model,len(bad),len(early),tuple(map(max,zip(*ok))),
              sorted(map(hex,early))[:12],flush=True)
        if model=='restart':
            print('REST',sorted(map(hex,bad)))
    print('GUARD',name,'releaseProof=False',flush=True)
    # Expose only the checked sets and per-path bounds to the queue test.
    return residue,paths,bound


def linked(root,folder,states):
    tools=root/'tools'
    # Bind the annotated inventory input to the actual verified ELF.
    import os
    objdump=Path(os.environ['OBJDUMP']).resolve()
    listing=folder/BOARD/'disassembly.txt'
    import re
    from subprocess import check_output
    machine=re.compile(rb'^[ \t]*[0-9a-f]+:[ \t]+(?:[0-9a-f]{2}[ \t]+)+.*$',re.M)
    raw=check_output([objdump,'-d','-C','-z',folder/BOARD/'build/Repetier.ino.elf'])
    assert machine.findall(raw)==machine.findall(listing.read_bytes()) and machine.findall(raw)
    z=Local(folder)
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    original=irq['timer1_exclusion']
    graphs=[]
    def capture(g,entry,ins):
        graphs.append((g,entry,ins))
        return original(g,entry,ins)
    with patch.dict(irq['inventory'].__globals__,timer1_exclusion=capture):
        result=irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    t=result[17]
    assert t['states']==states
    assert t['conditionalOwnCpuBudget']['closedConditionalGraph']
    assert t['conditionalOwnCpuBudget']['pathBudget']['closedConditionalPaths']
    graph,=graphs
    return graph,irq


def run(root,folder,*,follow=None):
    price=verify(root,folder)
    z=Local(folder)
    digest=sha256(z.read(BOARD+'/build/Repetier.ino.hex')).hexdigest()
    name,=(k for k,v in IMAGES.items() if v[0]==digest)
    graph,irq=linked(root,folder,{'first':38309,'four':38327}[name])
    audit(*graph,irq,name,price)
    if follow is not None:
        follow(*graph,irq,name,price)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
