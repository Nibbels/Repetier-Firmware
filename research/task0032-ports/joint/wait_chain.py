"""X44. Conditional age of the CR16 shift used by the two-interrupt replay."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_prior as prior

g,ack,pair = prior.g,prior.ack,prior.pair
FRAME = g.tx.FRAME
OPEN = (165,166,167,230,231,428,429,430,431,432)
# Bounds for the whole wall interval, including carry-in. These are
# hypotheses on the earlier path, not conclusions from the later CPU slice.
LIMIT = {17:(4,1040),21:(6,231),22:(3,691),23:(1,111),25:(23,82)}


def deadline(x):
    # N20 needs the complete ACK15 and one frame to react.
    last = prior.frames(x)[4][1]-prior.ZERO
    return last-(len(prior.packet.QUEUED)//3+1)*FRAME


def service(count,limit=LIMIT):
    """Maximum elapsed time through count prior selections in a Timer1.

    While TX is eligible every opportunity must be stolen, with at
    most one A, B and overflow each in the ten-opportunity interval.
    """
    if type(count) is not int or not 0<=count<len(OPEN):
        raise ValueError('Bad count')
    costs = [limit[v][1] for v in (21,22,23)]+[limit[25][1]]*count
    return OPEN[count]-OPEN[0]+sum(sorted(costs,reverse=True)[:count])


def wall(k,excess,limit=LIMIT,chars=6):
    if type(k) is not int or not 0<=k<=chars or excess<0:
        raise ValueError('Bad stall count or foreground excess')
    n = sum(q for q,d in limit.values())
    other = sum(q*d for v,(q,d) in limit.items() if v!=17)
    m,own = limit[17]
    timer = min(m*own,k*(own-OPEN[0]+OPEN[-1]))
    return (chars-k)*FRAME+k*74+(k+n)*5+excess+other+timer


def age(points,end):
    assert points==sorted(set(points)) and 0<points[0]<points[-1]<end
    cut = max(map(deadline,prior.OFFSETS))
    horizon = prior.START-cut
    assert (FRAME,cut,horizon)==(640,-15196,12106)
    assert len(prior.packet.QUEUED)==66 and len(b'ok 16\r')==6
    # Controller entry on or after cut. Allow a full initial UDR interval
    # even with six more writes and re-price only uncovered opportunities.
    miss = ack.missed(points,8)
    assert miss[7:]==[247,0] and end+miss[7]*66>horizon
    # Earlier controller entry. A complete Timer1 cannot fit into a
    # continuous ready wait. Seven RX selections would require four
    # new bytes after at most three older ones.
    assert service(9)==1792<3*FRAME
    edges = [0,*points,end]
    gaps = [b-a for a,b in zip(edges,edges[1:])]
    excess = sum(max(0,d-5) for d in gaps)
    assert sorted(d for d in gaps if d>5)==[15,15,15,31,163] and excess==214
    bounds = [wall(k,excess) for k in range(7)]
    assert max(bounds)==11933<horizon and max(wall(k,excess,chars=7) for k in range(8))>=horizon
    return dict(cut=cut,age=horizon,own=end,eligible=len(points),missed=miss[7],
                minimumLate=end+miss[7]*66,excess=excess,early=bounds,
                margin=horizon-max(bounds),tenth=service(9))


class Waiting(g.tx.Nested):
    """Check the isolated wait shape at four earlier cadence credits."""
    ready_mask,entry_counter = 12,0

    def trial(self,tx,direction,enabled,base,state):
        self.openings = []
        for a,v in ((0x6e,7),(0x672,12),(0x47,184),(0x78b,1),(0x71,2),
                    (0x21,0x54),(0x22,4),(0x107,1),(0x108,1),(0x30,8)):
            self.put(a,v)
        self.put(0x462,1000,4)
        return super().trial(tx,-1,1,self.credit,15)

    def boundary(self,pc):
        if pc!=g.base.RETURN and self.flag(7) and self.img.code[self.trace[-1][0]][1]!='sei':
            self.openings.append(self.cy)
        return super().boundary(pc)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    h = prior.Hotend(img)
    tr = h.profile('first')
    end = h.starts[0]-40-706
    assert end==5051 and (0x3ba38,end,1) in tr
    for u,v in zip(tr,tr[1:]):
        assert v[1]-u[1]==edge(ins,irq['cost'],irq['target'],u,v)
    lower = [ack.shortest(img,v,irq['target']) for v in LIMIT]
    assert min(lower)==66
    points = [t for t in ack.eligible(img,tr) if t<end]
    assert len(points)==3055
    credits = []
    for period in range(12,16):
        c = Waiting(img)
        c.credit = period*3001
        r = c.run_case('reverse',0)
        g.tx.verify_tx(c,ins,irq,edge)
        assert tuple(c.openings)==OPEN and not r['pulse'] and r['clock']==c.credit
        assert r['top']==3000 and r['elapsed']==1040 and r['old']==608 and not r['fallback']
        credits.append(c.credit)
    return dict(credits=credits,openings=OPEN,proof=age(points,end),limits=LIMIT)


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {ack.START,0x3ba38,0xe7a4,0xec26,0xecda}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
