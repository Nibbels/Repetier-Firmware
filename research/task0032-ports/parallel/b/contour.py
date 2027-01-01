"""X44. Last fade layer with identical geometry but different planning progress."""
import json
import struct
import sys

from . import planned as plan
from .balance import prepared, RATIO, ECMP, UNIT
from .images import load

JOB = (('X',65.75,1), ('Y',40.75,2), ('X',65,3), ('Y',40,4), ('Z',2.50,4), ('X',65.75,5))
CORNERS = ((10019,6095), (10019,6209), (9905,6209), (9905,6095))
LAYERS = (0,2880,2560,320)
PENDING = (3200,2880,2560,320)
NEXT = (0,3200,2880,320)


def publish(c, j):
    axis, target, e = JOB[j]
    slot = plan.command(c, 100+j, axis, target, e/32, 300 if axis=='Z' else 5880)
    assert c.get(slot+16,4)==(9,9,8,9,0,9)[j]


def refresh(c, layers):
    assert struct.unpack_from('<4i', c.mem, c.img.addr('Printer::layers'))==layers
    assert c.symget('Printer::zMotion',4)==c.symget('Printer::zMotion',4,4)==2880
    rest = c.get(ECMP+4,4)
    c.execute(c.img.find('recalculateZCompensation('))
    assert c.symget('Printer::zMotion',4,16)==0 and c.get(ECMP+4,4)==rest
    assert c.get(ECMP,4)==(0 if layers==NEXT else RATIO)


def compare(c):
    emitted = 0
    for _ in range(32):
        if c.state()[-1]==5:
            return emitted
        c.edges.clear()
        c.vector(21)
        if c.edges:
            (a, high, rise), (b, low, fall) = c.edges
            assert a==b=='E0' and (high,low,fall-rise)==(1,0,31)
            emitted += 1 if c.mem[0x22] & 64 else -1
    raise AssertionError('E service did not settle')


def run(seed, early):
    c = plan.start(seed, (65.,40.,2.25), 0, 0, 0)
    # Copy only the prepared mesh and PrintLayers. Use the actual G1 planner
    # and published queue for all changes after this resting prehistory.
    ref = prepared(seed,1,2880)
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    for k in (mesh, 'Printer::layers'):
        x,y = seed.addr(k),seed.sizes[k]
        c.mem[x:x+y] = ref.mem[x:x+y]
    c.symput('Printer::zMotion',1,offset=42)
    refresh(c, LAYERS)
    for j in range(5):
        publish(c,j)
    refresh(c, PENDING)
    # Four warmup entries, then the four sides. The advance planning of Z
    # alone does not consume any material or replace the layer pair.
    shape = bytes(c.mem[plan.Q+4*65:plan.Q+8*65])
    if early:
        publish(c,5)
    assert bytes(c.mem[plan.Q+4*65:plan.Q+8*65])==shape
    layer = NEXT if early else PENDING
    refresh(c, layer)
    assert plan.activate(c,True)==47338
    motor = 0
    rows = []
    for side, (x,y) in enumerate(CORNERS):
        before = c.get(plan.COUNT)
        for _ in range(114):
            plan.perform(c)
            (a,high,rise),(b,low,fall) = c.edges
            assert a==b=='XY'[side%2] and (high,low)==(1,0) and fall>rise
            motor += compare(c)
        assert before-c.get(plan.COUNT)==1
        assert struct.unpack_from('<4i', c.mem, seed.addr('Printer::xyMotion'))==(x,y,x,y)
        base = (9,18,26,35)[side]
        extra, remainder = divmod(base*(0 if early else RATIO), UNIT)
        assert c.get(ECMP+4,4)==remainder
        p,h = c.state()[:2]
        assert p-h==base+extra-motor
        rows.append((motor,p,h,remainder))
        refresh(c, layer)
    assert (p,h)==(0,0) and motor==35+int(not early)
    if not early:
        publish(c,5)
        refresh(c, NEXT)
    assert c.get(plan.COUNT)==2 and not c.get(plan.ACTIVE,2)
    return rows


def check(img, source):
    seed = plan.seed(img, source)
    return {name:run(seed,early) for name,early in [('early',True), ('late',False)]}


if __name__=='__main__':
    source, a, n = sys.argv[1:]
    result = check(load(a,3000), source)
    assert check(load(n,1436),source)==result
    print(json.dumps(result,sort_keys=True))
