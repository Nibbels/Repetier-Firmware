"""X44 #2995. Fourth and final E booking and all interior X steps through X1401."""
from math import isqrt
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakex as b

c,p,x,w = b.c,b.p,b.x,b.w
FIRST,LAST = 1052,1401
MAX,D = b.MAX,b.D
KINDS = ('old','new','plain')


def period(k):
    if type(k) is not int or not FIRST<=k<=LAST:
        raise ValueError('Expected N15 steps 1052 through 1401')
    return c.tail_period(k,MAX),c.tail_period(k,0)


def trajectory():
    assert b.LAST==FIRST-1 and b.trajectory()['exitRates']==MAX+1
    phase = (-4*b.LAST)%1402
    assert phase==2 and 2**24<=(1401-FIRST)*D<MAX**2<2**30
    assert isqrt((1401-FIRST)*D)+isqrt((1402-FIRST)*D)>=8192
    for k in range(FIRST,LAST+1):
        phase -= 4
        assert (phase<0)==(k==FIRST)
        if phase<0:
            phase += 1402
        assert phase==(-4*k)%1402 and 1432-k>0 and 1402-k>0
        assert isqrt((1402-k)*D)>=676
        assert 1072<=period(k)[0]<=period(k)[1]<=47338
    # BRAKEX still covers non-booking steps if the next energy is at least 2**24.
    # Bound the remaining larger-period cases separately.
    assert 36*D < 2**24 <= 37*D and 4096**2==2**24
    assert 1401-37==1364 and c.tail_period(1365,4095)==2767
    assert phase==4
    return dict(first=FIRST,through=LAST,minPeriod=1072,maxPeriod=47338,phase=phase)


def restrict(graph,kind,long,cuts):
    if kind not in KINDS:
        raise ValueError('Unknown late N15 path')
    rules = b.gates(long)
    booking = kind!='plain'
    if booking:
        # Positive E, last phase 2, same direction, prior cooldown done.
        rules.update({0xe7ae:0xe7b0,0x2d304:0x2d306,0x2d312:0x2d314,0x2d34e:0x2d350,
                      0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind=='old' else 0x2ee1c,
                      0x2ee36:0x2ee68})
    else:
        # The next root can be zero at X1401. The sum is at least 676.
        del rules[0x2ce9a]
        del rules[0x2caca]
    view = nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    g = x.unfold(h,cuts)
    if booking:
        view = nx.subgraph_view(g,filter_node=lambda u:u[0] not in (0x2ca5c,0xddca))
        g = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END}
    points = {u[0] for u in g}
    assert not points&{0x2ee88,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2d236,
                       0x2ab8c,0x2abb6,0x2ac9e,0x2cac6,0x2cea8}
    assert {0x2dd98,0x2cd68,0x2aad0,0x2ac3e,0x2ce22,0x2ca5e,0xd2c0}<=points
    if booking:
        assert not {0xe7b2,0x2edf8,0x2ee38,0x2ca5c,0xddca}&points
        assert (0x2ee6a in points)==(kind=='new')
        for pc in (0x2d450,0x2d45a,0x2edf6,0x2ee10,0x2ee12,c.e.START,0x2d494):
            p.one(g,pc)
    else:
        assert {0xe7b0,0xe7b4,0xe7ba,0x2cacc,0xddf8}<=points and not {0x2d450,c.e.START}&points
    for pc in (0x31490,0x2d244,0x2d2cc,0x2d32c,0x2d65e,0x2d694,0x2d960,0x2dcde,0x2d9c0,0xe8f4):
        p.one(g,pc)
    return g


def linked(root,archive,sources):
    img,graph,cuts,op,cost = b.prepare(root,archive,sources)
    groups = {}
    for kind in KINDS:
        for long in (True,False):
            g = restrict(graph,kind,long,cuts)
            groups[p.key(kind,long)] = g,c.measure(g,op,cost,long,kind)
    validate(img,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def seed(img,r,distance,offset):
    cpu = b.seed(img,r,offset)
    def energy(k):
        return min(MAX**2,r*r+(1402-k)*D)
    for a,v,n in ((0x88,1693,2),(0x221,c.tail_period(FIRST-1,r),4),(0x694,2,4),
            (0x6a3,energy(FIRST),4),(0x6ab,isqrt(energy(FIRST)),2),
            (0x78c,isqrt(energy(FIRST-1)),2),(0x78f,int(r*r+350*D<=MAX**2),1),
            (0xa46,1433-FIRST,4),(0xa4e,1433-FIRST,4),(b.s.B+60,1403-FIRST,4),
            (0x46,255,1),(0x47,(255+distance)%256,1)):
        cpu.put(a,v,n)
    assert cpu.state()==(0,0,0,0,1,0,5)
    return cpu


def booking(cpu,r,distance,offset,groups,cost):
    cpu.vector(17)
    pcs = {pc:t for pc,t,_ in cpu.trace}
    target = offset+pcs[0x2d694]+1+c.tail_period(FIRST,r)
    long = target>=3000
    kind = 'old' if distance<2 else 'new'
    g,curve = groups[p.key(kind,long)]
    p.verify(cpu,g,curve,cost)
    limit = offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    cap = r*r+(1401-FIRST)*D
    assert cpu.get(0x6a3,4)==min(MAX**2,cap) and cpu.get(0x6ab,2)==isqrt(min(MAX**2,cap))
    assert cpu.get(0x78f)==(cap<=MAX**2) and cpu.get(0x792,4)==r*r
    assert cpu.get(0x221,4)==c.tail_period(FIRST,r)
    assert cpu.get(0x688,4)==701 and cpu.get(0x694,4)==1400
    assert cpu.get(0xa4e,4)==cpu.get(0xa46,4)==380 and cpu.get(b.s.B+60,4)==350
    d,jobs = c.e.chain(False,distance)
    t = pcs[0x2ee12]
    assert cpu.samples==[t+1] and pcs[c.e.START]+2-t==(9 if d<2 else 27)
    assert 79<=pcs[0x2d5c0]-pcs[c.e.START]-2<=87
    assert cpu.state()==(1,0,0,0,1,0,7) and cpu.get(0x47)==(255+d)%256
    return jobs


RATES = (0,1,299,987,7948,7976,7977,14938,14939)


def validate(img,groups,cost):
    hits = set()
    for i,r in enumerate(RATES):
        distance = (0,1,255)[i%3]
        for offset in (0,1400):
            cpu = seed(img,r,distance,offset)
            jobs = booking(cpu,r,distance,offset,groups,cost)
            for k in range(FIRST+1,LAST+1):
                cpu.put(0x35,2*int(k%2==0))
                hits.update(b.check(cpu,k,r,offset,groups,cost))
                if jobs:
                    cpu.vector(21)
                    assert cpu.cy-2==c.e.A[jobs.pop(0)][2]
            assert not jobs and cpu.state()==(0,0,0,0,1,0,5)
            assert cpu.get(0x694,4)==4 and cpu.get(0x6a3,4)==r*r and cpu.get(0x6ab,2)==r
            assert cpu.get(0xa46,4)==31 and cpu.get(b.s.B+60,4)==1
    assert {0x2dd98,0x2cd68,0x2aad0,0x2ac3e,0x2ce22,0x2ca5e,0x2cacc,0xddf8,0xd2c0,
            0xe7b0,0xe7b4,0xe7ba}<=hits


def run(root,archive,sources):
    return dict(build=2995,motion=trajectory(),paths=linked(root,archive,sources),
                cases=len(RATES)*2*(LAST-FIRST+1),conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXBRAKELATE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
