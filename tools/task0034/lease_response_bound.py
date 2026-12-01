"""Compose a conditional all-output lease response from exact linked bounds.

This is separate from the silicon/reset/power-stage safety case and does
not certify timer ownership. A finite result requires the listed semantic
premises; the A73 release flag remains false until those are discharged.
"""
def compose(row):
    irq={int(v):d for v,d in row["interrupts"].items()}
    assert set(irq)=={17,21,22,23,25,26,32}
    mask=row["foregroundMask"]
    foreground=mask["continuousForegroundHeaterResponseCycles"]
    assert foreground is not None, ("foreground admission not closed", mask)
    assert mask["unresolvedContexts"]==mask["changedReturnIContexts"]==0
    assert mask["maskedCalleesAllClosed"] and mask["terminalHeaterOffContexts"]
    assert all(not d["unresolvedAdmissionMaskedCycles"] and
               d["acyclicAdmissionMaskedBodyCycles"] is not None for d in irq.values()), {
        v: {"unresolved": d["unresolvedAdmissionMaskedCycles"],
            "components": d["admissionMaskedCycles"],
            "bound": d["acyclicAdmissionMaskedBodyCycles"]}
        for v,d in irq.items() if d["unresolvedAdmissionMaskedCycles"] or
        d["acyclicAdmissionMaskedBodyCycles"] is None}
    assert irq[17]["selfMask"]["statePairs"]>0
    assert all(not d["interruptOpenSites"] for v,d in irq.items() if v!=17)
    assert row["leaseGpio"]["clockHz"]==16000000
    fallback=row["leaseGpio"]["priorityFallback"]
    assert set(fallback)=={"17","21","22"}
    gpio=max(n for d in [row["leaseGpio"]]+list(fallback.values())
             for n in d["cyclesFromFirstHandlerInstruction"].values())
    body={v:d["acyclicAdmissionMaskedBodyCycles"] for v,d in irq.items()}
    # Conservative per-entry allowance: hardware PC save/vector JMP
    # (ATmega2560, awake) <= 8 clocks; use 10, and separately charge
    # an in-flight instruction of up to 5 clocks.
    entry=10
    instruction=max(5,mask["maxInFlightInstructionCycles"])
    # Before PWM pending: expiry flag may become visible one Timer3 tick
    # after equality. A previously selected PWM ISR might have sampled
    # flags before expiry, then changed OCR0B. Charge it in full once.
    # After that last possible update, free-running 8-bit Timer0 must
    # match within one complete /64 wrap plus one tick for visibility.
    first={"timer3FlagVisibility":256,
           "onePreExpiryPwmInvocation":entry+instruction+body[22],
           "timer0FullWrapAndFlagVisibility":(256+1)*64}
    # Once PWM pending, a NEW non-guard vector cannot win priority.
    # At most the existing Timer1 frame and one already selected/active
    # non-Timer1 ISR can block admission. If RETI requires an instruction,
    # charge it separately; any newly closed mask is covered by the
    # corresponding continuous Timer1/foreground bound.
    pending={"oneNonTimer1Blocker":entry+instruction+max(n for v,n in body.items() if v!=17),
             "oneTimer1Blackout":entry+instruction+body[17],
             "foregroundBlackout":foreground+instruction,
             "twoMandatoryPostRetiInstructions":2*instruction}
    last={"winningGuardEntryAndAllLow":entry+gpio}
    total=sum(first.values())+sum(pending.values())+sum(last.values())
    return {"fromCompareEqualityCycles":total,
            "fromCompareEqualityMicroseconds":total/16,
            "beforePwmPending":first,"afterPwmPending":pending,"winner":last,
            "continuousAdmittedBlockerEnvelopeCycles":sum(pending.values()),
            "semanticPremises":[
                "awake 16 MHz CPU; clock and peripheral progress, no invalid memory/MMIO aliases",
                "active Timer3 compare remains sticky and enabled until genuine revoke/cut or accepted guard; no expiry-erasing renewal",
                "Timer0 normal /64, COMPB enabled until physical cut, no software acknowledgement of COMPB, only PWM advances OCR0B",
                "after expiry flag visibility, each newly selected vector 17/21/22 or 32/33/34 cuts every fitted heater before enabling nested IRQs",
                "no other enabled higher-priority vector; Timer1 self-exclusion and non-nesting other handlers; RETI delay at most one instruction",
                "startup and terminal reset have no path to a fresh grant without valid initialization"
            ],
            "timerOwnershipReviewRequired":True,
            "releaseProof":False}


def self_test():
    # Synthetic unit fixture exercises arithmetic, mandatory delay and
    # rejects unresolved mask contexts. Actual bounds come from linked CI.
    d={"unresolvedAdmissionMaskedCycles":0,"acyclicAdmissionMaskedBodyCycles":100,
       "interruptOpenSites":0}
    irq={v:dict(d) for v in (17,21,22,23,25,26,32)}
    irq[17]["interruptOpenSites"]=1
    irq[17]["selfMask"]={"statePairs":1}
    mask={"continuousForegroundHeaterResponseCycles":100,
          "unresolvedContexts":0,"changedReturnIContexts":0,"maskedCalleesAllClosed":True,
          "terminalHeaterOffContexts":[1],"maxInFlightInstructionCycles":5}
    cut={"cyclesFromFirstHandlerInstruction":{"pin":10}}
    row={"interrupts":irq,"foregroundMask":mask,"leaseGpio":{
        **cut,"clockHz":16000000,"priorityFallback":{str(v):cut for v in (17,21,22)}}}
    r=compose(row)
    assert r["fromCompareEqualityCycles"]==256+115+16448+115+115+105+10+20
    mask["unresolvedContexts"]=1
    try:compose(row)
    except AssertionError:pass
    else:raise AssertionError("unclosed foreground context accepted")
