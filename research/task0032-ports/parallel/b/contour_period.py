"""X44. Queue lookahead, AVR periodic callback and the last ECMP layer.

Project Timer1 TOPs and one uninterrupted COMPB phase onto a common axis.
No cycle-exact interleaving or claims about a full commandLoop from reset.
"""
import json
import struct
import sys
from unittest.mock import patch

from . import planned as plan
from .balance import prepared, RATIO, ECMP, UNIT
from .contour import compare, LAYERS, PENDING, NEXT
from .images import load

TICK = '(anonymous namespace)::compensationTick'
CLOCK = '__vector_22::compensationCountdown'
PERIOD = 64*64


def period(c, state=0):
    """Call the whole helper with NotBusy (idle host) or Processing (after G1)."""
    due = c.symget(TICK)
    previous = c.get(ECMP,4)
    rest = c.get(ECMP+4,4)
    c.edges.clear()
    c.setpair(24,state)
    c.execute(c.img.find('Commands::checkForPeriodicalActions('))
    pcs = [pc for pc,_,_ in c.trace]
    assert pcs.count(0x9ec8)==pcs.count(0x7442)==due and not c.symget(TICK)
    assert c.get(ECMP+4,4)==rest and not c.edges and c.sp==0x21ff
    assert c.symget('Printer::zMotion',4)==c.symget('Printer::zMotion',4,4)==2880
    assert not c.symget('Printer::zMotion',4,16)
    if due:
        layers = struct.unpack_from('<4i',c.mem,c.img.addr('Printer::layers'))
        assert layers in (LAYERS, PENDING, NEXT)
        assert c.get(ECMP,4)==(0 if layers==NEXT else RATIO)
    else:
        assert c.get(ECMP,4)==previous
    return c.cy


def publish(c, z):
    """Observe dispatcher cycles without changing its state or instructions."""
    times = []
    original = plan.linked.CPU.run

    def timed(cpu,*args):
        original(cpu,*args)
        times.append(cpu.cy)

    with patch.object(plan.linked.CPU,'run',timed):
        if z:
            b = plan.command(c,101,'Z',2.50,.125,300)
        else:
            b = plan.command(c,102,'X',65.50,.25,150)
    assert len(times)==1 and (c.get(b+12,4),c.get(b+16,4))==((320,0) if z else (0,35))
    assert struct.unpack_from('<4i',c.mem,c.img.addr('Printer::layers'))==(PENDING if z else NEXT)
    return times[0],period(c,1)


def initial_service(c):
    assert (c.mem[0x47]-c.mem[0x46])%256<=2
    for i in range(8):
        c.edges.clear()
        c.vector(21)
        assert c.cy<=262
        if i<7:
            assert [(u,v) for u,v,_ in c.edges]==[('E0',1),('E0',0)]
            assert c.state()[4]==1 and (c.mem[0x47]-c.mem[0x46])%256==37
        else:
            assert not c.edges and c.state()[-1]==5
    return 7


def run(seed, early):
    c = plan.start(seed,(65.,40.,2.25),0,0,0,1)
    ref = prepared(seed,1,2880)
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    for k in (mesh,'Printer::layers'):
        x,y = seed.addr(k),seed.sizes[k]
        c.mem[x:x+y] = ref.mem[x:x+y]
    c.symput('Printer::zMotion',1,offset=42)
    assert c.symget(CLOCK)==62
    # A previous update at the resting XY position. All subsequent
    # compensation flags come from the actual PWM vector.
    c.symput(TICK,1)
    period(c)
    a = plan.command(c,100,'X',65.25,.125,150)
    period(c,1)
    assert c.get(plan.COUNT)==5
    assert c.get(a+4,4)==38 and c.get(a+16,4)==35
    assert struct.unpack_from('<4i',c.mem,c.img.addr('Printer::layers'))==LAYERS
    now = pulses = motor = booked = weighted = pwm = 0
    timeline, warmups, prices = [], [], {}
    while pulses<38:
        c.edges.clear()
        before = c.get(plan.COUNT)
        c.vector(17)
        top = c.get(0x88,2)
        until = now+top+1
        if c.edges:
            assert [(u,v) for u,v,_ in c.edges]==[('X',1),('X',0)]
            pulses += 1
            if pulses==1:
                assert c.cy==1746 and c.state()[:2]==(7,6)
            if pulses==38:
                assert c.state()[:2]==(-6,0)
                final_motor = motor
            base = (35*pulses+37)//38
            weighted += (base-booked)*c.get(ECMP,4)
            booked = base
            motor += initial_service(c) if pulses==1 else compare(c)
            p,h = c.state()[:2]
            assert motor+p-h==booked+weighted//UNIT
            assert c.get(ECMP+4,4)==weighted%UNIT
            if pulses==1:
                assert now==484216 and until==526323 and (motor,p,h)==(7,0,6)
        elif c.get(plan.COUNT)<before:
            warmups.append(now)
            assert top==32768 and c.symget('stepperWait',4)==67232
            assert c.cy==722
            if len(warmups)==1:
                prices['Z'] = publish(c,True)
                assert c.get(plan.COUNT)==5
                first = bytes(c.mem[a:a+65])
            if len(warmups)==4 and early:
                prices['E'] = publish(c,False)
                assert c.get(plan.COUNT)==3 and c.get(ECMP,4)==RATIO
                assert bytes(c.mem[a:a+65])==first
        elif now==400004:
            assert c.get(plan.ACTIVE,2)==a and c.symget('StepExecutor::stepIntervalTicks',4)==84211
        if pulses==38:
            break
        # Order COMPB samples against the nominal T1 compare boundaries.
        # Neither the peripheral counters nor preemption advance in execute().
        while (pwm+1)*PERIOD < until:
            pwm += 1
            c.edges.clear()
            c.vector(22)
            assert not c.edges and c.cy<=400
            if c.symget(TICK):
                cost = period(c)
                timeline.append((pwm,pulses,booked,c.get(ECMP,4),cost,until-pwm*PERIOD))
            elif pwm%39==0 or pwm%391 in (0,196):
                scan = period(c)
                if pwm==78:
                    assert scan==1842
        now = until
    assert warmups==[0,100001,200002,300003]
    assert [row[0] for row in timeline]==[62,125,187,250,312,375,437,500]
    assert timeline[0][1:4]==(0,0,RATIO)
    assert timeline[1][1:3]==(1,1)
    assert all(row[3]==(0 if early else RATIO) for row in timeline[1:])
    assert c.get(plan.COUNT)==1+early and not c.get(plan.ACTIVE,2)
    assert c.symget('Printer::xyMotion',4)==9943 and c.state()[:2]==(0,0)
    assert (booked,motor,weighted)==(35,36-early,RATIO*(1 if early else 35))
    if not early:
        prices['E'] = publish(c,False)
    assert c.get(plan.COUNT)==2
    assert final_motor==42-early
    # Charge one additional scan helper and at most nine PWM bodies.
    assert 722+sum(prices['Z'])+9*400 < 32769
    if early:
        assert 722+sum(prices['E'])+1842+9*400 < 32769
    # Only the first two compensation publications need a local time window.
    for _,_,_,_,cost,room in timeline[:2]:
        assert cost+4*400 < room
    # At X1, one initial arm and seven 37-tick cooldowns. Include a
    # tick for the match and charge entire handlers in addition to waits.
    assert 1746+192+7*38*64+8*262+7*400 < 125*PERIOD-484216
    return dict(periods=timeline,command=prices,net=motor,remainder=weighted%UNIT,lastX=now)


def check(img, source):
    seeded = plan.seed(img,source)
    return {name:run(seeded,early) for name,early in [('early',True), ('late',False)]}


if __name__=='__main__':
    source,a,n = sys.argv[1:]
    result = check(load(a,3000),source)
    assert check(load(n,1436),source)==result
    print(json.dumps(result,sort_keys=True))
