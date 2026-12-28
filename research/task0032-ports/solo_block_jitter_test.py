"""Small exact time grids to check the publication-interval overapproximation."""
from itertools import accumulate,product
from solo_block_jitter import ZERO,merge,publish,interval
from solo_gain_feedback import enumerate_deadlines

F,B=19585,6666


def levels(total,pending):
    sign=1 if pending>0 else -1
    return [(sign,total-pending+sign*i) for i in range(1,abs(pending)+1)]


def contains(states,key,due,age):
    last,earliest=states[key]
    assert (due or 0)<=last
    assert len(earliest)==len(age) and all(t<=u for t,u in zip(earliest,age))


def sample(gaps,values):
    # Compare every fixed schedule at integer displacements -1, 0, +1
    # against one merged sequence. Retain all distinct absolute deadlines
    # and signed physical positions in the independent computation.
    assert len(gaps)==len(values)
    times=list(accumulate(gaps,initial=30000))
    united={ZERO:(0,())}
    targets=[]
    for a,b,v in zip(times[:-1],times[1:],values,strict=True):
        after=publish(united,v,a,1,F)
        united=interval(after,a,b,1,B)
        targets.append((after,united))
    schedules=visits=0
    for changes in product((-1,0,1),repeat=len(times)):
        when=[a+u for a,u in zip(times,changes)]
        if any(a>=b for a,b in zip(when,when[1:])):
            continue
        schedules+=1
        exact={(0,0,0,None,())}
        base=0
        for (after,united),v,t,end in zip(targets,values,when[:-1],when[1:],strict=True):
            future=set()
            for lead,p,m,due,starts in exact:
                history=dict(zip(levels(lead+base,p),starts,strict=True))
                floor=lead if v is None else v//65536
                current=floor+int(v is not None and v%65536!=0 and floor<lead and p<=0)
                total=base+int(v is None)+current
                pending=total-(base+lead-p)
                opened=tuple(history.get(k,t) for k in levels(total,pending))
                changed=p!=pending
                held=pending==0 or (abs(pending)==1 and pending!=m)
                inherited=p*pending>0 and min(abs(p),abs(pending))>=2
                limit=None if held else due if not changed or inherited else t+F
                contains(after,(current,pending,m),limit,opened)
                old={(lead,p,m,due)}
                successors=enumerate_deadlines(old,v,t,end,F,B,True)
                # A late branch can be inconsistent with the next deadline.
                for new,q,direction,deadline in successors:
                    assert new==current
                    at=tuple(history.get(k,t) for k in levels(total,q))
                    contains(united,(new,q,direction),deadline,at)
                    future.add((new,q,direction,deadline,at))
                    visits+=1
            base+=int(v is None)
            assert future
            exact=future
    return schedules,visits


def edges():
    # A pulse may occur before its deadline. The residual deadline is
    # last+B. A fully paid path remains possible even after that time.
    aligned={(0,2,1):(10,(1,2))}
    assert interval(aligned,3,15,0,B)=={(0,1,1):(10+B,(2,))}
    paid=interval(aligned,3,11+B,0,B)
    assert paid=={(0,0,1):(0,())}
    fresh={(0,2,-1):(30000,(1,2))}
    same=interval(fresh,3,2563,0,B)
    assert set(same)=={(0,2,-1),(0,2,1)}
    assert (0,1,1) in interval(fresh,3,2563,1,B)
    assert (0,0,1) not in interval(fresh,3,4867,0,B)
    assert (0,0,1) in interval(fresh,3,4868,0,B)
    assert publish(aligned,0,5,1,F)==aligned
    dest={}
    merge(dest,(2,2,1),500,(2,3))
    merge(dest,(2,2,1),450,(1,4))
    assert dest=={(2,2,1):(500,(1,3))}
    for bad in ({}, {(2,2,1):(450,(1,3))}, {(2,2,1):(500,(2,3))}):
        try:
            contains(bad,(2,2,1),500,(1,3))
        except (KeyError,AssertionError):
            continue
        raise AssertionError(bad)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    edges()
    cases=[
        ([1,2560,2304,F,B],[None,None,0,3*65536,0]),
        ([F,B,2560,F,2304],[4*65536,0,None,65537,None]),
        ([2400,2304,1,2560,B],[None,65536,0,None,None]),
        ([F,2560,2304,2560,F],[3*65536,0,None,None,0]),
        ([2560,F,B,F+B,B],[None,131071,131071,65535,0]),
    ]
    rows=[sample(*r) for r in cases]
    assert rows==[(486,19413),(729,55350),(486,14202),(729,32481),(729,9261)]
    print('strict schedules and successor comparisons',rows,tuple(map(sum,zip(*rows))))
