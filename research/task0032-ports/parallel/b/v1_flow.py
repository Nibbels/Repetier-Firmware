"""Variable-flow envelope, elapsed service and maximum booking distance for the X44 V1 path."""
from itertools import product
import json
from math import isqrt
import struct
import sys
from . import planned as plan
from .density import SLOT, FIRST, Booking, ceil, bounds
from .images import load
from .restart_tail import MOVES, G, B, elapsed, v

f = plan.f
FACTORS = ((.33,.30,-.5,0), (.33,.30,.2,1), (3.,1.,.375,14))
GAINS = {62:(9,277), 63:(9,273), 79:(7,217), 80:(7,215)}


def geometry():
    prev = {'Z':256}
    rows = []
    for axis,value,e in MOVES:
        pos = int(f(f(value/100)*f(1280 if axis=='Z' else 152.38))+.5)
        if axis in prev:
            rows.append((axis,pos-prev[axis],e))
        prev[axis] = pos
    sides = [80,79,79,62,62,63,-79,-79,-80,-63,-62,-62]
    assert [n for a,n,e in rows if e]==16*sides
    assert [e for a,n,e in rows if e]==list(range(1,193))
    assert [n for a,n,e in rows if not e]==[154,153,154,153,154]*3
    return rows


def ceiling():
    # M221 and DigitFlow. Even taking one ulp below 0.30 leaves >0.433.
    lower = f(f(f(.33)*f(.3-2**-24))*4.375)
    assert lower>.433 and f(f(3)*4.375)==13.125
    assert 3*(lower-2**-21)>1
    assert min(GAINS)//14==4
    for n,(small,large) in GAINS.items():
        assert int(f(f(13.125/n)*f(f(65.536)*20)))==large
        assert int(f(f(1/61)*f(f(65.536)*20)))<min(x[1] for x in GAINS.values())
    lead = []
    for side,first,g in [(238,80,217), (187,63,277)]:
        rate = v(side+first)
        lead.append(ceil(rate*g,65536))
    assert lead==[40,46]
    maxq=[]
    for i in range(36,41):
        q = bounds([Booking(1,4*SLOT,0,46)], FIRST+SLOT, (i+2)*64+4+216,True)[0][1]
        maxq.append(q)
    assert max(maxq)==9
    # A new service episode after the first slot starts only when h
    # changes. The first, possibly partial inter-edge interval is free.
    back = []
    for n in GAINS:
        assert (n-1)//14>=4
        assert elapsed(4,0)==94675>FIRST+8*B
        old = 46-max(0,ceil(elapsed(n-1,0)-FIRST,B))
        new = max(1+ceil(v(d+1)*277,65536)
                  - max(0,ceil(elapsed(max(0,d-1),0)-FIRST,B)) for d in range(n-1))
        assert old<0 and new==6
        back.append(max(new,old))
    return dict(lead=lead,maxq=maxq,reverse=back,ordinary=FIRST+8*B,drain=18530+5*B)


def distance():
    # Last possible next ground booking is the first slot of XY line i+3.
    a = geometry()
    maxima = [0]*4
    for i,(_,_,e) in enumerate(a):
        if not e:
            continue
        for advance in range(1,4):
            j = next((k for k in range(i+1,len(a)) if a[k][2]==e+advance),len(a))
            maxima[advance] = max(maxima[advance],sum(abs(n) for _,n,_ in a[i:j]))
    assert maxima[1:]==[216,296,375]
    return maxima[1:]


def start(seed, j, carry):
    xyz = {'Z':.2}
    for axis,b,_ in MOVES[:j]:
        xyz[axis] = b/100
    return plan.start(seed,tuple(xyz[k] for k in 'XYZ'),(MOVES[j][2]-1)/64,carry,1)


def factors(c,menu,digit):
    assert c.img.sizes['Printer::digitCompensation']==23
    for name,offset,value in [('menuExtrusionFactor',0,menu),('digitCompensation',13,digit)]:
        struct.pack_into('<f',c.mem,c.img.addr('Printer::'+name)+offset,value)


def publish(c,j):
    axis,b,e = MOVES[j]
    return plan.command(c,j+16,axis,b/100,e/64 if e else None,300 if axis=='Z' else 5880)


def test(img,source):
    seed = plan.seed(img,source)
    rows = geometry()
    sizes = set()
    for j,(menu,digit,carry,expected) in product((2,3,5,7),FACTORS):
        c = start(seed,j,carry)
        factors(c,menu,digit)
        slot = publish(c,j)
        n = abs(rows[j-2][1])
        sizes.add(n)
        assert c.get(slot+60,4)==n and c.get(slot+16,4)==expected
        assert c.get(slot+58,2)==GAINS[n][int(menu==3)] and c.get(slot+48,4)*2==G
        # A zero integer increment does not suppress the material flag.
        assert c.get(slot)&8
        if expected:
            assert plan.activate(c,False)==47338
            plan.perform(c)
            assert c.state()[:2]==((3,2) if expected==14 else (1,0))
            assert c.state()[-1]==(7 if expected==14 else 5)
    assert sizes==set(GAINS)
    # First 11 increments at 100%, then minimum effective flow. A Z lift
    # between those XY lines preserves the carry. No sender times assumed.
    assert 11*4.375==48.125
    c = start(seed,13,.125)
    factors(c,.33,.30)
    amounts,steps,gains = [],[],[]
    for j in range(13,18):
        slot = publish(c,j)
        amounts.append(c.get(slot+16,4))
        steps.append(c.get(slot+60,4))
        gains.append(c.get(slot+58,2))
    assert amounts==[1,0,0,0,1] and steps==[62,154,80,79,79] and sum(steps[:-1])==375
    assert gains==[9,0,7,7,7]
    return [amounts,steps,gains]


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    source, a, b = sys.argv[1:]
    print(ceiling(),distance(),flush=True)
    isolated = test(load(a,3000),source)
    assert isolated==test(load(b,1436),source)
    print(json.dumps(isolated))
