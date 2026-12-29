"""X44 #2995, priority after a long correctionDeadline calculation.

Run linked on the checked solo_tx_phase graph. Use Proof only after
joint.timer and joint.timer_phase including their hardware checks.
"""
from functools import cache, partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_dms_tail as pointer
import solo_tx_slots as slots
import solo_tx_timer_compare as compare
from joint import timer_phase

WARM,RESUME,LONG = 0x28454,0xe7f6,0xe802
PREVIOUS = {0x31464:(WARM,5),0xe7f4:(RESUME,1),0xe8f6:(LONG,2)}
BASE = {WARM:550,RESUME:505,LONG:499}
CASES = {p:(0,t) for p,t in BASE.items()} | {
    p:(1,BASE[q]+d) for p,(q,d) in PREVIOUS.items()}


def possible(distance):
    """Include a possible natural wrap between the two TCNT1 samples."""
    assert 0<distance<=255
    # When the timer wraps, the first reading was at least 65536-d.
    # The return at 31090 is 32 bits. No pre-clamp request exceeds
    # 0xfeff because e816 splits 0xff00 and above at 0x8000.
    assert 65536-distance+1>0xfeff
    # An unsplit request then stores zero remainder. A split request
    # sets TOP >=32768. It cannot admit T1 within this prefix.
    assert 32768-distance-113-4>25000
    # Without a wrap (a reset by compare would set OCF1A), the deadline
    # is no later than the final sample + 1. Its maximum with the final
    # sample + 128 reaches the latter exactly.
    assert 128-113+4==19


def linked(g,start,ins,irq,*args):
    if not __debug__:
        raise RuntimeError('Assertions required')
    from pwm_sample_state import edge_cycles
    op = partial(compare.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    table = slots.bounds(g,start,ins,irq,unrestricted=True)
    pointer.bounds(g,start,ins,irq,table)
    compare.audit(g,start,ins,irq,table)
    assert [op(p) for p in (0xe818,0xe81a,0xe81c,0xe81e,0xe820)]==[
        ('mov','r8, r1'),('ldi','r18, 0x80'),('mov','r9, r18'),
        ('mov','r10, r1'),('mov','r11, r1')]
    gates = compare.dms.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    for pc,(q,n) in PREVIOUS.items():
        sources = [u for u in sites if u[0]==pc]
        assert sources
        for u in sources:
            v, = h[u]
            assert v in sites and v[0]==q and v not in blocked and cost(u,v)==n

    def price(origins,fixed,end=None):
        @cache
        def walk(u):
            if u[0]==end:
                return 0
            if not h[u]:
                assert ins[u[0]][1]=='reti'
                return 5 if end is None else None
            return max((cost(u,v)+t for v in h[u] if v in blocked and
                        fixed.get(u[0],v[0])==v[0] and (t:=walk(v)) is not None),
                       default=None)
        return max(t for u in origins if (t:=walk(u)) is not None)

    first = {u for u in h if u[0]==0x31008}
    distance = price(first,{},end=0xe83c)
    assert distance==201
    possible(distance+4)
    for pc,t in BASE.items():
        rule = {0x30f26:0x30f4a} if pc==WARM else {}
        origins = {u for u in sites if u[0]==pc and (pc!=WARM or 0x31468 in u[1])}
        assert origins
        # If any lower-priority service wins after RETI, the second
        # sticky flag test must have been clear. Both tests then agree.
        clear = rule | {0xe858:0xe85a,0xe862:0xe864}
        assert price(origins,clear)==t
        assert price(origins,clear | {0x31090:-1})==t-7
    assert table['after_warmup'][WARM][1]=={0:281}
    print('T1_WARM',distance,BASE,'releaseProof=False',flush=True)


class Proof(timer_phase.Proof):
    def timelines(self,case,key,split):
        pc,p = key
        j,old = CASES.get(pc,(-1,-1))
        # No credit on the projected planar tails or any replacement.
        original = j>=0 and case[10][pc]=={j:old}
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            i,t = when
            if original and j+2<=i<7 and times[i]-t==202:
                # The first new invocation uses the positive remainder
                # tariff. Two other services have already won after RETI.
                # The first one lasts longer than 19. Even the longest
                # full prefix must be over before the wrap alternative.
                assert t+case[1]+a+o+max(prices)+4*82 < 25000
                times = times[:j]+tuple(x-7 for x in times[j:])
                when = i,t-7
            yield prices,times,when,slots,a,o


if __name__=='__main__':
    import solo_tx_phase
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('timer_warm.py SOURCE_1b16d032 2995.zip')
    solo_tx_phase.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=linked)
