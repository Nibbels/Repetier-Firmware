"""X44. Reach the 375-slot hold from a real V1 prefix and discharge both histories."""
from collections import Counter
import json
import sys
from . import planned, v1_flow as flow, revised, contour_edges
from .density import SLOT, Booking, bounds
from .revised_mix import FIRST_WORK, snapshot, Controller


def limits():
    assert flow.distance()[-1]==375 and flow.ceiling()['reverse']==[6]*4
    spans = []
    for i in range(36,41):
        work = (i+2)*64+4+216
        row = Booking(1,4*SLOT,0,46)
        q = bounds([row],FIRST_WORK+SLOT,work,True)[0][1]
        assert q<=6
        spans.append(q)
    return spans


def run(img, batch):
    c = flow.start(img,2,0.)
    c.put(planned.E+4,0)
    def fill(a,b):
        for j in range(a,b):
            if j==13:
                flow.factors(c,.33,.30)
            p=flow.publish(c,j)
            if j>=13:
                assert (c.get(p+16,4),c.get(p+58,2),c.get(p+60,4))==(
                    (1,9,62),(0,0,154),(0,7,80),(0,7,79),(1,7,79))[j-13]
    fill(2,18 if batch else 13)
    clk=Controller(c,0,'clear-wins')
    slots, cut = 0, False
    booking = []
    axes = Counter()
    for _ in range(5000):
        before=len(clk.base)
        clk.dispatch()
        assert not clk.retry and not clk.ties
        axes.update(a for a,v,t in c.edges if a!='E0' and v)
        slots=sum(axes.values())
        if before<len(clk.base):
            assert before+1==len(clk.base)
            booking.append(slots)
        s=snapshot(c)
        assert s[0]-s[1]==len(clk.base)-sum(v for _,v in clk.edges)
        if not batch and len(clk.base)==49:
            assert s==(1,0,-1,0,0) and clk.n21==141 and clk.edges[-1][0]<clk.base[48]
        if not (c.get(planned.COUNT) or c.get(0x6e)&2):
            if batch or cut:
                break
            assert s==(0,0,-1,0,0) and len(clk.base)==48 and slots==788
            # Untimed foreground cut. Continue both timers from the saved phase.
            fill(13,18)
            cut=True
    assert cut!=batch and len(booking)==50 and booking[-2:]==[789,1164]
    assert axes==dict(X=714,Y=374,Z=154) and slots==1242
    assert not c.get(planned.COUNT) and not c.get(planned.ACTIVE,2)
    assert c.symget('Printer::extrusionCompensation',4,4)==0
    net = sum(v for _,v in clk.edges)
    if batch:
        assert clk.base[-2:]==[4036205,6348497] and clk.edges[-1]==(4443813,-1)
        assert s==(1,0,-1,0,0) and net==49
    else:
        assert clk.base[-2:]==[4289574,6944999] and clk.edges[-2:]==[(6948147,1),(6950707,1)]
        assert s==(0,0,1,0,0) and net==50
    clk.close()
    # Use the actual M400 wait function with separately injected E comparisons.
    edges=contour_edges.monitor(c)
    contour_edges.settle(c)
    assert edges==(Counter({('E0',1):1}) if batch else Counter())
    return dict(base=clk.base[-2:],last=clk.edges[-2:],before=s,net=net,
                hold=0 if batch else clk.edges[-2][0]-clk.base[-2],
                m400=edges['E0',1],final=c.state()[:2])


def check(img,source):
    seed=planned.seed(img,source)
    return dict(full=run(seed,True),split=run(seed,False),bounds=limits())


if __name__=='__main__':
    source,a,b=sys.argv[1:]
    result=check(revised.load(a,3001),source)
    print(json.dumps(result,sort_keys=True),flush=True)
    assert check(revised.load(b,1437),source)==result
