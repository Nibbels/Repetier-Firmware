#!/usr/bin/env python3
"""Independent finite controls for the prepared exact-rational bound."""
from fractions import Fraction as F
import random
from signed_manifest import U, maximum_excursion, signed_manifest_bound, ceil
from advance_arrival import NominalChainEnvelope

rng = random.Random(320133)
counts = dict(compressed=0, actualWindows=0, eligiblePrefixes=0, huge=0)


def trial_manifest():
    return [(n, rng.randrange(n+1), rng.choice((-1,1)), rng.randrange(2,32))
            for n in (rng.randrange(1,17) for _ in range(rng.randrange(1,9)))]


def actual_stores(segments, cap):
    residue=rng.randrange(U); t=0; events=[]; firsts=[]
    for n,e,sign,period in segments:
        t+=rng.randrange(100) # independent delayed publication
        error=0
        for _ in range(n):
            t+=period+rng.randrange(12)
            error-=e
            if error<0:
                error+=n
                firsts.append((t,sign)); events.append((t,sign))
                extra,residue=divmod(residue+sign*rng.randrange(cap+1),U)
                if extra:
                    assert extra==sign
                    events.append((t+1,extra))
            t+=rng.randrange(7) # suffix before next full period
    return firsts,events


# Brute force the actual optimization objective independently, then cover
# true signed atomic windows (including cuts between nominal/extra stores).
for _ in range(2400):
    segments=trial_manifest(); chain=NominalChainEnvelope(segments)
    signs=[s for _,e,s,_ in segments for _ in range(e)]
    times=[chain.prefix(i) for i in range(len(signs))]
    ratio=rng.choice((0,1,419430,U-1,U))
    rate=F(rng.randrange(0,10),rng.randrange(1,80)); latency=rng.randrange(0,100)
    lead=rng.randrange(0,60); carry=rng.randrange(0,10)
    row=signed_manifest_bound(segments,ratio,rate,latency,lead,carry)
    firsts,events=actual_stores(segments,ratio)
    assert len(firsts)==len(signs)
    for direction in (1,-1):
        weights=[F(U+ratio,U) if s==direction else F(-1) for s in signs]
        prefix=[F(0)]
        for w in weights: prefix.append(prefix[-1]+w)
        for slope in (F(0),rate):
            exact=max([F(0)]+[prefix[j+1]-prefix[i]-slope*(times[j]-times[i])
                             for i in range(len(times)) for j in range(i,len(times))])
            assert maximum_excursion(chain,segments,ratio,direction,slope)==exact
            counts['compressed']+=1
        deficit=row['positive' if direction==1 else 'negative']['deficitUpper']
        net=[0]
        for _,d in events: net.append(net[-1]+direction*d)
        for i in range(len(events)):
            for j in range(i,len(events)):
                # Shortest integer half-open window containing this run.
                t=events[j][0]-events[i][0]+1
                supplied=ceil(max(F(0),rate*(t-latency)))
                assert net[j+1]-net[i]-supplied<=deficit
                counts['actualWindows']+=1

# Synthetic eligible epochs: arbitrary lead changes and signed base stores,
# actual service moves toward zero. At each high-debt tick after latency, a
# unit-rate periodic server supplies the prefix lower curve, or exits the
# epoch. Check the invariant at *every* publication and service boundary.
# This intentionally does not model actual AVR costs or direction timing.
for _ in range(2000):
    segments=trial_manifest(); ratio=rng.choice((0,1,419430,U))
    _,events=actual_stores(segments,ratio)
    lead_max=rng.randrange(0,20); initial=rng.randrange(-4,5)
    stride=rng.randrange(1,15); latency=rng.randrange(0,30)
    rate=F(1,stride)
    row=signed_manifest_bound(segments,ratio,rate,latency,lead_max,abs(initial))
    timeline=dict(events); last=events[-1][0] if events else 0
    # Unique timestamps here: next nominal follows full period, extra at +1.
    assert len(timeline)==len(events)
    p=initial;l=0;epoch_start=0;epoch_sign=0;served=0
    def check():
        assert row['pendingLowerSteps']<=p<=row['pendingUpperSteps']
        assert row['baseResidualLowerSteps']<=p-l<=row['baseResidualUpperSteps']
    def update_epoch(t):
        global epoch_start,epoch_sign,served
        s=(1 if p>=2 else -1 if p<=-2 else 0)
        if s!=epoch_sign:
            epoch_sign=s;epoch_start=t;served=0
    update_epoch(0);check()
    for t in range(last+61):
        if t in timeline:
            p+=timeline[t];update_epoch(t);check()
        if rng.randrange(12)==0:
            new=rng.randrange(lead_max+1);p+=new-l;l=new
            update_epoch(t);check()
        if epoch_sign:
            # Serve enough to meet the integer prefix curve. Use a stronger
            # service model than the requested lower curve when necessary.
            target=ceil(max(F(0),rate*(t-epoch_start+1-latency)))
            while epoch_sign and served<target:
                s=epoch_sign;p-=s;served+=1
                update_epoch(t);check()
                if epoch_sign!=s:break
            counts['eligiblePrefixes']+=1

n=0x7fffffff
for segments in ([(n,n,1,3200)],[(n,1,-1,3200),(n,0,1,3200),(n,1,1,3200)],[]):
    row=signed_manifest_bound(segments,419430,F(1,8775),35100,99,0)
    assert row['nominalSlots']==sum(e for _,e,_,_ in segments)
    counts['huge']+=1
print(counts)
