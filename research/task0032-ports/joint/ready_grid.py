"""Which first ready TX phases need an extra COMPA delay on X44 #2995?"""
from concurrent.futures import ProcessPoolExecutor
from functools import reduce
from hashlib import sha256
from operator import or_
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import accept, ready_age as s

p = accept.p
f = p.run.front
COMMON = f.chain.COMMON
SITES = (s.THIRD,s.STEP)
AGES = (0,128,256,512,1024,1206,1385,1523)


def bounds(pc,age):
    """Previous B row, inclusive next B timestamps relative to TX."""
    assert pc in SITES and 0<=age<=s.BO_AGE
    n,own,after = (2,2,1) if pc==s.THIRD else (3,177,141)
    # O costs three clocks more than R, but the paired B cannot be
    # flagged until 64 after O. If B was served before the first NOP
    # only O and R remain. With O absent, count all other slots as R.
    assert s.O-s.R<64 and s.O<min(s.B)
    latest = 4096-s.tx.pwm.order.B_MIN-after
    return [(4096-age-own-price-(n-1)*s.R,latest) for price in s.B]


def possible(pc,age):
    grid = f.cost.geometry()
    result = 0
    for q,(lo,hi) in enumerate(bounds(pc,age)):
        result |= grid[(q+1)%4] & s.phase.visible(2,hi) & ~s.phase.visible(2,lo-1)
    assert not result & ~s.possible(s.no_a(pc,age))
    return COMMON & result


def setup(data):
    first = data['linked']['timers']['first']
    # Up through the third NOP, exactly two own clocks. If A never
    # ran, e7ba cannot have selected B. The last possible selection
    # of B is at THIRD. The shortest own path to STEP still has 141.
    assert first[hex(s.THIRD)]['low']==[2,1,0]
    assert first[hex(s.STEP)]['low']==[143,2,1,0]
    assert data['linked']['timers']['ready']['sites'][3]=={hex(s.STEP):177}
    assert p.replay.extend.later_order.B_MIN==232
    return {age:{pc:possible(pc,age) for pc in SITES} for age in AGES}


def requirements(case,split,caps,reviewed):
    proof = p.pwmprice.Proof(p.zmove_select.Proof(caps))
    table = p.grant_clock.restrict(case)
    pairs = {}
    for a,b,n,points in reviewed['timerBounds']['byPair']:
        key = int(a,16),int(b,16)
        if key[0] not in SITES:
            continue
        bad = p.e.rx_tail.rectangles(proof,table,key,split,verify=True)
        assert f.sufficient(f.corners(bad))==tuple(map(tuple,points))
        assert reduce(or_,bad.values(),0).bit_count()==n
        pairs[key] = bad
    return pairs


def partition(conditions,active):
    """Highest failing COMPA bound plus one on each phase, without a T1 floor."""
    masks = {}
    for key,bad in conditions.items():
        for (a,t),bits in bad.items():
            assert 1<=t<=f.LIMIT
            masks[a] = masks.get(a,0) | (bits & active[key[0]])
    accounted = 0
    rows = []
    for a,mask in sorted(masks.items(),reverse=True):
        fresh = mask & ~accounted
        if not fresh:
            continue
        rows.append([a+1 if a<f.LIMIT else None,fresh.bit_count()])
        accounted |= fresh
    rows.append([1,(COMMON & ~accounted).bit_count()])
    assert sum(n for _,n in rows)==COMMON.bit_count()
    return rows[::-1]


def group(args):
    record,split,caps,model,grid = args
    name,tx,first = record[0][:3]
    assert first==1 and model['model']==[name,tx,first]
    output = dict(model=model['model'])
    for case,label in zip(record,p.e.pending.LABELS,strict=True):
        r = model[label]
        pairs = requirements(case,split,caps,r)
        ready = r['firstReady']
        out = []
        for sample in ready['anyOrder']:
            age = sample[0]
            allowed = grid[age]
            # For an unresolved branch with a preceding A, retain all
            # original failing regions even when no-A would be impossible.
            hold = {tuple(int(v,16) for v in x) for x in ready['withA']}
            masks = [reduce(or_,bad.values(),0) & (COMMON if key in hold else allowed[key[0]])
                     for key,bad in pairs.items()]
            total = [sum(bool(x) for x in masks),sum(x.bit_count() for x in masks)]
            assert all(x<=y for x,y in zip(total,sample[-2:],strict=True))
            free = (COMMON & ~reduce(or_,allowed.values(),0)).bit_count()
            assert free>=sample[3]
            counts = partition(pairs,allowed)
            if name=='recent':
                assert not hold and all(a is not None for a,n in counts)
                assert counts[0][1]>=free
            out.append(dict(age=age,open=total,excludedWithoutA=free,
                            requiredWithoutA=counts,withA=ready['withA']))
        assert [x['age'] for x in out]==list(AGES)
        output[label] = out
    return output


def compute(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    script = p.run.digest(Path(__file__))
    raw = accept.accept(*paths,jobs=jobs,refresh=refresh)
    report = accept.checked(raw,p.sources())
    data,prior = p.resume.prepare(*paths,jobs=jobs)
    assert prior['checkpoint']==p.e.pending.DIGEST
    cases,split,caps = data
    grid = setup(report)
    work = [(cases[tuple(m['model'])],split,caps,m,grid) for m in report['models'] if m['model'][2]==1]
    if jobs==1:
        rows = list(map(group,work))
    else:
        with ProcessPoolExecutor(min(jobs,len(work))) as pool:
            rows = list(pool.map(group,work))
    assert len(rows)==4
    if script!=p.run.digest(Path(__file__)) or raw!=accept.accept(*paths,jobs=jobs):
        raise ValueError('Inputs changed during verification')
    result = dict(progress=accept.RESULT,script=script,models=rows,firstGapOnly=True,
                  firstReady=True,conditional=True,physicalAcceptance=False,
                  runHistory=False,releaseProof=False)
    encoded = p.cache.encode(result)+b'\n'
    print('READY_GRID',sha256(encoded).hexdigest(),'releaseProof=False')
    return encoded


if __name__=='__main__':
    p.e.main(compute)
