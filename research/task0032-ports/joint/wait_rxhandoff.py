"""X44 #2995. Conditional TX silence at the first V2 byte, even with early Timer1."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwarm as w, wait_rxbusy as rx, wait_column as column

host,line = w.batch.host,w.batch.a
q,front = rx.poll.q,rx.front
HOLD,FIRST = 240000,10640
FRAME,TX,EMPTY = 640,74,61
RATE,FG = 163,703


def measure(g,op,cost):
    """Own cycles less RATE per guaranteed slot passed. Keep the final slot unpaid."""
    order = list(nx.topological_sort(g))
    slots = w.guaranteed(g,order,op)
    minimum = nx.shortest_path_length(g,w.START,w.END,weight=lambda u,v,d:int(v in slots))
    assert len(slots)==minimum==10 and w.END not in slots
    fresh,cut = {w.START:w.ADMIT},{w.START:w.ADMIT}
    for v in order[1:]:
        def step(u,dist,reset):
            x = dist[u]-RATE*int(u in slots)
            # A ready edge partway through u may miss even an open boundary at u.
            return (max(0,x) if reset else x)+cost(u,v)
        fresh[v] = max(step(u,fresh,False) for u in g.pred[v])
        cut[v] = max(step(u,cut,True) for u in g.pred[v])
    whole = fresh[w.END]+w.RETI
    assert whole<=0
    return dict(nodes=len(g),minimum=minimum,whole=whole,fresh=max(fresh.values()),
                cut=max(max(cut.values()),cut[w.END]+w.RETI))


def linked(root,archive):
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,_,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    w.anchors(ins)
    w.batch.anchors(ins)
    w.work.active.anchors(ins,irq)
    host.credit.anchors(ins)
    assert line.cut(g,c)==46
    img = column.tx.w.cold_boot.linked.Image(archive,column.tx.w.image.BOARD)
    column.vectors(img,ins,irq,edge_cycles)
    assert (column.FRAME,column.TX,column.SPAN)==(FRAME,TX,(608,FRAME-TX))
    build = w.fault.builds.inspect(archive)
    h,_ = w.work.phase.irq_graph(build.flash[:build.text_size],17)
    assert len(h)==22101 and w.BASE.items()<={(u[0],v[0]) for u,v in h.edges}
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    return {k:measure(w.restrict(h,w.BASE,k),op,cost) for k in ('idle','resume')}


def shifter():
    """Exercise all old shift remainders at selection in the Stream writer."""
    h = host.credit.host()
    for left in range(FRAME+1):
        h.cy,h.tx_end = 5000+column.WRITE,5000+left
        h.mem[0xc0] = 32
        h.write(host.credit.UDR,ord('o'))
        assert h.tx_empty==max(h.cy,5000+left) and h.tx_end==h.tx_empty+FRAME
        assert bool(h.mem[0xc0]&32)==(left<=column.WRITE)
    return FRAME+1


def quota(t):
    counts,prices = q.quota(t)
    return sum(counts[1:3]),sum(prices[1:3])


def before_c(old,fresh):
    # For a full new Timer1, ten displaced slots pay both its own
    # cycles and the preceding foreground gap. Direct B/O pay one gap.
    assert 10*RATE+FG<=10*FG
    h,cost = quota(HOLD)
    clocks = 63*(FRAME+TX+old+FG+fresh)+h*FG+cost
    assert clocks+2*FRAME<HOLD
    return dict(other=h,service=cost,oldReti=clocks,oldWire=clocks+2*FRAME)


def after_c(n,old,fresh):
    """n M110 bytes left in software. Count even the empty TX clearing UDRIE0."""
    if type(n) is not int or not 0<=n<=4:
        raise ValueError('Only the four M110 bytes may remain')
    h,cost = quota(FIRST)
    assert h==6
    # With all four bytes left, the first write feeds the idle shifter.
    # The next selection belongs to the same continuously ready interval.
    pair = int(n==4)
    first_busy = int(n<=2)
    gaps = n-pair
    assert h+pair<10
    f = [front.bound(j,'zeroE') for j in range(7)]
    f.append(2*f[3])  # eight open instructions split into two groups of four
    assert all(v<=f[0]+j*RATE for j,v in enumerate(f))
    # A busy initial UDR allows a cut in Timer1. Otherwise C is foreground.
    # The final ready interval reaches the empty TX. At its start the last
    # byte needs at most one additional frame on the wire.
    ready = cost+(h+pair)*RATE+first_busy*(FRAME+old)+gaps*(FRAME-TX+old+f[0]+fresh)+n*TX
    return dict(pending=n,wire=ready+FRAME,disabled=ready+f[0]+fresh+EMPTY)


def handoff(old,fresh):
    assert (rx.BYTE,rx.RX,rx.READ)==(FRAME,82,33)
    host.methods()
    grant = host.exercise()
    assert grant['firstGap']==HOLD+1+FIRST and not grant['ackRequired']
    pre,_ = host.credit.parse.loss.profile()
    lag = rx.poll.LIMIT+rx.RX-rx.READ
    age = line.clocks(list(map(len,pre.splitlines(keepends=True))),lag)
    assert age==dict(ticks=[13248,51648],ms=[3,6])
    start = before_c(old,fresh)
    tail = [after_c(n,old,fresh) for n in range(5)]
    peak = max(max(row['disabled'],row['wire']) for row in tail)
    assert peak<FIRST
    return dict(ages=age,host=grant,shifter=shifter(),before=start,after=tail,spare=FIRST-peak)


def run(root,archive):
    if not __debug__:
        raise ValueError('Assertions required')
    timer = linked(root,archive)
    old,fresh = [max(row[k] for row in timer.values()) for k in ('cut','fresh')]
    assert (old,fresh)==(671,202)
    return dict(build=2995,timer=timer,rate=RATE,**handoff(old,fresh),conditional=True,
                v2RxProof=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXHANDOFF',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
