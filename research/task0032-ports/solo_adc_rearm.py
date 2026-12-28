"""RF2000-X44 #2995, after solo_adc_phase_free.py. CHECKOUT CI2995_ZIP."""
from collections import Counter
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import networkx as nx

import solo_adc_queue as queue
from solo_adc_phase_free import operation
from solo_tx_queue import PRINT

ARM, START, LEAD, DRAIN, WAIT = 0x2ee72, 0x2edac, 0x2ee78, 0x2eeb0, 0xa046


def finish(g, ins, irq):
    """Old queue invocation with the ordinary stationary exit at 2d0aa."""
    from pwm_sample_state import edge_cycles

    target = irq['target']
    assert ins[0x2d0aa][1] == 'call' and target(ins[0x2d0aa][2]) == 0x2c970
    first, = (u for u in g if u[0] == 0xe7a0)
    filtered = nx.subgraph_view(g, filter_edge=lambda u,v: PRINT.get(u[0],v[0]) == v[0])
    live = filtered.subgraph(nx.descendants(filtered,first) | {first})
    point, = (u for u in live if u[0] == 0x2d0aa)
    assert len(live) == 30239 and point[1] == (0xe8d0,)
    before = nx.ancestors(live,point)
    assert not any(u[0] == 0xe8f4 for u in before)

    # Every exit from this call loads 1000, restores only unrelated
    # registers and returns to the comparison with 3000.
    after = nx.descendants(live,point)
    start = {u for u in after if u[0] == 0x2d0ae}
    assert start
    assert not any(live.out_degree(u) == 0 for u in
                   nx.descendants(nx.restricted_view(live,start,[]),point))
    for k,b in enumerate((1000).to_bytes(4,'little')):
        assert operation(ins,0x2d108+2*k) == ('ldi',f'r{22+k}, 0x{b:02x}')
    for pc in range(0x2d04e,0x2d060,2):
        assert ins[pc][1] == 'pop' and ins[pc][2] not in ('r22','r23','r24','r25')
    assert ins[0x2d060][1] == 'ret'
    for pc in (0x2d0ae,0x2d110,0xe8d0):
        assert ins[pc][1] == 'rjmp'
    assert [operation(ins,p) for p in range(0xe8e4,0xe8f4,2)] == [
        ('movw','r12, r22'),('movw','r14, r24'),('ldi','r20, 0xb8'),('cp','r12, r20'),
        ('ldi','r20, 0x0b'),('cpc','r13, r20'),('cpc','r14, r1'),('cpc','r15, r1')]
    assert ins[0xe8f4][1] == 'brcs' and target(ins[0xe8f4][2]) == 0xe8f8 and 1000 < 0xbb8
    tests = start
    for pc in [0x2d0ae,*range(0x2d108,0x2d112,2),*range(0x2d04e,0x2d062,2),
               0xe8d0,*range(0xe8e4,0xe8f4,2)]:
        assert all(u[0] == pc and len(live[u]) == 1 for u in tests)
        tests = {v for u in tests for v in live[u]}
    assert tests == {v for v in after if v[0] == 0xe8f4}
    assert all(nx.descendants(live,u).isdisjoint(tests) for u in tests)

    # The union may also retain bypasses. Every cut of a real invocation
    # through point is still present, including cuts after the comparison.
    rejected = [(u,v) for u in tests for v in live[u] if v[0] != 0xe8f8]
    keep = before | {point} | nx.descendants(nx.restricted_view(live,[],rejected),point)
    assert len(keep) == 4689
    blocked = irq['admission_blocked_states'](g,ins)
    order = list(reversed(list(nx.topological_sort(live.subgraph(keep & blocked)))))
    edges = {s:[(v,edge_cycles(ins,irq['cost'],target,s,v)) for v in live[s]
                if v in keep and (s not in tests or v[0] == 0xe8f8)] for s in keep}
    prev, result = {}, []
    for _ in range(2):
        # First instruction fully charged, then zero or one further
        # displaced admission. Only paths reaching RETI contribute.
        cur = {s:prev.get(s) for s in keep-blocked}
        def step(s):
            if ins[s[0]][1] == 'reti':
                return 5
            return max((t+cur[v] for v,t in edges[s] if cur[v] is not None),default=None)
        for s in order:
            cur[s] = step(s)
        prev = {s:cur[s] if s in blocked else step(s) for s in keep}
        result.append(max(v for v in prev.values() if v is not None))
    assert result == [277,282]
    print('REARM_LAST',len(keep),result,flush=True)
    return max(result)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    nodes = [(u[0][0],c['calls'].get(u),u[1],key) for key,c in contexts.items() for u in c['graph']]
    assert len(nodes) == 107545 and len(closed) == 60 and len(sites) == 5
    assert {pc for pc,_,_,_ in nodes if ins[pc][1]=='sts' and
            operation(ins,pc)[1].startswith('0x006e,')} == {
                0x359e0,0x35aa8,0x3613c,0x3614e,0x36e82,0x1ec6e,ARM}
    assert operation(ins,0x1ec6c) == ('andi','r18, 0xfd')
    assert operation(ins,ARM-2) == ('ori','r19, 0x02')
    assert operation(ins,ARM) == ('sts','0x006e, r19')
    arm = {key for pc,_,_,key in nodes if pc == ARM}
    assert arm == {(START,0),(LEAD,0)}
    assert all(pc not in sites for pc,_,_,k in nodes if k in closed)
    # A folded call must be attributed to its outermost caller.
    for key in closed:
        if set(contexts[key]['calls'].values()) & arm:
            arm.add(key)
    assert arm == {(START,0),(LEAD,0),(DRAIN,0)}
    assert {(p,c) for p,c,_,k in nodes if c in arm and k in closed} == {
        (0x2eeb8,(LEAD,0)),(0x2eede,(START,0))}
    # In a masked drain both attempts share one mask. The second
    # reads again, so a first successful arm bypasses the second call.
    assert [operation(ins,p) for p in (0x2eea4,0x2eea8,0x2eed4,0x2eed8)] == [
        ('lds','r22, 0x006e'),('sbrs','r22, 1'),('lds','r22, 0x006e'),('sbrc','r22, 1')]
    assert ins[0x2eeda][1] == 'rjmp' and target(ins[0x2eeda][2]) == 0x2eee2
    assert target(ins[0x2eeaa][2]) == target(ins[0x2eede][2]) == START
    assert all(not enabled for pc,_,enabled,k in nodes if k in arm)
    outer = {i:p for i,(p,c,_,k) in enumerate(nodes) if c in arm and k not in closed}
    assert Counter(outer.values()) == {WAIT:1,0xa998:1,0x282cc:2,0x274b8:1,0x1d58e:1,0x13af8:2}
    for i,pc in outer.items():
        dest = START if pc == 0xa998 else DRAIN
        assert ins[pc][1] == 'call' and target(ins[pc][2]) == dest and not nodes[i][2]
        print('REARM_CALL',hex(pc),labels[nodes[i][3][0]],flush=True)

    def observe(edges,blocked,charge,limit):
        pred = [[] for _ in edges]
        for i,row in enumerate(edges):
            for j in row:
                pred[j].append(i)
        call, = (i for i,p in outer.items() if p == WAIT)
        cursor = call
        for pc in reversed([0x9fe0,0x9fe2,0x9fe6,0x9fea,0x9fee,0x9ff2,0x9ff6,0x9ff8,
                            0x9ffa,0x9ffc,0xa002,0xa004,0xa03e,0xa042]):
            cursor, = pred[cursor]
            assert nodes[cursor][0] == pc
            if pc != 0x9fe0: assert not nodes[cursor][2]
        assert ins[0x9fe0][1] == 'cli' and target(ins[0x9fee][2]) == 0x24784
        assert [operation(ins,p) for p in (0x9fe2,0x9fe6,0xa03e)] == [
            ('lds','r16, 0x0a6a'),('lds','r24, 0x168f'),('lds','r24, 0x0856')]
        for pc in (0x9fea,0x9ff2,0xa042):
            assert operation(ins,pc) == ('cpse','r24, r1')
        assert [operation(ins,p) for p in (0x9ff6,0x9ff8,0x9ffa,0xa002)] == [
            ('ldi','r24, 0x01'),('cp','r14, r24'),('cpc','r15, r1'),('and','r16, r16')]
        assert all(ins[p][1]=='breq' for p in (0x9ffc,0xa004,0xa974))
        assert target(ins[0xa974][2]) == 0xa99c and target(ins[0xb34e][2]) == 0x9f90
        assert operation(ins,0xb34a) == ('ldi','r24, 0x01')

        # Include the entire masked caller for cuts inside a folded
        # callee. Give EACH side independently four open instructions.
        def span(back):
            stack,seen = [(call,0,0)],set()
            high = 0
            while stack:
                i,n,t = stack.pop()
                assert i not in outer or (i == call and not n and not t)
                if (i,n,t) in seen: continue
                seen.add((i,n,t))
                high = max(high,t)
                for j in (pred if back else edges)[i]:
                    k = j if back else i
                    count = n + int(not blocked[k])
                    if count <= limit:
                        stack.append((j,count,t+charge[k]+4*(nodes[k][0] in sites)))
            return high
        sides = span(True),span(False)
        assert sides == (163,341)
        print('REARM_WAIT',sides,flush=True)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=4)


def run(root,archive):
    times = []
    fresh, refine = queue.fresh, queue.refine
    def inspect(*args):
        refine(*args)
        foreground(*args)
    def timer(g,start,ins,cost,target):
        fresh(g,start,ins,cost,target)
        irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
        times.append(finish(g,ins,irq))
    with patch.object(queue,'fresh',timer), patch.object(queue,'refine',inspect):
        queue.run(root,archive)
    assert times == [282]
    wait = 111+2*236+206+163+341
    assert wait+282+236 < 2470
    assert [2529-(wait+t+850) for t in (0,282)] == [386,104]
    print('ADC_REARM',wait,wait+282,386,104,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
