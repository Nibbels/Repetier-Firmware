"""X44. Last base/ECMP booking and the terminal X suffix with Advance at I=36."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_capacity_clip as clip, wait_limit as limit

settle, end = limit.settle, limit.end
motion, pair = end.forward, end.pair
ceil, UNIT = end.end.ceil, clip.f.UNIT
B = clip.f.PERIOD
# The target can precede the last nominal compare by 824 clocks.
# Finish even a straddling COMPA, leave one more full period and a strict tick.
CUT = 824+settle.OWN+B+1


def parts(slots):
    """From the terminal step back. Only the oldest line can be partial."""
    yield (slots,)
    for n in range(2,slots):
        for prefix in parts(slots-n):
            yield (n,)+prefix


def suffix(shape,ratio,include):
    # The oldest step is in the budget for a new crossing but not
    # when q is already bounded at its SBI (after the E booking).
    count = (shape[-1]-int(not include))//ratio
    boundaries = set()
    k = 0
    for n in shape[:-1]:
        k += n
        boundaries.add(k)
        count += n//ratio
    # Never credit a boundary. The last period uses the stronger
    # denominator bound, up to the compare, not just to the last SBI.
    elapsed = sum(settle.LAST if j==1 else ceil(end.end.CLOCK,end.speed(j))
                  for j in range(1,sum(shape)) if j not in boundaries)
    return count,elapsed


def envelope(ratio,rate,cap,distance=16,cut=CUT):
    """q at a cut at least T-cut, assuming continued q>=2 until then."""
    if not all(type(x) is int for x in (ratio,rate,cap,distance,cut)) or not (
            ratio>=2 and 0<=rate<=UNIT and cap>=1 and 1<=distance<=16 and 0<cut<settle.LAST):
        raise ValueError('Bad geometry, ECMP, q cap or timing cut')
    prior, fresh = {}, []
    for d in range(distance+1):
        for shape in parts(d+1):
            crossing = d<distance
            k,t = suffix(shape,ratio,crossing)
            if crossing and not k:
                continue
            debit = k+ceil(k*rate,UNIT)
            pulses = end.due(t-cut,B)
            if crossing:
                fresh.append(1+debit-pulses)
            else:
                prior.setdefault(k,[]).append((t,pulses,cap+debit-pulses))
    rows = {k:min(points) for k,points in sorted(prior.items())}
    return dict(longCases=sum(map(len,prior.values())),window=distance,byBookings=rows,
                priorMax=max(v[-1] for v in rows.values()),freshCases=len(fresh),
                freshMax=max(fresh,default=None))


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    old = limit.bounds()
    assert old['targetBeforeNominal']==824 and old['margin']==48
    assert (B,end.FIRST,settle.OWN,CUT)==(6666,19585,262,7753)
    assert settle.LAST-settle.PUBLICATION==27787>max(CUT,end.FIRST+824)
    assert CUT-settle.OWN-B==825
    out = {}
    for r,rate,cap in ((3,1684808,11),(5,UNIT,12)):
        # The shortest full line has the largest per-booking
        # discount for the terminal slot. Longer lines only help.
        assert clip.allowance('X',r,1)==rate
        assert clip.bound([('X',r,1,rate)],repeat=True)==(cap,0)
        data = envelope(r,rate,cap)
        assert data['longCases']==1597 and data['freshMax']<=1 and data['priorMax']<=1
        out[r] = dict(ecmp=rate,cap=cap,**data)
    assert envelope(3,1684808,11,15)['priorMax']==2
    assert envelope(3,419431,11,15)['priorMax']==1
    return dict(beforeNominal=CUT,profiles=out,oldReverseMargin=old['margin'],
                advanceInterval=36,positiveAtReleaseOnlyHeld=True)


def trial(img,e,gain,count,extra):
    """Last three X slots, one correction-only call, then the pending Z visit."""
    n = 30
    q = img.addr('PrintLine::queue')
    assert q==0xc63 and img.addr('StepExecutor::stepErrors')+16==0x688
    h = 2 if gain else 0
    c = motion.hand.Cpu(img,q=-h,lead=h,direction=1)
    rem = UNIT-extra*clip.f.AUTO if extra else 0
    # Same runnable X slot and correction target for both queue lengths.
    # Initial error after N-3 accepted slots, zero original E phase.
    for a,v,w in ((0x168b,q,2),(0x168e,count,1),(0x168f,count,1),(q+2,0 if e<n else 3,1),
                  (q+3,0x99,1),(q+4,n,4),(q+16,e,4),(q+60,3,4),(q+52,14939,2),
                  (q+48,228570,4),(q+58,gain,2),(0x6a3,914280,4),(0x6a7,489,4),
                  (0x6ab,956,2),(0x78c,1171,2),(0x790,0xffff,2),(0x688,n//2,4),
                  (0x694,(3*e)%n,4),(0x798,n,4),(0x7da,clip.f.AUTO,4),(0x7de,rem,4),
                  (0x6b1,38000,4),(0xa46,1000,4),(0xa4e,1000,4),(0x78b,1,1),
                  (0x88,1000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),
                  (0x488,1,1),(0x484,320,2),(0x46a,-400,4),(0x462,1000,4),
                  (0x20d,15,1),(0x208,0,4),(motion.hand.E+4,70,1)):
        c.put(a,v,w)
    added = []
    for left,top in ((3,19608),(2,30407),(1,16930),(1,1000),(0,3000)):
        assert c.get(q+60,4)==left and c.get(0x694,4)==left*e%n
        p,h = c.state()[:2]
        c.vector(17)
        pcs = [pc for pc,_,_ in c.trace]
        assert c.get(0x88,2)==top and 0x3109e in pcs
        if top in (16930,3000):
            assert c.state()[:2]==(p,h) and c.get(q+60,4)==left
            assert c.get(0x694,4)==left*e%n and c.get(0x7de,4)==rem
            assert not {0x2d31c,0x2d450,0x2d4f0,0x2d65e,0x2ee78}.intersection(pcs)
            assert (0xec26 in pcs)==(0xecda in pcs)==(top==3000)
            continue
        base = left*e//n-(left-1)*e//n
        carry,rem = divmod(rem+base*clip.f.AUTO,UNIT)
        added.append(base+carry)
        assert c.get(q+60,4)==left-1 and c.get(0x694,4)==(left-1)*e%n
        assert c.get(0x7de,4)==rem and c.get(0xa4e,4)==1004-left
        assert pcs.count(0x2d450)==base and pcs.count(0x2d4f0)==carry
        assert pcs.index(0x2d31c)<pcs.index(0x2d65e)<pcs.index(0x2d94a)
        if base:
            assert pcs.index(0x2d450)<pcs.index(0x2d65e)
        if carry:
            assert pcs.index(0x2d450)<pcs.index(0x2d4f0)<pcs.index(0x2d65e)
        target = {3:956,2:676,1:0}[left]*gain
        new = settle.release.lead(target,h,p+base+carry)
        assert c.state()[:2]==(p+base+carry+new-h,new)
        if left==1:
            assert 0x2d0a2 in pcs and 0x2d108 in pcs
            assert not c.get(0x168b,2) and c.get(0x168f)==count-1
        else:
            assert 0x2d9a6 in pcs and c.get(0x221,4)==(19608 if left==3 else 47338)
            # Complete the isolated eligible E services. No elapsed time model.
            for _ in range(5):
                if c.state()[-1]==5:
                    break
                motion.interval.compare(c,36)
            assert c.state()[-1]==5
    assert 30407+1+16930==47338
    assert bool(added[-1])==(e==n)
    assert bool(added[-2])==(2*e>=n)
    pending = c.state()[0]
    if pending==2:
        assert (e,gain,extra)==(n,0,3)
        assert [motion.interval.compare(c,36) for _ in range(3)]==[1,1,0]
        assert c.state()[0]==0 and c.state()[-1]==5
    return tuple(added),pending


def evaluate(root,inputs):
    files = motion.sense.sources(root)
    motion.anchors(files)
    order = motion.mesh.ordered
    order(files,'Motion.cpp','delta[X_AXIS] > delta[E_AXIS]', 'primaryAxis = X_AXIS;',
          'delta[Z_AXIS] > delta[E_AXIS]', 'primaryAxis = E_AXIS;', 'stepsRemaining = delta[primaryAxis];')
    order(files,'StepExecutor.h','value[3] = 0;', 'bool advanceQueued(',
          'int32_t next = value[axis] - delta;', 'const bool pulse = next < 0;',
          'next += primarySteps;', 'value[axis] = next;')
    order(files,'StepExecutor.cpp','stepErrors[FOR_QUEUE].start(queuedPrimarySteps);',
          'errors.advanceQueued(E_AXIS,','if (doESteps) {','Printer::extrusionOutput.addSteps(dir);',
          'Printer::extrusionCompensation.addBaseStep(forward)','Printer::extrusionOutput.addSteps(dir);',
          'Printer::startXStep(dir);','move->stepsRemaining--;')
    rows = {(e,gain,count,extra):trial(inputs[1],e,gain,count,extra)
            for e,gain,count,extra in product(range(1,31),(0,152),(1,2),range(4))}
    assert len(rows)==480
    assert rows[10,152,1,1]==((2,0,0),-2)
    assert rows[16,152,1,1]==((0,2,0),-1)
    assert rows[30,0,1,3]==((1,1,2),2)
    assert all(v==rows[e,gain,1,extra] for (e,gain,_,extra),v in rows.items())
    assert all(p<=0 for (e,*_),(_,p) in rows.items() if e<30)
    assert sum(a[-1]==2 for a,p in rows.values())==4 and sum(p==2 for a,p in rows.values())==2
    return dict(cases=len(rows),timer1=5*len(rows),finalBase=sum(bool(a[-1]) for a,p in rows.values()),
                finalCarry=sum(a[-1]==2 for a,p in rows.values()),
                finalTwoPositive=sum(p==2 for a,p in rows.values()))


def check(root,*paths,jobs=4,graph=False):
    proof = bounds()
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    first,pcs = rows[0]
    assert {0x2d450,0x2d4f0,0x2d65e,0x2d0a2,0xec26,0xecda}<=set(pcs)
    if graph:
        with redirect_stdout(sys.stderr):
            verified = clip.check(Path(root).resolve(),Path(paths[0]).resolve())
        assert verified['bounds']['X']==[[3,1684808,11],[5,UNIT,12]]
    return dict(proof=proof,builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),
                perImage=first,conditional=True,prepared=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False,graphRechecked=graph)


if __name__=='__main__':
    args = ArgumentParser(description=__doc__)
    args.add_argument('source')
    args.add_argument('images',nargs=4)
    args.add_argument('--graph',action='store_true')
    a = args.parse_args()
    print(json.dumps(check(a.source,*a.images,graph=a.graph),sort_keys=True))
