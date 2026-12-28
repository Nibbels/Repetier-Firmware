"""X44 #2995, consistent old Timer1 states through the final compare.

Same three inputs and assumptions as solo_tx_fg_wrap.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_tx_fg_wrap as terminal
import solo_tx_retry as retry

chain, dms = terminal.chain, terminal.dms
STEP, FIRST = retry.STEP, retry.FIRST


def bounds(g,start,ins,irq,slots):
    from pwm_sample_state import edge_cycles

    view = nx.subgraph_view(g,filter_edge=lambda u,v: dms.axes.adc.MOVING.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    mask = irq['admission_blocked_states'](g,ins)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1] != 'sei' for v in h.pred[u])}
    op = partial(dms.axes.op,ins)
    node = partial(dms.retire.node,h)

    def verify(pc,expected,next_pcs):
        states = {u for u in h if u[0] == pc}
        assert states and states <= mask and op(pc) == expected
        assert all({v[0] for v in h[u]} == set(next_pcs) for u in states)

    # Reading TIFR1 does not clear OCF1A. No vector entry or W1C
    # between these two tests. A new match between them stays possible.
    verify(0xe858,('sbis','0x16, 1'),(0xe85a,0xe85c))
    verify(0xe85c,('ldi','r18, 0x01'),(0xe85e,))
    verify(0xe85e,('sts','0x020c, r18'),(0xe862,))
    verify(0xe862,('sbis','0x16, 1'),(0xe864,0xe866))
    sticky = ({0xe858:0xe85a},{0xe862:0xe866})

    # As in solo_tx_dms_tail, isolate the 3000-clock wait and the
    # warmup invocation of retireFront. Other dispatches stay covered.
    idle = nx.subgraph_view(h,filter_node=lambda u: u[0] != 0xebf0)
    wait = node(0xec26)
    warm, = (u for u in sites if u[0] == 0x28454 and 0x31468 in u[1])
    null = {0x30f26:0x30f4a}
    waiting = null | {0xe816:0xe822}
    assert slots['dispatch'][0xec26][1] == {0:522}
    assert slots['after_warmup'][0x28454][1] == {0:281}

    # The locked wait and deadline read the same motor wake bit.
    verify(0xec38,('lds','r24, 0x0673'),(0xec3c,))
    verify(0xec3c,('sbrc','r24, 2'),(0xec3e,0xec40))
    verify(0x30fc0,('lds','r24, 0x0673'),(0x30fc4,))
    verify(0x30fc4,('sbrs','r24, 2'),(0x30fc6,0x30fc8))
    for pc,load in ((0xec3c,0xec38),(0x30fc4,0x30fc0)):
        assert {v[0] for u in h if u[0] == pc for v in h.pred[u]} == {load}

    def stable(begin,end,addresses):
        span = nx.descendants(idle,wait)
        finishes = {u for u in span if u[0] == end}
        assert finishes
        for finish in finishes:
            between = (nx.ancestors(idle,finish) & span) | {finish}
            origins = {u for u in between if u[0] == begin}
            assert origins and not nx.has_path(nx.restricted_view(idle,origins,[]),wait,finish)
            assert between <= mask
            for u in between:
                code,arg = op(u[0])
                assert code not in ('st','std','xch','lac','las','lat')
                if code == 'sts':
                    assert int(arg.split(',')[0],16) not in addresses
    stable(0xec38,0x30fc4,{0x673})
    awake = ({0xec3c:0xec3e},{0x30fc4:0x30fc6})

    def cost(graph,origins,j,choices):
        @cache
        def walk(u,k):
            if not h[u]:
                assert ins[u[0]][1] == 'reti'
                return None if k else 5
            values = []
            for v in graph[u]:
                n = k-int(v not in mask)
                if choices.get(u[0],v[0]) != v[0] or n < 0:
                    continue
                tail = walk(v,n)
                if tail is not None:
                    values.append(edge_cycles(ins,irq['cost'],irq['target'],u,v)+tail)
            return max(values,default=None)
        return max((t for u in origins if (t:=walk(u,j)) is not None),default=0)

    assert cost(idle,[wait],0,waiting) == 635 and cost(h,[warm],0,null) == 552
    a = max(522,*(cost(idle,[wait],0,waiting | s | w) for s in sticky for w in awake))
    b = max(281,*(cost(h,[warm],0,null | s) for s in sticky))
    result = {0xec24:{1:a+1},0xec26:{0:a},0x31464:{1:b+5},0x28454:{0:b}}
    for pc,j,price in ((0xe7f4,1,508),(0xe7f6,0,507),(0xe802,0,501),
                       (0xe8f4,1,109),(0xe8f4,2,504),(0xe8f6,1,503)):
        group = [u for u in sites if u[0] == pc]
        assert cost(h,group,j,{}) == price
        result.setdefault(pc,{})[j] = max(cost(h,group,j,s) for s in sticky)

    # The retry proof checks every pre-STEP opening and all three exits.
    assert not slots['no_retry'][FIRST][1] and not slots['no_retry'][STEP][1]
    cases,_ = retry.bounds(g,start,ins,irq)
    assert cases['sticky'] == (386,386,381)
    t = max(cases['sticky'])
    result.update({STEP:{0:t},FIRST:{1:175+t,2:177+t}})
    assert result == {0xec24:{1:631},0xec26:{0:630},0x31464:{1:555},0x28454:{0:550},
                      0xe7f4:{1:506},0xe7f6:{0:505},0xe802:{0:499},
                      0xe8f4:{1:109,2:502},0xe8f6:{1:501},FIRST:{1:561,2:563},STEP:{0:386}}
    print('TIMER_STATE_CLOCKS',{hex(p):r for p,r in result.items()},flush=True)
    return result


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert all(c.keys()==costs[p].keys() and all(t<=costs[p][j] for j,t in c.items())
               for p,c in proof.items())
    current = costs | proof
    prefixes = inside | {FIRST:(175,177)}
    rest = {k:b for k,b in remaining.items() if k[0] not in proof}
    for cleared,entry in ((True,(short,{})),(False,fresh)):
        selected = {k:b for k,b in remaining.items() if k[0] in proof and (k[0] in dms.NULL)==cleared}
        outcomes = chain.check(selected,rows,prices,table | adjusted if cleared else table,
            *entry,current,gap,pending,allowed=partial(dms.pref.allowed,tx=tx,earliest=first),
            prefixes=prefixes)
        rest.update({k:b & selected[k] for k,b in outcomes.items() if b & selected[k]})
    # Earlier foreground restrictions sometimes cover additional phases.
    # A missing bit must survive both calculations for the same pair.
    assert all(b and not b & ~remaining[k] for k,b in rest.items())
    expected = {('broad',84):(576,47,36), ('broad',74):(537,44,31),
                ('recent',84):(451,19,11), ('recent',74):(418,16,10)}
    assert len(rest) == expected[name,tx][(1,1450,2531).index(first)]
    if (name,tx,first) == ('broad',84,1):
        assert chain.counts(rest) == (576,74,397,58)
        assert sum(b.bit_count() for b in rest.values()) == 4137612
    print('TIMER_STATE',name,tx,first,chain.counts(remaining),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,current,prefixes,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t = dms.moving.timer
    proofs = []
    def timer(*args):
        data = old_t(*args)
        proofs.append(bounds(*args,data[0]))
        return data
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',timer):
        terminal.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
