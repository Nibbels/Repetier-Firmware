#!/usr/bin/env python3
"""Same-image E-chain / IRQ / serial conditional response diagnostics.

Observed finite-chain maxima are NOT arrival envelopes for changed or
arbitrary schedules. This report deliberately does not choose a group,
claim loss-free UART, or certify an overflow deadline.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("demand",HERE/"finite-window-demand.py")
demand=importlib.util.module_from_spec(spec);spec.loader.exec_module(demand)
from advance_service import response_limited_lower_bound, service_lower_bound

def response_cover(irq,foreground,window,timer1_count,timer0a_count,
                   timer1_cycles,timer0a_cycles,target):
    """Sufficient pending-to-ack inequality, under complete envelopes.

    Count all higher-priority own execution intersecting the window,
    including an in-flight handler. T1's internal masks are included in
    its own execution, not charged again. Other IRQs are nonnested.
    A lower/equal-priority handler can only be in flight at the release;
    no new one may win while the target remains visible and enabled.
    Outside handlers, charge one foreground blackout initially and
    one after EVERY competing RETI (conservative, may double charge
    resumed T1 instructions). A tighter *aggregate* foreground bound
    may later replace this term only with independent evidence.
    One Timer0 tick (64 cycles) is a conditional flag-visibility
    allowance; 10 cycles cover vector admission/ack. RX diagnostic
    additionally charges the actual linked read prefix externally.
    """
    assert target in (23,25)
    assert window>0
    assert min(timer1_count,timer0a_count,timer1_cycles,timer0a_cycles)>=0
    assert not foreground["unresolvedContexts"] and not foreground["changedReturnIContexts"]
    assert foreground["maskedCalleesAllClosed"]
    assert set(irq)=={"17","21","22","23","25","26","32"}
    for v in ("21","22","23","25","26","32"):
        q=irq[v]
        assert not q["unresolvedOwnCpuCycles"] and not q["interruptOpenSites"]
    # Reuse the existing PWM own-cost event envelope, not a second model.
    pwm=demand.ledger(irq,window,0,0,0)["knownConditionalUpperCycles"]["pwm"]
    pwm_count=window//4096+3
    overflow_count=window//16384+3 if target==25 else 0
    overflow=overflow_count*(irq["23"]["ownCpuBodyCycles"]+demand.ENTRY)
    blocker=max(q["ownCpuBodyCycles"]+demand.ENTRY for v,q in irq.items()
                if int(v)>=target)
    competing=timer1_count+timer0a_count+pwm_count+overflow_count
    fg=foreground["continuousForegroundHeaterResponseCycles"]
    assert fg>=foreground["maxInFlightInstructionCycles"]>0
    fixed=64+demand.ENTRY+blocker+timer1_cycles+timer0a_cycles+pwm+overflow
    fg_budget=(1+competing)*fg
    return dict(targetVector=target,windowCycles=window,
        conditionalHigherOwnCycles=timer1_cycles+timer0a_cycles+pwm+overflow,
        conditionalSingleCarryInCycles=blocker,
        flagVisibilityAndEntryAllowanceCycles=64+demand.ENTRY,
        foregroundBlockEpisodesUpper=1+competing,
        conditionalForegroundBlockedCycles=fg_budget,
        remainingCyclesForAggregateForegroundBlock=window-fixed,
        conditionalBusyWindowWorkCoverCycles=fixed+fg_budget,
        conditionalPendingToAckUpperCycles=fixed+fg_budget if fixed+fg_budget<=window else None,
        conditionalAckWithinWindow=fixed+fg_budget<=window,
        releaseProof=False)

def conditional_e_pending_unavailable(window, irq, foreground, motion_count, e_count,
                                      blocked_motion_cycles, lower_count, lower_own,
                                      foreground_mask_cycles=None):
    """Charge only work that can block an already pending E compare.

    All counts include intersecting vectors/carry-in; T1 is self-masked
    while active, and all lower-priority handlers are nonnested. With
    a continuously visible enabled E compare, no fresh lower handler
    can win at an actual admission point. T1's own admission-blocked
    work includes its entry, I=0 and delayed SEI/SREG states. Charge
    at most one in-flight instruction at each pending release and one
    mandatory resumed instruction per competing RETI, conservatively
    including T1 and lower handlers. Charge an additional release for
    an unfinished pending wait at the right boundary. E handler own
    execution is excluded from unavailable time: the service curve
    charges it itself. Timer flag visibility delay (<=64 clocks,
    conditional clock premise) is separate. Foreground mask time must
    be independently bounded across the same window, not inferred
    from CPU slack. Counts from a trace are only hypothetical inputs.
    """
    assert window>0
    assert min(motion_count,e_count,blocked_motion_cycles,lower_count,lower_own)>=0
    assert not foreground["unresolvedContexts"] and not foreground["changedReturnIContexts"]
    assert foreground["maskedCalleesAllClosed"]
    assert irq["17"]["selfMask"]["statePairs"]>0
    lower=[q["ownCpuBodyCycles"]+demand.ENTRY for v,q in irq.items() if int(v)>21]
    assert all(not q["interruptOpenSites"] and not q["unresolvedOwnCpuCycles"]
               for v,q in irq.items() if int(v)>=21)
    # A lower handler can be in flight when the visible flag arrives.
    # Also include one release already pending at the left boundary
    # and one whose vector has not yet been selected at the right.
    releases=e_count+2
    lower_carry=min(lower_own,releases*max(lower))
    # Foreground max-in-flight covers the audited AVR instruction
    # domain, but never use a smaller value than the architecture bound.
    instruction=max(5,foreground["maxInFlightInstructionCycles"])
    resumed=instruction*(releases+motion_count+lower_count)
    visibility=64*releases
    fixed=blocked_motion_cycles+lower_carry+resumed+visibility
    if foreground_mask_cycles is not None:
        assert type(foreground_mask_cycles) is int and foreground_mask_cycles>=0
    return dict(windowCycles=window,conditional=True,releaseProof=False,
        timer1BlockedOwnUpperCycles=blocked_motion_cycles,
        lowerCarryOwnUpperCycles=lower_carry,inFlightAndResumedUpperCycles=resumed,
        visibilityUpperCycles=visibility,foregroundMaskedUpperCycles=foreground_mask_cycles,
        knownConditionalUnavailableUpperCycles=min(window,fixed),
        completeConditionalUnavailableUpperCycles=None if foreground_mask_cycles is None
            else min(window,fixed+foreground_mask_cycles),
        missing=[] if foreground_mask_cycles is not None else ["all-window foreground mask envelope"],
        premises="Exact priority/ownership, complete vector arrivals and stable eligible pending clock; observed substitutions are not production envelopes")


def window_row(q,fg,motion_upper,e_own,latency,interval,w):
    n=w["windowCycles"];m=w["observedMaxima"]
    wire=demand.uart_wire_envelope(n)
    # Full saturation cost, independent of the representative
    # 20k RX B/s target. This is not a forecast of simultaneous traffic.
    other=demand.ledger(q,n,wire["rx"],wire["tx"],wire["empty"],lease_expiries=1)
    other_cost=other["knownConditionalSumCycles"]
    # A finite trace is not a future upper bound. Even here,
    # independent maxima are allowed to overcharge.
    observed=m["jointMotionOwnCycles"]
    conditional=m["timer1Intersecting"]*motion_upper+m["timer0Intersecting"]*e_own
    assert m["cfgMotionUpperCycles"]<=m["timer1Intersecting"]*motion_upper
    assert m["jointMotionOwnCycles"]<=m["jointCfgChargeUpperCycles"]<=conditional
    assert m["cfgMotionAdmissionBlockedUpperCycles"]<=m["cfgMotionUpperCycles"]
    lower_count=wire["rx"]+wire["tx"]+wire["empty"]+n//4096+3+n//16384+3+1
    row=dict(windowCycles=n,traceObservedMaxima=m,
             observedClassCountMaxima=w["observedClassCountMaxima"],
             conditionalPreparedChainEnvelope=w["conditionalPreparedChainEnvelope"],
             observedClassHypotheticalEUnavailable=conditional_e_pending_unavailable(
                 n,q,fg,m["timer1Intersecting"],m["timer0Intersecting"],
                 m["cfgMotionAdmissionBlockedUpperCycles"],lower_count,other_cost),
             residualAfterObservedClassChargeAndOther=n-m["jointCfgChargeUpperCycles"]-other_cost,
             otherConditionalOwnCycles=other_cost,
             residualAfterObservedMotionAndOther= n-observed-other_cost,
             residualAfterFullPathChargeAndOther=n-conditional-other_cost,
             representativeRxBytesAt20k=n*20000//16000000,
             foregroundDemandUpper=None,productionAdmission=None)
    if n==16384:
        # Counts from the longer 16384-cycle window would
        # cover a 16383-cycle response window IF independently
        # established as true workload envelopes.
        row["overflowHypotheticalCover"]=response_cover(q,fg,n-1,
            m["timer1Intersecting"],m["timer0Intersecting"],
            m["timer1Intersecting"]*motion_upper,m["timer0Intersecting"]*e_own,23)
        # Class-restricted costs are still hypothetical until
        # all intersecting arrivals have independent bounds.
        row["overflowObservedClassHypotheticalCover"]=response_cover(q,fg,n-1,
            m["timer1Intersecting"],m["timer0Intersecting"],
            m["cfgMotionUpperCycles"],m["timer0Intersecting"]*e_own,23)
    row["conditionalEligiblePulseSupply"]=response_limited_lower_bound(
        n,interval,e_own,latency,m["atomicAdditions"]+1)
    # Charge actual compare-pending wall wait, not all CPU
    # execution during calibrated cooldowns. Diagnostic only:
    # the trace is serial, and future all-window waiting and
    # direction-service envelopes remain to be established.
    row["observedWaitHypotheticalEligibleSupply"]=service_lower_bound(
        n,interval,e_own,m["comparePendingWaitCycles"],
        m["directionServicesIntersecting"])
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();root=a.evidence
    def read(name):return json.loads((root/name).read_text())
    summary=read("summary.json");assert not summary["failures"]
    irq=read("task0032/irq-cpu.json")
    a73=read("a73-linked.json")
    advance=read("task0032/advance-service.json")
    transport=read("task0032/linked-transport.json")
    chain=read("task0032/linked-advance-debt.json")
    merge=summary["sha"]
    assert merge==irq["testedMerge"]==a73["merge"]==advance["testedMerge"]==transport["candidate_sha"]==chain["candidate_sha"]
    assert irq["sha256"]==a73["archiveSha256"]==advance["sha256"]
    assert not a73["archiveFailures"]
    assert transport["uart_baud"]==250000 and transport["character_cycles"]==640
    result=dict(testedMerge=merge,archiveSha256=irq["sha256"],boards={},
                releaseProof=False,
                scope="Observed serial and T0A-in-T1 trace costs and hypothetical independently bounded count substitution; not a complete concurrent workload certificate",
                missing=["all-window motion work-class arrivals under nesting",
                         "physical E tracking and direction/lead demand under admitted workload",
                         "foreground parser/planner/thermal/DMS/LCD completion budget",
                         "Timer0 wrap-to-ack and UART RX FIFO service on final admitted envelope"])
    for board in demand.BOARDS:
        elf=hashlib.sha256((root/board/"build/Repetier.ino.elf").read_bytes()).hexdigest()
        assert elf==summary["targets"][board]["elf_sha256"]==a73["boards"][board]["hashes"]["build/Repetier.ino.elf"]
        assert elf==advance["boards"][board]["elfSha256"]==transport["boards"][board]["elf_sha256"]==chain["metadata"][board]["elf_sha256"]
        q=irq["boards"][board];fg=a73["boards"][board]["foregroundMask"]
        motion_upper=demand.motion_charge(q["17"],[dict(count=1,maxGroup=1)])[0]["chargedCycles"]
        e_own=advance["boards"][board]["ownInvocationUpperCycles"]
        latency=advance["boards"][board]["pendingAdmission"]["pendingToSelectionUpperCycles"]
        rows=[]
        for case in chain["boards"][board]["continuousChainCases"]:
            case_rows=[]
            for w in case["observedWindows"]:
                case_rows.append(window_row(q,fg,motion_upper,e_own,latency,case["intervalTicks"],w))
            rows.append(dict(segments=case["segments"],advance=case["advance"],
                             ratioUnits=case["ratioUnits"],finalRatioUnits=case["finalRatioUnits"],
                             initialEcmpRemainder=case["initialEcmpRemainder"],
                             finalEcmpRemainder=case["finalEcmpRemainder"],
                             signedEcmpNumerator=case["signedEcmpNumerator"],ratioChanges=case["ratioChanges"],
                             minimumSignedPending=case["minimumSignedPending"],
                             maximumSignedPending=case["maximumSignedPending"],
                             minimumBaseResidual=case["minimumBaseResidual"],
                             maximumBaseResidual=case["maximumBaseResidual"],
                             heldSingleton=case["heldSingleton"],
                             heldSingletonObservations=case["heldSingletonObservations"],
                             maximumObservedHeldAgeCycles=case["maximumObservedHeldAgeCycles"],
                             cancelledOppositePairs=case["cancelledOppositePairs"],
                             signedEpochTrace=case["signedEpochTrace"],
                             lateCycles=case["lateCycles"],scaleChanges=case["scaleChanges"],
                             maximumObservedCompareResponseCycles=case["maximumObservedCompareResponseCycles"],
                             maximumOutstandingAgeCycles=case["maximumObservedOutstandingAgeCycles"],
                             windows=case_rows))
        nested_rows=[]
        for case in chain["boards"][board]["nestedChainCases"]:
            # Exact same prepared input, distinct E admission scheduling.
            serial,=[c for c in chain["boards"][board]["continuousChainCases"]
                if c["segments"]==case["segments"] and c["advance"]==case["advance"]
                and c["ratioUnits"]==case["ratioUnits"] and c["maximum"]==case["maximum"]
                and c["lateCycles"]==0 and not c["scaleChanges"] and not c["ratioChanges"]]
            nw=[window_row(q,fg,motion_upper,e_own,latency,case["intervalTicks"],w)
                for w in case["observedWindows"]]
            nested_rows.append(dict({k:v for k,v in case.items() if k!="observedWindows"},
                windows=nw,serialElapsedCycles=serial["elapsedCycles"],
                serialMaximumOutstandingAgeCycles=serial["maximumObservedOutstandingAgeCycles"],
                serialMaximumCompareResponseCycles=serial["maximumObservedCompareResponseCycles"],
                serialWindowMaxima=[w["observedMaxima"] for w in serial["observedWindows"]],
                scope="Actual nested T0A/T1 on prepared queue; excludes all other IRQs and foreground"))
        result["boards"][board]=dict(elfSha256=elf,timer1FullPathUpperIncludingEntry=motion_upper,
            timer0aOwnUpperIncludingEntry=e_own,conditionalECompareResponse=latency,
            cases=rows,nestedCases=nested_rows)
    a.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
