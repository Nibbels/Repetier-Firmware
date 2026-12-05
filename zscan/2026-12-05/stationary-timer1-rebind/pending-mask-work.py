#!/usr/bin/env python3
"""Aggregate foreground execution while an IRQ stays continuously pending.

Reuse the exact A73 SREG/delayed-enable CFG and its verified terminal
heater-off endpoint. An ordinary admission-eligible instruction can execute
only as an in-flight instruction or a mandatory resumed instruction after
RETI, if the pending vector remains continuously visible and enabled.
All masked/delayed instructions and closed masked calls are charged. Calls
entered with I=1 lead to the child entry; RET edges conservatively permit
every actual callsite continuation (no optimistic call-stack pruning).
No claim about which interrupts may intervene; that is a separate proof.
"""
import bisect, collections, hashlib, json, pathlib, runpy, sys, zipfile
import networkx as nx

def bounded_work(succ, costs, blocked, allowance):
    # No finite work bound if a cycle can execute without another
    # admission-eligible instruction. Reject such a graph.
    n=len(succ)
    mask=nx.DiGraph()
    mask.add_nodes_from(i for i in range(n) if blocked[i])
    mask.add_edges_from((i,j) for i in mask for j in succ[i] if blocked[j])
    order=list(reversed(list(nx.topological_sort(mask))))
    eligible=[i for i in range(n) if not blocked[i]]
    vals=[]; decisions=[]; maxima=[]
    for k in range(allowance+1):
        v=[0]*n; choice=[None]*n
        def extend(i,previous):
            if succ[i]:
                j=max(succ[i],key=lambda j:previous[j])
                v[i]=costs[i]+previous[j]
                choice[i]=j
            else:
                v[i]=costs[i]
        if k:
            for i in eligible:
                extend(i,vals[k-1])
        for i in order:
            extend(i,v)
        start=max(range(n),key=lambda i:v[i])
        maxima.append((v[start],start))
        vals.append(v);decisions.append(choice)
    result=[]
    for k,(value,start) in enumerate(maxima):
        i=start;remain=k;trace=[]
        while i is not None and (blocked[i] or remain):
            trace.append(i)
            j=decisions[remain][i]
            if not blocked[i]:remain-=1
            i=j
        assert sum(costs[i] for i in trace)==value
        assert sum(not blocked[i] for i in trace)<=k
        result.append((value,trace))
    return result

def self_test():
    # 5 blocked cycles, then one admitted instruction, then 7 blocked.
    # After another eligible instruction a 3-cycle mask follows.
    g=[[1],[2],[3],[4],[]]
    assert [v for v,_ in bounded_work(g,[5,1,7,2,3],[True,False,True,False,True],2)]==[7,13,18]
    # A two-state blocked cycle is not a finite response witness.
    try:bounded_work([[1],[0]],[1,1],[True,True],0)
    except nx.NetworkXUnfeasible:pass
    else:raise AssertionError('unbounded masked loop accepted')

def main():
    repo,archive,out=map(pathlib.Path,sys.argv[1:4])
    allowance=int(sys.argv[4]) if len(sys.argv)>4 else 5
    assert 5<=allowance<=24
    sys.path.insert(0,str(repo/'tools/task0034'))
    ctx=runpy.run_path(str(repo/'tools/task0034/contextual-stack-diagnostic.py'))
    fm=runpy.run_path(str(repo/'tools/task0034/foreground-irq-masks.py'))
    irq=runpy.run_path(str(repo/'tools/task0034/irq-mask-cfg.py'))
    fg=ctx['fg'];cost=irq['cost']
    self_test()
    result={}
    with zipfile.ZipFile(archive) as z:
        a73=json.loads(z.read('a73-linked.json'))
        summary=json.loads(z.read('summary.json'))
        assert a73['merge']==summary['sha'] and not summary['failures']
        for board,r in a73['boards'].items():
            p=board+'/'
            trace={}
            frame=fg.inventory(z,board,True,trace)
            assert not frame['errors']
            listing=z.read(p+'disassembly.txt').decode()
            assert hashlib.sha256(listing.encode()).hexdigest()==r['hashes']['disassembly.txt']
            ins,_,labels=fg.decode_linked(listing,board)
            root=(int(frame['main'],16),0)
            contexts=fm['discover'](ins,trace,root[0],irq['WRITES'],irq['NO_WRITE'])
            terminal=fm['verify_terminal_reset'](board,ins,labels,z.read(p+'symbols.txt').decode(),fg.target,cost)
            original=r['foregroundMask']
            assert not original['unresolvedContexts'] and not original['changedReturnIContexts']
            assert original['maskedCalleesAllClosed']
            # Exact same terminal endpoint classification as A73.
            contexts={k:dict(v) for k,v in contexts.items()}
            for k,v in contexts.items():
                v['graph'],_=fm['classify_graph'](v['graph'],v['calls'],v['entry'],terminal)
            # Close I=0 callees with the same conservative own-cycle
            # graph accounting (no upper cost from a name alone).
            closed={}
            candidates={k for k,v in contexts.items() if k[1]==0 and
                all(s[1]==0 for s in v['graph']) and not v['unknown'] and nx.is_directed_acyclic_graph(v['graph'])}
            def longest(k,bounds):
                v=contexts[k];g=v['graph'];d={}
                for s in nx.topological_sort(g):
                    child=bounds[v['calls'][s]] if s in v['calls'] and v['calls'][s][1]==0 else 0
                    d[s]=cost(ins[s[0][0]][1])+child+max((d[q] for q in g.predecessors(s)),default=0)
                return max(d.values(),default=0)
            while candidates:
                ready=[k for k in candidates if all(c in closed for c in contexts[k]['calls'].values())]
                if not ready:break
                for k in ready:
                    closed[k]=longest(k,closed);candidates.remove(k)
            assert all(c in closed for v in contexts.values() for s,c in v['calls'].items() if s[1]==0)
            snap,upper,refine=fm['snapshot_wrap_cover'](ins,labels,contexts,closed,cost,z.read(p+'build/sketch/HAL.cpp').decode())
            refined={}
            for k in closed:
                refined[k]=upper if k==snap else longest(k,refined)
                assert refined[k]<=closed[k]
            live={k for k in contexts if k[1]==1}|{root}
            nodes=[(k,s) for k in sorted(live) for s in contexts[k]['graph']]
            idx={node:i for i,node in enumerate(nodes)}
            succ=[[] for _ in nodes]; costs=[0]*len(nodes); cheaper=costs.copy();blocked=[]
            return_to=collections.defaultdict(set)
            macros={}
            for i,(k,s) in enumerate(nodes):
                v=contexts[k];pc=s[0][0];op=ins[pc][1]
                nexts=list(v['graph'].successors(s))
                blocked.append(fm['blocked'](s))
                costs[i]=cheaper[i]=cost(op)
                if s in v['calls']:
                    callee=v['calls'][s]
                    if callee[1]==0:
                        assert s[1]==0 and callee in closed
                        costs[i]+=closed[callee];cheaper[i]+=refined[callee]
                        macros[i]=callee
                    else:
                        assert s[1]==1 and callee in live
                        e=contexts[callee]['entry']
                        assert not fm['blocked'](e)
                        succ[i]=[idx[(callee,e)]]
                        return_to[callee].update(idx[(k,n)] for n in nexts)
                        continue
                succ[i]=[idx[(k,n)] for n in nexts]
            for i,(k,s) in enumerate(nodes):
                if ins[s[0][0]][1]=='ret' and k in return_to:
                    assert s[1]==k[1]==1
                    assert not succ[i]
                    # Return to every possible caller continuation.
                    # This can add infeasible paths, never delete one.
                    succ[i]=sorted(return_to[k])
            addresses=sorted(labels)
            def describe(pc):
                a=addresses[bisect.bisect_right(addresses,pc)-1]
                return labels[a]+'+'+hex(pc-a)
            rows={}
            for kind,weights in [('unrestricted',costs),('timer3WrapCorrelated',cheaper)]:
                work=bounded_work(succ,weights,blocked,allowance)
                witnesses=[]
                for k,(cycles,seq) in enumerate(work):
                    segments=[]
                    for i in seq:
                        (ctx,s)=nodes[i];pc=s[0][0]
                        token='masked' if blocked[i] else 'eligible'
                        if not segments or segments[-1]['kind']!=token or token=='eligible':
                            segments.append(dict(kind=token,cycles=0,first=describe(pc),last=describe(pc),maskedCalls=[]))
                        row=segments[-1];row['cycles']+=weights[i];row['last']=describe(pc)
                        if i in macros:
                            row['maskedCalls'].append(dict(at=describe(pc),callee=describe(macros[i][0]),upper=weights[i]-cost(ins[pc][1])))
                    witnesses.append(dict(eligibleInstructionBudget=k,upperCycles=cycles,segments=segments))
                rows[kind]=witnesses
            # The zero-eligible work is the existing continuous local
            # mask bound minus (at least) one in-flight instruction.
            assert rows['unrestricted'][0]['upperCycles']<=original['continuousForegroundHeaterResponseCycles']
            assert rows['timer3WrapCorrelated'][0]['upperCycles']<=original['conditionalTimer3SnapshotRefinement']['conditionalContinuousForegroundCycles']
            assert all(a['upperCycles']>=b['upperCycles'] for a,b in zip(rows['unrestricted'],rows['timer3WrapCorrelated']))
            result[board]=dict(nodes=len(nodes),edges=sum(map(len,succ)),closedMaskedCallees=len(closed),work=rows,
                              canonicalContinuous=original['continuousForegroundHeaterResponseCycles'],
                              canonicalRefined=original['conditionalTimer3SnapshotRefinement']['conditionalContinuousForegroundCycles'])
            print('MASK WORK',board,json.dumps({'unrestricted':[x['upperCycles'] for x in rows['unrestricted']],
                'timer3WrapCorrelated':[x['upperCycles'] for x in rows['timer3WrapCorrelated']],
                'nodes':len(nodes),'edges':sum(map(len,succ))}),flush=True)
    out.write_text(json.dumps(dict(tested_sha=summary['sha'],archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        boards=result,release_proof=False,scope='Conditional aggregate foreground work with at most N admission-eligible instructions; no IRQ arrival or priority composition.'),indent=2)+'\n')
if __name__=='__main__':main()
