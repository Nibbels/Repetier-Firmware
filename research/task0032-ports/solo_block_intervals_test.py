"""Small exact rate/time products and separate absolute deadline enumeration."""
from itertools import product
from math import isqrt
from solo_gain_feedback import enumerate_deadlines,step
from solo_block_jitter_test import F,B,levels
from solo_block_intervals import ZERO,threshold,publish,advance,targets,add


def changes():
    checks=0
    for gain in (147,150,152,16384):
        for old,sign in product(range(45),(-1,0,1)):
            key=(old,sign,1)
            for goal in range(1,45):
                edge=threshold(key,goal,gain)
                assert step(key,isqrt(edge)*gain)[0]==goal
                assert step(key,isqrt(edge-1)*gain)[0]==goal-1
                checks+=2
    assert threshold((10,1,1),10,152)==4312**2
    assert threshold((10,0,1),10,152)<4312**2
    return checks


def covers(table,key,due,openings,x,t):
    left,ages,a,b=table[key]
    assert a<=x<=b
    assert left==-1 if due is None else left>=due-t>=0
    assert all(age>=t-start for age,start in zip(ages,openings,strict=True))


def exact(spec,slope):
    # states here have one integer energy, absolute time, an unmerged
    # deadline and an opening time for each pending signed position.
    actual={(0,0,0,None,(),0,0)}
    base=visits=0
    merged=ZERO
    for band,short,long in spec:
        future=set()
        changed=publish(merged,band,F,slope)
        merged,longest=advance(changed,short,long,B)
        for lead,p,m,due,openings,x,t in actual:
            history=dict(zip(levels(lead+base,p),openings,strict=True))
            values=[x] if band is None else range(band[0],band[1]+1)
            for y in values:
                if abs(x-y)>slope:
                    continue
                q=None if band is None else isqrt(y)*band[2]
                raw=lead if q is None else q//65536
                current=raw+int(q is not None and q%65536!=0 and raw<lead and p<=0)
                target=base+int(q is None)+current
                pending=target-(base+lead-p)
                opened=tuple(history.get(k,t) for k in levels(target,pending))
                holds=pending==0 or (abs(pending)==1 and pending!=m)
                keeps=pending==p or (p*pending>0 and min(abs(pending),abs(p))>=2)
                limit=None if holds else due if keeps else t+F
                covers(changed,(current,pending,m),limit,opened,y,t)
                for dt in range(short,long+1):
                    end=t+dt
                    for i,start in enumerate(opened):
                        last=end if limit is None else min(end,limit+i*B)
                        assert last-start<=longest
                    destinations=enumerate_deadlines({(lead,p,m,due)},q,t,end,F,B,True)
                    for new,b,d,next_due in destinations:
                        assert current==new
                        started=tuple(history.get(k,t) for k in levels(target,b))
                        covers(merged,(new,b,d),next_due,started,y,end)
                        future.add((new,b,d,next_due,started,y,end))
                        visits+=1
        assert future
        base+=int(band is None)
        actual=future
    return visits


def controls():
    k=(4,2,1)
    group={}
    add(group,k,31,(7,3),23,26)
    add(group,k,24,(8,2),21,28)
    assert group[k]==(31,(8,3),21,28)
    for bad in ((30,(8,3),21,28),(31,(8,2),21,28),(31,(8,3),21,27)):
        try:
            covers({k:bad},k,131,(92,97),28,100)
        except AssertionError:
            continue
        raise AssertionError(('accepted damaged bound',bad))
    assert not list(targets(k,(38,40,150),21,28,9))
    assert len(list(targets(k,(38,40,150),21,28,10)))==1


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    controls()
    a,b,c=(15,17,16384),(34,36,16384),(63,65,16384)
    t=(None,1,2)
    rows=[exact([t,(a,2559,2561),(b,2303,2305),t,(a,F-1,F+1)],18),
          exact([(b,F-1,F+1),(c,B-1,B+1),t,(b,2559,2561)],35),
          exact([(c,2560,2561),((0,0,16384),2304,2305),t,(a,B,B+1)],64)]
    print(changes(),'threshold sides',rows,sum(rows),'successors, 3 rejected changes')
