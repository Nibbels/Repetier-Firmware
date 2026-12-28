"""RF2000-X44 #2995, empty queue. After solo_adc_rearm.py. CHECKOUT CI2995_ZIP."""
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_adc_rearm as rearm
from solo_adc_phase_free import operation
from solo_pair import rx_chain

IDLE = {**rearm.PRINT, 0xebf0:0xebf4, 0xebea:0xec0e, 0x30e80:0x30eac,
        0x30f26:0x30f4a, 0xed04:0xecda}
FRESH = {0xe602:0xe608, 0xe638:0xe63a, 0xe71c:0xe720, 0xe724:0xe728, 0xe72e:0xe780}
# Pending steps, lead, interval, cooldown, direction and fault flags.
PROTECTED = (set(range(0xa35,0xa46))-{0xa39,0xa43}) | {0x809,0xaa2,0x168b,0x168c,0x168f}


def stores(ins,pcs):
    result = set()
    for pc in pcs:
        op,arg = operation(ins,pc)
        assert op not in ('st','std','xch','las','lac','lat')
        if op == 'sts' and int(arg.split(',')[0],0) in PROTECTED | {0x6e}:
            result.add(pc)
    return result


def last_slot(ins,target):
    # Stationary G1 issues updateAdvanceSteps(move,0) before finishMove(move,true).
    op = lambda p: operation(ins,p)
    assert [op(p) for p in (0x2d09c,0x2d09e,0x2d0a6)] == [
        ('ldi','r23, 0x00'),('ldi','r22, 0x00'),('ldi','r22, 0x01')]
    assert [target(ins[p][2]) for p in (0x2d0a2,0x312e2,0x312f0,0x31314)] == [
        0x312a8,0x3bc44,0x31312,rearm.LEAD]
    assert op(0x312b0) == ('movw','r18, r22')
    assert [op(p) for p in (0x312b2,0x312ba,0x312ca,0x312d2,0x312da)] == [
        ('lds','r20, 0x0a44'),('lds','r20, 0x0a45'),('lds','r24, 0x0a45'),
        ('lds','r24, 0x0aa2'),('lds','r24, 0x0809')]
    assert ins[0x312b8][1] == 'breq' and target(ins[0x312b8][2]) == 0x3131a
    assert [op(p) for p in (0x312be,0x312ce,0x312d6,0x312de)] == [
        ('cpse','r20, r1')]+[('cpse','r24, r1')]*3
    # Every partial product has a zero factor. All additions and carries are zero.
    assert [op(p) for p in range(0x3bc44,0x3bc62,2)] == [
        ('mul','r26, r18'),('movw','r22, r0'),('mul','r27, r19'),('movw','r24, r0'),
        ('mul','r26, r19'),('add','r23, r0'),('adc','r24, r1'),('eor','r1, r1'),
        ('adc','r25, r1'),('mul','r27, r18'),('add','r23, r0'),('adc','r24, r1'),
        ('eor','r1, r1'),('adc','r25, r1'),('ret','')]
    assert [op(p) for p in (0x312e6,0x312ec,0x312ee,0x31312)] == [
        ('movw','r12, r24'),('movw','r20, r12'),('or','r22, r23'),('movw','r24, r20')]
    assert ins[0x312f0][1] == 'breq'
    assert op(0x2c97c) == ('cpse','r22, r1')
    assert target(ins[0x2c97e][2]) == 0x2ca4e and target(ins[0x2ca4e][2]) == 0x28454
    assert [op(p) for p in (0x28472,0x28476,0x2847a,0x2847e,0x28480)] == [
        ('sts','0x168c, r1'),('sts','0x168b, r1'),('lds','r24, 0x168f'),
        ('subi','r24, 0x01'),('sts','0x168f, r24')]
    assert [op(p) for p in (0x2ee78,0x2ee7c,0x2ee80,0x2ee82,0x2ee84,0x2ee88,0x2ee8c)] == [
        ('lds','r18, 0x0a37'),('lds','r19, 0x0a38'),('movw','r20, r24'),
        ('sub','r20, r18'),('sbc','r21, r19'),('sts','0x0a38, r25'),('sts','0x0a37, r24')]


def idle(g,ins,irq):
    from pwm_sample_state import edge_cycles
    target = irq['target']
    last_slot(ins,target)
    first, = (u for u in g if u[0] == 0xe7a0)
    root, = (u for u in g if u[0] == 0xe5ba)
    def filtered(gates):
        return nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0]) == v[0])

    # The fresh timer stops before any idle dispatch. Include all three NOPs
    # and the subsequent CLI in the no-store check.
    fresh = filtered(FRESH)
    prefix = (nx.ancestors(fresh,first)|{first}) & (nx.descendants(fresh,root)|{root})
    assert len(prefix) == 121
    assert not stores(ins,{u[0] for u in prefix}|{0xe7a2,0xe7a4,0xe7a6,0xe7a8})
    assert [ins[p][1] for p in range(0xe7a0,0xe7aa,2)] == ['sei','nop','nop','nop','cli']
    view = filtered(IDLE)
    keep = nx.descendants(view,first) | {first}
    live = view.subgraph(keep)
    assert len(keep) == 1643 and not stores(ins,{u[0] for u in keep})
    assert not {0xed0a,0x2ee72,0xe8cc}.intersection(u[0] for u in keep)
    op = lambda p: operation(ins,p)
    for pc in (0xebe0,0x30e76,0xe7d4,0x30fb0):
        assert [op(pc),op(pc+4)] == [('lds','r24, 0x168b'),('lds','r25, 0x168c')]
    for pc in (0xe7dc,0x30fb8):
        assert target(ins[pc][2]) == 0x30f0a
    assert {u[1][-1] for u in keep if u[0] == 0x30f26} == {0xe7e0,0x30fbc}
    assert [op(p) for p in (0x30f0a,0x30f24,0xebec,0xebf0,0xecfa,0xecfe,0xed02)] == [
        ('movw','r30, r24'),('sbiw','r30, 0x00'),('lds','r24, 0x168f'),('cpse','r24, r1'),
        ('lds','r24, 0x0a37'),('lds','r25, 0x0a38'),('or','r24, r25')]
    for p in (0xebea,0x30e80,0x30f26,0xed04):
        assert ins[p][1] == 'breq' and target(ins[p][2]) == IDLE[p]
    assert op(0xebe8) == op(0x30e7e) == ('or','r24, r25')

    blocked = irq['admission_blocked_states'](g,ins)
    order = list(reversed(list(nx.topological_sort(live.subgraph(keep & blocked)))))
    edges = {u:[(v,edge_cycles(ins,irq['cost'],target,u,v)) for v in live[u]] for u in live}
    prev = {u:{False:0} for u in live}
    results = []
    for _ in range(2):
        cur = {u:prev[u] for u in keep-blocked}
        def step(u):
            if not edges[u]:
                assert ins[u[0]][1] == 'reti'
                return {True:5}
            result = {}
            for v,t in edges[u]:
                for ret,w in cur[v].items():
                    result[ret] = max(result.get(ret,0),t+w)
            return result
        for u in order:
            cur[u] = step(u)
        prev = {u:cur[u] if u in blocked else step(u) for u in live}
        results.append(tuple(max(r[k] for r in prev.values() if k in r) for k in (False,True)))
    assert results == [(661,675),(662,676)]
    print('IDLE_T1',len(keep),results,flush=True)
    return results[-1]


def first_a(ins,irq):
    """A preceding an actual drain rearm has to leave OCIE0A clear."""
    from pwm_sample_state import edge_cycles, SKIP
    cost,target = irq['cost'],irq['target']
    a = nx.DiGraph()
    stack = [0xd8cc]
    while stack:
        pc = stack.pop()
        if pc in a and a.out_degree(pc):
            continue
        w,op,arg = ins[pc]
        nxt = pc+w
        if op == 'reti': continue
        if op == 'rjmp': children = [target(arg)]
        elif op.startswith('br'): children = [nxt,target(arg)]
        elif op in SKIP: children = [nxt,nxt+ins[nxt][0]]
        else:
            assert op not in ('call','rcall','jmp','ret','icall','ijmp','eicall','eijmp')
            children = [nxt]
        for v in children:
            a.add_edge(pc,v,weight=edge_cycles(ins,cost,target,(pc,),(v,)))
        stack.extend(children)
    op = lambda p: operation(ins,p)
    assert {p for p in a if op(p)[0]=='sts' and op(p)[1].startswith('0x006e,')} == {0xd9de,0xdaf8}
    # Ordinary service with nonzero interval. Failure or inhibit at
    # 0xd9de is incompatible with a later successful start.
    assert [op(p) for p in (0xd918,0xd930,0xd938,0x2edb4,0x2edd6,0x2edde)] == [
        ('lds','r18, 0x0a45'),('lds','r18, 0x0809'),('lds','r18, 0x0aa2')]*2
    assert op(0xd900) == ('sts','0x0809, r24') and op(0xd8fe) == ('ldi','r24, 0x01')
    assert [op(p) for p in (0xd92c,0xd934,0xd93c,0x2edb8,0x2edda,0x2ede2)] == [
        ('cpse','r18, r1')]*6
    assert all(target(ins[p][2]) == 0x2ee76 for p in (0x2edba,0x2eddc,0x2ede4))
    assert ins[0xd946][1] == 'breq' and target(ins[0xd946][2]) == 0xd9a8
    for i in range(4):
        assert op(0xd91c+4*i) == ('lds',f'r{24+i}, 0x{0xa3a+i:04x}')
    assert [op(p) for p in (0xd940,0xd942,0xd944)] == [
        ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1')]
    bad = [(p,p+2) for p in (0xd92c,0xd934,0xd93c)] + [(0xd946,0xd9a8)]
    assert not nx.has_path(nx.restricted_view(a,[],bad),0xd8cc,0xd9de)
    assert not nx.has_path(nx.restricted_view(a,[],[(0xda34,0xda38)]),0xd8cc,0xda44)
    a.remove_edge(0xd8fc,0xd8fe)
    end = 0xdaf8
    b = a.subgraph((nx.ancestors(a,end)|{end}|nx.descendants(a,end)) & (nx.descendants(a,0xd8cc)|{0xd8cc}))
    assert nx.is_directed_acyclic_graph(b) and not stores(ins,b)-{end}
    assert {p for p in b if not b.out_degree(p)} == {0xda16}
    assert {p for p in b if not b.in_degree(p)} == {0xd8cc}
    assert ins[0xda16][1] == 'reti'
    price = rx_chain.ENTRY+nx.dag_longest_path_length(b)+cost('reti')
    assert price == 170
    # Cooldown is zero. Pending is either zero, or its sign does
    # not match the stored direction. Only the latter permits a restart.
    assert set(b[0xd95e]) == {0xd960}
    assert set(b[0xda22]) == {0xda24,0xda26}
    assert set(b[0xda34]) == {0xda36}
    assert [op(p) for p in (0xda18,0xda1c,0xda20,0xda30,0xda34)] == [
        ('lds','r24, 0x0a35'),('lds','r25, 0x0a36'),('sbiw','r24, 0x00'),
        ('lds','r19, 0x0a42'),('cpse','r19, r18')]
    assert ins[0xda22][1] == ins[0xd95e][1] == 'brne'
    assert [op(p) for p in (0xda26,0xda28,0xda2a,0xda2e)] == [
        ('ldi','r18, 0x01'),('cp','r1, r24'),('cpc','r1, r25'),('ldi','r18, 0xff')]
    assert ins[0xda2c][1] == 'brlt' and target(ins[0xda2c][2]) == 0xda30
    assert len(b) == 92
    assert {p for p in b if ins[p][1]=='sts'} == {end}
    print('IDLE_FIRST_A',len(b),price,flush=True)
    return price


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    """Price the full M400 call, including cuts inside any masked callee."""
    from pwm_sample_state import edge_cycles
    op = lambda p: operation(ins,p)
    assert [op(p) for p in (0x2eeb4,0x2eeb6)] == [('ldi','r25, 0x00'),('ldi','r24, 0x00')]
    assert ins[0x2ee86][1] == ins[0x2ee36][1] == 'breq'
    assert target(ins[0x2ee86][2]) == 0x2eeae and target(ins[0x2ee36][2]) == 0x2ee68
    for i in range(4):
        for pc,r in ((0xd948,24),(0x2ee1c,20)):
            assert op(pc+4*i) == ('lds',f'r{r+i}, 0x{0xa3e+i:04x}')
        assert op(0x2ee2e+2*i) == ('cpc' if i else 'cp',f'r{20+i}, r1')
    assert op(0xd958) == ('sbiw','r24, 0x00')
    assert [op(p) for p in (0xd95a,0xd95c)] == [('cpc','r26, r1'),('cpc','r27, r1')]
    nodes = [(u[0][0],c['calls'].get(u)) for c in contexts.values() for u in c['graph']]
    prices = []
    def observe(edges,blocked,charge,limit):
        pred = [[] for _ in edges]
        for i,row in enumerate(edges):
            for j in row: pred[j].append(i)
        idx, = (i for i,(p,c) in enumerate(nodes) if p == rearm.WAIT)
        for pair in (False,True):
            gates = {0x2ee86:0x2eeae}
            if pair: gates[0x2ee36] = 0x2ee68
            pcs,table = set(),{}
            def price(key):
                if key is None: return 0
                if key in table: return table[key]
                assert key in closed
                c = contexts[key]
                h = nx.subgraph_view(c['graph'],filter_edge=lambda u,v:
                                     gates.get(u[0][0],v[0][0]) == v[0][0])
                keep = nx.descendants(h,c['entry']) | {c['entry']}
                times = {}
                for u in reversed(list(nx.topological_sort(h.subgraph(keep)))):
                    pc = u[0][0]
                    pcs.add(pc)
                    body = price(c['calls'].get(u))+4*(pc in sites)
                    if not h[u]: assert ins[pc][1] == 'ret'
                    times[u] = body+max((edge_cycles(ins,cost,target,u[0],v[0])+times[v]
                                         for v in h[u]),default=cost(ins[pc][1]))
                table[key] = times[c['entry']]
                return table[key]
            def span(back):
                stack,seen = [(idx,0,0)],set()
                high = 0
                while stack:
                    i,n,t = stack.pop()
                    if (i,n,t) in seen: continue
                    seen.add((i,n,t))
                    high = max(high,t)
                    following = (pred if back else edges)[i]
                    assert following
                    for j in following:
                        k,dst = (j,i) if back else (i,j)
                        m = n+int(not blocked[k])
                        if m > limit: continue
                        pc,child = nodes[k]
                        pcs.add(pc)
                        w = edge_cycles(ins,cost,target,(pc,),(nodes[dst][0],))
                        stack.append((j,m,t+w+price(child)+4*(pc in sites)))
                return high
            sides = span(True),span(False)
            assert sides == ((149,165) if pair else (149,188))
            assert table[rearm.LEAD,0] == 14 and table[0x24784,0] == 119
            assert table[rearm.DRAIN,0] == (148 if pair else 171)
            assert stores(ins,pcs) == ({rearm.ARM} if pair else
                                       {rearm.ARM,0x2ee56,0x2ee5a,0x2ee5e,0x2ee62})
            assert len(pcs) == (229 if pair else 249)
            prices.append(sum(sides))
            print('IDLE_WAIT',pair,len(pcs),sides,flush=True)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=4)
    return prices


def report(budget,one,fg):
    assert budget == (662,676) and one == 170 and fg == [337,314]
    stay,leave = budget
    single = max(90+236,111+202)
    twice = 90+one+202
    ordinary = [leave+single+206+t for t in (557,456)]
    drain = [leave+overhead+206+t for overhead,t in zip((single,twice),fg,strict=True)]
    assert max(stay+single,1538,1293,*ordinary,*drain)+236 == 2001 < 2470
    totals = [stay+single+850,1538+850,1293+850,ordinary[0]+710,ordinary[1]+850,
              drain[0]+850,drain[1]+850]
    assert totals == [1838,2388,2143,2475,2514,2395,2508]
    assert 4096+153+72-14*128-max(totals) == 15
    print('ADC_IDLE',totals,'reserve',15,'releaseProof=False')


def run(root,archive):
    old_t,old_f = rearm.finish,rearm.foreground
    times,prices = [],[]
    def timer(g,ins,irq):
        base = old_t(g,ins,irq)
        times.extend([idle(g,ins,irq),first_a(ins,irq)])
        return base
    def inspect(*args):
        old_f(*args)
        prices.extend(foreground(*args))
    with patch.object(rearm,'finish',timer),patch.object(rearm,'foreground',inspect):
        rearm.run(root,archive)
    report(*times,prices)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
