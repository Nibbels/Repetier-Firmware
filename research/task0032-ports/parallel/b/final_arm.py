"""Timer0 counter envelope for the last release in a stopped V1 predecessor."""
import json
import sys
from . import planned as plan
from .contour import compare
from .images import lead_open
from .restart_tail import B, FIRST, elapsed, prove, direction_check, PROFILES
from .revised import load


def cost():
    prove()
    for _,_,g,_,stop,_ in PROFILES.values():
        direction_check(g,stop)
    assert elapsed(3,1) > FIRST+B
    # q=-3, DIR forward, h=2 before d=1 must already be held with
    # zero wait. Otherwise the direction is known or one pulse suffices.
    fresh = 193+4234+B+1
    same = FIRST-B
    limit = max(fresh+2*B,same+2*B,FIRST+B)
    assert (fresh,same,limit)==(11350,12663,26507)
    assert elapsed(1,0)-limit-1==20830
    return limit


def end(img,warm):
    c = plan.start(img,(33.17,1.27,.56),36/64,-.5,int(not warm))
    slot = plan.command(c,57,'X',33.69,37/64)
    assert c.get(slot+60,4)==80 and c.get(slot+58,2)==71
    assert plan.activate(c,warm)==47338
    for _ in range(79):
        plan.perform(c)
        compare(c)
    assert c.state()==((0,1,70,0,-1,0,5) if warm else (-1,1,70,0,1,0,5))
    return c


def cuts(img,warm):
    base = end(img,warm)
    first = lead_open(img)+2
    assert img.code[first-4][1]=='sei'
    assert img.code[first-2][1:3]==('pop',('r15',))
    assert img.code[first][1:3]==('pop',('r14',))
    results = set()
    for delta in range(256):
        c = plan.hand.Cpu(img)
        c.mem[:] = base.mem
        c.mem[0x46],c.mem[0x47] = 255,(255+delta)%256
        c.mem[0x35] = 2
        plan.perform(c)
        assert not c.get(plan.COUNT) and not c.get(plan.ACTIVE,2)
        assert c.state()==((-1,0,70,0,-1,0,7) if warm else (-2,0,70,0,1,0,7))
        sample, = c.samples
        opened, = [t for pc,t,i in c.trace if pc==first and i]
        assert c.get(0x47)==(255+min(delta,2))%256 and not c.get(0x35)&2
        clear = [t for _,a,x,t in c.events if a==0x35 and x==2]
        arm, = [t for _,a,x,t in c.events if a==0x6e and x==7]
        assert len(clear)==1+int(delta>1) and clear[0]<sample<arm<opened
        if delta>1:
            assert sample<clear[1]<arm and clear[1]-sample<64
        # A previous compare could be visible at admission. Its selection
        # can only be earlier. The probe itself costs at most one clock.
        deadline = 1+64*(min(delta,2)+1)-(opened-sample)
        assert 0<deadline<=193
        c.edges.clear()
        c.vector(21)
        assert (len(c.edges),c.state()[0],c.state()[4])==((2,0,-1) if warm else (0,-2,-1))
        assert (c.get(0x47)-c.get(0x46))%256==(37 if warm else 41)
        assert c.cy==(233 if warm else 185)
        results.add((min(delta,2), opened-sample, deadline, c.cy-2))
    assert {row[:3] for row in results}=={(0,16,49),(1,16,113),(2,34,159)}
    return sorted(results)


def check(img,source):
    seed = plan.seed(img,source)
    return dict(off=cost(),opening=hex(lead_open(seed)+2),
                pulse=cuts(seed,True),direction=cuts(seed,False))


if __name__=='__main__':
    source,a,b = sys.argv[1:]
    result = check(load(a,3001),source)
    print(result,flush=True)
    assert check(load(b,1437),source)==result
    print(json.dumps(result,sort_keys=True))
