"""X44. Conditional end of the old COMPB before the cut used for ACK16."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_stall as stall

old,s = stall.old,stall.s
clear,live,w = old.clear,old.live,old.w
ARM = w.carry.ARM
FLAG = -17664


def fragments(rows,limit):
    """Longest segment traversing at most k open instructions, ending anywhere."""
    if not rows or type(limit) is not int or limit<0:
        raise ValueError('Need a vector and a nonnegative slot bound')
    out = []
    for k in range(limit+1):
        times = [0]*len(rows)
        for i in reversed(range(len(rows))):
            opened,edges = rows[i]
            if not edges:
                assert not opened
                times[i] = 5  # RETI
            elif not opened or k:
                assert all(i<j<len(rows) and cost>0 for j,cost in edges)
                tail = last if opened else times
                times[i] = max(cost+tail[j] for j,cost in edges)
        out.append(max(8+times[0],max(times)))  # entry plus vector JMP
        last = times
    return out


def graph(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    i = clear.idle
    assert old.qualified(g,start,ins,irq)=={'split':(1085,1405),'idle':(1218,1570)}
    assert ins[0xe610][1]=='brcc' and irq['target'](ins[0xe610][2])==0xe61e
    assert [ins[t][1] for t in range(0xe7a0,0xe7aa,2)]==['sei','nop','nop','nop','cli']
    result = {}
    for kind,rules in (('split',{0xe7c4:0xe7c8}),('idle',i.IDLE|{0xe7c4:0xe7c6})):
        gate = i.FRESH|{0xe610:0xe61e}|rules  # exclude terminal exit
        view = nx.subgraph_view(g,filter_edge=lambda u,v:gate.get(u[0],v[0])==v[0])
        h = view.subgraph(nx.descendants(view,start)|{start})
        order = list(nx.topological_sort(h))
        index = {u:j for j,u in enumerate(order)}
        assert order[0]==start and ARM not in {u[0] for u in order}
        last, = (u for u in order if not h[u])
        assert not g[last] and last[0]==0xe6a2 and ins[last[0]][1]=='reti'
        final, = (u for u in order if u[0]==0xe7a8)
        assert last not in nx.descendants(nx.restricted_view(h,[final],[]),start)
        for pc in range(0xe7a2,0xe7aa,2):
            node, = (u for u in order if u[0]==pc)
            assert {u[0] for u in h.pred[node]}=={pc-2}
        pre = clear.path(g,start,final,gate,cost,8)
        assert sorted((u[0],t) for u,t in pre.items() if u not in blocked)==[
            (0xe7a4,202),(0xe7a6,203),(0xe7a8,204)]
        if kind=='idle':
            # The same filter includes physical waiting without a queue lookup.
            assert any(u[0]==0xecd6 and v[0]==0xecda for u,v in h.edges)
            assert any(u[0]==0xebec for u in h)
        rows = [(u not in blocked,[(index[v],cost(u,v)) for v in h[u]]) for u in order]
        result[kind] = fragments(rows,3)
    assert result==dict(split=[670,671,672,1179],idle=[674,675,684,686])
    return result


def linked(args):
    result = []
    def visit(g,start,ins,irq):
        result.append(graph(g,start,ins,irq))
        return clear.ORIGINAL(g,start,ins,irq)
    with patch.object(live.entry,'linked',visit):
        _,pcs = live.linked(*args)
    own, = result
    return own,pcs


def late_bound(own,missed,earlier):
    """Discard even a point exactly on the cut. Before LF15 earlier TX may run."""
    if any(type(n) is not int or n<0 for n in (own,missed,earlier)):
        raise ValueError('Nonnegative integer times and counts required')
    return max(0,own-earlier)+66*max(0,missed-earlier-1)


def evaluate(root,inputs,*,sites):
    _,img,*_ = inputs
    for pc in sites:
        assert img.code[pc]  # COMPB pricing graph from wait_counts
    traces,profiles = [],[]
    trace,original = stall.rx.trace,s.evaluate
    def productive(cpu):
        sample,points = trace(cpu)
        assert points[:3]==[165,166,167]
        assert sum(pc==ARM for pc,t,f in cpu.trace)==1
        traces.append(sample)
        return sample,points
    def controller(*args):
        data = original(*args)
        profiles.append(data['profiles']['dualBed'])
        return data
    with patch.object(stall.rx,'trace',productive),patch.object(s,'evaluate',controller):
        curves = stall.evaluate(root,inputs)
    assert len(traces)==16
    bed, = profiles
    # Only the part strictly after LF15 can rely on the seven TX windows.
    late = min(late_bound(r['minimumPrefix'],r['missed'],s.LEFT-FLAG) for r in bed.values())
    assert late==112712>s.CUT-s.LEFT
    for state in s.PROFILES:
        cpu = s.ack.Controller(img)
        assert all(pc!=ARM for pc,t,on in cpu.profile(state))
    prod = curves['productive'][1][:4]
    fg = curves['profiles']['dualBed'][1][:5]
    assert prod==[322,324,326,340] and fg==[381,383,385,387,389]
    limits = stall.calculate(curves)['lf']['dualBed']
    return dict(productive=prod,foreground=fg,minimumLate=late,
                withB=limits['five']['margin'],withoutB=limits['fiveNoCarryB']['margin'])


def bounds(paths,trace):
    prior,target,*others = w.prices(5)
    assert prior==target==423 and others==[354,354,423]
    assert w.bounds()['bFlags'][0]==FLAG and s.LEFT-FLAG==2490
    assert w.A==231 and w.A_GAP==2470
    deadline = s.LEFT-FLAG-target
    # Even counting an A in progress, one autonomous selection suffices
    # up to this latest admissible B selection. A fresh arm may add one.
    assert deadline+w.A<w.A_GAP
    assert w.carry.LOWER<=prior and 2*w.A+2<w.A_GAP
    rows = {}
    for name,curve in (paths|{'productive':trace['productive']}).items():
        a = 1+int(name=='productive')
        own,fg = curve[1+a],trace['foreground'][2+a]
        # Charge a full old B OR any other partial vector, a full
        # instruction, the local old fragment and even a fresh entry.
        delay = prior+6+a*w.A+own+fg+204
        assert delay<deadline
        rows[name] = dict(a=a,old=own,foreground=fg,selection=delay,
                          elapsed=delay+target,margin=deadline-delay)
    latest = FLAG+max(r['elapsed'] for r in rows.values())
    assert latest==-15306 and trace['withB']==-293 and trace['withoutB']==132
    return dict(flag=FLAG,cut=s.LEFT,selectionLimit=deadline,paths=rows,
                latest=latest,margin=s.LEFT-latest,lfMargin=trace['withoutB'])


def check(root,observer,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Expected assertions, four images and one to four workers')
    root,observer,*paths = (Path(q).resolve() for q in (root,observer,*paths))
    live.pair.bind(paths)
    proof,sites = w.priced(root,observer,paths[0])
    assert proof['overflow'][-1]==14473 and proof['pwmSites']==len(sites)
    rows = live.pair.collect(root,*paths,jobs=jobs,evaluate=partial(evaluate,sites=sites))
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    per,pcs = rows[0]
    assert {ARM,0xe7a4,0xe438,0xe102,0xe0c8}<=set(pcs)
    with ProcessPoolExecutor(jobs) as pool:
        results = list(pool.map(linked,[(root,paths[0],j,p) for j,p in enumerate(paths)]))
    live.pair.bind(paths)
    assert len(results)==4 and all(r==results[0] for r in results)
    curves,addresses = results[0]
    return dict(builds=list(live.pair.ORDER),graphAddresses=len(addresses),pwmAddresses=len(sites),
                replayAddresses=len(pcs),curves=curves,perImage=per,bounds=bounds(curves,per),
                conditional=True,warmInductionBuild=2995,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
