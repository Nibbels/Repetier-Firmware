"""Earliest base, lead and executable request on the four buffered V1 restarts."""
from itertools import product
import json
import sys

from .images import lead_store_end, lead_open, load
from .planned import (seed, start, command, activate, perform, E, UNITS, MAX_RATIO)
from joint.solo_host_job import MOVES

# Accepted packet, preceding M105s, signed travel, steps, gain, first rate with lead.
ROWS = ((59, (58,), 'X', 79, 4, 72, 911),
        (56, (53,54,55), 'Y', -63, 5, 91, 721),
        (48, (), 'Y', 62, 4, 92, 713))


def check(img, row, warm, extra, delta):
    number, polls, axis, distance, amount, gain, threshold = row
    ix = number-16-len(polls)
    coords = {}
    for letter, v, _ in MOVES[:ix]:
        coords[letter] = v/100
    key, v, e = MOVES[ix]
    assert axis==key and MOVES[ix-1][-1]==e-1
    # E=1/64 mm -> 35/8 steps, ties to the larger step with carry in [-.5,.5).
    carry = ((e-1)*35+4)%8/8-.5
    c = start(img, tuple(coords[k] for k in 'XYZ'), (e-1)/64, carry, 0 if warm else 1)
    addr = command(c, number, axis, v/100, e/64)
    index = 'XY'.index(axis)
    assert c.get(addr+2)==index and c.get(addr+4+4*index,4)==abs(distance)
    assert bool(c.get(addr+3) & (1<<index)) == (distance>0)
    assert c.get(addr+16,4)==amount and c.get(addr+58,2)==gain
    assert (65535//gain)+1==threshold and c.get(addr+48,4)==228570
    assert c.get(addr+52,2)>=956
    # Only for the negative control prepare the first ECMP carry into the next unit.
    comp = 'Printer::extrusionCompensation'
    c.symput(comp, MAX_RATIO, 4)
    c.symput(comp, UNITS-MAX_RATIO-1+extra, 4, 4)
    c.put(0x46, 158)
    c.put(0x47, (158+delta)%256)
    assert activate(c, warm)==47338
    assert c.state()==(0,0,70,0,-1,0,5)
    assert perform(c)==19608
    assert c.symget('StepExecutor::queuedRate',2)==676
    assert c.state()==(1+extra,0,70,0,-1,0,5+2*extra)
    assert c.symget(comp,4,4)==(0 if extra else UNITS-1)
    [(a,high,rise),(b,low,fall)] = c.edges
    assert a==b==axis and (high,low)==(1,0)
    stores = [t for _,addr0,_,t in c.events if addr0==E]
    assert len(stores)==1+extra and max(stores)<rise
    if not extra:
        assert perform(c)==15045
        assert c.symget('StepExecutor::queuedRate',2)==956
        assert c.state()==(2,1,70,0,-1,0,7)
        [(a,high,rise),(b,low,fall)] = c.edges
        assert a==b==axis and (high,low)==(1,0)
        [(pc,t)] = [(pc,t) for pc,addr0,_,t in c.events if addr0==E]
        assert pc==lead_store_end(c.img) and fall<t
        assert any(p==lead_open(c.img) and state for p,_,state in c.trace)
    assert c.get(0x47)==(158+(delta if delta<=1 else 2))%256
    assert c.state()[0]==2
    c.edges.clear()
    c.vector(21)
    assert c.state()==(2,1-extra,70,0,1,0,7) and not c.edges
    assert (c.get(0x47)-c.get(0x46))%256==41
    c.vector(21)
    assert c.state()==(1,1-extra,70,0,1,0,7)
    assert [(a,b) for a,b,_ in c.edges]==[('E0',1),('E0',0)]
    assert c.edges[1][2]-c.edges[0][2]==31
    return (number,warm,c.get(addr+52,2),1 if extra else 2)


def evaluate(img, root):
    prepared = seed(img, root)
    cases = list(product(ROWS, (False,True), (0,1), (0,1,2,255)))
    rows = sorted({check(prepared,*case) for case in cases})
    assert len(rows)==12
    return dict(preparedCases=len(cases), nWarmMaxSlot=rows,
                firstBasePeriod=47338, secondPeriod=19608, continuousTime=False)


if __name__=='__main__':
    source, arduino, native = sys.argv[1:]
    a = evaluate(load(arduino,3000), source)
    assert evaluate(load(native,1436), source)==a
    print(json.dumps(a,sort_keys=True))
