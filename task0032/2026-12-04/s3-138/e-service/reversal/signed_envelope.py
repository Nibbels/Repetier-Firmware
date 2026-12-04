"""Count signed E busy epochs across real print/travel/retract boundaries."""
import argparse
from functools import lru_cache
from math import isqrt
import runpy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from manifest_service import CLOCK, PERIOD, SOURCE, digest, supply


def directional_bound(t, count, signs, times, sign, initial, service):
    # Last epoch start was a base update. Before its first update the
    # normalized coordinate is <=1, or its exact initial value at input 0.
    # Until the sampled high point, every complete service moves it lower.
    best=1
    changes=0
    for j in reversed(range(count)):
        changes+=sign*signs[j]
        if signs[j] != sign:
            continue
        prior=initial if j==0 else 1
        best=max(best,prior+changes-service(t-times[j]))
    return best


def extrema_at(t,k,signs,times,lead,service):
    history=[0]
    for delta in signs[:k]:
        history.append(history[-1]+delta)
    b=history[-1]
    # X always lies between the historical minimum and maximum pressure
    # targets (and the initial zero), even with unknown phase or direction.
    pos=directional_bound(t,k,signs,times,1,0,service)
    neg=directional_bound(t,k,signs,times,-1,-lead,service)
    return max(b-max(history)-lead,-lead-neg),min(b-min(history),pos)


def stationary_times(source, rows, probes, trace):
    # Both reviewed planners keep the two endpoints stationary at every
    # join between a pure E segment and an XY-bearing neighbor.
    pins={
        'MotionPlanner.cpp': {'e1c4c032940f771aeaab4fd02111444a9ac5d17bafc24c2384d6b4bb38f6f3c7',
                              'a4b4f820d1c58325b736ae97a1c7f5f063b1da7e3b64c346147da5a83b9e0bfa'},
        'Motion.h':{'39c96a49356a534136657283e1ad700fd20ab8b515fea81e41df22a8e2aef74a',
                    '02ee794cb5a73347338b797b22f9ac9a4159d8697d020de52439c9390c43cc58'},
        'PreparedDirectProfile.h':{'d0912f90f2120915510a957326eee38c7c942c080b3dd87e9ef8cff34318cc77'},
        'ExactQueuedPeriod.h':{'23cea00a6cccf4d149a41be4d6b7663e134b3fd0af5876826d794d9612af21d3'},
    }
    for file,acceptable in pins.items():
        assert digest((source/'Repetier'/file).read_bytes()) in acceptable
    assert trace['printAccSteps']==trace['travelAccSteps']==[228570,228570,128000,1680000]
    is_pure=[p['direction'] & 240 == 128 for p in rows]
    assert is_pure==[False,False,True,False,True,False]
    now=0
    times=[]
    segment_totals=[]
    for i,(row,alt) in enumerate(zip(rows,probes)):
        n,e,v=alt['n'],alt['e'],max(alt['rates'])
        stationary=(0<i<len(rows)-1 and is_pure[i-1]!=is_pure[i]!=is_pure[i+1])
        assert stationary==(i in (2,3,4))
        total=0
        if stationary:
            acc=1680000 if is_pure[i] else 228570
            assert is_pure[i] or not row['e'] and not row['direction']&64
            # Reachability from entry rest and to exit rest each limits E(k).
            roots=[isqrt(min(v*v,2*acc*k,2*acc*(n-k))) for k in range(n+1)]
            rest_root=min(v,isqrt(acc))
        for k in range(n):
            d=2*v
            if stationary:
                # If both actual boundary roots are zero, the dedicated
                # rest-triangle uses a possibly different denominator.
                d=max(rest_root,roots[k]+roots[k+1])
            duration=-(-(2*CLOCK)//d)
            now+=duration
            total+=duration
            if -(-((k+1)*e)//n) != -(-(k*e)//n):
                times.append(now)
        segment_totals.append(total)
    return [t-times[0] for t in times],segment_totals


def envelope(source, archive, trace, probes):
    sys.path.insert(0,str(source/'tools/task0032'))
    from advance_arrival import NominalChainEnvelope
    from advance_service import response_limited_lower_bound
    pins=runpy.run_path(str(source/'tests/task0032-refill-arrival.py'))['PINS']
    for name,expected in {**pins,**SOURCE}.items():
        assert digest((source/name).read_bytes())==expected, 'review changed '+name
    own,pending,arm=supply(archive,trace)
    @lru_cache(None)
    def service(span):
        # Count only strictly earlier pulses at a potential same-clock tie.
        window=span-arm-1
        if window<=0: return 0
        return response_limited_lower_bound(window,PERIOD,own,pending,1)['completePulseLower']
    assert trace['board']=='RF2000' and trace['advanceMs']==35
    assert trace['hotendTargetC']==130 and trace['thermalPasses'] and trace['grants']
    assert trace['sourceCount']==8 and len(trace['creditReport']['hostReceivedAckCycles'])==8
    rows=[p for p in trace['queue'] if 'flags' in p and not p['flags']&1]
    assert len(rows)==len(probes)==len(trace['slotEntryStates'])==6
    manifest=[];signs=[]; group_indices=[]; lead=0
    for p, state, alt in zip(rows,trace['slotEntryStates'],probes):
        n=max(p['x'],p['y'],p['e'])
        e=p['e']
        sign=1 if p['direction']&8 else -1
        assert n==alt['n'] and e==alt['e'] and state['integerDemand']==sign*e
        assert alt['gain']==p['gain'] and len(alt['rates'])==25 and 1<=min(alt['rates'])
        assert alt['rates'][alt['original']]==p['maxRate'] and max(alt['rates'])<=31250
        vmax=max(alt['rates'])
        lead=max(lead,vmax*p['gain']>>16)
        manifest.append((n,e,sign,-(-CLOCK//vmax)))
        if e:
            group_indices.append(len(signs))
        signs.extend([sign]*e)
    chain=NominalChainEnvelope(manifest)
    times=[chain.prefix(i) for i in range(len(signs))]
    constant_times=times
    times,minimum_segment_time=stationary_times(source,rows,probes,trace)
    assert len(times)==len(constant_times)
    assert all(b-a>=y-x for a,b,x,y in zip(times,times[1:],constant_times,constant_times[1:]))
    reference_base=[t for t,kind,_ in trace['signedEvents'] if kind=='base']
    assert len(reference_base)==len(times)
    assert all(y-x>=b-a for a,b,x,y in zip(times,times[1:],reference_base,reference_base[1:]))
    # Check both the post- and pre-publication endpoints. Within a base-free
    # interval an E pulse can only draw q toward [-Lmax,0]. Lead-only updates
    # do not change q=B-X. Thus interior extrema are also covered.
    ranges=[];before=[]
    for i,t in enumerate(times):
        ranges.append(extrema_at(t,i+1,signs,times,lead,service))
        before.append(extrema_at(t,i,signs,times,lead,service))
    low=min([-lead]+[a for a,b in ranges+before])
    high=max([0]+[b for a,b in ranges+before])
    assert trace['baseSignedLagRange'][0]>=low and trace['baseSignedLagRange'][1]<=high
    assert trace['targetSignedLagRange'][0]>=low and trace['targetSignedLagRange'][1]<=high+lead
    assert [p['integerDemand'] for p in trace['slotEntryStates']]==[1,0,-168,0,168,0]
    at_retract,at_recover=group_indices[1:]
    assert (at_retract,at_recover)==(1,169)
    bounds=[dict(beforePublishedBaseIndex=i+1,baseMinusPhysical=before[i],
                 physicalSignedPosition=[sum(signs[:i])-before[i][1],sum(signs[:i])-before[i][0]])
            for i in (at_retract,at_recover)]
    # At the final retract publication enough motor reversal is already
    # unavoidable to establish negative DIR. Across this zero-gain stretch
    # B cannot increase and L stays zero. Once a negative pulse occurs,
    # later pulses cannot be positive before the first unretract update.
    assert all(p['gain']==0 for p in rows[1:5])
    final_retract=at_recover-1
    b_retract=sum(signs[:at_recover])
    low_at_last,high_at_last=ranges[final_retract]
    pre_retract=bounds[0]['physicalSignedPosition']
    reverse_before_last=pre_retract[0]-(b_retract-low_at_last)
    assert reverse_before_last>0 and high_at_last<=0
    # A remaining negative singleton is aligned, hence continuously eligible.
    # If debt had not settled by the next positive publication, the service
    # curve would complete more pulses than can possibly remain outstanding.
    coast_supply=service(times[at_recover]-times[final_retract])
    assert coast_supply>=-low_at_last
    bounds[1]['beforeAlignmentRefinement']=bounds[1]['physicalSignedPosition']
    bounds[1].update(baseMinusPhysical=[0,0],physicalSignedPosition=[b_retract,b_retract])
    reverse=max(0,-b_retract)
    forward=max(0,sum(signs)+reverse)
    assert sum(signs)==trace['physicalSignedE']==1 and trace['finalPending']==0
    assert trace['physicalForward']>=forward and trace['physicalReverse']>=reverse
    events=trace['signedEvents']
    assert events[0][1:]==['base',1] and events[1][1:]==['base',-1]
    assert events[1][0]>events[0][0] and trace['slotEntryStates'][2]['oldDebt']==1
    return dict(observedSingletonUntilWithdrawalClocks=events[1][0]-events[0][0],firstLine=trace['firstSourceLine'],lastLine=trace['lastSourceLine'],
                testedSha=trace['testedSha'],elfSha256=trace['elfSha256'],
                commandCount=8,motionCount=6,occupancyProbes=25*len(rows),maximumAdmittedLead=lead,
                signedBaseSteps=[p['integerDemand'] for p in trace['slotEntryStates']],
                conditionalBaseError=[low,high],conditionalTargetError=[low,high+lead],
                conditionalPerMilestone=bounds,
                guaranteedReverseByLastRetractBase=reverse_before_last,
                maximumRemainingAtLastRetractBase=-low_at_last,
                lowerLastRetractToFirstRecoveryClocks=times[at_recover]-times[final_retract],
                continuousSameSignSupplyOnGap=coast_supply,conditionalMinimumReversePulses=reverse,
                conditionalMinimumForwardPulsesThroughSettledDrain=forward,conditionalNetAfterSettledDrain=sum(signs),
                observedEntryDebt=[p['oldDebt'] for p in trace['slotEntryStates']],
                observedEntryDirection=[p['direction'] for p in trace['slotEntryStates']],
                observedEntryLead=[p['oldLead'] for p in trace['slotEntryStates']],
                observedInternalEntryExitRates=[[p['startRate'],p['endRate']] for p in trace['slotEntryStates']],
                minimumPureERequestedSlotClocks=manifest[2][-1],
                stationarySegmentLowerClocks=minimum_segment_time[2:5],
                observedPulseCounts=[trace['physicalForward'],trace['physicalReverse']],
                observedBaseError=trace['baseSignedLagRange'],observedTargetError=trace['targetSignedLagRange'],
                releaseProof=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','archive','trace','probes','out'): p.add_argument(name,type=Path)
    a=p.parse_args()
    out=envelope(a.source,a.archive,json.loads(a.trace.read_bytes()),json.loads(a.probes.read_bytes()))
    out.update(privateInputTraceSha256=digest(a.trace.read_bytes()),privateOccupanciesSha256=digest(a.probes.read_bytes()))
    a.out.write_text(json.dumps(out,indent=2)+'\n')
