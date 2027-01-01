"""X44. Does a future stationary reprime end the ECMP crossing for a running X?"""
import json
import struct
import sys
from . import planned as plan
from .balance import prepared, ECMP, RATIO, UNIT
from .contour import compare, LAYERS, PENDING, NEXT
from .contour_period import TICK, period


def run(seed, when):
    c = plan.start(seed,(65.,40.,2.25),0,0,0,1)
    ref = prepared(seed,1,2880)
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    for k in (mesh,'Printer::layers'):
        x,y = seed.addr(k),seed.sizes[k]
        c.mem[x:x+y] = ref.mem[x:x+y]
    c.symput('Printer::zMotion',1,offset=42)
    layer = lambda: struct.unpack_from('<4i',c.mem,c.img.addr('Printer::layers'))
    assert layer()==LAYERS
    c.symput(TICK,1)
    period(c)
    line = plan.command(c,100,'X',65.25,1/8,150)
    assert c.get(line+4,4)==38 and c.get(line+16,4)==35 and c.get(ECMP,4)==RATIO
    retract = plan.command(c,101,'',0,0,300)
    assert c.get(retract+16,4)==35 and not c.get(retract+3)&8
    plan.command(c,102,'Z',2.50,None,300)
    assert layer()==PENDING
    def suffix():
        if when=='down':
            plan.command(c,103,'Z',2.25,None,300)
            assert layer()==LAYERS
        prime = plan.command(c,103+int(when=='down'),'',0,1/8,300)
        assert c.get(prime+16,4)==35 and c.get(prime+3)&8 and not c.get(prime+3)&0x70
        assert layer()==(LAYERS if when=='down' else NEXT)
        if when!='down':
            plan.command(c,104,'Z',2.25,None,300)
            assert layer()==(2880,3200,2880,320)
    shape = bytes(c.mem[line:line+65])
    if when!='late':
        suffix()
    assert bytes(c.mem[line:line+65])==shape
    plan.activate(c,True)
    motor = 0
    for j in range(38):
        assert c.get(plan.ACTIVE,2)==line
        plan.perform(c)
        assert [(a,b) for a,b,_ in c.edges]==[('X',1),('X',0)]
        motor += compare(c)
        if not j:
            assert c.get(ECMP+4,4)==RATIO
            c.symput(TICK,1)
            c.edges.clear()
            c.setpair(24,0)
            c.execute(c.img.find('Commands::checkForPeriodicalActions('))
            assert 0x9ec8 in {pc for pc,_,_ in c.trace}
            assert not c.symget(TICK) and c.get(ECMP+4,4)==RATIO
            assert not c.edges and c.symget('Printer::zMotion',4,4)==2880
            assert c.get(ECMP,4)==(0 if when=='early' else RATIO)
    if when=='late':
        suffix()
    assert not c.get(plan.ACTIVE,2) and c.get(plan.COUNT)==4
    assert c.symget('Printer::xyMotion',4)==9943 and c.symget('Printer::zMotion',4)==2880
    assert motor==35+(when!='early') and c.state()[:2]==(0,0)
    assert c.get(ECMP+4,4)==RATIO*(1 if when=='early' else 35)%UNIT
    return (motor,c.get(ECMP+4,4),list(layer()))


def test(img,source):
    seed = plan.seed(img,source)
    return {when:run(seed,when) for when in ('early','late','down')}


if __name__=='__main__':
    source,a,b = sys.argv[1:]
    from .images import load
    result = test(load(a,3000),source)
    assert test(load(b,1436),source)==result
    print(json.dumps(result,sort_keys=True))
