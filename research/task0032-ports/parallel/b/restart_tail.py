"""Last stopped V1 segment. Suffix inequalities and two distinct linked states."""
from itertools import product
import json
from math import isqrt
import sys
from . import planned as plan
from .contour import compare
from .density import Booking, bounds, ceil, FIRST, SLOT
from .images import load
from .restart import ROWS, MOVES

# count, integer E, gain, first d of 2-step test, first d below it, vMax pair
PROFILES = {59: (80, 4, 71, 15, 7, (2212,6947)),
            56: (80, 4, 71, 15, 7, (2212,6947)),
            48: (62, 5, 92, 10, 4, (1607,5619))}
B, G = 6922, 457140


def v(d):
    return isqrt(G*d)


def elapsed(start, end):
    return sum(ceil(32_000_000, v(d)+v(d-1)) for d in range(end+1,start+1))


def prove():
    for interval in range(36,41):
        work = (interval+2)*64+4+216
        row = Booking(1,12*SLOT,0,21)
        assert bounds([row],FIRST+SLOT,work,True)[0][1] <= 5
    assert ceil(92*14939,65536)==21
    assert ceil(v(19)*92,65536)==5 and ceil(v(4)*92,65536)==2
    assert elapsed(3,1)==34653 > FIRST+2*B
    assert elapsed(18,1)==153510 > FIRST+19*B
    checks = {}
    for number,(n,e,g,start,stop,speeds) in PROFILES.items():
        last = n-1-(e-1)*n//e
        assert last>=12 and n//e>=12
        rate = ceil(2*65536,g)
        assert min(speeds)>=rate
        assert v(stop)<rate<=v(stop+1)
        assert v(start-1)*g < 3*65536
        assert v(2)*g >= 65536 and 0<v(1)*g<65536
        # The target rate bound over the approach is a sufficient condition.
        ramp = ceil(rate*rate,G)
        assert ramp==stop+1 and start+ramp<=n
        for d in range(1,start+1):
            speed = isqrt(min(rate**2, d*G, (start+ramp-d)*G))
            assert speed*g//65536 == (2 if d>stop else int(d>1))
        assert elapsed(last,stop)>FIRST+6*B
        assert elapsed(start-1,stop)>FIRST+2*B
        checks[number] = [rate, last, elapsed(last,stop), elapsed(start-1,stop)]
    assert elapsed(1,0)==47338
    assert elapsed(1,0)-FIRST-B-1==20830
    assert FIRST+3*B==40351 < elapsed(1,0)
    return checks


def lead(q,h,g,speed):
    whole, frac = divmod(g*speed,65536)
    return whole+int(frac!=0 and whole<h and q+h<=0)


def successors(state):
    """All prefixes of eligible DIR changes and pulses up to no demand."""
    q,h,direction = state
    yield state
    while q+h:
        sign = 1 if q+h>0 else -1
        if sign!=direction:
            if abs(q+h)==1:
                return
            direction = sign
        else:
            q -= sign
        yield (q,h,direction)


def direction_check(g,stop):
    # Before the change at stop, q<=-2 or q=-1 with reverse DIR.
    states = {(q,h,s) for q,h,s in product(range(-21,0),range(2,4),(-1,1))
              if (q<-1 or s==-1) and h<=ceil(v(stop+1)*g,65536)}
    for d in range(stop,0,-1):
        after = set()
        # One representative per quotient and nonzero remainder category.
        options = {divmod(g*w,65536)[0]: w for w in range(min(ceil(131072,g),v(d)),v(d)+1)}
        assert all(w*g%65536 for w in range(min(ceil(131072,g),v(d)),v(d)+1))
        for q,h,s in states:
            for w in options.values():
                after.update(successors((q,lead(q,h,g,w),s)))
        assert all(q<=-2 or q==-1 and s==-1 for q,h,s in after)
        if d==2:
            after = {x for x in after if x[0]>=-3}
        states = after
    assert all(h==1 for _,h,_ in states)
    # A full wait after the penultimate publication suffices for two pulses.
    settled = {list(successors(x))[-1] for x in states}
    assert settled=={(-2,1,1),(-1,1,-1)}
    assert {(q,s) for q,h,s in states}=={(-3,-1),(-3,1),(-2,-1),(-2,1),(-1,-1)}


def run(seed, row, warm):
    number, polls, *_ = row
    n,e,g,start,stop,speeds = PROFILES[number]
    j = number-16-len(polls)-1
    xyz = {}
    for a,b,_ in MOVES[:j]:
        xyz[a] = b/100
    a,b,k = MOVES[j]
    m = k-1
    carry = ((m*35+4)%8)/8-.5
    c = plan.start(seed, tuple(xyz[ch] for ch in 'XYZ'), m/64, carry, int(not warm))
    slot = plan.command(c,j+16,a,b/100,k/64)
    assert c.get(slot+60,4)==n and c.get(slot+16,4)==e
    assert c.get(slot+48,4)*2==G and c.get(slot+58,2)==g
    vmax = c.get(slot+52,2)
    assert vmax==speeds[warm] and c.get(slot+56,2)==0
    assert plan.activate(c,warm)==47338
    motor,base,leadold = 0,0,0
    for d in reversed(range(n)):
        period = plan.perform(c)
        assert [(axis,hi) for axis,hi,_ in c.edges]==[(a,1),(a,0)]
        p,h,_,w,s,_,mask = c.state()
        speed = c.symget('StepExecutor::queuedRate',2)
        assert speed==min(vmax,v(min(d,n-d)))
        base = e - d*e//n
        assert base==motor+p-h and h==lead(base-motor,leadold,g,speed)
        if d==1:
            assert period==47338
            assert (p,h,s,mask)==((-2,1,1,7) if warm else (-1,1,1,5))
        if not d:
            release = (p,h,s,w,mask)
            assert release==((-1,0,-1,0,7) if warm else (-2,0,1,0,7))
            assert not c.get(plan.COUNT) and not c.get(plan.ACTIVE,2)
        motor += compare(c)
        leadold = h
    assert motor==base==e and c.state()==(0,0,70,0,-1,0,5)
    # Same queue storage, continue from real logical E and rounding carry.
    axis,value,new_e = MOVES[j+1]
    addr = plan.command(c,number,axis,value/100,new_e/64)
    assert c.get(addr+58,2)==row[5] and c.get(addr+16,4)==row[4]
    assert plan.perform(c)==47338 and c.get(plan.ACTIVE,2)==addr
    assert plan.perform(c)==19608 and c.state()==(1,0,70,0,-1,0,5)
    plan.perform(c)
    assert c.state()==(2,1,70,0,-1,0,7)
    return [number,vmax,release]


def check(img,source):
    seed = plan.seed(img,source)
    return [run(seed,r,w) for r,w in product(ROWS,(False,True))]


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    source, a, b = sys.argv[1:]
    print(prove(),flush=True)
    for n,e,g,start,stop,_ in PROFILES.values():
        direction_check(g,stop)
    result = check(load(a,3000),source)
    assert result==check(load(b,1436),source)
    print(json.dumps(dict(prepared=result,continuousTime=False)))
