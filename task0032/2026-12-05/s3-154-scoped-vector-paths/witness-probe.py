"""Reproduce the additional S3.154 next-obligation witnesses.

Run with extracted independent restricted-curves.py, exact #1941 ZIP,
and output prefix. Does not edit the source or select a firmware policy.
"""
import pathlib,sys
s=pathlib.Path(sys.argv[1]).read_text()
i=s.index('        restricted=curves_for_graph(')
j=s.index('        for key in',i)
s=s[:j]+'''        if scope=='XY':
            restricted['maskWitness']=witness(graph,blocked,ins,labels)
'''+s[j:]
i=s.index('def curves_for_graph')
s=s[:i]+'''def witness(g,blocked,ins,labels):
    g=g.subgraph(set(g)&blocked); scores={}; parents={}
    for x in nx.topological_sort(g):
        p=max(g.predecessors(x),key=scores.get,default=None)
        scores[x]=cost(ins[x[0]][1])+(scores[p] if p is not None else 0);parents[x]=p
    end=max(scores,key=scores.get);last=end;path=[]
    while last is not None:path.append(last);last=parents[last]
    path.reverse(); funcs=sorted((a,n) for n,a in labels.items());addresses=[x[0] for x in funcs];spans=[]
    for x in path:
        pc=x[0]; n=funcs[bisect.bisect_right(addresses,pc)-1][1]; c=cost(ins[pc][1])
        if spans and spans[-1][0]==n:spans[-1][1]+=c;spans[-1][3]=hex(pc)
        else:spans.append([n,c,hex(pc),hex(pc)])
    return dict(cycles=scores[end],spans=spans,pcs=[hex(x[0]) for x in path])

'''+s[i:]
out=sys.argv[3]
def run(code,path):
    sys.argv=[sys.argv[0],archive,path]
    exec(compile(code,"restricted-witness","exec"),{"__name__":"__main__"})
archive=sys.argv[2]
run(s,out+'-allowed.json')
i=s.index('        restricted=curves_for_graph(')
s=s[:i]+'''        for key in ('queueExecutor','queueEnergyPlan'):
            pcs={int(pc,16) for pc in sites[key]}
            req={x for x in graph if x[0] in pcs}
            assert req
            keep=set(req)
            for x in req:keep.update(nx.ancestors(graph,x));keep.update(nx.descendants(graph,x))
            graph=graph.subgraph(keep)
            assert root in graph and all(x in terminals for x in graph if graph.out_degree(x)==0)
'''+s[i:]
run(s,out+'-required.json')
