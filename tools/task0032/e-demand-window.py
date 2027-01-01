#!/usr/bin/env python3
"""Step-domain E arrival interface for the common finite-window admission.

This is not a production speed cap. The caller must bound the actual
number of completed primary slots and all intersecting segment fragments
(including carry-in, joins, stop and resumed profiles) in the time window.
Do not infer that count from a nominal feed or IRQ invocation count.
All demand is expressed in physical E steps, before signed cancellation;
the signed physical tracking residual is a separate quantity.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from math import isqrt
from pathlib import Path
import random
import zipfile

from advance_arrival import window_service_budget
from advance_service import response_limited_lower_bound

Q16=65536
ECMP_UNIT=1<<23
CLOCK=16000000

def ceildiv(n,d):
    assert n>=0 and d>0
    return (n+d-1)//d

def base_count(primary,e,slots,offset=None):
    """E starts at zero Bresenham phase; arbitrary offset can be unknown."""
    assert all(type(v) is int for v in (primary,e,slots))
    assert 0<primary<=0x7fffffff and 0<=e<=primary and 0<=slots<=primary
    if offset is None:
        return ceildiv(slots*e,primary)
    assert type(offset) is int and 0<=offset<=primary-slots
    return ceildiv((offset+slots)*e,primary)-ceildiv(offset*e,primary)

def ecmp_upper(n,ratio):
    """Same-sign run, arbitrary normalized carry-in, dynamically varying ratio <= ratio."""
    assert type(n) is int and n>=0 and type(ratio) is int and 0<=ratio<=ECMP_UNIT
    return ceildiv(n*ratio,ECMP_UNIT)

def lead(rate,gain):
    assert type(rate) is int and 0<=rate<=65535
    assert type(gain) is int and 0<=gain<=32768
    # Only ordinary queued motion can have a fractional gain above 16384.
    assert gain<=16384 or rate<=31250
    return rate*gain//Q16

def held_unit(rate,gain):
    # The published lead is either the floor F or F+1. The latter is
    # impossible at an integer target or above the admitted domain.
    return int(lead(rate,gain)<16383 and bool(rate*gain%Q16))

def maximum_rate_jump(acceleration,maximum):
    """For ordinary admitted energy slots, |endEnergy-beforeEnergy| <= 2*a."""
    assert type(acceleration) is int and 0<acceleration<1024000000
    assert type(maximum) is int and 0<maximum<=31250
    drop=2*acceleration
    r=isqrt(drop)
    return min(maximum,r+int(r*r!=drop))

def fixed_target_run_bound(n,start,end,gain,acceleration,maximum):
    """Lead variation during one constant-target run of the queued owner.

    For a fixed desired energy and nonincreasing remaining-distance cap,
    the effective target is nonincreasing. Once a valid slot decreases
    energy, its endpoint is at least that slot's target, so no following
    slot in the run can increase it. Thus the root and floor target sequence
    is unimodal, including plateaux. No assertion that the entire move
    is monotone, or that DigitFlow cannot publish a different target.

    For every peak reached in n slots, two reachable-energy inequalities
    give 2*peak <= startEnergy+endEnergy+n*drop. Endpoints here are
    integer floor roots, so upper-bound their unknown residual energy.
    This is valid for both acceleration and braking and caps at maximum.
    """
    assert type(n) is int and n>0 and 0<=start<=maximum and 0<=end<=maximum
    jump=maximum_rate_jump(acceleration,maximum)
    assert abs(end-start)<=n*jump
    ceiling=maximum*maximum
    upper_start=min(ceiling,(start+1)**2-1)
    upper_end=min(ceiling,(end+1)**2-1)
    peak=isqrt(min(ceiling,(upper_start+upper_end+2*acceleration*n)//2))
    assert peak>=max(start,end)
    lp,ls,le=lead(peak,gain),lead(start,gain),lead(end,gain)
    # For successive floor targets F and actual leads L, L' lies between
    # L and F'. Thus (L'-L)+ <= (F'-F)+, and (L-L')+ + (L'-F') equals
    # (L-F')+, at most (L-F) + (F-F')+. Only the entering held fraction
    # can add a unit of negative variation over the entire run.
    carry=held_unit(start,gain)
    return dict(peakRateUpper=peak,positiveVariationUpper=lp-ls,
                negativeVariationUpper=lp-le+carry,
                absoluteVariationUpper=2*lp-ls-le+carry,
                positiveMutationUpper=min(n,lp-ls),
                negativeMutationUpper=min(n,lp-le+carry))

def fragment(primary,e,slots,ratio,gain,acceleration,maximum,
             offset=None,monotone_runs=None,boundary_jumps=(),forward=None,
             fixed_target_runs=None):
    """Bound one intersecting same-sign segment fragment.

    With no independent monotonicity/variation proof, charge the maximum
    rate/lead jump at *every* completed slot (DigitFlow can reverse ramps).
    If supplied, monotone_runs is a complete sequence of
    (completed_slots, actual_start_rate, actual_end_rate) with shared
    endpoints. Each run's monotonicity is an external proven premise, not
    established by endpoint arithmetic. Floor variation telescopes, with at
    most one extra negative unit for a held fraction at entry. A join with changed gain, suspend/resume,
    stationary lead release or other publication not covered by the
    ordinary slot bound must be explicitly charged in boundary_jumps.
    Each item is an independently bounded magnitude in physical steps.
    Nominal E and ECMP have the same sign within a fragment. A sign
    change requires a new fragment and a new ECMP rounding allowance.
    forward is a proven nominal E direction (None if unknown). Lead
    updates may have either sign independently of nominal E direction.
    """
    # fixed_target_runs, mutually exclusive with monotone_runs, covers
    # every slot with (length,startRoot,endRoot). The caller establishes
    # fixed requested target, immutable gain/acceleration and the real
    # nonincreasing cap in each run. Split at every scale/brake/owner
    # change; charge lead publications between runs separately.
    assert monotone_runs is None or fixed_target_runs is None
    assert forward is None or type(forward) is bool
    base=base_count(primary,e,slots,offset)
    extra=ecmp_upper(base,ratio)
    rate_jump=maximum_rate_jump(acceleration,maximum)
    assert 0<=gain<=32768
    floor_jump=ceildiv(gain*rate_jump,Q16)
    carry=int(gain!=0 and slots>0)
    # A single slot can release a held unit as well as today's floor
    # change. Over an uninterrupted fragment charge this carry only once.
    max_lead_jump=floor_jump+carry
    ordinary_lead=slots*floor_jump+carry
    positive_lead_mutations=negative_lead_mutations=min(slots,ordinary_lead)
    if monotone_runs is not None:
        assert sum(r[0] for r in monotone_runs)==slots
        last=None
        telescoped=0
        positive_lead_mutations=negative_lead_mutations=0
        for n,start,end in monotone_runs:
            assert type(n) is int and n>=0
            assert 0<=start<=maximum and 0<=end<=maximum
            assert abs(end-start)<=n*rate_jump
            assert last is None or start==last
            change=lead(end,gain)-lead(start,gain)
            release=held_unit(start,gain) if n else 0
            telescoped+=abs(change)+release
            positive_lead_mutations+=min(n,max(0,change))
            negative_lead_mutations+=min(n,max(0,-change)+release)
            last=end
        ordinary_lead=min(ordinary_lead,telescoped)
    if fixed_target_runs is not None:
        assert sum(r[0] for r in fixed_target_runs)==slots
        last=None;variation=0
        positive_lead_mutations=negative_lead_mutations=0
        for n,start,end in fixed_target_runs:
            assert last is None or start==last
            b=fixed_target_run_bound(n,start,end,gain,acceleration,maximum)
            variation+=b["absoluteVariationUpper"]
            positive_lead_mutations+=b["positiveMutationUpper"]
            negative_lead_mutations+=b["negativeMutationUpper"]
            last=end
        ordinary_lead=min(ordinary_lead,variation)
    assert all(type(v) is int and 0<=v<=16383 for v in boundary_jumps)
    boundary=sum(boundary_jumps)
    # Each nonzero signed lead publication consumes at least one unit of
    # absolute variation; base and ECMP are separate atomic additions.
    boundary_mutations=sum(v!=0 for v in boundary_jumps)
    lead_mutations=min(slots,ordinary_lead)
    mutations=base+extra+lead_mutations+boundary_mutations
    positive_mutations=(base+extra if forward is not False else 0)+min(lead_mutations,positive_lead_mutations)+boundary_mutations
    negative_mutations=(base+extra if forward is not True else 0)+min(lead_mutations,negative_lead_mutations)+boundary_mutations
    ordinary_burst=int(base>0)+int(extra>0)+min(max_lead_jump,ordinary_lead)
    # A boundary can share a vector with an ordinary slot or with a
    # previous fragment's final base/ECMP. Do not lose that carry-in.
    burst=ordinary_burst+boundary
    return dict(primarySteps=primary,segmentESteps=e,completedSlotsUpper=slots,
        offset=offset,nominalForward=forward,ecmpRatioUnitsUpper=ratio,gainQ16=gain,
        primaryAcceleration=acceleration,maximumPrimaryRate=maximum,
        nominalEUpper=base,ecmpUpper=extra,ordinaryLeadVariationUpper=ordinary_lead,
        boundaryLeadVariationUpper=boundary,absoluteAdditionsUpper=base+extra+ordinary_lead+boundary,
        atomicMutationsUpper=mutations,positiveMutationUpper=positive_mutations,
        negativeMutationUpper=negative_mutations,maximumRateJumpPerSlot=rate_jump,
        maximumOrdinaryLeadJumpPerSlot=max_lead_jump,
        fragmentBurstUpper=burst,monotoneRuns=monotone_runs,fixedTargetRuns=fixed_target_runs,
        boundaryJumps=list(boundary_jumps),releaseProof=False)

def lead_boundary_upper(old_gain,old_low,old_high,new_gain,new_low,new_high):
    """Independent old/new attained rate intervals, not nominal speed equality."""
    assert old_low<=old_high and new_low<=new_high
    a,b=lead(old_low,old_gain),lead(old_high,old_gain)
    c,d=lead(new_low,new_gain),lead(new_high,new_gain)
    # The new lead cannot overshoot either the old lead or the new
    # floor. Only the falling edge can release an extra old fraction.
    return max(b+held_unit(old_high,old_gain)-c,d-a,0)

def direction_upper(positive,negative,mutations,controls):
    """Bound direction alignments, independently of cooldown and pulse rate.

    Between controls that may reset the direction, alignment signs alternate.
    Each alignment to one sign needs a fresh publication of that sign since
    the preceding alignment to it, or carry-in to the control-free interval.
    Thus each sign has at most its publication count plus one per interval.
    Count both signs and take twice the smaller count (plus two per interval).
    Charge *all* controls as possible resets; publications caused by controls
    must already be in the signed mutation bounds. This is intentionally
    independent of physical delivery, signed cancellation, and hysteresis.
    """
    assert all(type(v) is int and v>=0 for v in (positive,negative,mutations,controls))
    return min(mutations+controls+1,2*(min(positive,negative)+controls+1))

def aggregate(window,fragments,carry_pending,interval,steps_per_mm,own,latency,
              controls=0,directions=None,cold_starts=None,guard_arms=None,
              max_slots_per_dispatch=1):
    """Interface to the final joint CPU/IRQ admission and physical lag proof.

    The caller supplies complete fragment and control arrival envelopes
    for this window. Any lead movement from a control transition is also
    charged as a boundary jump; controls counts only additional mutations.
    max_slots_per_dispatch is an external bound on completed ordinary
    slots in one dispatch (currently one, not a future packing default).
    A busy-window residual is conditional on continuous
    eligible signed debt; a mismatched held singleton is not eligible.
    Checking an arbitrary observation window does not prove a global
    backlog bound. All possible busy suffixes and sustainable repeated
    windows must be bounded, with carry-in and competing services.
    """
    assert type(carry_pending) is int and 0<=carry_pending<=32768
    assert type(controls) is int and controls>=0
    assert steps_per_mm>0
    assert type(max_slots_per_dispatch) is int and max_slots_per_dispatch>=1
    adds=sum(f["absoluteAdditionsUpper"] for f in fragments)
    mutations=controls+sum(f["atomicMutationsUpper"] for f in fragments)
    positive=sum(f["positiveMutationUpper"] for f in fragments)
    negative=sum(f["negativeMutationUpper"] for f in fragments)
    derived_directions=direction_upper(positive,negative,mutations-controls,controls)
    dirs=derived_directions if directions is None else min(derived_directions,directions)
    demand=window_service_budget(window,carry_pending,adds,mutations,interval,
                                 cold_starts,dirs,guard_arms)
    supply=response_limited_lower_bound(window,interval,own,latency,dirs)
    residual=max(0,carry_pending+adds-supply["completePulseLower"])
    max_slot_lead=max((min(f["maximumOrdinaryLeadJumpPerSlot"],f["ordinaryLeadVariationUpper"])
                       for f in fragments),default=0)
    boundary_lead=sum(f["boundaryLeadVariationUpper"] for f in fragments)
    max_lead=min(sum(f["ordinaryLeadVariationUpper"] for f in fragments),
                 max_slots_per_dispatch*max_slot_lead)+boundary_lead
    # Each nominal/ECMP stream is one indivisible quantum at a slot;
    # a large discrete Advance jump is not an unavoidable single-step
    # rounding error. Report it, do not declare it mechanically allowed.
    base_burst=min(max_slots_per_dispatch,sum(f["nominalEUpper"] for f in fragments))
    ecmp_burst=min(max_slots_per_dispatch,sum(f["ecmpUpper"] for f in fragments))
    return dict(windowCycles=window,carryPendingAbs=carry_pending,
        fragmentCount=len(fragments),absoluteAdditionsUpper=adds,
        atomicMutationUpper=mutations,positiveMutationUpper=positive,
        negativeMutationUpper=negative,derivedDirectionServiceUpper=derived_directions,
        directionServiceUpper=dirs,
        compareDemand=demand,conditionalEligiblePulseSupply=supply,
        conditionalBusyResidualUpper=residual,
        conditionalBusyResidualFilamentMM=float(Fraction(residual,1)/steps_per_mm),
        filamentQuantumMM=float(Fraction(1,1)/steps_per_mm),
        maxOrdinarySlotsPerDispatch=max_slots_per_dispatch,
        baseECMPDispatchBurstUpperSteps=base_burst+ecmp_burst,
        leadPublicationBurstUpperSteps=max_lead,
        conservativeInstantaneousBurstUpperSteps=base_burst+ecmp_burst+max_lead,
        physicalToleranceSelected=False,releaseProof=False)

def self_test():
    tested=0
    # Independent zero-phase integer recurrence, arbitrary fragment offset
    # and phase-independent ceil bound.
    for n in range(1,33):
        for e in range(n+1):
            error=0
            counts=[0]
            for _ in range(n):
                error-=e
                pulse=error<0
                if pulse:error+=n
                counts.append(counts[-1]+pulse)
            assert counts[-1]==e
            for offset in range(n+1):
                for size in range(n-offset+1):
                    exact=counts[offset+size]-counts[offset]
                    assert base_count(n,e,size,offset)==exact
                    assert exact<=base_count(n,e,size)
                    tested+=1
    # Dynamic ECMP ratio and normalized carry-in, both signs, exact
    # integer remainder ledger. Opposite signs must split fragments.
    rng=random.Random(320039)
    for _ in range(12000):
        maximum=rng.randrange(ECMP_UNIT+1)
        n=rng.randrange(65)
        rem=rng.randrange(ECMP_UNIT)
        sign=rng.choice((-1,1))
        count=0
        for _ in range(n):
            rem+=sign*rng.randrange(maximum+1)
            if rem<0 or rem>=ECMP_UNIT:
                rem-=sign*ECMP_UNIT
                count+=1
            assert 0<=rem<ECMP_UNIT
        assert count<=ecmp_upper(n,maximum)
        tested+=1
    # Exact floor roots and truncated Q16 targets differ by at most the ceil of
    # the maximum one-slot energy jump. Test both acceleration signs.
    for _ in range(40000):
        vmax=rng.randint(1,31250)
        a=rng.randint(1,1023999999)
        x=rng.randint(0,vmax*vmax)
        y=rng.randint(max(0,x-2*a),min(vmax*vmax,x+2*a))
        gain=rng.randint(0,32768)
        rate_jump=maximum_rate_jump(a,vmax)
        assert abs(isqrt(y)-isqrt(x))<=rate_jump
        assert abs(lead(isqrt(y),gain)-lead(isqrt(x),gain))<=ceildiv(gain*rate_jump,Q16)
        tested+=1
    # Independent interval-intersection oracle for constant target runs,
    # including falling caps, arbitrary initial energy and plateau turns.
    balances=random.Random(440029)
    for _ in range(16000):
        vmax=rng.randint(1,31250);ceiling=vmax*vmax
        a=rng.randint(1,1023999999);drop=2*a
        gain=rng.randint(0,32768)
        start=rng.randint(0,ceiling);energy=start;cap=ceiling
        target=rng.randint(0,ceiling);n=rng.randint(1,64)
        positive=negative=pm=nm=0;descending=False;peak=isqrt(start)
        actual=lead(peak,gain)+held_unit(peak,gain)
        up=down=0
        for k in range(n):
            low=max(0,energy-drop)
            cap=rng.randint(low,cap)
            end=max(low,min(energy+drop,cap,target))
            assert 0<=end<=cap and abs(end-energy)<=drop
            if end<energy:descending=True
            if end>energy:assert not descending
            change=lead(isqrt(end),gain)-lead(isqrt(energy),gain)
            positive+=max(0,change);negative+=max(0,-change)
            pm+=int(change>0);nm+=int(change<0)
            q=isqrt(end)*gain
            ceiling_step=ceildiv(q,Q16) if balances.getrandbits(1) else q//Q16
            output=min(ceiling_step,max(actual,q//Q16))
            up+=max(0,output-actual);down+=max(0,actual-output)
            actual=output
            peak=max(peak,isqrt(end));energy=end
        b=fixed_target_run_bound(n,isqrt(start),isqrt(energy),gain,a,vmax)
        assert peak<=b["peakRateUpper"]
        assert up<=positive and down<=negative+held_unit(isqrt(start),gain)
        assert up<=b["positiveVariationUpper"] and down<=b["negativeVariationUpper"]
        assert positive<=b["positiveVariationUpper"] and negative<=b["negativeVariationUpper"]
        assert pm<=b["positiveMutationUpper"] and nm<=b["negativeMutationUpper"]
        assert positive+negative<=b["absoluteVariationUpper"]
        fragment_bound=fragment(n,n,n,0,gain,a,vmax,forward=True,
                fixed_target_runs=((n,isqrt(start),isqrt(energy)),))
        assert positive+negative<=fragment_bound["ordinaryLeadVariationUpper"]
        assert pm+n<=fragment_bound["positiveMutationUpper"] and nm<=fragment_bound["negativeMutationUpper"]
        tested+=1
    # Exercise fractional carry and arbitrary pending signs on constant,
    # monotone and varying targets. Keep the existing seeded controls intact.
    check=random.Random(440012)
    for _ in range(4096):
        gain=check.randrange(32769)
        x=check.randrange(31000)
        n=check.randint(2,32)
        mode=check.randrange(4)
        dr=check.choice((-1,1))
        x=max(n*4,min(x,31000-n*4))
        start=x
        prior=x
        value=lead(x,gain)+held_unit(x,gain)
        pos=neg=0
        for slot in range(n):
            if mode:
                x+=check.randint(-4,4) if mode==1 else dr*check.randrange(5)
            q=x*gain
            floor=lead(x,gain)
            # Independent clamp to [floor,ceil] when there is no
            # positive balance, otherwise take the floor unconditionally.
            high=ceildiv(q,Q16) if check.randrange(2) else floor
            nxt=min(high,max(value,floor))
            pos+=max(0,nxt-value);neg+=max(0,value-nxt)
            assert floor<=nxt<=floor+held_unit(x,gain)
            assert abs(nxt-value)<=lead_boundary_upper(gain,prior,prior,gain,x,x)
            value=nxt
            prior=x
        a=fragment(n,0,n,0,gain,228570,31250,forward=True,
                monotone_runs=None if mode==1 else ((n,start,x),))
        assert pos+neg<=a["ordinaryLeadVariationUpper"]
        if mode!=1:
            b=fixed_target_run_bound(n,start,x,gain,228570,31250)
            assert pos<=b["positiveVariationUpper"] and neg<=b["negativeVariationUpper"]
        tested+=1
    # A constant floor can still release one entering unit.
    assert fragment(1,0,1,0,32768,1,3,monotone_runs=((1,3,3),))["ordinaryLeadVariationUpper"]==1
    # The worst discrete lead jump can be much larger than one E step.
    assert fragment(100,100,1,ECMP_UNIT,1310,228570,5000)["maximumOrdinaryLeadJumpPerSlot"]==15
    assert fragment(100,23,1,ECMP_UNIT,301,228570,5000)["maximumOrdinaryLeadJumpPerSlot"]==5
    assert fragment(100,100,1,ECMP_UNIT,16384,228570,5000)["maximumOrdinaryLeadJumpPerSlot"]==171
    assert lead_boundary_upper(1310,1000,1000,301,0,5000)==20
    assert lead(31250,32768)==15625 and lead(65535,16384)==16383
    # 0.75 requested steps can round to zero with carry-in. At 250 ms
    # this segment has a pressure gain of 12288 despite no nominal pulses.
    assert fragment(1,0,1,0,12288,228570,5000)["maximumOrdinaryLeadJumpPerSlot"]==128
    assert lead(5000,28672)==2187
    f1=fragment(100,100,2,ECMP_UNIT,1310,228570,5000,boundary_jumps=(7,))
    f2=fragment(100,100,2,ECMP_UNIT,1310,228570,5000,boundary_jumps=(11,))
    for group in (1,2,3,4,8):
        x=aggregate(160000,[f1,f2],0,36,280,283,5804,max_slots_per_dispatch=group)
        n=min(group,4)
        assert x["conservativeInstantaneousBurstUpperSteps"]==n*2+min(n*15,58)+18
        tested+=1
    # A sign-only ledger with service, publication and reset interleaving.
    # This deliberately allows alignment on singletons as a superset of
    # the real policy; a control can reset direction but not add debt.
    for _ in range(12000):
        pending=rng.randint(-8,8)
        direction=rng.choice((-1,0,1))
        positive=negative=controls=alignments=0
        for _ in range(rng.randrange(100)):
            op=rng.randrange(5)
            if op==0:
                pending+=rng.randint(1,8);positive+=1
            elif op==1:
                pending-=rng.randint(1,8);negative+=1
            elif op==2:
                direction=0;controls+=1
            elif pending:
                sign=1 if pending>0 else -1
                if direction!=sign:
                    direction=sign;alignments+=1
                else:
                    pending-=sign
        assert alignments<=direction_upper(positive,negative,positive+negative,controls)
        tested+=1
    f=fragment(100,100,20,ECMP_UNIT,0,228570,5000,forward=True)
    x=aggregate(160000,[f],0,36,280,283,5804)
    assert x["directionServiceUpper"]==2 and x["negativeMutationUpper"]==0
    return tested+5

def source_anchors(z,root):
    expected={
        "StepExecutor.h":("value[3] = 0;", "const bool pulse = next < 0;", "next += primarySteps;"),
        "ExtrusionOutput.h":("int16_t steps=int16_t(q >> 16);",
            "if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;",
            "setLeadSteps(steps);"),
        "StepExecutor.cpp":("const uint32_t lead = uint32_t(speed) * uint16_t(move.stepProfile.advanceL);",
            "Printer::extrusionOutput.trackLead(lead);",
            "Printer::extrusionCompensation.addBaseStep(forward)",
            "Printer::extrusionCompensation.consumeExtraStep(forward)",
            "updateAdvanceSteps(move,entry);","updateAdvanceSteps(move,0);",
            "updateAdvanceSteps(*move,completedRate);"),
        "ExtrusionCompensation.h":("unitsPerStep = INT32_C(8388608)",
            "remainder_ += ratio;", "remainder_ -= ratio;",
            "remainder_ += forward ? -unitsPerStep : unitsPerStep;"),
        "MotionPlanner.cpp":("Extruder::current->advanceL * 65.536f","scale <= 16384.0f",
            "(eSteps / float(primarySteps)) * scale","RMath::max(requestedInterval, int32_t(512))"),
        "ExtrusionPlanner.h":("const float requestedSteps = requestedMM * flow * stepsPerMm;",
            "result = {target, steps, remainder, requestedSteps};"),
        "PreparedQueuedProfile.h":("return diff<=drop?target:before+drop;",
            "const uint32_t end=diff<=drop?target:before-drop;"),
        "Configuration.h":("#define RF_MICRO_STEPS_E                    32",),
        "RF1000.h":("#define EXT0_STEPS_PER_MM (8.75 * RF_MICRO_STEPS_E)",),
        "RF2000.h":("#define EXT0_STEPS_PER_MM (8.0 * RF_MICRO_STEPS_E)",
            "#define EXT0_STEPS_PER_MM (8.75 * RF_MICRO_STEPS_E)"),
    }
    # Current deposition-only ECMP is a subset of the signed upper
    # envelope. Retain the old anchors for historical archived inputs.
    if "bool addDepositionStep()" in z.read(root+"ExtrusionCompensation.h").decode():
        original=expected["StepExecutor.cpp"]
        expected["StepExecutor.cpp"]=original[:2]+(
            "if (forQueue && forward) {",
            "if (move->isXOrYMove() && Printer::extrusionCompensation.addDepositionStep())",
        )+original[4:]
        expected["ExtrusionCompensation.h"]=("unitsPerStep = INT32_C(8388608)",
            "const Units sum = remainder_ + ratio;", "const bool extra = sum >= unitsPerStep;",
            "remainder_ = extra ? sum - unitsPerStep : sum;", "return extra;")
    # Historical archives used integer geometry or a strict substep
    # threshold. Both guarded forms have 0 < eSteps <= 1 and raw >= 1,
    # so the projected gain is at most 16384 even at equality.
    planner=z.read(root+"MotionPlanner.cpp").decode()
    if "float advanceSteps" in planner:
        original=expected["MotionPlanner.cpp"]
        guard="ordinaryHost && draft && scale && eSteps "
        threshold="< 1.0f" if guard+"< 1.0f" in planner else "<= 1.0f"
        expected["MotionPlanner.cpp"]=original[:2]+(
            "float advanceSteps = float(primarySteps);",
            guard+threshold+" && axis <= Y_AXIS",
            "raw >= 1.0f && error < 1.0f && error <= 0.125f * raw && error > 0.01f * raw",
            "advanceSteps = raw;", "(eSteps / advanceSteps) * scale", original[-1])
    # The common board header now owns the unchanged factory feedrate.
    # Historical archived candidates may still own it in each board header.
    common = root+"RFx000Defaults.h"
    if common in z.namelist():
        expected["RFx000Defaults.h"] = ("#define EXT0_MAX_FEEDRATE 25",)
        for file in ("RF1000.h", "RF2000.h"):
            expected[file] += ('#include "RFx000Defaults.h"',)
    else:
        for file in ("RF1000.h", "RF2000.h"):
            expected[file] += ("#define EXT0_MAX_FEEDRATE 25",)
    for file,anchors in expected.items():
        s=z.read(root+file).decode()
        assert all(anchor in s for anchor in anchors),(root,file)
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--advance-service-report",type=Path,required=True)
    p.add_argument("--tested-merge",required=True)
    args=p.parse_args()
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==args.archive_sha256
    service=json.loads(args.advance_service_report.read_text())
    assert service["sha256"]==args.archive_sha256 and service["testedMerge"]==args.tested_merge
    output=dict(sha256=args.archive_sha256,testedMerge=args.tested_merge,
                arithmeticCases=self_test(),boards={},releaseProof=False,
                scope="Conditional arrival interface and explicitly synthetic finite-window examples; no selected rate or tolerance")
    with zipfile.ZipFile(args.archive) as z:
        assert json.loads(z.read("summary.json"))["sha"]==args.tested_merge
        for board,s in service["boards"].items():
            root=board+"/build/sketch/"
            assert source_anchors(z,root)
            assert s["elapsedArrivalSourceReview"]["reviewed"]
            # Exact stock products. EEPROM calibration and microstep
            # settings can differ; the production caller must use those.
            steps=256 if board=="RF2000v2" else 280
            interval=40 if board=="RF2000v2" else 36
            own=s["ownInvocationUpperCycles"]
            latency=s["pendingAdmission"]["pendingToSelectionUpperCycles"]
            examples={}
            for name,e,ratio,gain,slots in (
                ("sparse_no_advance",23,ECMP_UNIT,0,20),
                ("dense_no_advance",100,ECMP_UNIT,0,20),
                ("sparse_advance_20ms",23,ECMP_UNIT,301,20),
                ("dense_advance_20ms",100,ECMP_UNIT,1310,20),
                ("dense_advance_250ms",100,ECMP_UNIT,16384,20)):
                f=fragment(100,e,slots,ratio,gain,228570,5000,forward=True)
                examples[name]=dict(fragment=f,admission=aggregate(160000,[f],0,interval,steps,own,latency))
            output["boards"][board]=dict(factoryStepsPerMM=steps,factoryIntervalTicks=interval,
                examples=examples,
                overloadWitnessFilamentMM=[float(Fraction(n,steps)) for n in (47,169)])
    print(json.dumps(output,indent=2))

if __name__=="__main__":
    main()
