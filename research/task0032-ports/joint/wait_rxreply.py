"""X44 #2995. Mandatory work from each final V2 byte to the next credit."""
from functools import cache
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activecredit as credit, wait_rxenqueue as queue
from joint import wait_rxv2 as v2

p,w = credit.parse,queue.w
FRAME,RX = v2.FRAME,v2.RX


def bound(line,price):
    """Lower bounds from the last byte end. Even the first ACK store is free."""
    if type(line) is not int or not 15<=line<=268 or type(price) is not int or price<=0:
        raise ValueError('Expected a productive frame with a successor credit')
    ack = credit.ACK[line]
    assert ack==p.gap.reply(line) and len(ack)==7+(line>=100)
    ready = RX+price
    wire = ready+len(ack)*FRAME
    return dict(ready=ready,wire=wire,nextByte=wire+2*FRAME)


class Timed(p.Byte):
    def boundary(self,pc):
        if self.previous is not None:
            start,t = self.previous
            assert self.cy-t==self.cost(start,pc)
        self.previous = pc,self.cy
        super().boundary(pc)


def sweep(img,cost):
    data = p.loss.profile()[1]
    assert data==p.gap.PACKETS and len(data)==259
    prices = {}
    for line,packet in enumerate(data[:254],15):
        assert len(packet)==22 and int.from_bytes(packet[4:6],'little')==line
        times = []
        for slot,count,phase in product((0,1),repeat=3):
            cpu = Timed(img)
            cpu.cost,cpu.previous = cost,None
            start = cpu.cy
            cpu.step(line,packet,len(packet)-1,slot,count,phase)
            assert cpu.pc==p.END and cpu.previous==(p.END,cpu.cy)
            times.append(cpu.cy-start)
        prices[line] = min(times)
    return prices


def report(prices):
    if set(prices)!=set(range(15,269)):
        raise ValueError('Missing credit')
    assert FRAME==640 and RX==82 and v2.FIRST==10640 and v2.COUNT==22
    first = v2.FIRST+(v2.COUNT-1)*FRAME
    assert first==24080
    rows = {line:bound(line,price) for line,price in prices.items()}
    minima = {}
    for lo,hi in ((15,99),(100,268)):
        minima[lo] = {k:min(rows[i][k] for i in range(lo,hi+1)) for k in rows[lo]}
    return dict(build=2995,credits=len(rows),executions=len(rows)*8,minimum=minima,
                afterC={k:first+t for k,t in rows[15].items()},lastByteCost=prices[15],
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    @cache
    def cost(a,b):
        return edge_cycles(ins,irq['cost'],irq['target'],(a,),(b,))
    def floor(u,v):
        width,op,arg = ins[u[0]]
        if op.startswith('br') and op!='break' and irq['target'](arg)==u[0]+width:
            return 1
        return cost(u[0],v[0])
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = p.d.tx.w.cold_boot.linked.Image(archive,p.d.tx.w.image.BOARD)
    idle = w.restrict(w.work.phase.irq_graph(code,17)[0],w.ORIGIN,'idle')
    assert queue.prices(ins,irq,code,floor,idle)[2]==RX
    credit.anchors(ins)
    p.anchors(ins)
    v2.host.methods()
    assert v2.host.exercise()['firstGap']==v2.h.HOLD+1+v2.FIRST
    return report(sweep(img,cost))


if __name__=='__main__':
    print('WAIT_RXREPLY',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
