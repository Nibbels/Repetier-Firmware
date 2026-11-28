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

ENTRY = 10
BOARDS = {"RF1000", "RF2000", "RF2000v2", "RF2000-X44"}

def ceildiv(n, d):
    return (n+d-1)//d

def ledger(irq, window, rx, tx, empty, advance_budget=None, lease_expiries=None):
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
    # P = abs(pending) + directionMismatch + timerArmed. A service
    # reduces P by at least one (pulse, direction alignment, or disarm).
    # Each external atomic mutation can raise the last two terms by
    # at most two, and abs(pending) by at most its absolute addition.
    # No claim of an arrival envelope without actual motion/lead budgets.
    advance_events = None
    if advance_budget is None:
        unknown.append("advance")
    else:
        carry, additions, mutations = advance_budget
        assert 0 <= carry <= 32768 and min(additions, mutations) >= 0
        advance_events = carry + 2 + additions + 2*mutations
        charge("advance",21,advance_events)
    if lease_expiries is None:
        unknown.append("leaseTimer3")
    else:
        assert lease_expiries >= 0
        charge("leaseTimer3",32,lease_expiries)
    # No complete motion or foreground demand envelope yet.
    unknown.extend(("motionTimer1", "foreground"))
    total = sum(known.values())
    return {"knownConditionalUpperCycles":known,
            "knownConditionalSumCycles":total,
            "unallocatedAfterKnownUpperCycles":window-total,
            "unknownDemand":unknown,
            "conditionalAdvanceServiceBound":advance_events,
            "motionCapacityCycles":None,
            "releaseProof":False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--irq-report",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--tested-merge",required=True)
    p.add_argument("--window-cycles",type=int,required=True)
    for name in ("rx","tx","empty"):
        p.add_argument("--"+name,type=int,required=True,
                       help="Explicit service count envelope including carry-in")
    p.add_argument("--advance-budget",type=int,nargs=3,metavar=("CARRY_PENDING","ABS_ADDITIONS","ATOMIC_MUTATIONS"),
                   help="Conditional non-overflowing pending addition and mutation envelope")
    p.add_argument("--lease-expiries",type=int,
                   help="Conditional Timer3 service count (at most one per boot after ownership review)")
    a = p.parse_args()
    report = json.loads(a.irq_report.read_text())
    assert report["sha256"] == a.archive_sha256 and report["testedMerge"] == a.tested_merge
    assert set(report["boards"]) == BOARDS
    result = {"sha256":report["sha256"],"testedMerge":report["testedMerge"],
              "windowCycles":a.window_cycles,
              "conditionalInputServiceCounts":{"rx":a.rx,"tx":a.tx,"empty":a.empty,
                                               "leaseTimer3":a.lease_expiries},
              "conditionalAdvanceBudget":a.advance_budget,
              "premises":["reviewed PWM /64 compare and overflow cadence, bounded carry-in",
                          "reviewed PWM event counter frequencies",
                          "UART service count envelopes include carry-in and all empty-ring IRQs",
                          "entry allowance 10 clocks per invocation; own body excludes nested ISR work",
                          "Advance budget requires non-overflowing signed additions and atomic external mutations, including lead/drain/reset and rearm",
                          "lease expiry count is an input until latched-off ownership is reviewed",
                          "unallocated is not certified capacity"],
              "boards":{b:ledger(irq,a.window_cycles,a.rx,a.tx,a.empty,a.advance_budget,a.lease_expiries)
                        for b,irq in report["boards"].items()}}
    print(json.dumps(result,indent=2))

if __name__ == "__main__":
    main()
