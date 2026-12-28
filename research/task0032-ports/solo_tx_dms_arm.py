"""X44 #2995, sufficient pre-TX Timer0 state for the DMS COMPA limits.

Run after solo_tx_dms_limit. Same two inputs as solo_tx_final_arm.
"""
from pathlib import Path
import sys

import networkx as nx

import solo_tx_dms_limit as limit
import solo_tx_final_arm as arm
import solo_tx_rearm as rearm


def verify(g,start,ins,irq,*args):
    pulse,direction = arm.clocks(ins,irq)
    sites,offsets = rearm.corridor(g,start,ins,irq)
    assert limit.LIMITS.keys() <= sites and not limit.LIMITS.keys() & offsets.keys()
    def writes_target(p):
        op,params = arm.idle.operation(ins,p)
        return (op,params.split(',')[0]) in {('out','0x27'),('sts','0x0047')}
    assert {p for p in ins if writes_target(p)} == {0xd996,0x2ee6a}
    # Count the actual OCR/TIFR writes in startTimer too, before OCIE.
    view = nx.subgraph_view(g,filter_edge=lambda u,v: rearm.adc.MOVING.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    blocked = irq['admission_blocked_states'](g,ins)
    targets = {u for u in h if u[0] in (0x2ee10,0x2ee6a,0x2ee6e,0x2ee72)}
    assert len(targets) == 52 and all(not u[-1] for u in targets)
    dist = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),targets,
                                               weight=lambda v,u,data:int(v not in blocked))
    sources = {u for u in h if u[0] in limit.LIMITS and u[-1] and
               any(ins[v[0]][1] != 'sei' for v in h.pred[u])}
    assert {u[0] for u in sources} == limit.LIMITS.keys()
    assert dist[start] == 34 and min(dist[u] for u in sources if u in dist) == 30
    # A before the NOP, then TX before CLI. Charge the intervening
    # instruction after RETI. This is a local prefix, not a reach proof.
    tx, = (u for u in sources if u[0] == 0xe7f6)
    nop, = h.pred[tx]
    assert nop[0] == 0xe7f4 and arm.idle.operation(ins,nop[0]) == ('nop','')
    assert nop not in blocked and tx not in blocked and irq['cost']('nop') == 1
    assert arm.idle.operation(ins,tx[0]) == ('cli','')

    phases = limit.dms.chain.COMMON
    assert phases.bit_count() == 10196
    # Bit i has the next overflow in i+1 clocks. Timer0 in normal
    # mode sets OCF0A on the tick *after* equality, even across wrap.
    def first(i,ocr):
        counter = 255-i//64
        return 64*((ocr-counter) % 256)+1+i%64

    for j in (0,1):
        need = max(r[j] or 1 for r in limit.LIMITS.values())
        assert need == (1339,1329)[j]
        assert (pulse-need,direction-need) == ((982,1238),(992,1248))[j]
        edge = need-20*64
        assert edge == (59,49)[j]
        good,early = 0,[]
        for i in range(16384):
            if not phases & (1 << i):
                continue
            counter = 255-i//64
            assert first(i,(counter+21)%256) >= need
            assert (first(i,(counter+20)%256) >= need) == (1+i%64 >= edge)
            assert first(i,(counter+19)%256) < need
            good += 1+i%64 >= edge
            # At the pulse's IN there were 48 clocks to RETI plus one
            # NOP to TX. At most one timer tick intervenes.
            previous = (counter-(49+i%64)//64) % 256
            early.append(first(i,(previous+37)%256))
        assert min(early) == pulse-1 and max(early) == pulse+62
        assert good == (974,2564)[j]
        print('DMS_ARM', (84,74)[j], need, pulse-need, direction-need, edge, good,
              (min(early),max(early)), 'releaseProof=False',flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    rearm.phase.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=verify)
