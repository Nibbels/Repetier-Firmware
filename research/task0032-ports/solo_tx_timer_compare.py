"""X44 #2995, actual Timer1 compare and next regular entry.
Use the three inputs from solo_tx_timer_state with assertions enabled.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_timer_window as window

state = window.state

chain, dms = state.chain, state.dms
WAIT, WARM, RESUME, LONG = 0xec26, 0x28454, 0xe7f6, 0xe802
OLD = {WAIT:630, WARM:550, RESUME:505, LONG:499}
OTHER = {WAIT:522, WARM:281}


def audit(g,start,ins,irq,slots):
    from pwm_sample_state import edge_cycles

    view = nx.subgraph_view(g,filter_edge=lambda u,v: dms.axes.adc.MOVING.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    mask = irq['admission_blocked_states'](g,ins)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1] != 'sei' for v in h.pred[u])}
    op = partial(dms.axes.op,ins)
    node = partial(dms.retire.node,h)

    # Every interruptible 0xe802 follows the >=3000 branch verified in
    # solo_tx_slots. The other predecessors have interrupts disabled.
    entrances = [u for u in sites if u[0] == LONG]
    assert entrances and len(entrances) == 2
    for u in entrances:
        for pc in (0xe8f6,0xe8f4,0xe8f2,0xe8f0,0xe8ee,0xe8ec,0xe8ea,0xe8e8):
            u, = h.pred[u]
            assert u[0] == pc
    assert ins[0xe8f6][1] == 'rjmp' and irq['target'](ins[0xe8f6][2]) == LONG

    # On a positive wait the old invocation subtracts one from r12..15.
    assert [op(p) for p in range(RESUME,LONG,2)] == [
        ('cli',''),('ldi','r18, 0x01'),('sub','r12, r18'),
        ('sbc','r13, r1'),('sbc','r14, r1'),('sbc','r15, r1')]
    u = node(RESUME)
    for p in range(RESUME+2,LONG+2,2):
        u, = h[u]
        assert u[0] == p and u in mask

    # The slow warmup branch returns the literal 100000 to the caller.
    # Other invocations of retireFront retain the 281-clock bound.
    warm, = (u for u in sites if u[0] == WARM and 0x31468 in u[1])
    entry = node(0x31468)
    assert nx.has_path(h,warm,entry)
    assert not nx.has_path(nx.restricted_view(h,[entry],[]),warm,node(0xe6a2))
    seq = [*range(0x31468,0x31472,2),0x313ee,0x313f0,0x313f2,0xe8d0,
           *range(0xe8e4,0xe8f6,2)]
    u = entry
    for pc in seq[1:]:
        u, = h[u]
        assert u[0] == pc and u in mask
    assert [op(p) for p in seq[:4]] == [('ldi',f'r{i+22}, 0x{v:02x}')
        for i,v in enumerate((100000).to_bytes(4,'little'))]
    assert [ins[p][1] for p in seq[4:9]] == ['rjmp','pop','pop','ret','rjmp']
    assert [op(p) for p in seq[5:7]+seq[9:11]] == [
        ('pop','r29'),('pop','r28'),('movw','r12, r22'),('movw','r14, r24')]
    assert 100000 > 65535
    assert slots['after_warmup'][WARM][1] == {0:OTHER[WARM]}
    # solo_tx_dms_tail already checked the WAIT literal, register
    # preservation through correctionDeadline and the other dispatch.
    assert slots['dispatch'][WAIT][1] == {0:OTHER[WAIT]}

    # Pressure from a nonzero correction can only make the pre-clamp
    # request smaller. The old register and TOP checks are replayed by
    # solo_tx_slots, solo_tx_retry and solo_tx_spacing.
    assert [op(p) for p in range(0xe82e,0xe836,2)] == [
        ('cpc' if i else 'cp',f'r{i+22}, r{i+8}') for i in range(4)]
    assert ins[0xe836][1] == 'brcc' and irq['target'](ins[0xe836][2]) == 0xe83a
    assert op(0xe838) == ('movw','r18, r22')
    assert all(irq['target'](ins[p][2]) == 0xe92e and ins[p][1] == 'rjmp'
               for p in (0xe870,0xed26,0xed2e))

    # From the last TCNT1 sample, no interruptible edge through RETI.
    # Both flag tests, the remainder branch and every store are retained.
    sampled,last = node(0xe83c),node(0xe6a2)
    span = nx.descendants(h,sampled) | {sampled}
    assert span <= mask and nx.is_directed_acyclic_graph(h.subgraph(span))
    assert {u for u in span if not h[u]} == {last} and ins[last[0]][1] == 'reti'
    tail = {}
    for path in nx.all_simple_paths(h.subgraph(span),sampled,last):
        pcs = [u[0] for u in path]
        assert all(p in pcs for p in (0xe850,0xe854,0xe858,0xe862,0xe92e,0xe932,0xe936,0xe93a))
        mark,flag = 0xe85e in pcs,0xe866 in pcs
        if mark and not flag:
            continue
        assert sum(p in pcs for p in (0xe866,0xed1e,0xed28)) == 1
        kind = 'marked' if mark else 'late' if flag else 'zero' if 0xed28 in pcs else 'positive'
        t = 5+sum(edge_cycles(ins,irq['cost'],irq['target'],u,v) for u,v in zip(path,path[1:]))
        tail[kind] = max(tail.get(kind,0),t)
    assert tail == {'zero':113,'positive':113,'late':106,'marked':108}
    # A zero correction deadline must return through the all-zero exit.
    # Of the other two predecessors, the first returns a signed value
    # greater than the zero-extended TCNT1, the second TCNT1 plus one.
    def back(pc,predecessors):
        assert {v[0] for u in h if u[0] == pc for v in h.pred[u]} == set(predecessors)
    back(0x30f96,(0x30f94,0x3108e,0x3109c))
    back(0x3108e,(0x3108c,))
    back(0x31090,(0x31076,0x3108c))
    assert [op(p) for p in (0x31008,0x3100c,0x31024,0x31026)] == [
        ('lds','r12, 0x0084'),('lds','r13, 0x0085'),('mov','r15, r1'),('mov','r14, r1')]
    assert [op(p) for p in range(0x31084,0x3108c,2)] == [
        ('cpc' if i else 'cp',f'r{i+12}, r{i+22}') for i in range(4)]
    assert ins[0x3108c][1] == 'brge' and irq['target'](ins[0x3108c][2]) == 0x31090
    assert [op(p) for p in range(0x31090,0x3109c,2)] == [
        ('movw','r24, r14'),('movw','r22, r12'),
        *(('sbci' if i else 'subi',f'r{i+22}, 0xff') for i in range(4))]
    # Check that level() preserves the saved phase. No other instruction
    # writes r12..15 until one of the two comparison exits.
    assert [op(p) for p in range(0x283e6,0x283ee,2)] == [('push',f'r{i}') for i in range(12,16)]
    assert [op(p) for p in range(0x28442,0x2844a,2)] == [('pop',f'r{i}') for i in range(15,11,-1)]
    for p in range(0x31028,0x3109e,2):
        if p in ins and ins[p][1] not in ('cp','cpc'):
            assert op(p)[1].split(',')[0] not in {'r12','r13','r14','r15'}
    assert ins[0x31060][1] == 'call' and irq['target'](ins[0x31060][2]) == 0x283e6
    assert {p for p in range(0x31028,0x3109e,2) if p in ins and ins[p][1] == 'call'} == {0x31060}
    exits = [u for u in h if u[0] in (0x3108e,0x3109c)]
    assert {u[0] for u in exits} == {0x3108e,0x3109c}
    through = nx.restricted_view(h,exits,[])
    assert not any(nx.has_path(through,u,last) for u in through if u[0] == 0x31014)
    for pc in (0x3108e,0x3109c):
        for finish in (u for u in h if u[0] == pc):
            path = nx.ancestors(h,finish)
            for address in (0x31008,0x3100c,0x31024,0x31026,0x31060,
                            *range(0x283e6,0x283ee,2),*range(0x28442,0x2844a,2)):
                cut = [u for u in path if u[0] == address]
                assert cut and not nx.has_path(nx.restricted_view(h,cut,[]),start,finish)

    # Reprice each return without correction. Dispatch remains separate
    # at WAIT. Respect the forced null pointer at WAIT and WARM.
    def price(origins,choices,end):
        @cache
        def walk(u):
            if u[0] == end:
                return 0
            values = []
            for v in h[u]:
                if v not in mask or choices.get(u[0],v[0]) != v[0]:
                    continue
                t = walk(v)
                if t is not None:
                    values.append(edge_cycles(ins,irq['cost'],irq['target'],u,v)+t)
            return max(values,default=None)
        return max(t for u in origins if (t:=walk(u)) is not None)
    no_correction = {}
    for pc in OLD:
        choices = {0x31014:-1,0xe82c:0xe83a,0xe858:0xe85a}
        if pc in (WAIT,WARM):
            choices[0x30f26] = 0x30f4a
        if pc == WAIT:
            choices.update({0xebf0:-1,0xe816:0xe822})
        origins = [warm] if pc == WARM else [u for u in sites if u[0] == pc]
        no_correction[pc] = price(origins,choices,0xe6a2)+5
    assert no_correction == {WAIT:492,WARM:409,RESUME:364,LONG:358}

    # The other WAIT case dispatches an actual queue command. Up to the
    # first selection only the two literal short returns reach 0xe8f4.
    dispatch = {0x313d8:0x313dc,0x313e0:0x313e2,0xecd6:0xecd8}
    first = node(WAIT)
    sub = nx.subgraph_view(h,filter_node=lambda u:u in mask or u==first,
        filter_edge=lambda u,v:dispatch.get(u[0],v[0])==v[0] and u[0]!=0xe8f4)
    sub = nx.DiGraph(sub.subgraph(nx.descendants(sub,first) | {first}))
    assert {u[0] for u in sub if not sub[u]} == {0x31454,0xe8f4}
    assert all(v not in mask for u in sub if u[0]==0x31454 for v in h[u])
    u, = (u for u in sub if u[0] == 0xe8f4)
    for pc in reversed(seq[5:-1]):
        u, = sub.pred[u]
        assert u[0] == pc
    assert {v[0] for v in sub.pred[u]} == {0x31436,0x313ec}
    durations = {}
    for literal,entry,forbid in ((1000,0x313e6,0x3142e),(2000,0x3142e,0x313e6)):
        for pc in range(entry+2,entry+8,2):
            assert {v[0] for u in sub if u[0] == pc for v in sub.pred[u]} == {pc-2}
        assert [op(p) for p in range(entry,entry+8,2)] == [
            ('ldi',f'r{i+22}, 0x{v:02x}') for i,v in enumerate(literal.to_bytes(4,'little'))]
        durations[literal] = price([first],dispatch | {0xe8f4:0xe8f8,forbid:-1},0xe8fa)
    assert durations == {1000:416,2000:258}
    assert {v[0] for u in sub if u[0] == 0x31436 for v in sub.pred[u]} == {0x31434}
    assert ins[0x31436][1] == 'rjmp'
    total = set()
    for u in h:
        if u[0] != 0xe8fa:
            continue
        assert nx.descendants(h,u) | {u} <= mask
        for path in nx.all_simple_paths(h,u,last):
            pcs = [v[0] for v in path]
            mark,flag = 0xe91c in pcs,0xe924 in pcs
            if mark and not flag:
                continue
            t = 5+sum(edge_cycles(ins,irq['cost'],irq['target'],a,b) for a,b in zip(path,path[1:]))
            total.add((mark,flag,t))
    assert total == {(False,False,92),(False,True,104),(True,True,106)}
    print('TIMER_COMPARE_BRANCH',no_correction,durations,sorted(total),flush=True)


    print('TIMER_COMPARE_TAIL',tail,flush=True)
    return tail,no_correction


def qualify(tail,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if name != 'recent' or first != 1:
        return
    tail,no_correction = tail
    threshold = 1403-(84-tx)
    allow = partial(dms.pref.allowed,tx=tx,earliest=threshold)
    assert gap == 13 and threshold < 1532
    assert all(costs[p] == {0:t} for p,t in OLD.items())
    assert pending == (204,205,206,224,225,226,227)
    assert chain.COMMON.bit_count() == 10196

    def check(pairs,limits,kind=None):
        out = {}
        for cleared,entry in ((True,(short,{})),(False,fresh)):
            group = {k:b for k,b in pairs.items() if (k[0] in dms.NULL)==cleared and k[0] in limits}
            if kind == 'positive':
                entry = (pending,{})
            miss = chain.check(group,rows,prices,table | adjusted if cleared else table,
                *entry,limits,gap,pending,allowed=allow,prefixes=inside,
                first_zero_gap=gap if kind == 'zero' else None)
            out.update({k:b & group[k] for k,b in miss.items() if b & group[k]})
        return out

    pairs = check(remaining,costs)
    def counts(group):
        return tuple(sum(pc==p for pc,q in group) for p in OLD)
    assert counts(pairs) == (12,8,4,2) and len(pairs) == 26
    other = {p:{0:t} for p,t in OTHER.items()}
    secondary = check(pairs,other)
    assert counts(secondary) == (6,0,0,0)

    no_deadline = check(pairs,{p:{0:t} for p,t in no_correction.items()})
    assert counts(no_deadline) == (2,0,0,0)
    assert not check(pairs,{WAIT:{0:258+106}})
    quick_zero = check(pairs,{WAIT:{0:416+92}},'zero')
    assert counts(quick_zero) == (2,0,0,0)
    assert 160-92 == 68 and 1000-219-92 == 689
    # With a preserved remainder the warmup path cannot enter at zero.
    # Deliberately keep the weaker 13-clock condition for zero remainder,
    # including the different short-tail formula outside the long branch.
    zero = check(pairs,costs | {WARM:other[WARM]},'zero')
    positive = check(pairs,costs,'positive')
    assert counts(zero) == (8,0,2,2) and positive == pairs

    # Replay the pair-specific RX induction. The time from RETI through
    # the last RX selection is independent of TX and the old tail. The
    # shorter dispatch may use the same gap because selections and the
    # first guaranteed RX gap can only occur earlier.
    bounds = window.verify(name,tx,first,remaining,table,adjusted,short,fresh,rows,
                           prices,costs,inside,gap,pending)
    assert bounds.keys() == pairs.keys()
    need = {p:max(h-tx-OLD[p] for (pc,q),h in bounds.items() if pc==p) for p in OLD}
    assert need == {WAIT:689,WARM:689,RESUME:605,LONG:605}
    # With both tests clear, TCNT+128 without wrap and no unobserved
    # earlier match, the programmed TOP protects at least 128-113 clocks.
    margin = {p:g+max(tail['zero'],tail['positive']) for p,g in need.items()}
    assert margin == {WAIT:802,WARM:802,RESUME:718,LONG:718}
    assert 128-tail['zero'] == 15
    for pc,top,largest in ((WAIT,3000,2198),(LONG,3000,2282),(WARM,32768,31966)):
        assert top-largest-tail['zero'] == need[pc]
        assert top-largest-1-tail['zero'] < need[pc]
    print('TIMER_COMPARE',tx,threshold,counts(pairs),counts(zero),counts(positive),
          counts(secondary),{hex(p):g for p,g in need.items()},counts(no_deadline),counts(quick_zero),
          'releaseProof=False',flush=True)
    return True


def run(root,observer,archive):
    original = dms.moving.timer
    tails,checked = [],[]
    def timer(*args):
        data = original(*args)
        tails.append(audit(*args,data[0]))
        return data
    def check(*args):
        tail, = tails
        if qualify(tail,*args):
            checked.append(args[1])
    with patch.object(dms.moving,'timer',timer):
        state.run(root,observer,archive,follow=check)
    assert checked == [84,74]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
