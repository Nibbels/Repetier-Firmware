"""Finite conditional bounds and an independent physical-level ledger.

A target is cumulative base plus current lead. Its sign can change even
with strictly positive base extrusion. Never assign a motor edge to the
oldest pending *command*. A falling target can withdraw part of a demand.
"""
from bisect import bisect_right
from collections import deque


def direction(n):
    return int(n>0)-int(n<0)


def target_bounds(stamps, targets, first, block):
    """Bound signed debt after each target update, for both orientations.

    During a continuous epoch with signed debt >= 2 the service contract
    charges first to the first pulse and block thereafter. At the start
    of such an epoch the previous signed debt is <= 1. Count only pulses
    strictly before the right endpoint, permitting exact ties.
    """
    assert stamps and len(stamps)==len(targets) and first>=block>0
    assert all(a<b for a,b in zip(stamps,stamps[1:]))
    prev=[0,*targets[:-1]]
    assert all(a!=b for a,b in zip(prev,targets))
    answer=[]
    for sign in (-1,1):
        # Split epoch candidates at age first. Recent starts pay zero
        # service. Older starts have an affine bound with integer rounding.
        recent=deque()
        extreme=min(sign*v for v in prev)
        next_old=0
        old=None
        values=[]
        for i,t in enumerate(stamps):
            while next_old<i and t-stamps[next_old]>first:
                key=stamps[next_old]-block*sign*prev[next_old]
                old=key if old is None else max(old,key)
                next_old+=1
            while recent and recent[0]<next_old:
                recent.popleft()
            while recent and sign*prev[recent[-1]]>=sign*prev[i]:
                recent.pop()
            recent.append(i)
            excess=-sign*prev[recent[0]]
            if old is not None:
                excess=max(excess,(old+first-t)//block)
            upper=max(1,1+sign*targets[i]+excess)
            # Direct check. Scan the starts backwards and stop only when
            # even the global extreme target cannot change the maximum.
            direct=1
            for j in range(i,-1,-1):
                served=max(0,(t-stamps[j]-first+block-1)//block)
                direct=max(direct,1+sign*(targets[i]-prev[j])-served)
                if served>=1+sign*targets[i]-extreme:
                    break
            assert upper==direct
            values.append(upper)
        answer.append(values)
    return answer


def possible(stamps, targets, limits, first, block, drain_at):
    """Cover (p,motor direction) after each target update and at drain.
    Over-approximate all unknown cooldowns, first dispatch times and
    direction changes. A singleton held opposite the motor never moves
    on a plateau. A singleton reached after a pulse is already aligned.
    """
    before = {(0,0)}
    old = 0
    reach = []
    for i,(t,g) in enumerate(zip(stamps,targets,strict=True)):
        after = {(p+g-old,m) for p,m in before if
                 -limits[0][i]<=p+g-old<=limits[1][i]}
        assert after
        reach.append(after)
        end = stamps[i+1] if i+1<len(stamps) else drain_at
        dt = end-t
        guaranteed = max(0,(dt-first+block-1)//block)
        before = set()
        for p,m in after:
            s = direction(p)
            if not p or (abs(p)==1 and s!=m):
                before.add((p,m))
                continue
            n = min(abs(p),guaranteed)
            if n==0:
                before.add((p,m))
            # Up to all remaining pulses or the physical spacing limit,
            # allowing prior DIR alone whenever a change is permitted.
            cap = min(abs(p),1+(dt-1)//(36*64))
            if s!=m and dt<=40*64:
                cap = 0
            before.update((p-s*k,s) for k in range(n,cap+1))
        assert before
        old = g
    return reach, before


def deadlines(updates, drain_at, timing):
    """No observed COMPA schedule is used to calculate these bounds."""
    stamps, targets, bases = zip(*updates, strict=True)
    assert stamps[-1]<drain_at and targets[-1]==bases[-1]
    first,block=timing['first'],timing['block']
    limits=target_bounds(stamps,targets,first,block)
    reach, residual = possible(stamps,targets,limits,first,block,drain_at)
    final = [p for p,m in residual]
    debt=max(1,max(map(abs, final)))
    through=timing['drain']+(debt-1)*block
    expiry={}
    for i,(t,g) in enumerate(zip(stamps,targets,strict=True)):
        prior=targets[i-1] if i else 0
        s=direction(g-prior)
        # At time t at most U steps are missing. Until a particular
        # threshold is reached or withdrawn, all pulses must move toward
        # it. While the target is strictly beyond it, at least two
        # steps are pending, so the first/block contract applies.
        upper=max(1,max(s*p for p,m in reach[i]))
        horizon=first+(upper-1)*block
        for level in range(s*prior+1,s*g+1):
            limit=drain_at+through
            start=None
            for j in range(i,len(targets)):
                v=s*targets[j]
                if v<level:
                    limit=stamps[j]
                    break
                gaps = [s*p-v+level for p,m in reach[j] if s*p>v-level]
                if not gaps:
                    limit=stamps[j]
                    break
                held = any(p==s and m!=s and v==level for p,m in reach[j])
                end=stamps[j+1] if j+1<len(stamps) else drain_at
                # With a constant target every eligible state clears the
                # remaining gap. A wrong-way singleton is the exception.
                cleared=stamps[j]+first+(max(gaps)-1)*block
                if not held and cleared<end:
                    limit=cleared
                    break
                if v==level:
                    start=None
                elif start is None:
                    start=stamps[j]
                if start is not None and start+horizon<end:
                    limit=start+horizon
                    break
            expiry[t,s,level]=limit
    positions = [g-b-p for g,b,r in zip(targets,bases,reach,strict=True) for p,m in r]
    # Between changes position moves monotonically toward the lead.
    positions.extend(g-b for g,b in zip(targets,bases,strict=True))
    bound=dict(afterFirst=max(end-k[0] for k,end in expiry.items() if k[0]>stamps[0]),
               physicalMinusBase=[min(positions),max(positions)],pending=[-max(limits[0]),max(limits[1])],
               refined=[min(p for r in reach for p,m in r),max(p for r in reach for p,m in r)],
               atDrain=[min(final),max(final)],
               drainToLast=through,untilCrossedOrWithdrawn=max(
                   through,max(end-key[0] for key,end in expiry.items())))
    return bound,expiry,reach,residual


def ledger(events,drain_at,timing,x_rises,*,amount=896):
    """Events are (clock, kind, delta). Direction changes use kind DIR."""
    g=m=b=0
    updates=[]
    states=[]
    before_drain=None
    on=None
    delays=[]
    levels={}
    resolved=[]
    stalled=[]
    stallsince=None
    motor=0
    pending=[0]
    position=[0]
    leads=[0]
    for t,kind,x in events:
        if t>=drain_at and before_drain is None:
            before_drain=(g-m,motor)
        if kind=='step':
            assert on is not None and on[1]==x
            delays.append((t-on[0],on[0],t))
            on=None
            assert x==direction(g-m)==motor
            m+=x
        elif kind=='dir':
            assert x==direction(g-m) and x!=motor
            assert abs(g-m)>=2 or t>=drain_at
            motor=x
        else:
            assert kind in ('base','lead') and x
            if kind=='base':
                assert x==1
                b+=x
            g+=x
            updates.append((t,g,b))
            states.append((g-m,motor))
        p=g-m
        pending.append(p)
        position.append(m-b)
        leads.append(g-b)
        assert 0<=g-b<=16383
        s=direction(p)
        missing={(s,v) for v in range(s*m+1,s*g+1)}
        removed=levels.keys()-missing
        if kind=='step':
            assert removed=={(x,x*m)}
        for sig,v in removed:
            since=levels.pop((sig,v))
            resolved.append((t-since,since,t,sig,v,kind))
        for key in missing-levels.keys():
            assert kind in ('base','lead')
            levels[key]=t
        assert len(levels)==abs(p)
        held=abs(p)==1 and s!=motor and t<drain_at
        if held or not p:
            on=None
        elif on is None or on[1]!=s:
            on=(t,s)
        if stallsince is not None and (not held or stallsince[1]!=s):
            a,prior=stallsince
            stalled.append((min(t,drain_at)-a,a,prior,kind))
            stallsince=None
        if held and stallsince is None:
            stallsince=(t,s)
    assert not levels and not stallsince and not on and b==g==m==amount
    bound,expiry,reach,residual=deadlines(updates,drain_at,timing)
    assert (before_drain or (g-m,motor)) in residual
    assert all(state in possible for state,possible in zip(states,reach,strict=True))
    assert bound['refined'][0]<=min(pending)<=max(pending)<=bound['refined'][1]
    lo,hi=bound['physicalMinusBase']
    assert lo<=min(position)<=max(position)<=hi
    for age,since,t,s,v,kind in resolved:
        assert t<=expiry[since,s,v]
    paid=[r for r in resolved if r[-1]=='step']
    dropped=[r for r in resolved if r[-1]!='step']
    assert len(paid)==sum(k=='step' for t,k,x in events)
    assert paid[0][1]==stalled[0][1]==updates[0][0]
    assert sum(abs(x) for t,k,x in events if k in ('lead','base'))==len(paid)+2*len(dropped)
    # Count path length, never a signed displacement across the turn.
    def distance(a,b):
        return bisect_right(x_rises,b)-bisect_right(x_rises,a)
    first=updates[0][0]
    bound['xInitial']=max(distance(key[0],end) for key,end in expiry.items() if key[0]==first)
    bound['xSubsequent']=max(distance(key[0],end) for key,end in expiry.items() if key[0]>first)
    spans=dict(initial=distance(*paid[0][1:3]),
               subsequent=max(distance(a,b) for _,a,b,*_ in paid[1:]),
               withdrawn=max(distance(a,b) for _,a,b,*_ in dropped))
    assert spans['initial']<=bound['xInitial']
    assert max(spans['subsequent'],spans['withdrawn'])<=bound['xSubsequent']
    return dict(bound=bound,xRises=spans,longestEligible=max(delays),
                peak=[min(pending),max(pending)],physicalMinusBase=[min(position),max(position)],
                maxLead=max(leads),changes=len(updates),paid=len(paid),cancelled=len(dropped),
                longestSubsequent=max(paid[1:]),longestOpposite=max(stalled[1:]),
                longestPaid=max(paid),longestCancelled=max(dropped),held=len(stalled),
                longestHeld=max(stalled))
