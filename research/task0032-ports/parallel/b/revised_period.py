"""X44 after the deposition-only change. Repeat the compensation time cut."""
import json
import sys

from . import planned as plan, revised, contour_edges, contour_input
from .balance import prepared, ECMP, RATIO, UNIT
from .contour import compare
from .contour_period import TICK, CLOCK, PERIOD, period, publish, initial_service


def timed(seed, early):
    c = plan.start(seed,(65.,40.,2.25),0,0,0,1)
    ref = prepared(seed,1,2880)
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    for k in (mesh,'Printer::layers'):
        x,y = seed.addr(k),seed.sizes[k]
        c.mem[x:x+y] = ref.mem[x:x+y]
    c.symput('Printer::zMotion',1,offset=42)
    assert c.symget(CLOCK)==62
    c.symput(TICK,1)
    period(c)
    a = plan.command(c,100,'X',65.25,.125,150)
    period(c,1)
    assert c.get(a+4,4)==38 and c.get(a+16,4)==35 and c.get(plan.COUNT)==5
    now = pulses = motor = booked = weighted = pwm = 0
    visits = []
    for _ in range(80):
        c.edges.clear()
        c.vector(17)
        until = now+c.get(0x88,2)+1
        if now in (0,100001,200002,300003):
            assert c.cy==722 and until-now==32769 and c.symget('stepperWait',4)==67232
        if now==0:
            z = publish(c,True)
            assert 722+sum(z)+9*400 < 32769
            assert c.get(plan.COUNT)==5 and c.get(ECMP,4)==RATIO
            first = bytes(c.mem[a:a+65])
        if now==300003 and early:
            e = publish(c,False)
            assert 722+sum(e)+1842+9*400 < 32769
            assert c.get(plan.COUNT)==3 and c.get(ECMP,4)==RATIO
            assert bytes(c.mem[a:a+65])==first
        if now==400004:
            assert c.get(plan.ACTIVE,2)==a
        if c.edges:
            assert [(u,v) for u,v,_ in c.edges]==[('X',1),('X',0)]
            pulses += 1
            base = (35*pulses+37)//38
            weighted += (base-booked)*c.get(ECMP,4)
            booked = base
            if pulses==1:
                x1 = c.cy
                assert (now,until)==(484216,526323) and c.state()[:2]==(7,6)
            if pulses==38:
                assert c.state()[:2]==(-6,0) and motor==42-early
            motor += initial_service(c) if pulses==1 else compare(c)
            p,h = c.state()[:2]
            assert motor+p-h==booked+weighted//UNIT
            assert c.get(ECMP+4,4)==weighted%UNIT
            if pulses==38:
                break
        while (pwm+1)*PERIOD < until:
            pwm += 1
            c.edges.clear()
            c.vector(22)
            assert not c.edges and c.cy<=400
            if c.symget(TICK):
                cost = period(c)
                visits.append((pwm,pulses,booked,c.get(ECMP,4),cost,until-pwm*PERIOD))
            elif pwm%39==0 or pwm%391 in (0,196):
                scan = period(c)
                if pwm==78:
                    assert scan==1842
        now = until
    assert [row[0] for row in visits]==[62,125,187,250,312,375,437,500]
    assert visits[0][1:4]==(0,0,RATIO) and visits[1][1:3]==(1,1)
    assert all(row[3]==(0 if early else RATIO) for row in visits[1:])
    assert (pulses,booked,motor,p,h,weighted)==(38,35,36-early,0,0,RATIO*(1 if early else 35))
    assert c.get(plan.COUNT)==1+early and not c.get(plan.ACTIVE,2)
    assert c.symget('Printer::xyMotion',4)==9943
    if not early:
        e = publish(c,False)
    assert c.get(plan.COUNT)==2
    assert x1+192+7*38*64+8*262+7*400 < 125*PERIOD-484216
    assert all(cost+4*400<room for *_,cost,room in visits[:2])
    return dict(x1=x1,z=z,e=e,first=visits[:2],net=motor,remainder=weighted%UNIT)


def controls(seed):
    stops = [contour_input.run(seed,o)['innerStops'] for o in (0,16384,32768)]
    assert stops==[[],[],[1,3,5,7]]
    a,full = contour_edges.run(seed,False)
    b,paused = contour_edges.run(seed,True)
    assert len(a)==len(b)==32 and [r[:2] for r in a]==[r[:2] for r in b]
    difference = [abs(r[2]-s[2]) for r,s in zip(a,b)]
    assert sum(bool(d) for d in difference)==15 and max(difference)==3
    for extra,probe in enumerate((full,paused)):
        assert probe['positive']==[100,60,80,150+extra]
        assert probe['negative']==[100,60,0,89+extra]
        assert probe['pending']==[0] and probe['maxLead']==10-2*extra
        assert probe['last']==((10971,7314,3920),61,61,0,0)
    return dict(innerStops=stops,corners=len(a),maxDifference=max(difference))


def check(img,source):
    seed = plan.seed(img,source)
    active = {name:timed(seed,early) for name,early in [('early',True),('late',False)]}
    return dict(active=active,controls=controls(seed))


if __name__=='__main__':
    source,a,n = sys.argv[1:]
    result = check(revised.load(a,3001),source)
    assert check(revised.load(n,1437),source)==result
    print(json.dumps(result,sort_keys=True))
