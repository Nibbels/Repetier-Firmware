"""Bound a whole pure-E stroke by mandatory E service in each normal Timer1 gate."""
from functools import lru_cache
import argparse
import json
from pathlib import Path
from signed_envelope import stationary_times, envelope, supply, deadlines

# State is material minus motor, normalized to the stroke sign, electrical
# direction (-1, unknown, +1), one possible unconsumed cooldown chunk, and
# whether an outstanding compare may still carry the 40-tick DIR wait.
@lru_cache(None)
def optional_visits(state):
    y,d,c,long=state
    seen=[state]
    while y or c:
        required=1 if y>0 else -1
        if c:
            c=0
            long=True
        elif d!=required:
            # Allow either alignment or continued withholding of a singleton.
            d=required
            long=True
        else:
            y-=required
            long=False
        seen.append((y,d,c,long))
    return tuple(seen)


def advance(states, interval, max_ratio, post_prefix, arm_prefix, short_wait=2432, long_wait=2688):
    result=set()
    lo=hi=0
    for st,age in states:
        y,d,c,long=st
        at_H=y>0 and (d==1 or y>=2) and interval+post_prefix>(long_wait if long or c else short_wait)
        for b,pre in enumerate(optional_visits(st)):
            y,d,c,long=pre
            for extra in ((0,1) if max_ratio and age==20 else (0,)):
                after=(y+1+extra,d,c,long)
                # If aligned with a normal short outstanding compare, an
                # arm completed by this publication matures by the next
                # flag read. An already enabled owner never retimes it.
                eligible=after[0]>0 and (d==1 or after[0]>=2)
                from_base=eligible and interval+arm_prefix>(long_wait if c or long else short_wait)
                lo=min(lo,y)
                hi=max(hi,after[0])
                for a,out in enumerate(optional_visits(after)):
                    if (not at_H or a or b) and (not from_base or a):
                        result.add((out,1 if extra else min(20,age+1)))
    return result,lo,hi


def stroke(entry, intervals, ratio, post_prefix, arm_prefix, settled_reverse=False):
    # Any normalized entering accumulator allows an immediate extra.
    # For Q=419430 the first possible following extra is 20 steps later:
    # after crossing, r<Q; after another 19 steps r<20Q<U. Reversing the
    # accumulator uses reflected remainder U-1-r and the same recurrence.
    assert 20*419430 < 1<<23
    states={((y,d,c,long),20) for y in range(entry[0],entry[1]+1)
            for d in (-1,0,1) for c in (0,1) for long in (False,True)}
    if settled_reverse:
        assert entry==(0,0)
        # At least one reverse STEP already happened, the final aligned
        # singleton settled, and there was no direction/calibration reset.
        states={((0,-1,0,False),20)}
    lo=hi=0
    checked=len(states)
    last=None
    for i in range(len(intervals)+1):
        # For the final publication only its pre/post extrema are needed.
        gap=intervals[i] if i<len(intervals) else 0
        states,low,high=advance(states,gap,ratio,post_prefix,arm_prefix)
        assert states
        lo=min(lo,low)
        hi=max(hi,high)
        if i==len(intervals)-1:
            # Verify each possible state before the last group. A direction
            # of +1 alone could reflect a mere alignment; the short clock
            # additionally excludes an outstanding direction wait.
            last=dict(allOutstandingAligned=all(s[0][1]==1 for s in states),
                      allClocksShort=all(not (s[0][2] or s[0][3]) for s in states))
        checked+=len(states)
    assert last['allOutstandingAligned'] and last['allClocksShort']
    return dict(normalizedMaterialError=[lo,hi],lastPublicationMaximumDebt=high,
                statesAcrossGates=checked,**last)


def qualify(source, archive, trace, probes, spacing, response):
    reference=envelope(source,archive,trace,probes)
    assert spacing['testedSha']==response['sha']==trace['testedSha']
    assert spacing['elf']==response['elfSha256']==trace['elfSha256'] and spacing['board']=='RF2000'
    clocks=spacing['clocksAtConservativeCost']
    post_prefix=clocks['postToStore']+clocks['storeToCounter']+clocks['prefix']
    arm_prefix=min(clocks['armToCounter'],clocks['storeToCounter'])+clocks['prefix']
    own,hosted,arm=supply(archive,trace)
    assert reference['maximumAdmittedLead']==1
    rows=[p for p in trace['queue'] if 'flags' in p and not p['flags']&1]
    t,_=stationary_times(source,rows,probes,trace)
    assert [s['integerDemand'] for s in trace['slotEntryStates']]==[1,0,-168,0,168,0]
    assert all(r['gain']==0 for r in rows[1:5])
    # The material may be two steps at the first group. Through this long
    # gap, any forward deficit of two remains continuously eligible until
    # a STEP brings it down to one; any lead decrease can at worst leave
    # the motor ahead of the monotone material by the maximum lead of one.
    assert t[1]-t[0]>arm+deadlines(1,own,hosted)
    reverse_gaps=[b-a for a,b in zip(t[1:168],t[2:169])]
    forward_gaps=[b-a for a,b in zip(t[169:-1],t[170:])]
    assert len(reverse_gaps)==len(forward_gaps)==167
    all_results={}
    for ratio in (0,419430):
        reverse=stroke((-1,1),reverse_gaps,ratio,post_prefix,arm_prefix)
        forward=stroke((0,0),forward_gaps,ratio,post_prefix,arm_prefix,settled_reverse=True)
        # After reverse's last base there is only a long zero-lead coast.
        # All reachable states now have the correct direction and a short
        # clock. Previous independent service proof already covers >=171.
        lower=-reverse['normalizedMaterialError'][1]
        upper=forward['normalizedMaterialError'][1]
        all_results[ratio]=dict(retract=reverse,recovery=forward,
            initialLeadMaximum=1,coastLowerClocks=t[169]-t[168],coastSupplyLower=reference['continuousSameSignSupplyOnGap'],
            wholeMaterialError=[min(-1,lower),max(2,upper)],
            wholePressureError=[min(-1,lower),max(3,upper,forward['lastPublicationMaximumDebt']+1)])
        count=max(forward['lastPublicationMaximumDebt'],1)
        all_results[ratio]['debtAtEffectiveFinalDrainUpper']=count
        all_results[ratio]['drainClocksFromEffectiveRequest']={lat:deadlines(count,own,lat) for lat in
            (hosted,response['withoutPrivatePWMCounterPremise'],response['withPrivatePWMCounterPremise'])}
        assert reverse['lastPublicationMaximumDebt']<=reference['continuousSameSignSupplyOnGap']
        if ratio==0:
            assert all_results[ratio]['wholePressureError'][0]<=trace['targetSignedLagRange'][0]
            assert all_results[ratio]['wholePressureError'][1]>=trace['targetSignedLagRange'][1]
    return dict(sha=trace['testedSha'],elfSha256=trace['elfSha256'],
                postGateAnchorAndFollowingGatePrefix=post_prefix,completedArmToAnchorAndGatePrefix=arm_prefix,
                minimumPureSlotClocks=min(reverse_gaps),byMaximumRatio=all_results,releaseProof=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','archive','trace','probes','spacing','response','out'): p.add_argument(name,type=Path)
    a=p.parse_args()
    out=qualify(a.source,a.archive,json.loads(a.trace.read_bytes()),json.loads(a.probes.read_bytes()),
                json.loads(a.spacing.read_bytes()),json.loads(a.response.read_bytes()))
    a.out.write_text(json.dumps(out,indent=2)+'\n')
