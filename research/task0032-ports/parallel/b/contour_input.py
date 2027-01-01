"""X44. Equal net E, different inner stops when binary32 loses absolute increments."""
import json
import sys
from . import planned as plan
from .images import load
from .contour import compare


def run(seed, origin):
    c = plan.start(seed, (65.,40.,2.25), origin, 0, 0)
    slots = [plan.command(c, 100+j, 'X', 65+(j+1)/16, origin+(j+1)/512)
             for j in range(8)]
    assert len(set(slots))==8 and c.get(plan.COUNT)==12
    coarse = origin==32768
    material = [int(bool(c.get(slot)&8)) for slot in slots]
    steps = [c.get(slot+16,4) for slot in slots]
    gains = [c.get(slot+58,2) for slot in slots]
    assert material==([0,1,1,0]*2 if coarse else [1]*8)
    assert steps==([0,1,1,0]*2 if coarse else [1,0]*4)
    assert gains==([0,143,159,0]*2 if coarse else [75]*8)
    stopped = []
    for j in range(7):
        end, start = c.get(slots[j]+56,2), c.get(slots[j+1]+54,2)
        assert bool(end)==bool(start)
        if not end:
            stopped.append(j+1)
    assert stopped==([1,3,5,7] if coarse else [])
    plan.activate(c, True)
    observed = []
    motor = 0
    for j, slot in enumerate(slots):
        if not c.get(plan.ACTIVE,2):
            assert plan.perform(c)>0 and not c.edges
        assert c.get(plan.ACTIVE,2)==slot
        n = c.get(slot+4,4)
        assert n==9+j%2
        for _ in range(n):
            plan.perform(c)
            assert [a[:2] for a in c.edges]==[('X',1),('X',0)]
            motor += compare(c)
        p, h = c.state()[:2]
        assert motor+p-h==sum(steps[:j+1])
        assert c.get(plan.COUNT)==7-j
        if j<7 and not c.get(plan.ACTIVE,2):
            assert not c.symget('StepExecutor::queuedRate',2)
            observed.append(j+1)
    assert observed==stopped and c.symget('Printer::xyMotion',4)==9981
    assert (p,h,motor)==(0,0,4)
    return dict(base=steps, q16=gains, innerStops=observed, net=motor, pending=p)


def check(img, source):
    seeded = plan.seed(img, source)
    result = {origin:run(seeded,origin) for origin in (0,16384,32768)}
    assert result[0]==result[16384]
    return result


if __name__=='__main__':
    source, a, n = sys.argv[1:]
    result = check(load(a,3000), source)
    assert check(load(n,1436),source)==result
    print(json.dumps(result,sort_keys=True))
