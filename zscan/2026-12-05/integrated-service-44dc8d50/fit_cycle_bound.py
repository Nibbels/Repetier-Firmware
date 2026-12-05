#!/usr/bin/env python3
"""Re-evaluate conservative numerical own-cycle bounds on exact canonical ELFs.

Uses the reviewed source loop bounds and finite-operand AVR softfloat loop
contracts from tools/scan-beta-fit-bound.py and planner-linked-window.py,
not unbounded or average timing. Excludes IRQ demand, caller and peripheral
latency. The graph comparison must have succeeded first.
"""
import argparse, collections, functools, json, sys, zipfile
from pathlib import Path
import networkx as nx
from fit_link_equivalence import Image, BOARDS, REF, TARGET, sha

# Reviewed inherited library contracts (pinned target source, see README).
LIB = {
 '__floatunsisf':((0x2e,0x20,8),(0x6e,0x66,24)),
 '__floatsisf':((0x2a,0x1c,8),(0x6a,0x62,24)),
 '__mulsf3x':((0x7e,0x6a,48),(0xa4,0x96,24)),
 '__udivmodsi4':((0x30,0xc,32),),
 '__addsf3x':((0x7c,0x6e,40),(0x5e,0x52,7),(0x50,0x38,4)),
 '__divsf3x':((0x8a,0x7e,24),(0x3e,0x32,8),(0x2a,0x16,32),(0xb6,0x9a,8)),
 '__fixunssfsi':((0x20,0x14,32),(0x4a,0x42,8),(0x40,0x34,32)),
 'sqrt':((0x70,0x52,2),(0x50,0x28,24)),
 '__fp_norm2':((0xa,0,24),),
 '__udivmod64':((0x92,0x4c,64),(0x40,0xe,8)),
}

def cost(op):
    if op in ('call','ret'):return 5
    if op=='rcall':return 4
    if op in ('cpse','sbrc','sbrs','sbic','sbis','jmp','lpm','elpm'):return 3
    if op.startswith('br') or op in ('rjmp','ld','ldd','lds','st','std','sts','push','pop','sbi','cbi','adiw','sbiw','mul','muls','mulsu','fmul','fmuls','fmulsu'):return 2
    assert op in set('adc add and andi asr bld bst clr com cp cpc cpi dec eor in inc ldi lsl lsr mov movw neg nop or ori out rol ror sbc sbci ser sub subi swap tst cli sei clc sec clt set bset bclr'.split()),op
    return 1

def analyze(img,z):
    used={};cut_info={};cuts={};source_cuts={};records={}
    # The entire linked numerical subtree is already checked against HEX.
    def control(a):
        _,e=img.step(a);op=img.inst[a][1]
        if op in ('call','rcall'):return e[1:]
        return e
    symbols={}
    for line in z.read(img.board+'/symbols.txt').decode().splitlines():
        import re
        m=re.match(r'^([0-9a-f]+) ([0-9a-f]+) [tT] (.*)$',line)
        if m:symbols[m[3]]=(int(m[1],16),int(m[2],16))
        else:
            m=re.match(r'^([0-9a-f]+) [tT] (.*)$',line)
            if m:symbols.setdefault(m[2],(int(m[1],16),0))
    for name,rows in LIB.items():
        start=symbols.get(name,(None,None))[0]
        if start is None:
            xs=[a for a,n in img.labels.items() if n==name]
            if not xs:continue
            start,=xs
        for a,b,n in rows:
            # Some library symbols are unused in fit; verify all actually-used
            # edges below, rather than silently accepting a moved witness.
            if start+a in img.inst and start+b in control(start+a):
                cuts[start+a,start+b]=n;cut_info[start+a,start+b]=(name,a,b,n)
    for name,(start,size) in symbols.items():
        if not any(k in name for k in ('ProbeTrace::advanceFit(', 'ProbeTrace::regression(', 'ProbeTrace::loss(', 'ProbeTrace::consider(')):continue
        assert size>0
        for pc in sorted(a for a in img.inst if start<=a<start+size):
            for dest in control(pc):
                if start<=dest<=pc:
                    n=16 if '::consider(' in name else 24
                    cuts[pc,dest]=n;source_cuts[pc,dest]=(name,pc-start,dest-start,n);cut_info[pc,dest]=source_cuts[pc,dest]
    def bounded(g,w):
        comps=list(nx.strongly_connected_components(g));dag=nx.condensation(g,comps);weights={}
        for i,c in enumerate(comps):
            v=next(iter(c))
            if len(c)==1 and not g.has_edge(v,v): weights[i]=w(v);continue
            sub=g.subgraph(c).copy();opts=[(a,b,cuts[a,b]) for a,b in sub.edges if (a,b) in cuts]
            # A backwards compiler jump from an out-of-line branch is not
            # necessarily a loop latch. Only allow the single source-loop
            # header cut that removes all cycles in that component.
            if len(opts)>1 and all((a,b) in source_cuts for a,b,n in opts):
                opts=[(a,b,n) for a,b,n in opts if b==min(c)]
            assert len(opts)==1,('unreviewed feedback topology',hex(min(c)),hex(max(c)),opts)
            a,b,n=opts[0];used[a,b]=n;sub.remove_edge(a,b)
            weights[i]=(n+1)*bounded(sub,w)
        out={}
        for i in nx.topological_sort(dag):out[i]=weights[i]+max((out[j] for j in dag.predecessors(i)),default=0)
        return max(out.values(),default=0)
    @functools.lru_cache(None)
    def fn(start):
        g=nx.DiGraph();todo=[start];seen=set()
        while todo:
            a=todo.pop()
            if a in seen:continue
            seen.add(a);g.add_node(a)
            for b in control(a):g.add_edge(a,b);todo.append(b)
            assert len(seen)<5000
        def weight(a):
            op=img.inst[a][1];v=cost(op)
            if op in ('call','rcall'):
                dst,fall=img.step(a)[1]
                if dst!=fall:v+=fn(dst)
            return v
        val=bounded(g,weight);records[img.labels.get(start,hex(start))]=val;return val
    out={name:fn(img.roots[name]) for name in ('beginFit','advanceFit')}
    used_source={k:v for k,v in source_cuts.items() if k in used};cnt=collections.Counter(v[0].split('::')[2].split('(')[0] for v in used_source.values())
    assert dict(cnt)==dict(advanceFit=2,regression=2,loss=1,consider=1),cnt
    return {'bound_own_cycles':out,'used_source_loops':dict(cnt),'used_feedback_witnesses':[{'pc':hex(a),'target':hex(b),'contract':list(cut_info[a,b])} for a,b in sorted(used)],'direct_call_bounds':records,'note':'Conditional on valid sealed count5..24, existing finite-operand AVR library contracts and no interrupt or peripheral demand.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('out',type=Path);a=p.parse_args();result={'tested_sha':TARGET,'archive_sha256':sha(a.archive.read_bytes()),'boards':{},'release_proof':False}
    with zipfile.ZipFile(a.archive) as z:
        for b in BOARDS:
            result['boards'][b]=analyze(Image(z,b,TARGET),z);print(b,result['boards'][b]['bound_own_cycles'],flush=True)
    a.out.write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
