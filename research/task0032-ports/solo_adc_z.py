"""X44 #2995, running queue including nominal Z. After solo_adc_wrap.py.
Run with the same three arguments as solo_adc_phase_free.py.
"""
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_adc_grid as adc
import solo_adc_phase_free as phase

RETRY = {0x2d27c, 0x2dc8c}
TEST = 0x30fbe


def nested(ins,irq):
    """Cover both skip edges and every reachable callee of all six vectors."""
    from pwm_sample_state import SKIP
    check = [v*4 for v in (21,22,23,25,26,32)]
    seen=set()
    assert all(ins[p][1]=='jmp' for p in check)
    while check:
        pc=check.pop()
        if pc in seen:
            continue
        seen.add(pc)
        w,op,arg=ins[pc]
        nxt=pc+w
        if op in ('ret','reti'):
            continue
        if op in ('call','rcall','jmp','rjmp') or op.startswith('br'):
            check.append(irq['target'](arg))
            if op in ('jmp','rjmp'):
                continue
        if op in SKIP:
            check.append(nxt+ins[nxt][0])
        assert op not in ('icall','eicall','ijmp','eijmp','xch','lac','las','lat')
        if op == 'sts':
            assert not arg.lower().startswith(('0x168b,','0x168c,'))
        check.append(nxt)
    # As in the original proof, assume valid objects, indices and stack.
    # Fixed extrusion/heat, local snapshot, ADC channels and the RX ring.
    stores = {p for p in seen if ins[p][1] in ('st','std')}
    assert stores == {0xda46,0xda48,0xdb60,0xdb62,0xde62,0xde64,0xde80,0xde82,
                      0xe066,0xe078,0xe0d2,0xe0d4,0xe0e8,0xe0ea,0xe0ec,0xe0ee,
                      0xe0f8,0xe31e,0xe320,0xe332,0x29fca}
    assert len(seen)==1218
    print('ADC_Z_NESTED',len(seen),len(stores),flush=True)


def check_slot(h, first, ins, irq, retry):
    """Check that the tested non-null slot still has bit 6 on both retries."""
    def states(pc):
        return {u for u in h if u[0] == pc}

    def successors(pc):
        return {v[0] for u in states(pc) for v in h[u]}

    def op(pc, name, args):
        assert phase.operation(ins,pc) == (name,args), hex(pc)

    # Pin both retry entries to their corresponding branches.
    assert successors(0x2d278) == {0x2d27a,0x2d27c}
    assert successors(0x2dc8a) == {0x2dc8e,0x2dc8c}
    assert {u[0] for u in retry} == RETRY and len(retry)==2
    assert {v[0] for u in retry for v in h.pred[u]} == {0x2d278,0x2dc8a}

    # Starting at the first gate, every retry crosses these instructions.
    load, = states(0x313ce)
    z, = states(0x2d24c)
    prefix = set.union(*(nx.ancestors(h,u) for u in retry))
    for pc in (0x313ce,0x313da,0x3150a,0x2d210,0x2d246,0x2d24c):
        node, = states(pc)
        assert node in prefix
        assert not retry.intersection(nx.descendants(nx.restricted_view(h,[node],[]),first))
    op(0x313ce,'lds','r28, 0x168b')
    op(0x313d2,'lds','r29, 0x168c')
    op(0x313d6,'sbiw','r28, 0x00')
    assert ins[0x313d8][1]=='breq' and irq['target'](ins[0x313d8][2])==0x313dc
    assert {u[0] for v in states(0x313da) for u in h.pred[v]} == {0x313d8}
    op(0x3150a,'movw','r24, r28')
    op(0x2d210,'movw','r28, r24')
    op(0x2d246,'ldd','r18, y+3')
    op(0x2d248,'sbrs','r18, 6')
    assert {u[0] for u in h.pred[z]} == {0x2d248}

    # No mutation of Y before copying it, no mutation of the copy before
    # performMove takes it back. A nested service must preserve the slot.
    head = (nx.descendants(h,load) | {load}) & nx.ancestors(h,z)
    assert len(head)==58
    assert {u[0] for u in head if u[-1]} == {0x2d214,0x2d216}
    for pc in {u[0] for u in head}:
        name,args = phase.operation(ins,pc)
        assert name in {'lds','sbiw','breq','rjmp','ldd','cp','cpc','brge','andi',
                        'brne','cpi','movw','pop','jmp','push','sei','nop','cli','sbrs'}
        if name in {'lds','ldd','sbiw','andi','movw','pop'}:
            if args.split(',')[0] in ('r28','r29'):
                assert pc in {0x313ce,0x313d2,0x313d6,0x3150c,0x3150e,0x2d210}
            if pc>0x3150a or pc<0x2d210:
                assert args.split(',')[0] not in ('r24','r25')

    # The deadline test cannot precede a retry. On the way from the Z
    # edge via a retry to that test, IRQs remain closed and SRAM is intact.
    assert not prefix.intersection(states(TEST))
    tail = set.union(*(nx.descendants(h,u) for u in retry))
    test, = tail.intersection(states(TEST))
    span = ((nx.descendants(h,z) & prefix) | retry | (tail & nx.ancestors(h,test)) | {test,z})
    assert nx.is_directed_acyclic_graph(h.subgraph(span))
    assert all(not u[-1] for u in span)
    assert not {ins[u[0]][1] for u in span} & {'st','std','sts','out','sbi','cbi','xch','lac','las','lat'}
    assert {u[0] for u in span if ins[u[0]][1]=='call'} == {0xe804,0x30fb8}
    for pc in (0x30fb0,0x30fb4,0x30fb8,0x30f0a,0x30f44,0x30fbc):
        via = nx.restricted_view(h,[u for u in span if u[0]==pc],[])
        assert all(not nx.has_path(via,u,test) for u in retry)
    assert successors(0x30fb8) == {0x30f0a}
    op(0x30fb0,'lds','r24, 0x168b')
    op(0x30fb4,'lds','r25, 0x168c')
    op(0x30fbc,'and','r24, r24')
    assert ins[TEST][1]=='breq' and irq['target'](ins[TEST][2])==0x30f90
    assert {v[0] for v in h[test]} == {0x30f90,0x30fc0}

    # cmpBetweenSlotsAllowed: r25 is zero on every early exit except
    # the null pointer branch. Otherwise return bit 6 XOR 1 in r24.
    pc=0x30f0a
    for line in (
        'movw r30, r24','lds r24, 0x0aa2','cpse r24, r1','rjmp 0x30f46',
        'lds r25, 0x0486','cpse r25, r1','rjmp 0x30f46',
        'lds r24, 0x0856','cpse r24, r1','rjmp 0x30f42',
        'sbiw r30, 0x00','breq 0x30f4a','lds r24, 0x0a6a','cpse r24, r1','rjmp 0x30f42',
        'ldd r24, z+3','mov r18, r24','andi r18, 0x30','breq 0x30f42',
        'bst r24, 6','eor r25, r25','bld r25, 0','ldi r24, 0x01','eor r25, r24',
        'mov r24, r25','ret','ldi r25, 0x00','rjmp 0x30f42','ldi r25, 0x01','rjmp 0x30f42'):
        name,_,args = line.partition(' ')
        if name in ('breq','rjmp'):
            assert ins[pc][1]==name and irq['target'](ins[pc][2])==int(args,16)
        else:
            op(pc,name,args)
        pc+=ins[pc][0]
    assert pc==0x30f4e
    return test


def through_retry(h,retry):
    before = set.union(*(nx.ancestors(h,u) for u in retry))
    after = set.union(*(nx.descendants(h,u) for u in retry))
    assert not (before & after or retry & (before | after))
    selected = h.subgraph(before | retry | after).copy()
    selected.remove_edges_from([(u,v) for u,v in selected.edges if u in before and v in after])
    assert not any(u[0]==adc.ARM for u in selected)
    return selected


def returns(h, blocked, ins, irq, entries, forced):
    """Only paths reaching RETI count. At most one extra opening."""
    from pwm_sample_state import edge_cycles
    assert {ins[u[0]][1] for u in h if not h[u]}=={'reti'}
    costs = {u:[(v,edge_cycles(ins,irq['cost'],irq['target'],u,v)) for v in h[u]] for u in h}
    reverse = list(reversed(list(nx.topological_sort(h.subgraph(blocked)))))
    last = dict.fromkeys(h,None)
    times=[]
    for k in range(2):
        now = {u:last[u] for u in h if u not in blocked}
        marked = {}
        def step(u,restriction=None):
            if not costs[u]:
                return 5
            values = []
            for v,c in costs[u]:
                if restriction and u[0]==restriction[0] and v[0]!=restriction[1]:
                    continue
                t = marked[v] if restriction and forced.get(v)==restriction else now[v]
                if t is not None:
                    values.append(t+c)
            return max(values,default=None)
        for u in reverse:
            if u in forced:
                marked[u] = step(u,forced[u])
            now[u] = marked[u] if u in entries else step(u)
        last = {u:now[u] if u in blocked else step(u) for u in h}
        times.append(max(t for t in last.values() if t is not None))
    return len(h),times


def verify(g, ins, irq, points):
    nested(ins,irq)
    first, = (u for u in g if u[0]==adc.OPEN)
    def live(choices):
        view = nx.subgraph_view(g,filter_edge=lambda u,v:choices.get(u[0],v[0])==v[0])
        return nx.DiGraph(view.subgraph(nx.descendants(view,first) | {first}))
    h = live(adc.MOVING)
    planar = live(adc.queue.PRINT)
    # The planar pulse proof extends unchanged. Only the Z branch gains
    # an outgoing edge and no OCIE0A clear can reach it. Its new states
    # cannot occur in the locked backwards slice of an E arm.
    extra = set(h)-set(planar)
    assert len(h)==30284 and len(extra)==45
    assert {u[0] for u in planar if set(h[u])!=set(planar[u])} == {0x2d248}
    z, = (u for u in h if u[0]==0x2d248)
    assert not any(u[0]==0x1ec6e for u in nx.ancestors(h,z))
    assert not any(ins[u[0]][1]=='sts' for u in extra)
    short = nx.restricted_view(h,[u for u in h if u[0] in {0x2d454,0x2d4f4,0x2eea4}],[])
    assert all(not nx.ancestors(short,u).intersection(extra) for u in short if u[0]==adc.ARM)
    print('ADC_Z_ARM',len(h),len(extra),flush=True)

    retry = {u for u in h if u[0] in RETRY}
    test = check_slot(h,first,ins,irq,retry)
    blocked = irq['admission_blocked_states'](g,ins)
    # Use the original all-motion proof for active bounds and absence
    # of an arm on *any* returning suffix. Refine only its RETI column.
    assert adc.finish(g,ins,irq,adc.MOVING)[2][0]==1140
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    entries, forced = adc.queue.edges.implications(g,ins,irq,reverse)
    adc.queue.extend(adc.MOVING,g,ins,irq,reverse,entries,forced)
    regular = h.copy()
    regular.remove_nodes_from(retry)
    regular = regular.subgraph(nx.descendants(regular,first) | {first})
    ordinary = returns(regular,blocked,ins,irq,entries,forced)
    assert ordinary==(30276,[676,681])

    # The retry subgraphs do not need any earlier forced-edge refinements.
    original = returns(through_retry(h,retry),blocked,ins,irq,set(),{})
    assert original==(1250,[621,877])
    print('ADC_Z_RETRY_RAW',original,flush=True)
    # Remove the impossible branch only for the histories through RETRY.
    other, = (v for v in h[test] if v[0]==0x30fc0)
    h.remove_edge(test,other)
    revised = returns(through_retry(h,retry),blocked,ins,irq,set(),{})
    assert revised==(1046,[393,649])
    print('ADC_Z_RETURN',ordinary,revised,flush=True)
    assert max(ordinary[1][1],revised[1][1]) == 681


def run(root,observer,archive):
    prior=phase.arms
    def check_timer(*args):
        prior(*args)
        verify(*args)
    with patch.object(phase,'arms',check_timer):
        phase.run(root,observer,archive)
    print('ADC_Z','releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
