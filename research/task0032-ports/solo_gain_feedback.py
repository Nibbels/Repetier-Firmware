"""Conservative conditional COMPA envelope with state-dependent Q16 feedback.

Use after solo_gain_check. Fix the base and rate-call times, not the lead
decisions. Physical service may vary under the #2995 service assumptions.
"""
from solo_e_levels import direction
from itertools import chain
from bisect import bisect_right


def eligible(p,m):
    return abs(p)>1 or (p!=0 and direction(p)==m)


def step(key,q):
    # q=None denotes one positive nominal publication.
    l,p,m=key
    if q is None:
        return l,p+1,m
    floor=q//65536
    keep=int(q%65536!=0 and l>floor and p<=0)
    return floor+keep,p+(floor+keep-l),m


def advance(states,dt,block):
    assert dt>0
    before={}
    def add(key,remaining):
        assert remaining>=0
        if key not in before or remaining>before[key]:
            before[key]=remaining
    for (l,p,m),left in states.items():
        if not eligible(p,m):
            assert not left
            add((l,p,m),0)
            continue
        sign=direction(p)
        if left>=dt:
            add((l,p,m),left-dt)
            if sign!=m:
                add((l,p,sign),left-dt)
        # No prior cooldown cost is charged. The first possible pulse in
        # this half-open interval may be immediate for an aligned motor.
        setup=0 if m==sign else 40*64
        maximum=min(abs(p),max(0,1+(dt-1-setup)//(36*64)))
        for n in range(1,maximum+1):
            debt=p-sign*n
            if debt==0:
                add((l,0,sign),0)
            elif left+n*block>=dt:
                add((l,debt,sign),min(block,left+n*block-dt))
    assert before
    return before


def rearm(key,new,continuous):
    if key==new:
        return False
    a,b=key[1],new[1]
    return not (continuous and min(abs(a),abs(b))>=2 and a*b>0)


def enumerate_deadlines(before,q,t,end,first,block,continuous):
    """Second construction. Do not merge states with different deadlines.
    Use absolute deadlines, rounded service counts and the latest possible
    time of the last pulse. Ignore cooldown inherited across boundaries.
    """
    dt=end-t
    following=set()
    for old,debt,dir0,due in before:
        if q is None:
            lead=old
            p=debt+1
        else:
            lo=q//65536
            hi=(q+65535)//65536
            lead=lo if debt>0 else min(hi,max(lo,old))
            p=debt+lead-old
        sign=(p>0)-(p<0)
        if p==0 or (abs(p)==1 and dir0!=sign):
            following.add((lead,p,dir0,None))
            continue
        inherited=continuous and ((p>=2 and debt>=2) or (p<=-2 and debt<=-2))
        if p!=debt and not inherited:
            due=t+first
        assert t<=due
        required=0 if end<=due else min(abs(p),(end-due+block-1)//block)
        if required==0:
            following.add((lead,p,dir0,due))
            following.add((lead,p,sign,due))
        setup=2560 if dir0!=sign else 0
        for n in range(max(required,1),abs(p)+1):
            if setup+2304*(n-1)>=dt:
                break
            last=min(end,due+(n-1)*block)
            left=p-n*sign
            following.add((lead,left,sign,last+block if left else None))
    return following


def cross(timing,updates,drain,continuous):
    before={(0,0,0,None)}
    for i,(t,q,_) in enumerate(updates):
        end=updates[i+1][0] if i+1<len(updates) else drain
        before=enumerate_deadlines(before,q,t,end,timing['first'],timing['block'],continuous)
        largest={}
        for lead,p,d,due in before:
            k=(lead,p,d)
            largest[k]=max(largest.get(k,0),0 if due is None else due-end)
        yield largest,len(before)


class Ages:
    """Track a union of missing signed levels, without path correlation."""
    def __init__(self,x,first):
        self.x=x
        self.first=first
        self.since={}
        self.worst=[0,0]
        self.distance=[0,0]

    def update(self,states,base,t,end,block,drain=None):
        # Base plus lead minus debt is the physical E position. A level
        # can become outstanding only at a base or target update.
        latest={}
        for (lead,p,m),left in states.items():
            s=direction(p)
            y=base+lead-p
            for j in range(1,abs(p)+1):
                key=s,s*y+j
                if drain is not None:
                    until=t+drain+(j-1)*block
                elif eligible(p,m):
                    until=min(end,t+left+(j-1)*block)
                else:
                    until=end
                latest[key]=max(latest.get(key,t),until)
        since={}
        for key,until in latest.items():
            start=self.since.get(key,t)
            idx=int(start!=self.first)
            count=bisect_right(self.x,until)-bisect_right(self.x,start)
            self.worst[idx]=max(self.worst[idx],until-start)
            self.distance[idx]=max(self.distance[idx],count)
            if until>=end:
                since[key]=start
        self.since=since


def feed(d,timing,drain,continuous=True):
    first,block=timing['first'],timing['block']
    assert (first,block,timing['drain'])==(19585,6666,18530)
    log=d['eLog']
    base=[t for t,pc,*_ in log['writes'] if pc==0x2d454]
    assert len(base)==896
    args=d['arguments']
    multiplications=[r[2]*r[4] for r in args if r[1]==0x312a8]
    calls=[r for r in args if r[1]==0x2ee78 and r[-1]==17]
    # The timestamp of a potential change is the low-byte store of p.
    # This point exists in the abstract schedule even for a no-op.
    updates=[(t,None,None) for t in base]
    for row,q in zip(calls,multiplications,strict=True):
        updates.append((row[0]+22,q,row))
    updates.sort(key=lambda item:item[0])
    assert updates[-1][0]<drain and updates[-1][1]==0
    pins=[]
    high=False
    for t,b,*_ in d['controls'][1:]:
        assert b&4
        if high:
            assert not b&16
        else:
            pins.append((t,bool(b&16),1 if b&64 else -1))
        high=bool(b&16)
    assert not high and pins[0][0]>updates[0][0]
    # Independent concrete replay. The observed trajectory and its own
    # remaining deadline must be included at every boundary.
    real=(0,0,0)
    reach={real:0}
    left=0
    j=0
    worst=0
    choices=[]
    low=high=posmin=posmax=0
    slack=[]
    previous=None
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    ages=Ages(x,base[0])
    nominal=0
    check=cross(timing,updates,drain,continuous)
    max_set=0
    for i,(t,q,call) in enumerate(updates):
        end=updates[i+1][0] if i+1<len(updates) else drain
        if call is not None:
            assert call[4]==real[0] and call[5]==real[1]&65535
            assert previous is None or t-22>previous
            assert not j or pins[j-1][0]<t-22
        after={}
        for key,remaining in reach.items():
            dest=step(key,q)
            if rearm(key,dest,continuous):
                remaining=first if eligible(*dest[1:]) else 0
            after[dest]=max(remaining,after.get(dest,0))
        nominal+=int(q is None)
        ages.update(after,nominal,t,end,block)
        possible={k[0] for k in after}
        if q is not None and len(possible)>1:
            assert possible=={q>>16,(q>>16)+1}
            choices.append(i)
        l,p,m=real
        new=(l,p+1,m) if q is None else (call[2],p+call[2]-l,m)
        if rearm(real,new,continuous):
            left=first if eligible(*new[1:]) else 0
        assert new in after and after[new]>=left
        start=t
        l,p,m=new
        while j<len(pins) and pins[j][0]<end:
            at,rise,s=pins[j]
            assert start<at and s==direction(p) and eligible(p,m)
            if rise:
                assert s==m and start+left>=at
                slack.append(start+left-at)
                p-=s
                start=at
                left=block if p else 0
            else:
                assert s!=m and abs(p)>=2
                m=s
            j+=1
        if eligible(p,m):
            left-=end-start
        assert left>=0
        real=(l,p,m)
        reach=advance(after,end-t,block)
        verify,size=next(check)
        assert reach==verify,(i,t,reach,verify)
        max_set=max(max_set,size)
        assert real in reach and reach[real]>=left
        worst=max(worst,len(reach),len(after))
        for l,p,m in chain(after,reach):
            low=min(low,p)
            high=max(high,p)
            posmin=min(posmin,l-p)
            posmax=max(posmax,l-p)
        previous=t
    assert all(not l for l,p,m in reach)
    residual=sorted({p for l,p,m in reach})
    limit=timing['drain']+(max(1,max(map(abs,residual)))-1)*block
    assert pins[-1][0]<=drain+limit and real[0]==0
    assert nominal==896 and ages.since.get((1,1)) is None
    ages.update(reach,nominal,drain,drain+limit,block,timing['drain'])
    return dict(age=ages.worst,xCount=ages.distance,pending=[low,high],physicalMinusBase=[posmin,posmax],maxKeys=worst,unmerged=max_set,
                ambiguous=len(choices),residual=residual,drainToLast=limit,
                actualMinSlack=min(slack))
