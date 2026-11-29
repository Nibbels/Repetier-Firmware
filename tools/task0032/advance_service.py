#!/usr/bin/env python3
"""Conditional lower Advance service curve for the actual Timer0 compare owner.

Separate the *supply* of completed vector21 services from arrival bounds
(advance_arrival.py) and the upper own-CPU charges (finite-window-demand.py).
This is not a workload admission or release proof. The service curve applies
only to a continuously armed, eligible busy window, not arbitrary signed debt.
A mismatched singleton can intentionally remain unarmed outside a drain.

For N invocations fully inside a window, charge at most two partial invocations
at its edges. Each invocation and carry-in phase can have one no-pending wait.
A normal compare is visible within D cycles of its TCNT0 sample, including
one conservative prescaler tick for flag visibility; a direction-only service
can add R cycles. Charge all H alignments intersecting the window and one
additional possible pre-window alignment delay. Compare scheduling is safe
only if the counter sample-to-clear path cannot erase a newly due flag.
The remaining time, when Compare A is enabled and pending but vector21 is
not running, must be charged to competing work B (including carry-in,
instruction/admission delays and all foreground execution while unavailable).
Thus W <= B + (N+2)*(C+D) + (H+1)*R. A completed eligible service emits
one E pulse except a direction alignment. No disarm-only invocation is
permitted in this busy-window premise. Do not equate signed-domain protection,
positive average idle CPU, or a conditional curve with sustainable admission.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
PRESCALE = 64
ENTRY = 10
GUARD = 2
DIRECTION_DELAY = 40
MAX_INTERVAL = 15


def ceildiv(n, d):
    return -(-n // d)


def service_lower_bound(window, interval, own_cycles, competing_cycles,
                        direction_services, initial_direction_wait=True):
    """Integer lower bound, conditional on the explicit busy-window premises.

    competing_cycles is a proven upper envelope of *unavailable* wall cycles,
    not unused budget after subtracting known demand. It must include all
    relevant higher-priority execution, carry-in of other IRQs, foreground
    masked/delayed admission, in-flight/resumed instructions, and any other
    reason for not serving a visible enabled Compare A. Full other-work CPU
    bounds including carry-in may be used conservatively instead.
    direction_services counts all intersecting alignments, including partial.
    """
    assert all(type(v) is int for v in (window, interval, own_cycles,
                                      competing_cycles, direction_services))
    assert window > 0 and 0 <= interval <= MAX_INTERVAL and own_cycles > 0
    assert competing_cycles >= 0 and direction_services >= 0
    assert type(initial_direction_wait) is bool
    normal = PRESCALE * (max(GUARD, interval) + 1)
    reverse = PRESCALE * (interval + DIRECTION_DELAY + 1)
    extra = reverse - normal
    unavailable = competing_cycles + extra * (direction_services +
                                               int(initial_direction_wait))
    n = max(0, ceildiv(window - unavailable, own_cycles + normal) - 2)
    return dict(windowCycles=window, intervalTicks=interval,
                ownInvocationUpperCycles=own_cycles,
                normalWaitUpperCycles=normal, directionWaitUpperCycles=reverse,
                competingUnavailableUpperCycles=competing_cycles,
                directionServiceUpper=direction_services,
                initialDirectionWaitPossible=initial_direction_wait,
                completeInvocationLower=n,
                completePulseLower=max(0, n-direction_services),
                conditional=True, releaseProof=False)



def pending_admission_upper(irq, foreground):
    """Bound a visible enabled Compare A to IRQ selection, conditionally.

    Once pending, no lower priority handler can newly win at an actual
    admission point. Timer1 is the only supported higher priority vector.
    If already inside it, charge a complete current admission blackout
    (including an optional entry). After return, at most one foreground
    blackout and one newly selected normal Timer1 prefix can precede
    the exact gate. Charge one lower/non-nesting carry-in handler and
    two resumed instructions. Vector21's own entry is charged separately
    in the service curve. No CPU utilization or traffic estimate is used.
    """
    t1 = irq["17"]
    gate = t1["pendingAdvanceGate"]
    assert t1["unresolvedAdmissionMaskedCycles"] == 0
    assert t1["acyclicAdmissionMaskedBodyCycles"] > 0
    assert foreground["unresolvedContexts"] == 0
    assert foreground["changedReturnIContexts"] == 0
    assert foreground["maskedCalleesAllClosed"]
    assert gate["bodyToPendingAdmissionUpperCycles"] > 0
    assert foreground["continuousForegroundHeaterResponseCycles"] > 0
    assert foreground["maxInFlightInstructionCycles"] > 0
    blockers = {}
    for vector in ("21", "22", "23", "25", "26", "32"):
        q = irq[vector]
        assert q["unresolvedOwnCpuCycles"] == 0 and not q["interruptOpenSites"]
        blockers[vector] = q["ownCpuBodyCycles"] + ENTRY
    charges = {
        "oneNonTimer1CarryIn": max(blockers.values()),
        "currentTimer1BlackoutIncludingEntry": t1["acyclicAdmissionMaskedBodyCycles"]+ENTRY,
        "oneForegroundBlackout": foreground["continuousForegroundHeaterResponseCycles"],
        "nextNormalTimer1PrefixIncludingEntry": gate["bodyToPendingAdmissionUpperCycles"]+ENTRY,
        "twoResumedInstructions": 2*foreground["maxInFlightInstructionCycles"],
    }
    return dict(pendingToSelectionUpperCycles=sum(charges.values()),
                charges=charges, nonTimer1InvocationUpperCycles=blockers,
                conditional=True, releaseProof=False,
                premises=[
                    "only reviewed IRQ sources enabled; Timer1 sole higher priority and self-excluded",
                    "visible sticky OCF0A and OCIE0A continuously set until selection",
                    "normal eligible Timer1 entries; terminal and mechanical-block bypass excluded",
                    "foreground terminal shutdown/reset excluded; intact AVR clocks and object accesses",
                    "other handlers non-nesting; mandatory resumed instructions accounted",
                    "source and linked ownership reviewed for this exact image; not final P0 review",
                ])


def response_limited_lower_bound(window, interval, own_cycles, pending_latency,
                                 direction_services, initial_direction_wait=True):
    """Invert the busy-window cover using a per-pending response bound.

    At most N+2 compare waits, including the two partial edge services,
    are charged an additional pending-to-selection allowance. This is
    independent of the total competing-work-envelope method; intersect
    the two valid lower bounds when both premises hold.
    """
    assert type(pending_latency) is int and pending_latency >= 0
    row = service_lower_bound(window, interval, own_cycles+pending_latency, 0,
                              direction_services, initial_direction_wait)
    row["ownInvocationUpperCycles"] = own_cycles
    row["pendingToSelectionUpperCycles"] = pending_latency
    row["competingUnavailableUpperCycles"] = None
    row["boundType"] = "perPendingResponse"
    return row


def phase_replay():
    """Exhaust modulo compare distance and prescaler phase, including init 0.

    For a late handler the actual source uses now+delay; otherwise due+delay.
    Translational symmetry permits old due=0 for all 256 elapsed values.
    The minimum time from a TCNT0 read until new compare equality is 65 CPU
    clocks at two ticks ahead, even at the last prescaler phase. The linked
    read-to-W1C path must be strictly shorter than that.
    """
    tested, shortest = 0, None
    for interval in range(MAX_INTERVAL+1):
        for direction in (False, True):
            delay = interval+DIRECTION_DELAY if direction else max(GUARD, interval)
            latest = interval if direction else delay-GUARD
            for elapsed in range(256):
                now = elapsed
                target = ((0 if elapsed <= latest else now) + delay) & 255
                ticks = (target-now) & 255
                assert (DIRECTION_DELAY if direction else GUARD) <= ticks <= delay
                for phase in range(PRESCALE):
                    clocks = ticks*PRESCALE-phase
                    assert 0 < clocks <= delay*PRESCALE
                    shortest = clocks if shortest is None else min(shortest, clocks)
                    tested += 1
        for phase in range(PRESCALE):
            clocks = max(GUARD, interval)*PRESCALE-phase
            assert clocks >= (GUARD-1)*PRESCALE+1
            tested += 1
    assert shortest == 65
    return dict(cases=tested, earliestEqualityAfterCounterReadCycles=shortest)


def linked_compare_paths(dump):
    """Close the short actual linked TCNT0-read -> OCR0A -> OCF0A W1C paths.

    Direct register site inventory only; source ownership, valid indirect
    memory accesses and atomic callers remain explicit premises. No inference
    from a sample of executed branches: both branch successors are traversed.
    Reject a changed instruction class/control transfer or unexpected writer.
    """
    labels = sorted((int(m[1],16),m[2]) for m in re.finditer(
        r"^([0-9a-f]+) <(.*)>:$", dump, re.M))
    ins = {}
    for line in dump.splitlines():
        m = re.match(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$", line)
        if m:
            ins[int(m[1],16)] = (len(bytes.fromhex(m[2])),m[3],m[4])

    def owner(pc):
        return next(n for a,n in reversed(labels) if a <= pc)

    def args(pc):
        return [v.strip() for v in ins[pc][2].split(";")[0].strip().split(",")]

    def direct_write(pc, io):
        _,op,_ = ins[pc]
        a = args(pc)
        return (op in ("out","sbi","cbi") and int(a[0],0) == io or
                op == "sts" and int(a[0],0) == io+0x20)

    ocr = [pc for pc in ins if direct_write(pc,0x27)]
    assert len(ocr) == 2, ocr
    assert sum(owner(pc) == "__vector_21" for pc in ocr) == 1
    assert sum(owner(pc).startswith("ExtrusionOutput::startTimer(") for pc in ocr) == 1
    reads = [pc for pc,(_,op,_) in ins.items()
             if op == "in" and args(pc)[1] == "0x26"
             and (owner(pc) == "__vector_21" or
                  owner(pc).startswith("ExtrusionOutput::startTimer("))]
    assert len(reads) == 3, reads
    simple = {"in":1,"out":1,"mov":1,"sub":1,"ldi":1,"add":1,
              "cp":1,"cpi":1,"lds":2,"ori":1}
    def branch_target(pc):
        m = re.search(r";\s*0x([0-9a-f]+)\s*<",ins[pc][2])
        assert m, ins[pc]
        return int(m[1],16)

    rows = []
    for read in sorted(reads):
        done = []
        def walk(pc, seen, clocks, written, previous):
            assert pc not in seen and len(seen) < 32, (hex(read),hex(pc))
            assert owner(pc) == owner(read), (hex(read),hex(pc))
            width,op,_ = ins[pc]
            a = args(pc)
            if direct_write(pc,0x15):
                assert op == "out" and written in ocr
                assert previous is not None
                assert ins[previous][1] == "ldi" and args(previous)[0] == a[1]
                assert int(args(previous)[1],0) == 2 # W1C only OCF0A
                done.append((clocks+1,written,pc))
                return
            if direct_write(pc,0x27):
                assert written is None and op == "out"
                written = pc
            if op in simple:
                succ = [(pc+width,simple[op])]
            elif op in ("brcs","brcc"):
                succ = [(pc+width,1),(branch_target(pc),2)]
            elif op == "rjmp":
                succ = [(branch_target(pc),2)]
            else:
                raise AssertionError((hex(pc),ins[pc]))
            for nxt,cost in succ:
                walk(nxt,seen|{pc},clocks+cost,written,pc)
        walk(read,set(),0,None,None)
        assert done and len({(w,c) for _,w,c in done}) == 1
        worst = max(v[0] for v in done)
        assert worst < (GUARD-1)*PRESCALE+1
        rows.append(dict(owner=owner(read),counterRead=hex(read),
                         compareWrite=hex(done[0][1]),flagClear=hex(done[0][2]),
                         readThroughClearUpperCycles=worst,paths=len(done)))
    assert {int(r["compareWrite"],16) for r in rows} == set(ocr)
    return rows


def self_test():
    # Exhaust finite-window arithmetic at the exact upper-cover boundary.
    # This proves the inversion/rounding, not the physical premises.
    tested = 0
    for interval in (0,1,2,7,15):
        for cost in (170,173,199):
            for n in range(20):
                for h in range(5):
                    for b in (0,500,50000):
                        for initial in (False,True):
                            d = PRESCALE*(max(GUARD,interval)+1)
                            r = PRESCALE*(interval+DIRECTION_DELAY+1)-d
                            w = b+(n+2)*(cost+d)+(h+int(initial))*r
                            for window in (w-1,w,w+1):
                                lower = service_lower_bound(window,interval,cost,b,h,initial)
                                assert lower["completeInvocationLower"] == n+(window>w)
                                assert lower["completePulseLower"] <= lower["completeInvocationLower"]
                                tested += 1
    return tested


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--irq-report",type=Path,required=True)
    p.add_argument("--a73-report",type=Path,required=True)
    p.add_argument("--tested-merge",required=True)
    p.add_argument("--window-cycles",type=int)
    p.add_argument("--interval",type=int)
    p.add_argument("--competing-cycles",type=int)
    p.add_argument("--direction-services",type=int)
    a = p.parse_args()
    optional = (a.window_cycles,a.interval,a.competing_cycles,a.direction_services)
    assert all(v is None for v in optional) or all(v is not None for v in optional)
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest() == a.archive_sha256
    report = json.loads(a.irq_report.read_text())
    assert report["sha256"] == a.archive_sha256 and report["testedMerge"] == a.tested_merge
    a73 = json.loads(a.a73_report.read_text())
    assert a73["archiveSha256"] == a.archive_sha256 and a73["merge"] == a.tested_merge
    assert not a73["archiveFailures"]
    result = dict(sha256=a.archive_sha256,testedMerge=a.tested_merge,
                  phaseReplay=phase_replay(),arithmeticCases=self_test(),boards={},
                  premises=["intact Timer0 normal /64, OCF0A sticky and no other owner clears it",
                    "atomic startTimer and nonnested vector21, valid MMIO/object accesses",
                    "continuous armed eligible debt, no inhibit/disable/reset/disarm-only service",
                    "stable interval and fitted valid E pulse output owner",
                    "explicit unavailable-cycle and alignment count envelopes include carry-in",
                    "one pre-window direction delay charged unless independently excluded"],
                  releaseProof=False)
    with zipfile.ZipFile(a.archive) as z:
        assert json.loads(z.read("summary.json"))["sha"] == a.tested_merge
        for board in BOARDS:
            root = board+"/build/sketch/"
            hal = z.read(root+"HAL.cpp").decode()
            extruder = z.read(root+"Extruder.cpp").decode()
            for anchor in ("advanceCompareGuard = 2","advanceDirectionDelay = 40",
                           "EXTRUDER_OCR = (elapsed <= latestElapsed ? due : now) + delay",
                           "EXTRUDER_OCR = TCNT0 + advanceStepDelay(stepInterval_)",
                           "TCCR0B = _BV(CS01) | _BV(CS00)","EXTRUDER_TCCR = 0"):
                assert anchor in hal,(board,anchor)
            assert "ratio >= 15.0f" in extruder and "return 15;" in extruder
            irq = report["boards"][board]["21"]
            assert irq["unresolvedOwnCpuCycles"] == 0 and irq["interruptOpenSites"] == 0
            c = irq["ownCpuBodyCycles"]+ENTRY
            paths = linked_compare_paths(z.read(board+"/disassembly.txt").decode())
            elf = hashlib.sha256(z.read(board+"/build/Repetier.ino.elf")).hexdigest()
            assert a73["boards"][board]["hashes"]["build/Repetier.ino.elf"] == elf
            admission = pending_admission_upper(report["boards"][board],
                                                a73["boards"][board]["foregroundMask"])
            latency = admission["pendingToSelectionUpperCycles"]
            curve = None if optional[0] is None else service_lower_bound(
                a.window_cycles,a.interval,c,a.competing_cycles,a.direction_services)
            response = None if optional[0] is None else response_limited_lower_bound(
                a.window_cycles,a.interval,c,latency,a.direction_services)
            result["boards"][board] = dict(ownInvocationUpperCycles=c,
                linkedComparePaths=paths,elfSha256=elf,pendingAdmission=admission,
                responseLimitedExamples10ms=[
                    response_limited_lower_bound(160000,ticks,c,latency,0)
                    for ticks in range(MAX_INTERVAL+1)],
                conditionalCurve=curve, conditionalResponseCurve=response,
                conditionalCombinedPulseLower=None if curve is None else
                  max(curve["completePulseLower"],response["completePulseLower"]))
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
