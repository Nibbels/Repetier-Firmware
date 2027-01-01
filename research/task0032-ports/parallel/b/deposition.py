"""X44. Signed prefix oracle for the 23-step XYZE fixture, plus negative controls."""
from itertools import product
import json
import struct
import sys
from . import planned as plan, revised
from .balance import ECMP, UNIT
from .contour import compare
from .contour_edges import settle, monitor
from .images import verified


SOURCE = '1f6acee1620b7bbcfa29eea233b76f39011e60a2'
ZIP = {3002:'8b47f4e8edbf6537ed2f4f62ae912f1e442f9608bc302323a9fb4c83cab755c4',
       1438:'bae30778c3fdd80fc294535cbef207846070944f1fc9b962dad0a75951904ee9'}


def load(path,number):
    # #3002 failed in current-z-compare-linked AFTER summary.json was written.
    return verified(path,(ZIP[number],*revised.PINS[number-1][1:]),SOURCE,0x31364,0x2ee4a)


def run(seed,xy,sign,advance,carry):
    c = plan.start(seed,(50,50,5),0,0,1,-sign)
    if not advance:
        c.symput('extruder',0,4,25)
        c.put(plan.E+15,0)
    # Force the exact signed integer geometry through the real G1 planner.
    flags = 0x185 | 32 | 64 | (24 if xy else 0)
    targets = [50+sign*v/152.38 for v in (100,61)] + [5+sign*73/1280,sign*23/280,300]
    struct.pack_into('<HHHHHfffff15x',c.mem,plan.PTR,flags,0,23,0,1,*targets)
    cpu=plan.linked.CPU(seed)
    cpu.mem=c.mem
    cpu.setpair(24,plan.PTR)
    cpu.sreg=128
    cpu.run(c.img.symbols['Commands::executeGCode(GCode*)'],300000)
    assert not cpu.edges and c.get(plan.COUNT)==1
    xyz=(100,61,73) if xy else (0,0,73)
    assert tuple(c.get(plan.Q+4+4*i,4) for i in range(4))==xyz+(23,)
    assert bool(c.get(plan.Q+3)&8)==(sign>0)
    c.put(ECMP,UNIT//4,4)
    c.put(ECMP+4,carry,4)
    n=max(xyz)
    edges = monitor(c)
    motor=0
    j=0
    for _ in range(4*n+3):
        c.edges.clear()
        c.vector(17)
        now=n-c.get(plan.Q+60,4)
        assert j<=now<=j+1
        j=now
        base=(23*j+n-1)//n
        add,rest=divmod(carry+(base*(UNIT//4) if xy and sign>0 else 0),UNIT)
        expected=sign*base+add
        assert c.get(ECMP+4,4)==rest
        for serviced in (False,True):
            if serviced:
                motor+=compare(c)
            p,h=c.state()[:2]
            assert motor+p-h==expected, (xy,sign,advance,carry,j,serviced,motor,p,h,expected)
            if not advance:
                assert not h and (not serviced or not p)
        if not c.get(plan.COUNT):
            break
    assert j==n and not c.get(plan.COUNT)
    settle(c)
    assert [edges[a,sign] for a in 'XYZ']==list(xyz)
    assert not any(edges[a,-sign] for a in 'XYZ')
    assert edges['E0',1]-edges['E0',-1]==expected and c.get(ECMP+4,4)==rest
    return expected,rest


def check(img,source):
    seed=plan.seed(img,source)
    rows=[]
    for xy,sign,advance,carry in product((True,False),(-1,1),(False,True),(0,UNIT-1)):
        net,rest=run(seed,xy,sign,advance,carry)
        if xy and sign==1:
            assert (net,rest)==((29,3*UNIT//4-1) if carry else (28,3*UNIT//4))
        else:
            assert net==sign*23 and rest==carry
        rows.append((xy,sign,advance,carry,net,rest))
    return rows


if __name__=='__main__':
    source,a,b=sys.argv[1:]
    result=check(load(a,3002),source)
    print(json.dumps(result),flush=True)
    assert check(load(b,1438),source)==result
