"""X44. Execute the E-only pair and both travels without replacing endpoint state."""
import json
import sys
import zlib

from . import balance
from .images import drain_entry, hand, load
from .planned import ACTIVE, COUNT, E, UNITS, command, perform, seed, start


def settled(c, x, ratio, rem):
    """Actual M400 branch. No injected Z progress or changes to position."""
    assert not c.get(COUNT) and not c.get(ACTIVE,2)
    assert c.state()[:2]==(0,0) and c.get(0x6e)==5
    assert [c.symget('Printer::xyMotion',4,k) for k in (0,4,8,12)]==[x,4571,x,4571]
    assert [c.symget('Printer::zMotion',4,k) for k in (0,4,12,16)]==[2880,2880,0,0]
    c.execute(0xb346, stop=(0xaffa,))
    assert c.popreturn()==hand.RETURN and c.sp==0x21ff
    assert {drain_entry(c.img),0x7442,0x7910,0xb37e}<={pc for pc,_,_ in c.trace}
    assert [c.symget('Printer::zMotion',4,k) for k in (0,4,12,16)]==[2880,2880,0,0]
    assert c.get(balance.ECMP,4)==ratio and c.get(balance.ECMP+4,4)==rem
    assert c.state()[:2]==(0,0) and not c.r[1]


def line(c, number, x, e, n):
    """A real G1 with or without E, then serial functional service to quiescence."""
    travel = x is not None
    addr = command(c,number,'X' if travel else None,x,None if travel else e,3000 if travel else 300)
    assert c.get(addr+2)==(0 if travel else 3) and c.get(addr+58,2)==0
    assert (c.get(addr+4,4),c.get(addr+16,4))==((abs(n),0) if travel else (0,abs(n)))
    assert c.get(addr+60,4)==abs(n) and c.get(COUNT)==1
    if not travel:
        assert c.get(addr+52,2)==1400
    assert perform(c)>0 and c.get(ACTIVE,2)==addr and not c.edges
    net = 0
    sign = 1 if n>0 else -1
    for _ in range(abs(n)):
        perform(c)
        assert not c.get(E+2,2)
        if travel:
            assert [(a,b) for a,b,_ in c.edges]==[('X',1),('X',0)]
            assert c.get(0x6e)==5
            net += sign
        else:
            assert not c.edges
            for _ in range(6):
                if c.get(0x6e)==5:
                    break
                c.edges.clear()
                c.vector(21)
                if c.edges:
                    assert [(a,b) for a,b,_ in c.edges]==[('E0',1),('E0',0)]
                    assert c.edges[1][2]-c.edges[0][2]==31
                    assert bool(c.get(0x22)&64)==(sign>0)
                    net += sign
            assert c.get(0x6e)==5
    assert not c.get(COUNT)
    return net


def evaluate(img, source):
    prepared = seed(img,source)
    c = start(prepared,(35,30,2.25),0,0,1,1)
    mesh, = [k for k in img.symbols if 'workingMesh' in k]
    geometry = balance.prepared(img,1,2880)
    for k in (mesh,'Printer::layers'):
        addr = img.addr(k)
        end = addr+img.sizes[k]
        c.mem[addr:end] = geometry.mem[addr:end]
    base = img.addr(mesh)
    words = [(j,0) for j in range(1,12)]+[(0,j) for j in range(1,12)]
    words.extend((x,y) for x in range(1,12) for y in range(1,12))
    payload = b''.join(c.mem[base+24*x+2*y:base+24*x+2*y+2] for x,y in words)
    c.put(base+294, zlib.crc32(payload)^0xffffffff,4)
    c.symput('Printer::zMotion',1,1,42)
    settled(c,balance.TOP,0,0)
    rev = line(c,75,None,-1,-280)
    assert rev==-280
    settled(c,balance.TOP,0,0)
    travel = balance.BOTTOM-balance.TOP
    assert line(c,77,55,-1,travel)==travel
    settled(c,balance.BOTTOM,balance.RATIO,0)
    fwd = line(c,79,None,0,280)
    extra, rem = divmod(280*balance.RATIO, UNITS)
    assert fwd==280+extra==293
    settled(c,balance.BOTTOM,balance.RATIO,rem)
    assert line(c,81,35,0,-travel)==-travel
    settled(c,balance.TOP,0,rem)
    assert c.symget('Printer::extrusionPlanner',12)==0
    return dict(xEachWay=travel, nominalE=0, reverse=rev, forward=fwd, net=rev+fwd, remainder=rem)


if __name__=='__main__':
    source, arduino, native = sys.argv[1:]
    for number, path in ((3000,arduino),(1436,native)):
        row = evaluate(load(path,number),source)
        print(number,json.dumps(row,sort_keys=True),flush=True)
