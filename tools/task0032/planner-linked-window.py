#!/usr/bin/env python3
"""Conditional linked planner cost envelope on immutable #1436 evidence.

This diagnostic deliberately pins the exact artifact and source topology.
It bounds the two planner functions and the inlined lookahead region, NOT
the surrounding prepareQueueMove geometry, parser, waits, or all foreground.
AVR math-loop contracts are reviewed below but remain conditional on valid
finite operands and the library's nonzero normalization invariants; do not
promote the result to a scheduler admission or release certificate.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import zipfile
import networkx as nx

SHA = "b7c1491da5965e853426dc88e17b40597d72ab4944a171aba1f1cc4c9845e98a"
MERGE = "406810b7a5b917dddf3663bf1b58da4c97142978"
BOARDS = ("RF1000","RF2000","RF2000v2","RF2000-X44")

# Exact #1436 relative feedback-edge witnesses. Values are conservative
# *taken-edge* bounds, not observed iterations. Integer normalization:
# high-byte right shift <=8; nonzero 24-bit left shift <=24.
# Float multiply: nonzero 48-bit significand product, <=48 left shifts;
# underflow right shift enters only exponent -24..-1. Add: at most four
# byte alignments and seven residual shifts; subtraction's nonzero
# 40-bit extended significand normalizes in <=40 shifts. Exact zero
# cancellation takes the explicit zero path. Float division: nonzero
# divisor normalization <=32 shifts; quotient shift register <=8 per
# partial division, nonzero leading quotient for the extra-bit loop.
# Conversion: finite nonzero significand, shifts within 32-bit result,
# signed exponent byte alignment/residual <=32/8. sqrt: nonzero mantissa
# normalization, fixed shifting 24-bit trial mask, final complement tail
# <=2. Integer division: explicit 33/64 counters, 64-bit byte skip <=8.
# No inferred generic bound for an unknown SCC or changed linked image.
LIB = {
 "__floatunsisf":((0x2e,0x20,8),(0x6e,0x66,24)),
 "__floatsisf":((0x2a,0x1c,8),(0x6a,0x62,24)),
 "__mulsf3x":((0x7e,0x6a,48),(0xa4,0x96,24)),
 "__udivmodsi4":((0x30,0xc,32),),
 "__addsf3x":((0x7c,0x6e,40),(0x5e,0x52,7),(0x50,0x38,4)),
 "__divsf3x":((0x8a,0x7e,24),(0x3e,0x32,8),(0x2a,0x16,32)),
 "__fixunssfsi":((0x20,0x14,32),(0x4a,0x42,8),(0x40,0x34,32)),
 "sqrt":((0x70,0x52,2),(0x50,0x28,24)),
 "__fp_norm2":((0xa,0,24),),
 "__udivmod64":((0x92,0x4c,64),(0x40,0xe,8)),
}


def cost(op):
    if op in ("call","ret","reti","eicall"): return 5
    if op in ("rcall","icall"): return 4
    if op in ("cpse","sbrc","sbrs","sbic","sbis","jmp","lpm","elpm"): return 3
    if op.startswith("br") or op in ("rjmp","ijmp","eijmp","ld","ldd","lds","st","std","sts","push","pop","sbi","cbi","adiw","sbiw","mul","muls","mulsu","fmul","fmuls","fmulsu"): return 2
    return 1


def dag(g, weight):
    out={}
    for x in nx.topological_sort(g):
        out[x]=weight(x)+max((out[p] for p in g.predecessors(x)),default=0)
    return max(out.values(),default=0)


def bounded(g, weight, cuts):
    comps=list(nx.strongly_connected_components(g))
    condensed=nx.condensation(g,comps)
    weights={}
    for i,c in enumerate(comps):
        if len(c)==1 and not g.has_edge(next(iter(c)),next(iter(c))):
            weights[i]=weight(next(iter(c)))
            continue
        sub=g.subgraph(c).copy()
        options=[(a,b,cuts[a,b]) for a,b in sub.edges if (a,b) in cuts]
        assert options,("unresolved component",hex(min(c)),hex(max(c)))
        priority=min(v[1] for a,b,v in options)
        sel=[(a,b,v) for a,b,v in options if v[1]==priority]
        assert len({v for a,b,v in sel})==1
        sub.remove_edges_from((a,b) for a,b,v in sel)
        weights[i]=(sel[0][2][0]+1)*bounded(sub,weight,cuts)
    return dag(condensed,lambda i:weights[i])


def analyze(dump):
    import bisect
    ins={}
    labels={}
    for line in dump.splitlines():
        m=re.match(r"^([0-9a-f]+) <(.*)>:$",line)
        if m: labels[int(m[1],16)]=m[2]
        m=re.match(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$",line)
        if m: ins[int(m[1],16)]=(len(bytes.fromhex(m[2])),m[3],m[4])
    addresses=sorted(labels)
    def owner(a):
        return labels[addresses[bisect.bisect_right(addresses,a)-1]]
    def symbol(name):
        return next(a for a,n in labels.items() if n.startswith(name))
    def target(arg):
        m=re.search(r";\s*0x([0-9a-f]+)\s*<",arg) or re.match(r"0x([0-9a-f]+)",arg)
        assert m,arg
        return int(m[1],16)
    def successors(a):
        width,op,arg=ins[a]
        n=a+width
        if op in ("ret","reti"): return []
        assert op not in ("ijmp","eijmp","icall","eicall"),(hex(a),op)
        if op in ("jmp","rjmp"): return [target(arg)]
        if op.startswith("br") and op!="break": return [n,target(arg)]
        if op in ("cpse","sbrc","sbrs","sbic","sbis"): return [n,n+ins[n][0]]
        return [n]
    def cfg(root,stops=()):
        g=nx.DiGraph()
        todo=[root]
        seen=set()
        while todo:
            a=todo.pop()
            if a in seen: continue
            seen.add(a);g.add_node(a)
            assert len(seen)<5000
            if a in stops: continue
            for b in successors(a):
                g.add_edge(a,b);todo.append(b)
        return g
    @lru_cache(None)
    def function(a):
        g=cfg(a)
        name=owner(a)
        cuts={}
        if name.startswith("MotionPlanner::prepareMove"):
            # Two four-axis loops; first loop's variable bit mask shift
            # axis index 0..3. Outer loop feedback cuts precede inner.
            cuts={(a+0x22a,a+0x1a4):(3,0),(a+0x470,a+0x38e):(3,0),
                  (a+0x1b2,a+0x1ac):(3,1)}
        elif name=="__divsf3_pse":
            root=symbol("__divsf3x")
            assert a in (root+0x98,root+0x9a)
            cuts={(root+0xb6,root+0x9a):(8,0)}
        elif name in LIB:
            cuts={(a+x,a+y):(n,0) for x,y,n in LIB[name]}
        for x,y in cuts: assert g.has_edge(x,y),(name,hex(x),hex(y))
        return bounded(g,weight,cuts)
    @lru_cache(None)
    def weight(a):
        width,op,arg=ins[a]
        return cost(op)+(function(target(arg)) if op in ("call","rcall")
                          and target(arg)!=a+width else 0)

    def connected(g,start,stops,markers,limits):
        """Unroll only counted loop SCCs; keep actual entry/exit connectivity."""
        comps=list(nx.strongly_connected_components(g))
        cid={x:i for i,c in enumerate(comps) for x in c}
        condensed=nx.condensation(g,comps)
        incoming=defaultdict(dict)
        incoming[cid[start]][start]=0
        ends={}
        for i in nx.topological_sort(condensed):
            if not incoming[i]: continue
            c=comps[i];sub=g.subgraph(c)
            cyclic=len(c)>1 or any(g.has_edge(x,x) for x in c)
            if cyclic:
                found=[x for x in c if x in markers]
                assert len(found)==1
                mark=found[0];limit=limits[markers[mark]]
                no=sub.copy();no.remove_node(mark)
                assert nx.is_directed_acyclic_graph(no)
            else:
                mark=None;limit=0
            sg=nx.DiGraph()
            todo=[(x,0) for x in incoming[i]]
            seen=set()
            while todo:
                x,k=todo.pop()
                if (x,k) in seen: continue
                seen.add((x,k));sg.add_node((x,k))
                used=k+int(x==mark)
                if used>limit: continue
                for y in sub.successors(x):
                    if used+int(y==mark)>limit: continue
                    sg.add_edge((x,k),(y,used));todo.append((y,used))
            assert nx.is_directed_acyclic_graph(sg)
            costs={}
            for st in nx.topological_sort(sg):
                x,k=st;used=k+int(x==mark)
                if used>limit: continue
                vals=[costs[p] for p in sg.predecessors(st) if p in costs]
                if k==0 and x in incoming[i]: vals.append(incoming[i][x])
                if not vals: continue
                value=max(vals)+(0 if x in stops else weight(x))
                costs[st]=value
                if used!=limit: continue
                if x in stops: ends[x]=max(ends.get(x,-1),value)
                for y in g.successors(x):
                    if y not in c: incoming[cid[y]][y]=max(incoming[cid[y]].get(y,-1),value)
        return ends

    r=symbol("PrintLine::prepareQueueMove(")
    assert symbol("MotionPlanner::prepareMove(")!=r
    assert ins[r+0xa02][1]=="in" and ins[r+0xab6][1]=="rjmp"
    assert target(ins[r+0xab6][2])==r+0xa02
    scan=cfg(r+0xa02,(r+0xab8,r+0xab6))
    markers={r+0xa2a:"f",r+0xa72:"b"}
    assert ins[r+0xa2a][1]=="mul" and ins[r+0xa72][1]=="and"
    post=cfg(r+0xab8,(r+0xafc,r+0xc18))
    marks={r+0xf3c:"dec",r+0x10a4:"acc",r+0x1472:"prof"}
    assert [ins[x][1] for x in marks]==["mov","movw","call"]
    sc={}
    for f in range(23):
        for b in range(23-f):
            ends=connected(scan,r+0xa02,{r+0xab8,r+0xab6},markers,dict(f=f,b=b))
            assert r+0xab8 in ends and r+0xab6 in ends
            sc[f,b]=(ends[r+0xab8],ends[r+0xab6]+cost(ins[r+0xab6][1]))
    rows={}
    for old in range(22):
        ends=connected(post,r+0xab8,{r+0xafc,r+0xc18},marks,
                       dict(dec=old,acc=old,prof=old))
        rows[old]=max(ends.values()) if old else ends[r+0xafc]
    # The graph conservatively retains data-branch paths that bypass a
    # whole SCC. A nonzero counted loop can never exceed its requested
    # iteration count; bypass adds a safe extra path, not a smaller bound.
    fail={}
    def splits(n):
        for f in range(int(n>=2),max(n-1,0)+1):
            for b in range(max(n-1,0)-f+1): yield f,b
    for n in range(24): fail[n]=max(sc[f,b][1] for f,b in splits(n))
    result=[]
    for n in range(24):
        best=(-1,None)
        for m in range(n+1):
            failed=sum(fail[k] for k in range(m+1,n+1))
            for f,b in splits(m):
                for old in {b,max(b-1,0)}:
                    v=failed+sc[f,b][0]+rows[old]
                    if v>best[0]: best=(v,(m,f,b,old))
        result.append(dict(initial=n,conditionalOwnCycles=best[0],
                           successfulSnapshot=best[1][0],forward=best[1][1],
                           backward=best[1][2],replanOldSlots=best[1][3]))
    return dict(prepareMoveConditionalUpperCycles=function(symbol("MotionPlanner::prepareMove(")),
                prepareProfileConditionalUpperCycles=function(symbol("MotionPlanner::prepareStepProfile(")),
                updateLookaheadConditionalUpperByInitial=result,
                postScanUpperByOldSlots=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    a=p.parse_args()
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==SHA
    result=dict(sha256=SHA,testedMerge=MERGE,boards={},releaseProof=False,
                conditionalOnly=True,unclosed=["finite operand/normalization source domain",
                    "surrounding prepareQueueMove geometry", "parser/ACK and foreground services",
                    "transfer of exact linked witnesses to changed images"])
    with zipfile.ZipFile(a.archive) as z:
        assert json.loads(z.read("summary.json"))["sha"]==MERGE
        for board in BOARDS:
            source=z.read(board+"/build/sketch/MotionPlanner.cpp").decode()
            queue=z.read(board+"/build/sketch/MoveQueue.h").decode()
            assert "capacity = 24" in queue
            for anchor in ("millis_t reservedTicks = 0;", "while (reservedTicks < planningReserveTicks && limit != end)",
                           "while (first != limit && !queue.slot(first).isEndSpeedFixed())",
                           "if (queue.readIndex() != read)", "while (start != first)",
                           "while (first != end)", "} while (first != end);"):
                assert anchor in source
            result["boards"][board]=analyze(z.read(board+"/disassembly.txt").decode())
            result["boards"][board]["elfSha256"]=hashlib.sha256(z.read(board+"/build/Repetier.ino.elf")).hexdigest()
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
