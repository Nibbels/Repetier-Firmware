#!/usr/bin/env python3
"""Measure a conservative Timer1 lower bound on the actual queue X path in a qualified archive.
Use companion task0032-x-budget.py and the checkout-specific Task0034 IRQ inventory.
"""
from hashlib import sha256
from heapq import heappop, heappush
from itertools import count
from pathlib import Path
import json
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile


def price(ins,x,y):
    # Reuse the standard 3-byte-PC ATmega2560 instruction clock model.
    pc=x[0]
    width,op,_=ins[pc]
    nxt=pc+width
    if op.startswith('br') and op != 'break':
        return 1+(y[0]!=nxt)
    if op in ('cpse','sbrc','sbrs','sbic','sbis'):
        if y[0]==nxt: return 1
        assert y[0]==nxt+ins[nxt][0]
        return 1+ins[nxt][0]//2
    if op in ('call','ret','reti'):return 5
    if op in ('rcall','icall','eicall'):return 4
    if op in ('jmp','lpm','elpm'):return 3
    if op in ('rjmp','ijmp','eijmp','ld','ldd','lds','st','std','sts','push','pop',
              'sbi','cbi','adiw','sbiw','mul','muls','mulsu','fmul','fmuls','fmulsu'):return 2
    return 1


def paths(g,starts,ins,inverse=False):
    serial=count()
    dist=dict(starts)
    queue=[]
    for node,d in starts.items():
        heappush(queue,(d,next(serial),node))
    visit=g.predecessors if inverse else g.successors
    while queue:
        d,i,x=heappop(queue)
        if dist[x]!=d:continue
        for y in visit(x):
            weight=price(ins,y,x) if inverse else price(ins,x,y)
            nd=d+weight
            if y not in dist or nd<dist[y]:
                dist[y]=nd
                heappush(queue,(nd,next(serial),y))
    return dist


def minimums(g,root,ins,rise):
    # All paths through the queued X GPIO, names and pin mapping checked
    # by the companion. Terminal RETI is charged even though it has no edge.
    exits={x:5 for x in g if ins[x[0]][1]=='reti'}
    assert exits and all(not g.out_degree(x) for x in exits)
    pre=paths(g,{root:0},ins)
    post=paths(g,exits,ins,True)
    assert len(pre)==len(g)
    sites=[x for x in g if x[0]==rise and x in post]
    assert sites and all(ins[x[0]][1]=='sbi' for x in sites)
    return (min(pre[x]+2 for x in sites),min(post[x]-2 for x in sites),
            min(pre[x]+post[x] for x in sites))


def test(board, helper, z, root):
    _paths=helper['paths']
    measured=[]
    def intercept(g,vec,ins,extra):
        values=_paths(g,vec,ins,extra)
        if not measured and not extra:
            symbols=z.read(board+'/symbols.txt').decode()
            ((p,n),)=[(int(f[0],16),int(f[1],16)) for line in symbols.splitlines()
                       if len(f:=line.split(None,3))==4 and f[3].startswith('long StepExecutor::performMove<(unsigned char)1>')]
            rise,={node[0] for node in g if p<=node[0]<p+n and
                   ins[node[0]][1]=='sbi' and ins[node[0]][2].startswith('0x11, 0')}
            result=minimums(g,vec,ins,rise)
            tail=292 if board=='RF1000' else 289
            expected=(381,tail,381+tail)
            assert result==expected,(board,result)
            # Either grafting a new direct route to the pulse or returning
            # immediately afterwards makes the bound fail. Restore the graph
            # before its independent companion checks are evaluated.
            sx=next(n for n in g if n[0]==rise)
            out=next(n for n in g if ins[n[0]][1]=='reti')
            for i,edge in enumerate(((vec,sx),(sx,out))):
                assert not g.has_edge(*edge)
                g.add_edges_from([edge])
                try:
                    shorter=minimums(g,vec,ins,rise)
                    assert shorter[i]<result[i]
                finally:
                    g.remove_edge(*edge)
            print(board,'toRise afterRise total',result,'controls=2 releaseProof=False',flush=True)
            measured.append(result)
        return values
    with patch.dict(helper['inspect'].__globals__,paths=intercept):
        helper['inspect'](z,board,root)
    return measured[0]


if __name__=='__main__':
    source,checkout,companion,sha,digest,*boards=sys.argv[1:]
    if not __debug__: raise SystemExit('Python assertions required')
    assert sha256(Path(source).read_bytes()).hexdigest()==digest
    assert sha256(Path(companion).read_bytes()).hexdigest()=='f9ce50a77605d4bf2ee7852c5ce7f20a6be84e9416fbba7eab44b380aef4cee4'
    helper=runpy.run_path(companion)
    with ZipFile(source) as z:
        a=json.loads(z.read('summary.json'))
        assert a['sha']==json.loads(z.read('task0032/irq-cpu.json'))['testedMerge']==sha
        assert sha==json.loads(z.read('task0032/linked-transport.json'))['candidate_sha']
        assert not a['failures'] and len(a['targets'])==4
        for b in boards or sorted(a['targets']):
            test(b,helper,z,Path(checkout).resolve())

