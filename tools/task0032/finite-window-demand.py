#!/usr/bin/env python3
"""Conditional demand ledger from the exact four linked IRQ inventories.

This is NOT a scheduling policy or a release proof. A count is an input
envelope for the entire observation window, including any carry-in. Unclosed
or unspecified demand is never counted as spare capacity. PWM/overflow count
premises require independent clock, ownership and event-frequency review.
"""
import argparse
import json
from pathlib import Path
from advance_arrival import service_budget, MAX_INTERVAL, window_service_budget, window_self_test

ENTRY = 10
BOARDS = {"RF1000", "RF2000", "RF2000v2", "RF2000-X44"}

def ceildiv(n, d):
    return (n+d-1)//d

def uart_wire_envelope(window):
    """Own-CPU invocation envelopes, including overlapping carry-in.

    250000 baud 8N1 at nominal 16 MHz gives 640 CPU cycles per
    contiguous frame. RX has two queued receive bytes plus a possible
    shift-register/carry-in frame; TX has two hardware slots and an
    arbitrary initial completion phase. Charge an additional invocation
    crossing the left boundary in both directions. These are service
    count bounds, not a proof of absence of DOR or TX starvation.

    With the disabled-only/nonempty wake contract, successive empty
    services require an intervening delivered byte. This also applies
    if the observation starts with an already pending empty service.
    """
    assert type(window) is int and window > 0
    delivered = window // 640 + 4
    return dict(rx=delivered, tx=delivered, empty=delivered+1)


def motion_charge(timer1, budget):
    """Charge explicit invocation envelopes, never infer arrival counts.

    Each bucket covers all invocations assigned to it, including carry-in.
    A bucket may restrict the linked-work tags only if the workload has
    independently established that every invocation satisfies that predicate.
    With no predicate, use the whole-image bound for the specified group.
    """
    proof = timer1.get("conditionalOwnCpuBudget", {})
    assert proof.get("closedConditionalGraph") is True
    assert isinstance(budget, list) and budget
    coarse = proof["bodyUpperCyclesByAssumedMaxGroup"]
    paths = proof.get("pathBudget")
    rows = []
    for bucket in budget:
        assert set(bucket) <= {"count", "maxGroup", "required", "excluded"}
        count, group = bucket["count"], bucket["maxGroup"]
        assert type(count) is int and count >= 0
        assert type(group) is int and str(group) in coarse
        required, excluded = set(bucket.get("required", [])), set(bucket.get("excluded", []))
        assert not required & excluded
        if required or excluded:
            assert paths and paths["closedConditionalPaths"] is True
            assert required | excluded <= set(paths["landmarks"])
            classes = paths["byAssumedMaxGroup"][str(group)]["classes"]
            matching = [c["bodyUpperCycles"] for c in classes
                        if required <= set(c["visitedLinkedWork"])
                        and not excluded & set(c["visitedLinkedWork"])]
            # Never turn an absent class or an unmatched predicate into zero.
            assert matching, bucket
            upper = max(matching)
        else:
            upper = (paths["byAssumedMaxGroup"][str(group)]["bodyUpperCycles"]
                     if paths and paths["closedConditionalPaths"] else coarse[str(group)])
        assert 0 < upper <= coarse[str(group)]
        rows.append({"count":count,"maxGroup":group,"required":sorted(required),
                     "excluded":sorted(excluded),"bodyUpperCycles":upper,
                     "chargedCycles":count*(upper+ENTRY)})
    return rows

def ledger(irq, window, rx, tx, empty, advance_budget=None, lease_expiries=None,
           motion_budget=None, foreground_cycles=None, advance_timing=None):
    assert window > 0 and min(rx, tx, empty) >= 0
    known, unknown = {}, []
    def charge(name, vector, count):
        d = irq[str(vector)]
        body = d["ownCpuBodyCycles"]
        if d["unresolvedOwnCpuCycles"] or body is None:
            unknown.append(name)
        else:
            known[name] = count*(body+ENTRY)
    pwm = irq["22"]
    n = window//4096+3
    if pwm["unresolvedOwnCpuCycles"] or pwm["ownCpuBodyCycles"] is None:
        unknown.append("pwm")
    else:
        events = pwm["eventCostDiagnostic"]
        assert events["entryCyclesExcluded"]
        assert events["candidateMinAverageSpacingInvocations"] == {
            "heaterFrame":128, "compensation":62, "adcPublication":32, "keyScan":2}
        counts = {"heaterFrame":ceildiv(n,128), "compensation":ceildiv(n,62),
                  "adcPublication":ceildiv(n,32), "keyScan":min(n,ceildiv(n,2)+1)}
        # Both are upper bounds for the same invocations.
        known["pwm"] = n*ENTRY + min(
            n*events["peakBodyCycles"],
            n*events["baseBodyCycles"]+sum(counts[k]*events["eventSurchargeCycles"][k] for k in counts))
    charge("timer0Overflow",23,window//16384+3)
    charge("uartRx",25,rx)
    uart = irq["26"]
    if uart["unresolvedOwnCpuCycles"] or uart["ownCpuBodyCycles"] is None:
        unknown.append("uartTx")
    else:
        events = uart["txEventBodyCycles"]
        known["uartTxByte"] = tx*(events["byteDelivered"]+ENTRY)
        known["uartTxEmpty"] = empty*(events["emptyRing"]+ENTRY)
    # Full-width E waits add cooldown-only invocations. Without an explicit
    # period envelope use the entire representable domain, never cap15.
    advance_events = None
    advance_window = None
    if advance_budget is None:
        unknown.append("advance")
    else:
        carry, additions, mutations = advance_budget
        assert 0 <= carry <= 32768 and min(additions, mutations) >= 0
        if advance_timing is None:
            # Preserve the potential-only bound absent exact clock/compare
            # evidence. The extra invocation charges left-edge CPU carry-in.
            advance_events = 1+service_budget(carry, additions, mutations, MAX_INTERVAL)
        else:
            advance_window=window_service_budget(window,carry,additions,mutations,
                                                **advance_timing)
            advance_events=advance_window["upperServices"]
        charge("advance",21,advance_events)
    if lease_expiries is None:
        unknown.append("leaseTimer3")
    else:
        assert lease_expiries >= 0
        charge("leaseTimer3",32,lease_expiries)
    motion_rows = None
    if motion_budget is None:
        unknown.append("motionTimer1")
    else:
        motion_rows = motion_charge(irq["17"], motion_budget)
        known["motionTimer1"] = sum(row["chargedCycles"] for row in motion_rows)
    if foreground_cycles is None:
        unknown.append("foreground")
    else:
        assert type(foreground_cycles) is int and foreground_cycles >= 0
        known["foreground"] = foreground_cycles
    total = sum(known.values())
    return {"knownConditionalUpperCycles":known,
            "knownConditionalSumCycles":total,
            "unallocatedAfterKnownUpperCycles":window-total,
            "unknownDemand":unknown,
            "conditionalAdvanceServiceBound":advance_events,
            "conditionalAdvanceElapsedBounds":advance_window,
            "conditionalMotionCharges":motion_rows,
            "conditionalDemandFits":None if unknown else total <= window,
            "conditionalSlackCycles":None if unknown else window-total,
            "motionCapacityCycles":None,
            "releaseProof":False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--irq-report",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--tested-merge",required=True)
    p.add_argument("--window-cycles",type=int,required=True)
    p.add_argument("--wire-envelope",action="store_true",
                   help="Use conservative saturated 250000 8N1 counts under reviewed UART ownership")
    for name in ("rx","tx","empty"):
        p.add_argument("--"+name,type=int,
                       help="Explicit service count envelope including carry-in")
    p.add_argument("--advance-budget",type=int,nargs=3,metavar=("CARRY_PENDING","ABS_ADDITIONS","ATOMIC_MUTATIONS"),
                   help="Conditional non-overflowing pending addition and mutation envelope")
    p.add_argument("--advance-service-report",type=Path,
                   help="Exact same-image compare chronology and IRQ evidence; enables elapsed-time arrival bounds")
    p.add_argument("--advance-interval-ticks",type=int,
                   help="Explicit stable calibration including carry-in; not inferred from example demand")
    p.add_argument("--advance-cold-starts",type=int,
                   help="Independently bounded non-pulse cooldown block starts (defaults to all mutations)")
    p.add_argument("--advance-direction-services",type=int,
                   help="Independently bounded alignments incl. carry-in (defaults to mutations+1)")
    p.add_argument("--advance-guard-arms",type=int,
                   help="Independently bounded successful idle guard starts (defaults to all mutations)")
    p.add_argument("--lease-expiries",type=int,
                   help="Conditional Timer3 service count (at most one per boot after ownership review)")
    p.add_argument("--motion-budget",type=Path,
                   help="JSON board->buckets: explicit invocation envelopes, NOT derived arrivals")
    p.add_argument("--foreground-cycles",type=int,
                   help="Explicit total foreground own-CPU requirement, including carry-in")
    a = p.parse_args()
    if a.wire_envelope:
        assert all(getattr(a,k) is None for k in ("rx","tx","empty"))
        for k,v in uart_wire_envelope(a.window_cycles).items():
            setattr(a,k,v)
    else:
        assert all(getattr(a,k) is not None for k in ("rx","tx","empty"))
    motion = None if a.motion_budget is None else json.loads(a.motion_budget.read_text())
    assert motion is None or set(motion) == BOARDS
    report = json.loads(a.irq_report.read_text())
    assert report["sha256"] == a.archive_sha256 and report["testedMerge"] == a.tested_merge
    assert set(report["boards"]) == BOARDS
    advance_timing=None
    window_tests=None
    if a.advance_service_report:
        assert a.advance_budget is not None
        service=json.loads(a.advance_service_report.read_text())
        assert service["sha256"] == report["sha256"]
        assert service["testedMerge"] == report["testedMerge"]
        assert set(service["boards"]) == BOARDS
        assert service["phaseReplay"]["earliestEqualityAfterCounterReadCycles"] == 65
        for board,info in service["boards"].items():
            irq=report["boards"][board]["21"]
            assert not irq["unresolvedOwnCpuCycles"] and not irq["interruptOpenSites"]
            assert info["ownInvocationUpperCycles"] == irq["ownCpuBodyCycles"]+ENTRY
            assert info["elapsedArrivalSourceReview"]["reviewed"] is True
            paths=info["linkedComparePaths"]
            assert len(paths)==4
            assert all(0<p["readThroughClearUpperCycles"]<65 for p in paths)
        advance_timing=dict(interval=a.advance_interval_ticks,
            cold_starts=a.advance_cold_starts,direction_services=a.advance_direction_services,
            guard_arms=a.advance_guard_arms)
        window_tests=window_self_test()
    else:
        assert all(v is None for v in (a.advance_interval_ticks,a.advance_cold_starts,
            a.advance_direction_services,a.advance_guard_arms))
    result = {"sha256":report["sha256"],"testedMerge":report["testedMerge"],
              "windowCycles":a.window_cycles,
              "conditionalInputServiceCounts":{"rx":a.rx,"tx":a.tx,"empty":a.empty,
                                               "leaseTimer3":a.lease_expiries},
              "conditionalAdvanceBudget":a.advance_budget,
              "conditionalAdvanceTiming":advance_timing,
              "advanceWindowArithmeticCases":window_tests,
              "wireEnvelopeSelected":a.wire_envelope,
              "premises":["reviewed PWM /64 compare and overflow cadence, bounded carry-in",
                          "reviewed PWM event counter frequencies",
                          "UART service count envelopes include carry-in and all empty-ring IRQs",
                          "entry allowance 10 clocks per invocation; own body excludes nested ISR work",
                          "Advance budget requires non-overflowing signed additions and atomic external mutations, including lead/drain/reset and rearm",
                          "elapsed Advance bound requires reviewed nonnested fresh sample/OCR/W1C chronology, no other flag writer, intact clock/MMIO",
                          "calibrated elapsed bound additionally requires a stable period including carry-in and complete cold-start/direction/guard count envelopes",
                          "compare demand upper is not physical E pulse supply or mechanical tracking allowance",
                          "lease expiry count is an input until latched-off ownership is reviewed",
                          "motion buckets require independently established invocation counts, group cap and any linked-work predicates",
                          "foreground total includes planner, parser, LCD, ADC/DMS/thermal service, other necessary work and carry-in, excluding IRQ execution",
                          "even a complete conditional demand sum is not a response-time or production schedulability proof",
                          "unallocated is not certified capacity"],
              "boards":{b:ledger(irq,a.window_cycles,a.rx,a.tx,a.empty,a.advance_budget,a.lease_expiries,
                                   None if motion is None else motion[b],a.foreground_cycles,advance_timing)
                        for b,irq in report["boards"].items()}}
    print(json.dumps(result,indent=2))

if __name__ == "__main__":
    main()
