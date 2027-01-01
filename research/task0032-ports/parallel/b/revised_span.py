"""X44. Last fade layer, 20 mm XY deposition for 1 mm filament."""
import json
import sys
from unittest.mock import patch
from . import planned as plan, revised
from .balance import prepared, ECMP, RATIO, UNIT
from .contour import compare
from .contour_period import TICK, PERIOD, period


def append(c,z):
    original = plan.linked.CPU.run
    costs = []
    def measured(cpu,*args):
        original(cpu,*args)
        costs.append(cpu.cy)
    with patch.object(plan.linked.CPU,'run',measured):
        if z:
            plan.command(c,101,'Z',2.50,1,300)
        else:
            plan.command(c,102,'X',105,2,150)
    assert len(costs)==1
    cost = costs[0]+period(c,1)
    assert cost+722+9*400+1842 < 32769
    return cost


def run(seed, early, finish=None):
    c = plan.start(seed,(65.,40.,2.25),0,0,0,1)
    ref = prepared(seed,1,2880)
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    for k in (mesh,'Printer::layers'):
        x,y = seed.addr(k),seed.sizes[k]
        c.mem[x:x+y] = ref.mem[x:x+y]
    c.symput('Printer::zMotion',1,offset=42)
    c.symput(TICK,1)
    period(c)
    a = plan.command(c,100,'X',85,1,150)
    period(c,1)
    assert c.get(a+4,4)==3047 and c.get(a+16,4)==280
    assert (c.get(a+52,2),c.get(a+58,2))==(380,120)
    pwm = now = motor = 0
    visits = []
    while now < 526323:
        c.edges.clear()
        c.vector(17)
        until = now+c.get(0x88,2)+1
        if now in (0,300003):
            assert c.cy==722 and until-now==32769
        if now==0:
            zcost = append(c,True)
            first = bytes(c.mem[a:a+65])
        if now==300003 and early:
            ecost = append(c,False)
            assert bytes(c.mem[a:a+65])==first and c.get(ECMP,4)==RATIO
        if c.edges:
            assert now==484216 and until==526323
            assert [(u,v) for u,v,_ in c.edges]==[('X',1),('X',0)]
            motor += compare(c)
            assert motor==1 and c.get(ECMP+4,4)==RATIO
        while (pwm+1)*PERIOD < until:
            pwm += 1
            c.edges.clear()
            c.vector(22)
            assert not c.edges and c.cy<=400
            if c.symget(TICK):
                cost = period(c)
                assert cost+4*400 < until-pwm*PERIOD
                visits.append((pwm,c.get(ECMP,4)))
            elif pwm%39==0:
                assert period(c)<=1842
        now = until
    ratio = 0 if early else RATIO
    assert visits==[(62,RATIO),(125,ratio)] and now==526323 and motor==1
    # From X2 onward, execute each slot and its E service in order.
    # No timing or PWM replay on the remaining constant-depth plateau.
    for i in range(2,3048):
        plan.perform(c)
        assert [(u,v) for u,v,_ in c.edges]==[('X',1),('X',0)]
        motor += compare(c)
        base = (280*i+3046)//3047
        extra,rest = divmod(RATIO+(base-1)*ratio,UNIT)
        assert c.state()[:2]==(0,0) and motor==base+extra and c.get(ECMP+4,4)==rest
        if i in (1524,3047):
            c.execute(0x7442)
            assert c.get(ECMP,4)==ratio and c.get(ECMP+4,4)==rest
    assert c.get(plan.COUNT)==1+early and not c.get(plan.ACTIVE,2)
    assert c.symget('Printer::xyMotion',4)==c.symget('Printer::xyMotion',4,8)==12952
    if not early:
        ecost = append(c,False)
    assert (motor,rest)==((280,RATIO) if early else (293,UNIT-112))
    row = dict(net=motor,rest=rest,costZ=zcost,costE=ecost)
    if finish is not None:
        row["end"] = finish(c,motor,rest)
    return row


def check(img,source):
    seed = plan.seed(img,source)
    return {name:run(seed,early) for name,early in [('early',True),('late',False)]}


if __name__=='__main__':
    source,a = sys.argv[1:]
    print(json.dumps(check(revised.load(a,3001),source),sort_keys=True))
