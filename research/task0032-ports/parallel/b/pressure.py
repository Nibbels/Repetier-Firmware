"""X44. Pressure without base on a real planner join, with a below-threshold control."""
import json
import struct
import sys

from .planned import ACTIVE, COUNT, E, activate, command, perform, seed, start
from .images import lead_store_end, drain_entry, hand, load


def service(c):
    pulses = []
    for _ in range(6):
        if c.state()[-1]==5:
            return pulses
        c.edges.clear()
        before = c.state()
        c.vector(21)
        if c.edges:
            assert [(a,b) for a,b,_ in c.edges]==[('E0',1),('E0',0)]
            assert c.edges[1][2]-c.edges[0][2]==31
            sign = 1 if c.mem[0x22]&64 else -1
            assert sign == before[4] == before[0]-c.state()[0]
            pulses.append(sign)
    raise AssertionError('unsettled E service')


def wait(c):
    c.execute(0xb346, stop=(0xaffa,))
    assert c.popreturn()==hand.RETURN and c.sp==0x21ff
    assert drain_entry(c.img) in {pc for pc,_,_ in c.trace}
    assert not c.get(COUNT) and c.state()[:2]==(0,0)


def prehistory(img):
    c = start(img,(10,10,.5),0,0,1,1)
    first = command(c,19,None,0,-10/512,300)
    assert c.get(first+16,4)==5 and c.get(first+58,2)==0
    assert activate(c,False)==256000
    pulses = []
    for i in range(5):
        perform(c)
        assert not c.edges
        if not i:
            assert c.state()==(-1,0,70,0,1,0,5)
        pulses.extend(service(c))
    assert pulses==[-1]*5
    wait(c)
    assert struct.unpack_from('<fff',c.mem,c.img.addr('Printer::extrusionPlanner'))==(-10/512,0,-15/32)
    for remaining in reversed(range(70)):
        c.edges.clear()
        c.vector(17)
        assert not c.edges and c.state()==(0,0,remaining,0,-1,0,5)
    return c


def pair(img, x, n, m, rate, h):
    c = prehistory(img)
    z = -10/512+1/8192
    a = command(c,21,'X',x,z)
    b = command(c,22,'X',x+.05,z+1/320)
    assert c.get(COUNT)==6
    for p, count, gain in ((a,n,1),(b,m,150)):
        assert c.get(p+4,4)==count and c.get(p+16,4)==0
        assert c.get(p+58,2)==gain and c.get(p)&8
    assert c.get(a+56,2)==c.get(b+54,2)==rate and rate*150//65536==h
    assert c.get(a)&64 and c.get(b+52,2)==rate
    for _ in range(4):
        assert perform(c)==100000 and not c.edges
    assert perform(c)==47338 and c.get(ACTIVE,2)==a
    signed = []
    for j in range(1,n+m+1):
        perform(c)
        assert [(a0,b0) for a0,b0,_ in c.edges]==[('X',1),('X',0)]
        changes = [(pc,t) for pc,k,_,t in c.events if k==E]
        if j in (n,n+m):
            assert len(changes)==1 and changes[0][0]==lead_store_end(c.img) and changes[0][1]>c.edges[1][2]
        else:
            assert not changes
        if j==n:
            assert c.get(ACTIVE,2)==b and c.get(b+60,4)==m
            assert c.state()==(h,h,70,0,-1,0,5 if h==1 else 7)
        if j==n+m:
            assert not c.get(COUNT)
            assert c.state()[:2]==((-2,0) if h==2 else (0,0))
        signed.extend(service(c))
        assert c.state()[0]-c.state()[1]==-sum(signed)
    assert signed==([1,1,-1,-1] if h==2 else [])
    wait(c)
    assert c.symget('Printer::extrusionCompensation',4,4)==0
    return dict(x=[n,m],rate=rate,lead=h,afterRestart=signed)


def run(img, source):
    prepared = seed(img,source)
    return [pair(prepared,10.15,23,7,869,1),pair(prepared,10.2,30,8,990,2)]


if __name__=='__main__':
    source, a, n = sys.argv[1:]
    result = run(load(a,3000),source)
    assert run(load(n,1436),source)==result
    print(json.dumps(result,sort_keys=True))
