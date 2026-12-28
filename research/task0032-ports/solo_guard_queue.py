"""Conditional queue paths of the local four-probe X44 image.
Same inputs as solo_guard_paths. No retargeting from the official image.
"""
from collections import defaultdict
from functools import cache
from itertools import combinations
from pathlib import Path
import sys
import networkx as nx
import solo_guard_paths as paths

CHOICES={0x269ba:0x269bc,0x269e4:0x269e8,0x269e8:0x269ec,0x269f2:0x269f4,
         0x26cc6:0x26cc8,0x26dc2:0x26dc6,0x26dca:0x26dce}
# Minimum sufficient compare delay under the selected upper envelopes.
LIMITS={0x268a4:260,0x26cfa:86,0x26cfc:341,0x30d7e:87,0x30d82:87,
        0x30d86:87,0x30d8a:1439}


def queue(g,entry,ins,irq):
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    for pc,dst in CHOICES.items():
        branch=pc in (0x269ba,0x269f2)
        if branch:
            assert ins[pc][1]=='brne' and dst==pc+2
        else:
            assert op(pc)==('cpse',('r28' if pc==0x269e8 else 'r24')+', r1')
            assert dst==pc+(2 if pc==0x26cc6 else 4)
        source=[u for u in g if u[0]==pc]
        assert source and all({v[0] for v in g[u]}=={pc+2,pc+4} for u in source)
    assert op(0x269b8)==('and','r28, r28') and op(0x269f0)==('and','r24, r24')
    for p in (0x269e0,0x26dbe):
        assert ins[p][1]=='call' and irq['target'](ins[p][2])==0x1e008
        assert 'PrintJob::stopBraking' in ins[p][2]
    for p in (0x269ec,0x26dc6):
        assert op(p)==('lds','r24, 0x0a6a') and 'Printer::pause' in ins[p][2]
    assert op(0x26cc2)==('lds','r24, 0x168f') and 'PrintLine::queue' in ins[0x26cc2][2]
    # At the dedicated E recheck the previously enabled and still
    # pending compare has priority over TX. The two bypasses skip CLI.
    seq=(0x268a4,0x268a6,0x268aa,0x268ae,0x268b2,0x268b4,0x268b6)
    assert [op(p) for p in seq]==[
        ('cli',''),('lds','r0, 0x006e'),('sbrs','r0, 1'),('sbis','0x15, 1'),
        ('sei',''),('nop',''),('cli','')]
    for pc in (0x268ac,0x268b0):
        assert ins[pc][1]=='rjmp' and irq['target'](ins[pc][2])==0x268b8
    for p,q in zip(seq,seq[1:]):
        assert {v[0] for u in g if u[0]==q for v in g.pred[u]}=={p}
    view=nx.subgraph_view(g,filter_edge=lambda u,v:CHOICES.get(u[0],v[0])==v[0])
    h=nx.DiGraph(view.subgraph(nx.descendants(view,entry)|{entry}))
    assert len(h)==30604 and not any(u[0]==0x2937e for u in h)
    return h


def arms(h,orig,mask):
    starts={u for u in h if u[0]==0x1e0e8}
    assert len(starts)==13 and all(not u[-1] for u in starts)
    todo=[(u,0,u[1][-1]) for u in starts]
    seen,pairs=set(),set()
    counts=defaultdict(set)
    while todo:
        u,n,end=todo.pop()
        if (u,n,end) in seen:
            continue
        seen.add((u,n,end))
        if u in orig:
            counts[u[0]].add(n)
        for v in h.pred[u]:
            # Also allow earlier service after a delayed I-bit restore.
            for k in range(n+int(u not in mask),n+int(bool(u[-1]))+1):
                if k>5:
                    continue
                if v in starts:
                    pairs.add((v[1][-1],end,k))
                todo.append((v,k,end))
    assert pairs=={(0x30ebc,0x30f5c,0)}
    assert len(counts)==13
    assert {k:v for k,v in counts.items() if k in LIMITS}=={
        0x30d8a:{0},0x30d86:{1},0x30d82:{2},0x30d7e:{3}}


@cache
def check(seq,maximum,offset,first):
    # The first byte finishes during the actual TX, not after its RETI.
    # Only the RX deadlines move. Timer boundaries are relative to TX.
    def visit(i,r,a):
        if i>=len(seq):
            return False
        t=84+seq[i]+82*r+248*a
        if t>=1532 or t+33>=(r+2)*640+offset:
            return False
        if a<maximum and t>=first and not visit(i+1,r,a+1):
            return False
        return t+82<(r+1)*640+offset or visit(i+1,r+1,a)
    def fixed(indices):
        paid=84
        reads=0
        for i,slot in enumerate(seq):
            tick=slot+paid
            if i in indices and tick<first:
                return True
            if tick>=1532:
                return False
            if i in indices:
                paid+=248
            else:
                if tick+33>=(reads+2)*640+offset:
                    return False
                paid+=82
                reads+=1
                if slot+paid<reads*640+offset:
                    return True
        return False
    result=visit(0,0,0)
    assert result==all(fixed(ix) for n in range(maximum+1)
                       for ix in combinations(range(len(seq)),n))
    return result


def verify(g,entry,ins,irq,name,price):
    assert name=='four'
    h=queue(g,entry,ins,irq)
    remaining,profiles,bound=paths.audit(h,entry,ins,irq,name,price,queue=True)
    arms(h,profiles.keys(),irq['admission_blocked_states'](g,ins))
    assert remaining['restart']==LIMITS.keys()
    for u,rows in profiles.items():
        for j,restart,s in rows:
            assert check(s,1+restart,0,1)==bool(bound(s,1+restart))
    for p,d in LIMITS.items():
        rows=[(s,1+b) for u,group in profiles.items() if u[0]==p for j,b,s in group]
        def good(offset,first):
            return all(check(s,count,offset,first) for s,count in rows)
        offset=16 if p==0x30d8a else 0
        assert good(offset,d) and not good(offset,d-1)
        if offset:
            assert not good(offset-1,1532)
            assert any(s[0]==1178 for s,count in rows)
            assert 1178+84+33==1280+15
    print('QUEUE',len(profiles),len(LIMITS),'first',max(LIMITS.values()),'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
