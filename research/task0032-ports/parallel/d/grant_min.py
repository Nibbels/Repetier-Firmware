"""Minimum mandatory interrupt work before an idle grant on RF2000-X44."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import current, first_e, first_e_arm


def graph(path,irq):
    from pwm_sample_state import edge_cycles
    saved = irq['admission_blocked_states']
    result = {}
    def inspect(g,ins):
        root = next(iter(g))
        i, = (v for v in irq['VECTORS'] if irq['target'](ins[v*4][2])==root[0])
        assert ins[i*4][1]=='jmp'
        if i not in (17,22,25):
            return saved(g,ins)
        def price(u,v,_):
            w,op,arg = ins[u[0]]
            if op.startswith('br') and v[0]==u[0]+w:
                return 1
            return edge_cycles(ins,irq['cost'],irq['target'],u,v)
        def distance(u,v):
            return nx.shortest_path_length(g,u,v,weight=price)
        end, = (u for u in g if not g[u])
        assert ins[end[0]][1]=='reti'
        if i==25:
            # Successful RX must write the byte and advance the ring head.
            # Short error paths cannot be charged at the normal price.
            assert ins[0x29f80][1]=='lds' and '0x00C6' in ins[0x29f80][2]
            assert ins[0x29fca][1]=='st' and 'Z, r18' in ins[0x29fca][2]
            assert ins[0x29fcc][1]=='sts' and '0x0626' in ins[0x29fcc][2]
            assert nx.is_directed_acyclic_graph(g)
            paths = {}
            for path_nodes in nx.all_simple_paths(g,root,end):
                sites = [u[0] for u in path_nodes]
                assert (0x29fca in sites)==(0x29fcc in sites)
                t = 8
                for u,v in zip(path_nodes,path_nodes[1:]):
                    t += price(u,v,None)
                    if u[0]==0x29f80:
                        assert t==33
                assert sites.count(0x29f80)==1
                paths.setdefault(0x29fcc in sites,[]).append(t+5)
            assert paths[True]==[82] and min(paths[False])<82
            result['rx'] = paths[True][0]
            result['otherRx'] = sorted(paths[False])
        elif i==17:
            gate, = (u for u in g if u[0]==0xe7a8)
            cut, = (u for u in g if u[0]==0xec26)
            assert cut not in saved(g,ins)
            result['prefix'] = 8+distance(root,cut)
            result['regular'] = 8+distance(root,gate)+distance(gate,end)+5
            result['idle'] = result['prefix']+distance(cut,end)+5
        else:
            result['pwm'] = 8+distance(root,end)+5
        return saved(g,ins)
    with ZipFile(path) as z, patch.dict(irq['inventory'].__globals__,
                                       admission_blocked_states=inspect):
        irq['inventory'](z,first_e.BOARD)
    return result


def check(source,old,oldnative,*archives):
    current.bind(archives)
    first_e.bind([old,oldnative])
    tools = Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((tools/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    rows = [graph(p,irq) for p in (old,oldnative,*archives)]
    assert rows==[rows[0]]*4
    from parallel.d.grant_wire import MIN
    assert {k:rows[0][k] for k in MIN}==MIN
    return rows[0]


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
