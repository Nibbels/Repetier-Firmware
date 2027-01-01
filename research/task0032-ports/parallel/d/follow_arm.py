"""X44 #3002/#1438. Open-to-open windows for later RX on a normal pickup."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import arm_current as arm, current, first_e, first_e_arm

NORMAL = arm.PICKUP | {
    0xec8a:0xec8c, 0xecc0:0xecc2,  # no endstop detour
    0x313f0:0x313f2, 0x31412:0x31414,  # regular line, enable succeeds
    0x2ee20:0x2ee48,  # zero new and previous lead
    0x2cf06:0x2cf22,  # valid rate
}
LONG = 0x2c7de


def widths(g, blocked, price):
    s, = (u for u in g if u[0]==0xec26 and u not in blocked)
    p = nx.subgraph_view(arm.select(g,NORMAL),filter_node=lambda u:u[0]!=0x2cf08)
    h = nx.DiGraph(p.subgraph(nx.descendants(p,s)|{s}))
    done, = (u for u in h if u[0]==0xe6a2)
    h = nx.DiGraph(h.subgraph(nx.ancestors(h,done)|{done}))
    assert NORMAL.keys()<={u[0] for u in h}
    assert not {0x246cc,arm.SAMPLE,arm.ARM}&{u[0] for u in h}
    end, = (u for u in h if not h[u])
    assert end[0]==0xe6a2
    # Propagate across masked instructions only. Keep all loops that
    # include at least one opening. Terminal tails never count as a slot.
    sites = set(h)-blocked
    edges = {}
    for u in list(reversed(list(nx.topological_sort(h.subgraph(blocked)))))+list(sites):
        d = {}
        for v in h[u]:
            for dst,delay in (edges[v] if v in blocked else {v:0}).items():
                d[dst] = max(d.get(dst,-1),price(u,v)+delay)
        if u==end:
            d[end] = 5
        edges[u] = d
    assert sorted((u[0],edges[u][end]) for u in sites if end in edges[u])==[
        (0xe802,501),(0xe8f8,107)]
    def within(omit):
        # Cumulative maximum for up to k edges. This also covers a
        # shorter prefix cut at the final opening of the invocation.
        dist = {u:0 for u in sites}
        for _ in range(6):
            dist = {u:max((d+dist[v] for v,d in edges[u].items() if v in dist),default=0)
                    if u[0] not in omit and u!=s else 0 for u in sites}
            yield max(dist.values())
    result = list(within(set())),list(within({LONG}))
    assert result==([313,318,319,321,323,325],[86,88,90,92,97,99])
    return result


def bound(costs,a,prices):
    # At P no pending higher priority flag. One old RX or TX costs <=84.
    # Whole first streak including three RXs, even paying O + the worst B,
    # fits before a repeated flag or the fourth completion.
    assert 84+145+85+max(first_e.PWM)+max(costs)+3*82 < 1920
    ends = []
    for k in (1,2,3):
        service = max(max(prices)+costs[k+bool(a)],prices[0]+85+costs[k+1+bool(a)])
        ends.append(84+a+service+(k-1)*82)
    return dict(reads=[t+33 for t in ends],thirdReturn=ends[-1]+82)


def windows(wide,short):
    rows = [bound(wide,0,first_e.PWM),bound(wide,145,(582,691,651,651)),
            bound(short,145,first_e.PWM),bound(wide,145,first_e.PWM)]
    assert [r['reads'][0] for r in rows]==[1272,1272,1189,1418]
    assert all(r['thirdReturn']<1920 for r in rows)
    return rows


def run(source,*archives):
    current.bind(archives)
    tools = Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((tools/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    from pwm_sample_state import edge_cycles
    saved = irq['admission_blocked_states']
    result = []
    class Done(Exception):
        pass
    def inspect(g,ins):
        assert len(g)==38223 and next(iter(g))[0]==0xe5ba
        price = partial(edge_cycles,ins,irq['cost'],irq['target'])
        result.append(widths(g,saved(g,ins),price))
        raise Done
    for path in archives:
        with ZipFile(path) as z, patch.dict(irq['inventory'].__globals__,
                                           admission_blocked_states=inspect):
            try:
                irq['inventory'](z,first_e.BOARD)
            except Done:
                continue
            raise AssertionError('missing Timer1 graph')
    assert result[0]==result[1]
    return dict(sha=current.CURRENT, widths=result[0],rows=windows(*result[0]),
                lastOpeningOnly=True,runHistory=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
