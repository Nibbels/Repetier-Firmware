"""Variable times and squared rates at each ordered E publication."""
from math import isqrt
from solo_gain_feedback import eligible,rearm,step
from solo_block_envelope import G

# Negative remaining time stands for a held singleton or no outstanding demand.
ZERO={(0,0,0):(-1,(),0,0)}


def add(group,key,remaining,ages,lo,hi):
    assert (remaining>=0)==eligible(*key[1:]) and len(ages)==abs(key[1]) and 0<=lo<=hi
    if key in group:
        left,old,a,b=group[key]
        remaining=max(remaining,left)
        ages=tuple(map(max,old,ages))
        lo,hi=min(lo,a),max(hi,b)
    group[key]=(remaining,ages,lo,hi)


def threshold(old,target,gain):
    # First integer squared speed able to produce at least target.
    # A nonpositive balance may keep the preceding higher lead even
    # when only the ceil of the new product reaches the requested level.
    if not target:
        return 0
    if old[1]<=0 and old[0]>=target:
        return ((target-1)*65536//gain+1)**2
    return ((target*65536+gain-1)//gain)**2


def targets(old,band,a,b,slope):
    if band is None:
        yield step(old,None),a,b
        return
    lo,hi,gain=band
    if slope is not None:
        lo,hi=max(lo,a-slope),min(hi,b+slope)
    if lo>hi:
        return
    start=step(old,isqrt(lo)*gain)[0]
    stop=step(old,isqrt(hi)*gain)[0]
    assert start<=stop
    for lead in range(start,stop+1):
        first=lo if lead==start else threshold(old,lead,gain)
        last=hi if lead==stop else threshold(old,lead+1,gain)-1
        assert first<=last
        yield (lead,old[1]+lead-old[0],old[2]),first,last


def publish(before,band,first,slope):
    after={}
    for old,(left,ages,a,b) in before.items():
        for key,lo,hi in targets(old,band,a,b,slope):
            due=left
            if rearm(old,key,True):
                due=first if eligible(*key[1:]) else -1
            q,p=old[1],key[1]
            keep=min(abs(q),abs(p)) if q*p>0 else 0
            add(after,key,due,ages[:keep]+(0,)*(abs(p)-keep),lo,hi)
    return after


def advance(after,lo,hi,block):
    assert 0<lo<=hi
    before={}
    longest=0
    for key,(left,ages,a0,b0) in after.items():
        l,p,m=key
        if left<0:
            later=tuple(a+hi for a in ages)
            if later:
                longest=max(longest,later[0])
            add(before,key,-1,later,a0,b0)
            continue
        sign=1 if p>0 else -1
        for i,a in enumerate(ages):
            longest=max(longest,a+min(hi,left+i*block))
        # Service in [0,dt). At an exact deadline the pulse may
        # belong to the following interval. Keep the DIR-only path.
        if lo<=left:
            later=tuple(a+min(hi,left) for a in ages)
            add(before,key,left-lo,later,a0,b0)
            if m!=sign:
                add(before,(l,p,sign),left-lo,later,a0,b0)
        setup=2560 if sign!=m else 0
        for n in range(1,len(ages)+1):
            earliest=max(lo,setup+2304*(n-1)+1)
            if earliest>hi:
                break
            debt=p-sign*n
            if debt==0:
                add(before,(l,0,sign),-1,(),a0,b0)
            elif earliest<=left+n*block:
                # The last pulse is no later than dt and left+(n-1)B.
                # Latest deadline and greatest age can use different dt.
                rest=min(block,left+n*block-earliest)
                later=tuple(a+min(hi,left+n*block) for a in ages[n:])
                add(before,(l,debt,sign),rest,later,a0,b0)
    assert before
    return before,longest


def bounds(samples):
    for group in zip(*samples,strict=True):
        counts=[r[2] for r in group]
        gain=group[0][1]
        assert all(g==gain for v,g,dt in group)
        if gain is None:
            assert all(v is None for v,g,dt in group)
            band=None
        else:
            assert 0<gain<65536
            values=[v for v,g,dt in group]
            band=(min(values),max(values),gain)
        yield band,min(counts),max(counts)


def solve(rows,timing,observe=None,*,slope=G):
    first,block,last=(timing[k] for k in ('first','block','drain'))
    assert (first,block,last)==(19585,6666,18530)
    before=ZERO
    age=peak=high=low=left=right=variable=count=0
    for i,(band,lo,hi) in enumerate(rows):
        if observe:
            observe(i,before)
        after=publish(before,band,first,slope)
        count+=int(band is None)
        variable+=int(band is not None and band[0]!=band[1])
        peak=max(peak,len(after))
        for l,p,m in after:
            low=min(low,p)
            high=max(high,p)
            left=min(left,l-p,l)
            right=max(right,l-p,l)
        before,duration=advance(after,lo,hi,block)
        age=max(age,duration)
    if observe:
        observe(i+1,before)
    assert all(l==0 for l,p,m in before)
    residual=sorted({p for l,p,m in before})
    for _,ages,_,_ in before.values():
        for n,a in enumerate(ages):
            age=max(age,a+last+n*block)
    return dict(base=count,events=i+1,variable=variable,maxStates=peak,pending=[low,high],
                physical=[left,right],age=age,residual=residual,
                drain=last+(max(1,max(map(abs,residual)))-1)*block)
