"""Link the first COMPA assumptions of solo_tx_dispatch to active timers.
Same three arguments as solo_tx_dispatch, assertions required.
"""
from pathlib import Path
import sys
from unittest.mock import patch
import networkx as nx
import solo_tx_dispatch as dispatch
import solo_tx_dms_arm as previous


def clocks(g,start,ins,irq,*rest):
    previous.verify(g,start,ins,irq,*rest)
    pulse,direction = previous.arm.clocks(ins,irq)
    # The twelfth PC is the CALL entering retireFront from a queue release.
    # Include the writes to TIFR0 and OCR0A before the enable, as in the
    # eleven-source check. The resumed instruction cannot itself select.
    pcs = set(previous.limit.LIMITS) | {0x2ca4e}
    gates = previous.rearm.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    targets = {u for u in h if u[0] in (0x2ee10,0x2ee6a,0x2ee6e,0x2ee72)}
    assert len(targets)==52 and targets <= blocked
    origins = {u for u in h if u[0] in pcs and u[-1] and
               any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    assert {u[0] for u in origins}==pcs
    dist = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),targets,
                                               weight=lambda v,u,data:int(v not in blocked))
    assert dist[start]==34 and all(dist.get(u,8)>7 for u in origins)
    assert ins[0x2ca4e][1]=='call' and irq['target'](ins[0x2ca4e][2])==0x28454
    print('DISPATCH_ARM',len(pcs),min(dist[u] for u in origins if u in dist),flush=True)

    # At TX assume a free TOV3 and no earlier wrap still in flight.
    # The first Timer3 edge may already be one CPU clock away.
    latest = 2560+874
    assert (65536-65521-1)*256+1 > latest >= (65536-65522-1)*256+1
    common = dispatch.tail.chain.COMMON
    for name,bound,limits in [('quiet',1424,[(897,1153),(907,1163)]),
                              ('settled',1369,[(952,1208),(962,1218)])]:
        for index,tx in enumerate((84,74)):
            need = bound-(84-tx)
            assert (pulse-need,direction-need)==limits[index]
            d,r = divmod(need,64)
            assert (d,r)==((22,16-10*index) if name=='quiet' else (21,25-10*index))
            count = 0
            for i in range(16384):
                if not common & (1<<i):
                    continue
                counter = 255-i//64
                for delta in (d-1,d,d+1):
                    ocr = (counter+delta)%256
                    flag = 64*((ocr-counter)%256)+1+i%64
                    assert (flag>=need)==(delta>d or (delta==d and 1+i%64>=r))
                    count += int(delta==d and flag>=need)
            print('DISPATCH_PHASE',name,tx,need,d,r,count,flush=True)
    return pcs


def run(root,observer,archive):
    original = dispatch.dms.moving.timer
    previous_test = dispatch.qualify
    origins,fees = [],[]
    def timer(*args):
        origins.append(clocks(*args))
        return original(*args)
    def verify(heat,slots,tx,remaining,*args):
        pcs, = origins
        assert {k[0] for k in remaining}==pcs
        fees.append(tx)
        previous_test(heat,slots,tx,remaining,*args)
    with patch.object(dispatch.dms.moving,'timer',timer),patch.object(dispatch,'qualify',verify):
        dispatch.run(root,observer,archive)
    assert fees==[84,74]
    print('DISPATCH_ARM_DONE releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
