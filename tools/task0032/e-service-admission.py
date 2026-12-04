#!/usr/bin/env python3
"""Conditional E timing admission; no selected production rate.

A no-Advance burst must settle before the next nominal E publication,
not before every XYZ slot. Test actual primary-slot spacing, exact
Bresenham E positions, segment joins, and the previous direction.
For Advance, expose a composable all-window arrival/service contract.
No guessed mechanical tolerance, rate, or competing-work budget.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import random
from advance_arrival import chain_envelope_self_test

CLOCK=16000000
PRESCALE=64
CHUNK=254
ALIGNMENT_TICKS=42 # 40 cooldown + phase guard + equality-to-OCF timer tick
ECMP_UNIT=1<<23

def ceildiv(n,d):
    assert d>0
    return -(-n//d)

def burst_complete_upper(pulses,interval,own,latency,alignment_possible,
                         initial_direction_wait_possible=False, initial_reset_possible=True):
    """Effective arm/publication -> last physical pulse, full-cycle charge.

    Premises: settled previous signed debt, stable nonzero calibration,
    same-sign burst, continuously eligible until delivered, no other
    publications that change its sign or reset/inhibit the owner. Every
    visible enabled compare is selected within latency; own includes IRQ
    entry. The first cooldown may be the full calibrated wait, subsequent
    ones are restarted after each physical pulse. Charge every partial
    chunk, guard, possible alignment and an optional in-flight direction
    wait. After a previously delivered burst the latter is impossible.
    With a full reset interval and a near old OCR the first natural flag
    wakes the handler, which then starts the untouched cooldown. A reset
    may conservatively restart the 40-tick DIR wait instead of a shorter
    calibrated interval. Charge the greater initial wait and the natural
    wake (at most two /64 timer ticks from completed arming). A preceding
    completed burst in the same reset-free chain rules out this state.
    A caller timing from the first debt store must separately cover its
    publisher's prefix through effective interrupt arming.
    The final pulse's following cooldown need not expire to settle debt.
    """
    assert all(type(v) is int for v in (pulses,interval,own,latency))
    assert pulses>=1 and 1<=interval<=0xffffffff and own>0 and latency>=0
    assert type(alignment_possible) is bool
    assert type(initial_direction_wait_possible) is bool
    assert type(initial_reset_possible) is bool
    k=ceildiv(interval,CHUNK)
    normal=k*(own+latency)+PRESCALE*(interval+2*k)
    align=own+latency+PRESCALE*ALIGNMENT_TICKS
    cold = own + latency + 2*PRESCALE + max(0,align-normal) if initial_reset_possible else 0
    return cold + pulses*normal + align*(alignment_possible+initial_direction_wait_possible)

def e_slot(primary,e,index):
    """One-based nominal E pulse ordinal -> one-based primary slot."""
    assert all(type(v) is int for v in (primary,e,index))
    assert 1<=index<=e<=primary<=0x7fffffff
    return (index-1)*primary//e+1

def no_advance_chain(segments,interval,own,latency,initial_direction=None,
                     initial_direction_wait_possible=True,
                     publication_jitter=0):
    """Finite-chain sufficient condition for no nominal-E retry.

    Each segment supplies primarySteps, nominalESteps, forward, a proven
    lower physical inter-slot spacing in CPU cycles (including its first
    slot measured from the preceding segment's last slot), and the
    maximum simultaneous nominal+ECMP pulses (1 or 2). The caller must
    cover the entire continuous owner chain, including joins through
    E-free segments, with stable calibration, settled initial debt,
    and no uncharged control/reset/other E publications. Direction is
    inherited from the last delivered E pulse, not the XYZ direction.

    Actual E publication time within a slot can differ from its primary
    edge. publication_jitter bounds the maximum decrease in an E-to-E
    publication gap versus the sum of primary inter-slot gaps, including
    nested work and segment transition. Do not silently substitute zero
    for an unproved bound. If a publication starts a masked owner, include
    its publisher's delay through effective arming in this gap allowance.
    All demands are integer CPU cycles.

    The last E burst may finish after the final primary slot; its
    additional stationary drain is reported, not assumed zero. A
    continuous successor must be included in the chain or separately
    admitted with the returned carry state. A passing result supplies
    no permission to retire an unqualified real-time segment.
    """
    assert initial_direction is None or type(initial_direction) is bool
    assert type(publication_jitter) is int and publication_jitter>=0
    prev_direction=initial_direction
    previous=None
    since=0
    minimum_slack=None
    failures=[]
    rows=[]
    def check(label,available,required):
        nonlocal minimum_slack
        # The actual publication must be strictly after settlement.
        slack=available-publication_jitter-required-1
        minimum_slack=slack if minimum_slack is None else min(minimum_slack,slack)
        if slack<0:
            failures.append(dict(location=label,primaryGapLowerCycles=available,
                                 requiredCompletionUpperCycles=required,
                                 publicationGapJitterUpperCycles=publication_jitter,
                                 slackCycles=slack))
    for i,seg in enumerate(segments):
        assert set(seg)=={"primarySteps","nominalESteps","forward","minimumSlotCycles","maxPulsesPerESlot"}
        n,e,t,b=(seg[k] for k in ("primarySteps","nominalESteps","minimumSlotCycles","maxPulsesPerESlot"))
        forward=seg["forward"]
        assert all(type(v) is int for v in (n,e,t,b))
        assert 1<=n<=0x7fffffff and 0<=e<=n and t>=1 and b in (1,2)
        assert type(forward) is bool
        if not e:
            since+=n*t
            rows.append(dict(segment=i,nominalESteps=0))
            continue
        if previous is not None:
            check(f"join-to-{i}",since+t,previous)
        align=prev_direction is None or prev_direction!=forward
        first=burst_complete_upper(b,interval,own,latency,align,
                                   previous is None and initial_direction_wait_possible,
                                   initial_reset_possible=previous is None)
        steady=burst_complete_upper(b,interval,own,latency,False,initial_reset_possible=False)
        if e>=2:
            check(f"first-pair-{i}",(e_slot(n,e,2)-1)*t,first)
            if e>=3:
                # The exact later gaps are floor/ceil(n/e); use the lower
                # of the two, not the average E step frequency.
                check(f"interior-{i}",(n//e)*t,steady)
        last=e_slot(n,e,e)
        since=(n-last)*t
        previous=first if e==1 else steady
        prev_direction=forward
        rows.append(dict(segment=i,nominalESteps=e,firstESlot=1,lastESlot=last,
            trailingPrimarySlots=n-last,firstBurstUpperCycles=first,
            steadyBurstUpperCycles=steady,
            minimumInternalESlotSpacingCycles=(n//e)*t if e>=2 else None,
            minimumSlotCyclesRequiredForFirstPair=
                ceildiv(first+publication_jitter+1,n//e) if e>=2 else None))
    # Since is a lower primary-edge gap; use the same signed publication
    # phase allowance. Do not count a stationary drain as moving time.
    tail=max(0,previous+publication_jitter-since) if previous is not None else 0
    return dict(conditionalNoNominalERetry=not failures,failures=failures,segments=rows,
        minimumCheckedSlackCycles=minimum_slack,publicationJitterUpperCycles=publication_jitter,
        finalDirection=prev_direction,finalBurstCompletionUpperCycles=previous,
        primaryTimeSinceFinalPublicationEdgeLowerCycles=since,
        additionalStationaryDrainUpperCycles=tail,releaseProof=False)

def queue_compare_anchor_chain(segments,interval,own,latency,initial_direction=None,
                               initial_direction_wait_possible=True):
    """Same no-Advance calculation, using nominal logical-slot periods.

    External premises: sole-slot ordinary QUEUE owner, no prefix
    repayment, each prior base E publication finishes before its
    sampled Timer1 anchor, next base publication follows its nominal
    compare. Stable current owner/clock, no temporary TOP wrap,
    first-store-to-effective-E-arm prefix must be covered by the actual
    slot/anchor ordering or a separate bound. No stale early flag
    admission; compare split/clamp must preserve
    every armed delay. At a join use the destination slot's admitted
    period and an anchor no earlier than the previous publication.
    Every segment must supply a lower bound on those *armed periods*,
    not measured physical edge spacings, and cover all intervening
    slots. This is not a claim that physical-edge publication jitter
    is zero. Direct prefix repayment and future packed groups are
    excluded. Actual linked replays and concurrent response evidence
    are separate prerequisites.
    """
    row=no_advance_chain(segments,interval,own,latency,initial_direction,
                        initial_direction_wait_possible,publication_jitter=0)
    row["timingReference"]="conditionalQueueCompareAnchor"
    row["physicalEdgeJitterBoundCycles"]=None
    row["requiresReviewedAnchorPremises"]=True
    return row

def affine_busy_contract(arrival_burst,arrival_rate,carry,interval,own,
                         direction_burst,direction_rate,latency=None,
                         competing_burst=None,competing_rate=None):
    """Sufficient all-window busy-envelope condition, exact rational maths.

    Every integer half-open window must satisfy absolute additions
    <= arrival_burst + ceil(arrival_rate * cycles), and alignments
    <= direction_burst + ceil(direction_rate * cycles). Cover boundary
    publications, direction resets, all overlapping segment fragments,
    and carry-in. The bound concerns an eligible continuously busy
    suffix. Opposite cancellation can only decrease absolute debt.
    The horizontal deviation is a service-equivalent delay; a FIFO
    attribution of surviving demands needs an explicit cancellation
    convention (as in the linked replay). It cannot guarantee the age
    of a held, ineligible singleton.

    Use per-compare pending response, OR a proven bound on total
    competing unavailable wall cycles in every window (not mean CPU
    load). Use the stronger independently qualified result externally.
    No policy is accepted merely because the arithmetic converges.
    """
    assert all(type(v) is int and v>=0 for v in (arrival_burst,carry,direction_burst))
    assert 1<=interval<=0xffffffff and own>0
    a=Fraction(arrival_rate);d=Fraction(direction_rate)
    assert a>=0 and d>=0
    assert (latency is None)!=(competing_burst is None)
    if latency is not None:
        assert type(latency) is int and latency>=0 and competing_rate is None
        own_with_response=own+latency
        unavailable_burst=0;unavailable_rate=Fraction(0)
    else:
        assert type(competing_burst) is int and competing_burst>=0
        own_with_response=own
        unavailable_burst=competing_burst
        unavailable_rate=Fraction(competing_rate)
        assert unavailable_rate>=0
        unavailable_burst+=int(unavailable_rate>0) # ceil allowance
    k=ceildiv(interval,CHUNK)
    block=k*own_with_response+PRESCALE*(interval+2*k)
    align=own_with_response+PRESCALE*ALIGNMENT_TICKS
    # A one-time near reset wake costs <= 128 + own_with_response, which
    # fits the shortest block (192 + own_with_response). The two boundary
    # blocks therefore cover either that wake or a partial initial block,
    # and the final partial block. No wake recurs in a continuously armed epoch.
    # The additional initial alignment charge also covers any excess of
    # a reset's restarted 40-tick wait over the ordinary calibrated block;
    # there cannot be both an old direction wait and a longer reset wait
    # outstanding at entry. Later actual direction changes count separately.
    fixed=unavailable_burst+align*(direction_burst+1+int(d>0))+2*block
    unavailable_rate+=align*d
    out=dict(conditional=True,releaseProof=False,mode="pendingResponse" if latency is not None else "competingEnvelope",
        carryPendingUpperSteps=carry,
        pulseBlockUpperCycles=block,alignmentUpperCycles=align,
        arrivalRateStepsPerCycle=str(a),unavailableRate=str(unavailable_rate),
        serviceRateStepsPerCycle=None,serviceLatencyUpperCycles=None,
        conditionalSustainedRateFits=False,conditionalEligibleBacklogUpperSteps=None,
        conditionalEligibleDelayUpperCycles=None,physicalToleranceSelected=False)
    if unavailable_rate>=1:
        return out
    mu=(1-unavailable_rate)/block
    L=Fraction(fixed)/(1-unavailable_rate)
    out.update(serviceRateStepsPerCycle=str(mu),serviceLatencyUpperCycles=ceildiv(L.numerator,L.denominator))
    if a>mu:
        return out
    # Real affine upper with integer ceiling allowance. Network-calculus
    # vertical and horizontal deviations from the same rate-latency curve.
    sigma=arrival_burst+carry+int(a>0)
    backlog=sigma+a*L
    delay=L+Fraction(sigma)/mu
    out.update(conditionalSustainedRateFits=True,
        conditionalEligibleBacklogUpperSteps=backlog.numerator//backlog.denominator,
        conditionalEligibleDelayUpperCycles=ceildiv(delay.numerator,delay.denominator))
    return out

def dense_arrival(window, minimum_period, ratio_units, sign_runs=1):
    """Absolute E additions in a dense ordinary single-slot chain.

    External premises: adjacent nominal base publications are separated
    by at least minimum_period, including all joins. No prefix repayment,
    premature compare, packed slot, or additional owner publication.
    The ratio is bounded at every slot. Sign runs bound the number of
    nonempty same-direction nominal runs intersecting the window; a run
    starts with an arbitrary normalized Q23 remainder. Lead changes,
    control publications and carry-in debt are charged separately.
    """
    assert type(window) is int and window>0
    assert type(minimum_period) is int and minimum_period>0
    assert type(ratio_units) is int and 0<=ratio_units<=ECMP_UNIT
    assert type(sign_runs) is int and sign_runs>=1
    n=ceildiv(window,minimum_period)
    # sum ceil(n_i*r/U) <= ceil(n*r/U)+k-1, and each nominal
    # slot can request at most one extra step. Zero ratio is exact.
    extra=min(n,ceildiv(n*ratio_units,ECMP_UNIT)+min(n,sign_runs)-1) if ratio_units else 0
    return n+extra

def dense_fixed_sign_affine(minimum_period, ratio_units):
    """All integer half-open windows: A(t) <= burst + ceil(rate*t).

    N <= ceil(t/P), A <= ceil((1+r/U)*N). Since N < t/P+1,
    rounding once more costs at most ceil(1+r/U) extra steps.
    Not a production rate, and never apply to mixed-sign runs.
    """
    assert type(minimum_period) is int and minimum_period>0
    assert type(ratio_units) is int and 0<=ratio_units<=ECMP_UNIT
    factor=Fraction(ECMP_UNIT+ratio_units,ECMP_UNIT)
    return ceildiv(factor.numerator,factor.denominator),factor/minimum_period

def dense_service_targets(minimum_period, ratio_units, interval, own):
    """What a sufficient busy-service proof must achieve at this slope.

    Not a necessary deadline for hardware and not a selected speed.
    For constant-sign dense demand, the rate-latency service curve
    needs a <= (1-rho)/block, or a <= 1/(block+k*latency).
    Here rho is an independently bounded affine fraction of unavailable
    pending wall time, NOT total IRQ utilization or an observed mean.
    Fixed alignment/carry/arm bursts still affect finite debt and lag.
    A nonzero recurring direction-service rate would reduce the supply.
    """
    assert 1<=interval<=0xffffffff and own>0
    _,a=dense_fixed_sign_affine(minimum_period,ratio_units)
    k=ceildiv(interval,CHUNK)
    block=k*own+PRESCALE*(interval+2*k)
    latency=(1/a-block)/k
    rho=1-a*block
    # Pure physical minimum rise spacing supplies a separate necessary
    # upper capacity for the constant-sign dense plateau.
    minimum_rise=PRESCALE*interval+1
    return dict(diagnosticDemandRateStepsPerCycle=str(a),
        cooldownOnlyNecessaryRateFits=a*minimum_rise<=1,
        cooldownOnlyMaximumRateStepsPerSecond=str(Fraction(CLOCK,minimum_rise)),
        zeroResponseSufficientRateFits=latency>=0,
        sufficientCompareResponseTargetCycles=latency.numerator//latency.denominator if latency>=0 else None,
        sufficientUnavailableAffineRateMaximum=str(rho) if rho>=0 else None,
        pulseBlockWithoutResponseUpperCycles=block,releaseProof=False)


def net_base_arrival(window, minimum_period, ratio_units):
    """Bound either SIGNED net base sum, not absolute IRQ demand.

    For complete slots: extra = floor((r0 + sum(sign*ratio))/U).
    Thus opposite signs cancel in this balance even when each slot
    causes an extra step. Only the first store of each nominal slot
    is counted by the minimum-period premise. Charge at most one
    split extra store at each window boundary. No resets of the Q23
    remainder or overlapping base transactions are permitted.
    """
    return dense_arrival(window, minimum_period, ratio_units) + 2*int(ratio_units>0)


def signed_epoch_contract(minimum_period, ratio_units, maximum_lead,
                          initial_carry, initial_arm_upper, interval, own,
                          latency=None, competing_burst=None, competing_rate=None):
    """Bound signed debt even with arbitrary E sign and lead changes.

    A high-debt epoch has a constant pending sign and |pending|>=2.
    Start it just before the crossing publication: signed carry in
    the NEW direction is <=1 (possibly negative), or the separately
    bounded initial debt. All subsequent pulses in that epoch have
    the epoch sign. With no reset/inhibition/calibration change,
    arming completes within initial_arm_upper and at most one new
    direction alignment is necessary, regardless of lead variation.
    Charge a possible in-flight direction wait separately.

    At each prefix, p = p0 + netBase + lead - lead0 - signedService.
    For q = p-lead, lead telescopes. Positive q <= B, negative q >=
    -B-L, where B bounds signed carry plus base arrivals minus service
    and 0<=lead<=L. At |p|<=1 the same inequalities hold directly.
    This is NOT a bound on absolute additions, compare invocation
    demand, or arbitrary request age: a held singleton can outlive
    any finite window. Require complete, independently established
    service premises and publication spacing for every such epoch.
    """
    assert type(maximum_lead) is int and 0<=maximum_lead<=16383
    assert type(initial_carry) is int and 0<=initial_carry<=32768
    assert type(initial_arm_upper) is int and initial_arm_upper>=0
    burst,a=dense_fixed_sign_affine(minimum_period,ratio_units)
    burst+=2*int(ratio_units>0)
    carry=max(1,initial_carry)
    # Reuse the service curve: signed net base is not the physical
    # absolute arrival workload. This use only bounds base minus S
    # within a fixed-sign high-debt epoch, not across disarmed gaps.
    service=affine_busy_contract(burst,a,carry,interval,own,1,Fraction(0),
        latency=latency,competing_burst=competing_burst,competing_rate=competing_rate)
    out=dict(conditional=True,releaseProof=False,
        minimumFirstStoreGapCycles=minimum_period,diagnosticRatioUpperUnits=ratio_units,
        netBaseBurst=burst,netBaseRateStepsPerCycle=str(a),
        netBaseUpperByWindow={str(w):net_base_arrival(w,minimum_period,ratio_units)
                             for w in (640,4096,16383,160000)},
        maximumLeadSteps=maximum_lead,epochSignedCarryUpperSteps=carry,
        initialArmUpperCycles=initial_arm_upper,
        serviceCurve={k:v for k,v in service.items() if k not in
            ("conditionalEligibleBacklogUpperSteps","conditionalEligibleDelayUpperCycles")},
        conditionalSustainedRateFits=service["conditionalSustainedRateFits"],
        baseResidualLowerSteps=None,baseResidualUpperSteps=None,
        absolutePendingUpperSteps=None,highDebtEpochDeliveryOrExitUpperCycles=None,
        heldSingletonWallAgeUpperCycles=None,physicalToleranceSelected=False)
    if not service["conditionalSustainedRateFits"]:
        return out
    # Include first publication->arm plus integer endpoint convention.
    # Ceil the underlying rate-latency curve before the backlog algebra.
    L=service["serviceLatencyUpperCycles"]+initial_arm_upper+1
    sigma=burst+carry+int(a>0)
    b=sigma+a*L
    B=max(carry,b.numerator//b.denominator)
    mu=Fraction(service["serviceRateStepsPerCycle"])
    # If the high-debt epoch continues without sign change, all older
    # requests are serviced or cancelled; otherwise the epoch ends.
    # The same request may survive the exit, so no wall-age assertion.
    bound=B+maximum_lead
    out.update(baseResidualLowerSteps=-bound,baseResidualUpperSteps=B,
               absolutePendingUpperSteps=bound,
               highDebtEpochDeliveryOrExitUpperCycles=L+ceildiv(bound*mu.denominator,mu.numerator))
    return out


def signed_tracking_contract(busy, maximum_lead, may_hold_singleton, initial_carry=0):
    """Lift an eligible-busy bound to a conditional signed position bound.

    Required for EVERY eligible busy epoch, not just a sampled window:
    all-window absolute arrivals, alignment/control and competing-work
    envelopes; stable calibration; non-inhibited owner; no uncharged
    changes or lost compares. At an epoch start carry is zero, a held
    mismatch singleton, or the independently bounded initial debt.
    A sign reversal cancels older opposite demand. FIFO delivery of
    surviving requests is an attribution convention, not a physical
    per-request identity.

    A held singleton breaks eligibility, not count conservation.
    Its wall age (including a later release) is unbounded unless the
    caller separately proves release or cancellation within a deadline.
    A finite eligible-service bound must not be reported as that age.
    """
    assert type(maximum_lead) is int and 0<=maximum_lead<=16383
    assert type(may_hold_singleton) is bool
    assert type(initial_carry) is int and 0<=initial_carry<=32768
    carry=max(initial_carry,int(may_hold_singleton))
    assert busy["carryPendingUpperSteps"]>=carry
    out=dict(conditional=True,releaseProof=False,
             heldMismatchDebtUpperSteps=int(may_hold_singleton),
             initialCarryUpperSteps=initial_carry,
             maximumLeadSteps=maximum_lead,
             absolutePendingUpperSteps=None,signedPendingLowerSteps=None,
             signedPendingUpperSteps=None,baseResidualLowerSteps=None,
             baseResidualUpperSteps=None,
             continuouslyEligibleDeliveryUpperCycles=None,
             newSurvivingRequestWallAgeUpperCycles=None,
             heldSingletonWallAgeUpperCycles=None if may_hold_singleton else 0,
             requiresAllEligibleEpochs=True,physicalToleranceSelected=False)
    if not busy["conditionalSustainedRateFits"]:
        return out
    bound=max(carry,busy["conditionalEligibleBacklogUpperSteps"])
    mu=Fraction(busy["serviceRateStepsPerCycle"])
    # At publication a surviving request has at most bound requests
    # including itself ahead of the next service. Subsequent requests
    # cannot get ahead of it. Charge a fresh service latency plus B/mu.
    service=busy["serviceLatencyUpperCycles"]+ceildiv(bound*mu.denominator,mu.numerator)
    out.update(absolutePendingUpperSteps=bound,signedPendingLowerSteps=-bound,
               signedPendingUpperSteps=bound,
               baseResidualLowerSteps=-bound-maximum_lead,
               baseResidualUpperSteps=bound,
               continuouslyEligibleDeliveryUpperCycles=service,
               newSurvivingRequestWallAgeUpperCycles=None if may_hold_singleton else service)
    return out

def self_test():
    cases=0
    for n in range(1,100):
        for e in range(1,n+1):
            error=0;actual=[]
            for slot in range(1,n+1):
                error-=e
                if error<0:actual.append(slot);error+=n
            assert actual==[e_slot(n,e,i) for i in range(1,e+1)]
            cases+=1
    # Compare compressed sufficient checks against explicit publication
    # chronology using the same conditional service assumptions.
    rng=random.Random(32003951)
    for _ in range(10000):
        interval=rng.choice((1,36,40,255,10000))
        own=rng.randrange(100,300);latency=rng.randrange(0,6000)
        jitter=rng.randrange(0,500)
        initial=rng.choice((True,False,None));wait=rng.choice((True,False))
        segments=[]
        for _ in range(rng.randint(1,8)):
            n=rng.randrange(1,40)
            segments.append(dict(primarySteps=n,nominalESteps=rng.randrange(n+1),
                forward=rng.choice((True,False)),minimumSlotCycles=rng.randrange(1,30000),
                maxPulsesPerESlot=rng.choice((1,2))))
        got=no_advance_chain(segments,interval,own,latency,initial,wait,jitter)
        anchored=queue_compare_anchor_chain(segments,interval,own,latency,initial,wait)
        assert not got["conditionalNoNominalERetry"] or anchored["conditionalNoNominalERetry"]
        assert anchored["requiresReviewedAnchorPremises"] and anchored["physicalEdgeJitterBoundCycles"] is None
        direction=initial;end=0;prior_time=prior_need=None;fits=True
        for seg in segments:
            n,e,t,b=(seg[k] for k in ("primarySteps","nominalESteps","minimumSlotCycles","maxPulsesPerESlot"))
            error=0
            for _ in range(n):
                end+=t;error-=e
                if error>=0:continue
                error+=n
                if prior_time is not None:
                    fits &= end-prior_time-jitter>prior_need
                prior_need=burst_complete_upper(b,interval,own,latency,
                    direction is None or direction!=seg["forward"],prior_time is None and wait,
                    initial_reset_possible=prior_time is None)
                prior_time=end;direction=seg["forward"]
        # The compressed min interior spacing can be pessimistic but
        # cannot accept an explicitly failing gap.
        assert not got["conditionalNoNominalERetry"] or fits
        if prior_time is not None:
            assert got["additionalStationaryDrainUpperCycles"]==max(0,prior_need+jitter-(end-prior_time))
        cases+=1
    # Check exact rational busy bound versus discrete service lower curve
    # at selected integer windows, including rounding and direction bursts.
    for _ in range(5000):
        i=rng.choice((1,36,40,255,10000));c=rng.randrange(100,300);l=rng.randrange(6000)
        b=rng.randrange(100);carry=rng.randrange(2);db=rng.randrange(4)
        dr=Fraction(rng.randrange(3),100000);ar=Fraction(rng.randrange(10),100000)
        row=affine_busy_contract(b,ar,carry,i,c,db,dr,latency=l)
        if row["conditionalSustainedRateFits"]:
            P=row["pulseBlockUpperCycles"];D=row["alignmentUpperCycles"]
            for t in (1,64,1000,16384,160000,10000000):
                arrivals=b+carry+ceildiv((ar*t).numerator,(ar*t).denominator)
                aligns=db+ceildiv((dr*t).numerator,(dr*t).denominator)
                lower=max(0,ceildiv(t-D*(aligns+1),P)-2)
                assert arrivals-lower<=row["conditionalEligibleBacklogUpperSteps"]
        cases+=1
    # Exact half-open count and affine rounding. Exercise both small
    # fractions and the stress ratio; no 419430 production admission.
    for period in (1,2,63,512,3200,16000):
        for ratio in (0,1,419430,ECMP_UNIT-1,ECMP_UNIT):
            burst,rate=dense_fixed_sign_affine(period,ratio)
            for t in (1,period,period+1,2*period-1,2*period,16383,160000):
                n=ceildiv(t,period)
                bound=dense_arrival(t,period,ratio)
                assert bound==n+ceildiv(n*ratio,ECMP_UNIT)
                assert bound<=burst+ceildiv((rate*t).numerator,(rate*t).denominator)
                assert dense_arrival(t,period,ratio,n)<=2*n
                cases+=1
    # Alternate signs across the carry boundary. Even 1 Q23 unit can
    # cause an extra pulse on every slot (initial remainder U-1).
    rem=ECMP_UNIT-1
    for i in range(100):
        sign=1 if i%2==0 else -1
        extra,rem=divmod(rem+sign,ECMP_UNIT)
        assert extra==sign
    assert dense_arrival(100,1,1,100)==200
    busy=affine_busy_contract(2,Fraction(1000,CLOCK),1,36,283,1,Fraction(0),latency=5804)
    held=signed_tracking_contract(busy,100,True)
    assert held["absolutePendingUpperSteps"]>=1
    assert held["baseResidualLowerSteps"]==-held["absolutePendingUpperSteps"]-100
    assert held["continuouslyEligibleDeliveryUpperCycles"]>0
    assert held["newSurvivingRequestWallAgeUpperCycles"] is None
    ordinary=signed_tracking_contract(busy,0,False)
    assert ordinary["newSurvivingRequestWallAgeUpperCycles"]==ordinary["continuouslyEligibleDeliveryUpperCycles"]
    # Independent integer chronology: include either boundary of the
    # two stores, arbitrary signs, varying ratio and sparse E slots.
    # The alternating-sign 1-unit case is a worst absolute-arrival
    # witness but has zero signed net over every complete pair.
    for _ in range(500):
        P=rng.randint(2,30)
        cap=rng.choice((0,1,419430,ECMP_UNIT-1,ECMP_UNIT))
        rem=rng.randrange(ECMP_UNIT)
        events=[];time=0
        for slot in range(rng.randint(2,24)):
            time+=P+rng.randrange(P)
            sign=rng.choice((-1,1))
            ratio=rng.randrange(cap+1)
            extra,rem=divmod(rem+sign*ratio,ECMP_UNIT)
            events.append((time,sign))
            if extra:events.append((time+rng.randrange(1,P),extra))
        boundaries={0}
        for t,_ in events:boundaries.update((t,t+1))
        for left in boundaries:
            for right in boundaries:
                if right<=left:continue
                net=sum(v for t,v in events if left<=t<right)
                assert abs(net)<=net_base_arrival(right-left,P,cap)
                cases+=1
    # Check the telescoping epoch bound against the discrete lower
    # supply curve, including variable lead extrema and both signs.
    for _ in range(5000):
        P=rng.randrange(1000,40000)
        cap=rng.choice((0,1,419430,ECMP_UNIT))
        lead=rng.randrange(16384);carry=rng.randrange(8)
        arm=rng.randrange(3000);own=rng.randrange(100,300)
        latency=rng.randrange(6000);interval=rng.choice((36,40,255))
        row=signed_epoch_contract(P,cap,lead,carry,arm,interval,own,latency=latency)
        if row["conditionalSustainedRateFits"]:
            service=row["serviceCurve"];B=row["baseResidualUpperSteps"]
            block=service["pulseBlockUpperCycles"]
            align=service["alignmentUpperCycles"]
            for t in (1,64,1000,16383,160000,10000000):
                arrivals=net_base_arrival(t,P,cap)
                supply=max(0,ceildiv(t-arm-1-2*align,block)-2)
                # Max positive q at lead0=0, max negative q at lead0=L.
                assert max(1,carry)+arrivals-supply<=B
                assert max(1,carry)+arrivals+lead-supply<=row["absolutePendingUpperSteps"]
            assert row["baseResidualLowerSteps"]==-B-lead
            assert row["heldSingletonWallAgeUpperCycles"] is None
        cases+=1
    for interval in (1,36,40,254,255,10000):
        for P in (1,512,3200,16000,16000000):
            for cap in (0,1,419430,ECMP_UNIT):
                row=dense_service_targets(P,cap,interval,283)
                rate=Fraction(row["diagnosticDemandRateStepsPerCycle"])
                k=ceildiv(interval,CHUNK)
                block=row["pulseBlockWithoutResponseUpperCycles"]
                lat=row["sufficientCompareResponseTargetCycles"]
                if lat is None:
                    assert rate*block>1
                else:
                    assert rate*(block+k*lat)<=1<rate*(block+k*(lat+1))
                    rho=Fraction(row["sufficientUnavailableAffineRateMaximum"])
                    assert 0<=rho<1 and rate*block+rho==1
                cases+=1
    return cases+2

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--advance-service-report",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--tested-merge",required=True)
    args=p.parse_args()
    service=json.loads(args.advance_service_report.read_text())
    assert service["sha256"]==args.archive_sha256 and service["testedMerge"]==args.tested_merge
    output=dict(sha256=args.archive_sha256,testedMerge=args.tested_merge,
        arithmeticCases=self_test(),compressedChainEnvelopeCases=chain_envelope_self_test(),boards={},releaseProof=False,
        scope="Conditional synthetic inputs, no production admission or selected tolerance")
    assert set(service["boards"])=={"RF1000","RF2000","RF2000v2","RF2000-X44"}
    for board,s in service["boards"].items():
        assert s["elapsedArrivalSourceReview"]["reviewed"] is True
        own=s["ownInvocationUpperCycles"];lat=s["pendingAdmission"]["pendingToSelectionUpperCycles"]
        interval=40 if board=="RF2000v2" else 36
        steps=256 if board=="RF2000v2" else 280
        rows={}
        for name,e,pulses in (("sparse_nominal",23,1),("sparse_ecmp",23,2),("dense_ecmp",100,2)):
            seg=dict(primarySteps=100,nominalESteps=e,forward=True,
                minimumSlotCycles=3200,maxPulsesPerESlot=pulses)
            rows[name]=no_advance_chain([seg,seg],interval,own,lat,initial_direction=True,
                initial_direction_wait_possible=False,publication_jitter=0)
        plateau={};signed_epochs={}
        charges=s["pendingAdmission"]["charges"]
        # Conditional normal queued arm in the same-image reviewed
        # masked contexts, not an independently proved admission bound.
        arm_upper=max(charges["currentTimer1BlackoutIncludingEntry"],
                      charges["oneNonTimer1CarryIn"],
                      charges["oneForegroundBlackout"])
        for rate in (1000,5000):
            period=CLOCK//rate
            for ratio in (0,419430,ECMP_UNIT):
                burst,slope=dense_fixed_sign_affine(period,ratio)
                busy=affine_busy_contract(burst,slope,1,interval,own,1,Fraction(0),latency=lat)
                key=f"{rate}-{ratio}"
                target=dense_service_targets(period,ratio,interval,own)
                signed_epochs[key]=signed_epoch_contract(period,ratio,
                    rate*1310//65536,0,arm_upper,interval,own,latency=lat)
                plateau[key]=dict(minimumPeriodCycles=period,diagnosticRatioUnits=ratio,
                    conditionalSustainedSupplyTargets=target,
                    absoluteAdditionsUpperByWindow={str(w):dense_arrival(w,period,ratio)
                        for w in (640,4096,16383,160000)},
                    mixedDirectionUpperByWindow={str(w):dense_arrival(w,period,ratio,ceildiv(w,period))
                        for w in (640,4096,16383,160000)},
                    conditionalEligibleBusy=busy,
                    conditionalSignedTracking=signed_tracking_contract(busy,rate*1310//65536,True),
                    scope="Hypothetical fixed-sign plateau with constant lead, proved minimum publication gap required; not general workload or group selection")
        output["boards"][board]=dict(factoryStepsPerMM=steps,periodTicks=interval,
            conditionalDensePlateau=plateau,
            conditionalSignedHighDebtEpoch=signed_epochs,
            syntheticNoAdvanceChains=rows,
            onePulseSameDirectionUpperCycles=burst_complete_upper(1,interval,own,lat,False),
            twoPulsesReversalUpperCycles=burst_complete_upper(2,interval,own,lat,True),
            syntheticAdvanceBusyContract=affine_busy_contract(14,Fraction(1000,CLOCK),1,
                interval,own,1,Fraction(0),latency=lat),
            syntheticInputs="3200 cycles/slot, zero publication jitter only for arithmetic illustration; not an actual linked spacing bound")
    print(json.dumps(output,indent=2))

if __name__=="__main__":
    main()
