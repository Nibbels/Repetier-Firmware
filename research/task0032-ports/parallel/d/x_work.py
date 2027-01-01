"""Minimum X44 work before TX within a productive first E grant."""
import json
import sys
from unittest.mock import patch

import networkx as nx
from parallel.d import arm_current as arm


def minimums(source,*images):
    if not __debug__:
        raise ValueError('enable assertions')
    motion,compa = arm.motion,arm.compa
    out = {}

    def inspect_t1(g,blocked,price,ins,irq):
        report = motion(g,blocked,price,ins,irq)
        def low(u,v,_):
            w,op,arg = ins[u[0]]
            if op.startswith('br') and v[0]==u[0]+w:
                return 1
            return price(u,v)
        root = next(iter(g))
        seen = arm.select(g,arm.INNER)
        origins = {u for u in g if u[0]==arm.SAMPLE and u[1] in arm.CALLS.values()}
        viable = set().union(*(nx.descendants(seen,u) for u in origins))
        goal, = (u for u in viable-blocked if u[0]==arm.TX)
        prefix = nx.single_source_dijkstra_path_length(g,root,weight=low)
        remainder = nx.single_source_dijkstra_path_length(seen.reverse(copy=False),goal,
                                                          weight=lambda v,u,d:low(u,v,d))
        out['throughProbe'] = {name:arm.ENTRY+min(prefix[u]+remainder[u]
                                for u in origins if u[1]==stack) for name,stack in arm.CALLS.items()}
        for name,(before,_,after) in report['activation'].items():
            assert out['throughProbe'][name]>=arm.ENTRY+before+after
        end, = (u for u in g if not g[u])
        edges = {u for u in g if u[0]==0x2d5f8 and u[1]==(0xe8d0,)}
        assert edges and ins[0x2d5f8][1]=='sbi'
        reverse = lambda v,u,d:low(u,v,d)
        suffix = nx.single_source_dijkstra_path_length(g.reverse(copy=False),end,weight=reverse)
        out['withX'] = arm.ENTRY+min(prefix[u]+suffix[u] for u in edges)+5
        from_edge = {u:nx.single_source_dijkstra_path_length(g,u,weight=low) for u in edges}
        to_edge = {u:nx.single_source_dijkstra_path_length(seen.reverse(copy=False),u,weight=reverse)
                   for u in edges if u in remainder}
        active = {}
        for name,stack in arm.CALLS.items():
            probes = {u for u in origins if u[1]==stack}
            costs = [prefix[e]+row[p]+remainder[p] for e,row in from_edge.items()
                     for p in probes if p in row]
            costs.extend(prefix[p]+row[p]+remainder[e] for e,row in to_edge.items()
                         for p in probes if p in row)
            active[name] = arm.ENTRY+min(costs)
        out['productive'] = active
        # Condition on a queued X edge in the next Timer1. No branch
        # filters in the wide case. Ignore the optional A gate at e7ba.
        fresh = {0xe602:0xe608, 0xe610:0xe61e, 0xe638:0xe63a, 0xe71c:0xe720,
                 0xe724:0xe728, 0xe72e:0xe780,
                 0xe884:0xe8ae, 0xe8b2:0xe8b6, 0xe8b6:0xe8ba, 0xe8c0:0xe8c2,
                 0xebea:0xebec, 0x31372:0x31374, 0xe7c4:0xe7c6}
        for name,rules in (('wide',{}),('regular',fresh)):
            view = arm.select(g,rules)
            live = set().union(*(nx.ancestors(view,e) for e in edges))
            assert root in live
            todo, best, slots = [(root,0,arm.ENTRY)], {}, [0]*5
            while todo:
                u,i,t = todo.pop()
                assert t<750 and u[0] not in (arm.ARM,arm.SAMPLE,0x2d450)
                if best.get((u,i),-1)>=t:
                    continue
                best[u,i] = t
                if u not in blocked and u[0]!=0xe7ba:
                    slots[i] = max(slots[i],t)
                    i += 1
                    if i==len(slots):
                        continue
                children = [v for v in view[u] if v in live]
                assert children, (u,i,t)
                todo.extend((v,i,t+price(u,v)) for v in children)
            assert rules.keys() <= {u[0] for u,_ in best}
            out[name] = slots
        assert out['regular'][:3]==report['fresh']
        return report

    def inspect_a(g,price,ins):
        report = compa(g,price,ins)
        root,end = next(iter(g)),next(u for u in g if not g[u])
        assert ins[end[0]][1]=='reti'
        def low(u,v,_):
            w,op,arg = ins[u[0]]
            if op.startswith('br') and v[0]==u[0]+w:
                return 1
            return price(u,v)
        out['compa'] = arm.ENTRY+nx.shortest_path_length(g,root,end,weight=low)+5
        return report

    with patch.object(arm,'motion',inspect_t1), patch.object(arm,'compa',inspect_a):
        arm.run(source,*images)
    from parallel.d import x_wire
    assert out == dict(x_wire.PRICES,wide=[374,375,376,589,724],regular=[202,203,204,381,516])
    return out


if __name__ == '__main__':
    print(json.dumps(minimums(*sys.argv[1:]),sort_keys=True))
