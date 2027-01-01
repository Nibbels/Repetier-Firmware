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
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("demand",HERE/"finite-window-demand.py")
demand=importlib.util.module_from_spec(spec);spec.loader.exec_module(demand)
from advance_service import pending_admission_upper, response_limited_lower_bound, service_lower_bound
from irq_response_cover import joint_open_charge, self_test as joint_open_self_test
from advance_arrival import (eligible_epoch_compare_upper, eligible_epoch_self_test,
                             prepared_queue_envelope_self_test, prepared_queue_rare_work_self_test,
                             transition_window_self_test, zero_correction_other_self_test,
                             stable_cmp_other_self_test, exclusive_plan_idle_charge,
                             exclusive_plan_idle_self_test, fixed_profile_self_test,
                             signed_excursion_self_test, fixed_phase_self_test,
                             fixed_transition_self_test, queue_work_class)

def review_ack_only_source(root):
    """Bind the ACK/span/frame assumptions to the reviewed sources.

    This does NOT establish that an arbitrary command/periodic path is
    silent: that remains an explicit workload premise, including carry.
    """
    # Named field masks preserve the historical wire values and bytewise predicates.
    # Bind the newly shared definitions as well as their callers; fresh linked timing required.
    # CU-040: exactly the released constant declarations/uses changed; all
    # capacity values and the wire/admission predicates remain identical.
    # CU-070 U1: only the unreachable decoded format-status alias/state is
    # retired. ASCII starts with zero and sets extension bits 0-10; binary
    # parsing still rejects reservedExtensionFields == 0xf800 before success.
    # The serial replay preserves repeated reserved-bit rejection, exact
    # ACK/resend bytes and line/text rollback. Recompute linked costs/layout.
    # Task0032 RX: Fletcher is reduced after <=21 bytes, with a
    # 64493 worst second sum. Comment bytes never extend the frame.
    # Replay remains foreground-owned, sticky loss checked per byte.
    # No TX writer intervenes between reads except requestResend, which
    # rechecks both failures. Comment-only headers and body bytes skip append. They
    # still advance the tail, prefix and visit budget, including on wrap.
    # Preview remembers only impossible ASCII/binary M starts. A split
    # marker stays live, a possible one still requires the whole prefix.
    # RX255: a stationary tail cannot be lapped. A cached nonzero size
    # remains valid until read/discard, which both clear it. A separate
    # bool brackets admission. Neither preview nor discard creates ACKs.
    # A visit and host credit remain 127. The unconditional carry-in must
    # cover the entire 255-byte usable ring in the pinned declaration.
    assert demand.RX_CAPACITY == 255
    spans=(
        ("GCodeFields.h","namespace GCodeFields {",None,
         "d9b08265e138b83aaf30ddd6affea9ed0a7e96a424bc3dcbad6345fbd3bba4e5"),
        ("GCodeInput.cpp","struct PendingAck {","using ReplayMode",
         "2762f46e75c99c2d229f2bfa6df2ec1299bfb7bea0911c51348c5c0862c3359f"),
        ("GCodeInput.cpp","void GCodeInput::readFromSerial() {",r"/** \brief Converts a binary",
         "80b53e162ed3c901cc84d1a9c37b93af39e6e790446c7ce93868de1fcf9c05f2"),
        ("BinaryFrame.h","namespace BinaryFrame {",None,
         "50b7d09f092bcd22030678e65d945168d5421763d5597159c3769add6c1e0f04"),
        ("ResendEnvelope.h","    static ResendEnvelope binary(","    void binaryParsed(",
         "2b462d523d007102746d7198425450d52ba917ce740d8cb56006c87d2a3fc166"),
        # CU-051: both ordinary and recovery admission use the distinct
        # host gate. It adds post-Stop presentation to the existing block;
        # ACK construction, credit publication and ordinary healthy motion
        # predicates are otherwise identical. This is NOT a completion
        # workload proof; that requires independent linked evidence.
        # CU-070 removes only the format-status read with no admitted producer;
        # raw-envelope, sequence, host gate and final loss fence remain.
        ("GCodeInput.cpp","void GCodeInput::checkAndPushCommand","GCode* GCodeInput::peekCurrentCommand",
         "dab8458cbfb2fdd4ea2c82633f63efbee41928e00efb51521e6a2bb0fb1f6a8a"),
        ("PrintJob.h","    bool commandsBlocked() const","    // Non-tail completion",
         "354e2fcc4fae2553720c2a29b35d8c96c4eea919f5cfa135f78dfbaa5dd4e0dd"),
        ("PrintJob.h","    enum class Phase : uint8_t","    enum class Terminal : uint8_t",
         "68141e42b5ffdd5d097c5c8b1483e503901c523bcf0934714d265f25ce7c18fa"),
        # An empty read returns -1 before prefix, budget or frame changes.
        # The entry bound survives every non-append edge. A full append
        # rechecks length after resend before the next byte is read.
        # A leading NUL consumes one visit-budget byte via the empty-ASCII
        # path. Only a complete, nonempty frame can reach processFrame.
        # CU-070 drops the unused counter snapshot/restore; failed candidates
        # still restore currentLineNumber and discard unadmitted borrowed text.
        ("GCodeInput.cpp","void GCodeInput::readFrame()","static __attribute__((noinline)) void serviceActiveTransportTx()",
         "b94213ca357c4da0b2e9cca8a2efd78a9ec61d6d3551d029433292733cefcfc7"),
        # A uint32 has at most ten decimal digits. The ACK buffer reserves
        # three bytes for its prefix and two for CRLF before publishing once.
        ("DecimalDigits.h","namespace DecimalDigits {","\n}\n",
         "27b5d463f5708414b45ecbf1f56a161116850b0876389262a0b4e72c02f7b744"),
        # The ordinary reader pays the byte budget when consuming the ring.
        # Preview uses the same framer on a local copy with a read-only ring
        # snapshot. It can enter the terminal reset but cannot publish an ACK,
        # advance the receive tail, or admit ordinary motion.
        # Include the preview state: the cached prefix starts empty and
        # covers only unread bytes already proved free of emergency markers.
        ("GCodeInput.cpp","struct ReceiveFrame {","// Embedded flash commands use",
         "60cf118f2d76214ea824611c93620d4e937a5d2f229a22ea0c6475b1b2ed3c2d"),
        ("GCodeInput.cpp","enum class LineOrder","static bool receiveReady()",
         "00d6aefa668b090869afc82da12188a94524294e32bfdc8db4bf913d2b08d5e1"),
        # A bulk RX discard must invalidate the proof before resend publication.
        ("GCodeInput.cpp","static void discardUnadmittedFrame()","} // namespace",
         "da92135fdddc839d40de7b7beb6be361f3dae2eb292d58421e6f17957ae621a7"),
        # Known binary payload is copied within the same snapshot/frame limit;
        # header framing, complete-frame classification and all owners are unchanged.
        ("GCodeInput.cpp","__attribute__((noinline)) static bool pendingEmergency","void GCodeInput::readFromSerial()",
         "72bc8f2def89a6e462a23e4207e254eb9691d2a1f282a229d0bbbe386c71b479"),
        ("UsbSerial.h","struct ReceiveSnapshot {","static void write(uint8_t byte);",
         "8083a644baf5876fb52ef97463755f1060b9f745841eba1cbfd53fea8d38d1f7"),
        # Bind the unchanged owners behind the prefix invariant: replay drops
        # the ring, one successful read retires one byte, and RX only appends.
        ("UsbSerial.cpp","bool UsbSerial::tryWriteResendSpan(","uint16_t UsbSerial::transmitRetired()",
         "f449738330d69e8470cdd878621da78f64628d05fe36a89a7cf4f3e02e4b0f9c"),
        # Single consumer loads the tail once, observes the published head
        # and retires the byte only after the existing acquire/read fences.
        ("UsbSerial.cpp","bool UsbSerial::available()","// Only the foreground publisher enables UDRE;",
         "2f6e92fadd990c5b53a5de54def6f9ef29cefdc88bbae238a7686213b3414c72"),
        ("UsbSerial.cpp","inline void UsbSerial::receiveInterrupt()","inline void UsbSerial::transmitInterrupt()",
         "04237f2ad6ca5b672854f21a1a122e9b069d4f02cf55be996f3f24e924f86c48"),
        ("HAL.h","    static inline bool serialByteAvailable()","    static inline void serialWriteByte",
         "13a6c5083fbbc76944001252fe922475931e88a1d01ae462263680b6103eb169"),
        ("UsbSerial.cpp","bool UsbSerial::tryWriteSpan","void UsbSerial::flush",
         "01e65f77a6b064f523178e71c1e676eee5ac39991402e65a3971123a320be5ae"),
        ("UsbSerial.h","static constexpr uint16_t receiveBufferSize","static void begin()",
         "812852564d45ba5c414f5e57b67aef593fdc9bebc8965ac0a1634148f659afda"),
    )
    for filename,start,end,expected in spans:
        source=re.sub(r"^#line .*\n","",(root/filename).read_text(),flags=re.M)
        i=source.index(start)
        if end is None:
            j=len(source)  # BinaryFrame: formerly up to the final include guard.
        elif filename=="DecimalDigits.h":
            assert source.endswith(end)
            j=len(source)-len(end)  # Preserve the span before the namespace close.
        else:
            j=source.index(end,i+len(start))
        actual=hashlib.sha256(source[i:j].encode()).hexdigest()
        assert actual==expected,(filename,start,actual)
    return len(spans)


def ack_only_uart_windows(q):
    """Conditional healthy motion-only stream sensitivity, not admission."""
    rows=[]
    for n in (640,4096,16384,160000,1600000):
        wire=demand.uart_wire_envelope(n)
        full=demand.ledger(q,n,**wire,lease_expiries=1)["knownConditionalSumCycles"]
        for minimum in (14,22,26):
            ack=demand.ack_only_uart_envelope(n,minimum)
            counts={k:ack[k] for k in ("rx","tx","empty")}
            cost=demand.ledger(q,n,**counts,lease_expiries=1)["knownConditionalSumCycles"]
            rows.append(dict(windowCycles=n,minimumFrameBytes=minimum,
                maximumAckBytes=15,rxCarryInBytes=demand.RX_CAPACITY,conditionalCounts=ack,
                fullWireOtherOwnUpperCycles=full,ackOnlyOtherOwnUpperCycles=cost,
                conditionalReductionCycles=full-cost,releaseProof=False))
    return rows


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

def pending_deadline_cover(irq, foreground, window, motion_count, e_count,
                           motion_blocked, e_cycles, target, endpoint_cycles, *, motion_own):
    """Sufficient visible-pending deadline, not a utilization inequality.

    T1 masks itself. At an eligible open instruction boundary, a
    continuously pending enabled target must win unless a higher
    vector wins. Thus only T1 admission-blocked own work (incl entry
    and SEI/SREG delay), plus a resumed instruction per competing
    return, is chargeable. A nonnested equal/lower handler can be
    carried in, never newly selected except one earlier RX byte.

    PWM rearm does not depend on periodic PWM arrival counts: only a
    carry-in PWM may block it. OVF and tagged RX use the reviewed
    periodic counts conditionally on independently established rearm
    and wrap readiness. For RX, induction from an initially empty
    FIFO and strict per-byte <1280 clocks gives at most one older
    unread byte at completion of the next contiguous 640-clock frame.
    Charge its entire service even if it is already the carry-in.
    A bound on the next RX invocation alone is not a tagged-byte bound.
    """
    assert (target,window) in ((22,4031),(23,16383),(25,1279))
    assert min(motion_count,e_count,motion_blocked,e_cycles)>=0 and endpoint_cycles>0
    assert set(irq)=={"17","21","22","23","25","26","32"}
    assert irq["17"]["selfMask"]["statePairs"]>0
    assert irq["17"]["conditionalOwnCpuBudget"]["pathBudget"]["closedConditionalPaths"]
    assert not foreground["unresolvedContexts"] and not foreground["changedReturnIContexts"]
    assert foreground["maskedCalleesAllClosed"]
    for key in ("21","22","23","25","26","32"):
        q=irq[key]
        assert not q["unresolvedOwnCpuCycles"] and not q["interruptOpenSites"]
    pwm_count=window//4096+3 if target>22 else 0
    pwm=demand.ledger(irq,window,0,0,0)["knownConditionalUpperCycles"]["pwm"] if pwm_count else 0
    ovf_count=window//16384+3 if target>23 else 0
    ovf=ovf_count*(irq["23"]["ownCpuBodyCycles"]+demand.ENTRY)
    older_rx=int(target==25)
    older_rx_cost=older_rx*(irq["25"]["ownCpuBodyCycles"]+demand.ENTRY)
    carry=max(q["ownCpuBodyCycles"]+demand.ENTRY for key,q in irq.items() if int(key)>=target)
    competing=motion_count+e_count+pwm_count+ovf_count+older_rx
    # Charge all competing returns plus the carry-in return and one
    # in-flight instruction at visibility. Foreground max is retained
    # for every possible return to foreground, even nested returns.
    resumed=(competing+2)*max(5,foreground["maxInFlightInstructionCycles"])
    fg=(competing+2)*foreground["continuousForegroundHeaterResponseCycles"]
    # PWM's next equality is 4032 cycles after the current flag becomes
    # visible. Previously 64+work<=4095 used the prior equality origin;
    # work<=4031 is exactly equivalent, not a new execution-time saving.
    # Retain the unrelated conservative visibility reserve for OVF/RX.
    visibility=0 if target==22 else 64
    fixed=visibility+endpoint_cycles+carry+motion_blocked+e_cycles+pwm+ovf+older_rx_cost+resumed
    cover=fixed+fg
    # Preserve the original independent certificate. The cumulative one
    # charges the same carry/visibility/endpoint/non-T1 work, but allocates
    # the shared admissible-instruction credits over T1 and foreground.
    d0=foreground["cumulativeForeground"]["maxForegroundClocksByOpenInstructionCount"]
    d1=irq["17"]["cumulativeAdmission"]["maxOwnClocksByOpenInstructionCount"]
    assert d0[0]==foreground["largestClosedLocalCycles"]
    assert d1[0]==irq["17"]["acyclicAdmissionMaskedBodyCycles"]
    cumulative=joint_open_charge(d0,d1,motion_count,competing-motion_count,
                                 motion_blocked,motion_own,demand.ENTRY,
                                 endpoints=irq["17"]["cumulativeAdmission"]["endpointPathClocks"])
    if cumulative["available"]:
        upper=fixed-motion_blocked+cumulative["combinedOwnUpperCycles"]
        cumulative.update(completeConditionalCoverCycles=upper,
                          conditionalEndpointWithinWindow=upper<=window,
                          conditionalResponseUpperCycles=upper if upper<=window else None)
        cumulative["improvesPriorCover"] = upper < cover
    return dict(targetVector=target,windowCycles=window,
        cumulativePendingCover=cumulative,
        timer1AdmissionBlockedUpperCycles=motion_blocked,
        higherNonTimer1OwnUpperCycles=e_cycles+pwm+ovf,
        conditionalOlderRxOwnUpperCycles=older_rx_cost,
        initialEqualOrLowerCarryUpperCycles=carry,
        flagVisibilityAllowanceCycles=visibility,endpointOwnIncludingEntryCycles=endpoint_cycles,
        responseOrigin="visible pending target flag",
        resumedAndInitialInstructionUpperCycles=resumed,
        conditionalForegroundBlockedUpperCycles=fg,
        remainingCyclesForAggregateForegroundBlock=window-fixed,
        completeConditionalCoverCycles=cover,
        conditionalEndpointWithinWindow=cover<=window,
        conditionalResponseUpperCycles=cover if cover<=window else None,
        requiresIndependentPwmRearm=target>22,
        requiresIndependentOverflowReadiness=target==25,
        taggedByteInductionFromEmpty=target==25,
        premises="fixed prepared chain, target continuously visible/enabled; reviewed I/mask ownership and intact clocks",
        productionAdmission=None,releaseProof=False)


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


def eligible_epoch_window(window, irq, foreground, admission, interval, *, timer1_blocked_upper=None):
    """Independent pending-specific blocking cover inside a busy E epoch.

    Uses the fresh calibrated compare chronology and the linked pending
    gate's PER-RELEASE proof. Not the number of E or Timer1 services seen
    in a replay. After a visible enabled E compare, no new lower-priority
    handler can win; the gate admits E before a new normal Timer1 prefix
    can proceed. The reviewed per-release proof charges at most one
    foreground blackout, even if a lower IRQ or the current Timer1 was
    in flight when the flag became visible. Thus multiplying that local
    bound by the independently clock-bounded number of pending episodes
    gives an aggregate foreground bound DURING E PENDING ONLY. It does
    not bound foreground masks outside these episodes, or foreground
    completion, Timer0 OVF or UART response.

    The total lower IRQ work is separately limited by the saturated wire,
    PWM, overflow and one latched lease-expiry envelope. Its intersection
    with pending waits is at most that total and at most one nonnested
    carry per visible pending episode. E's own prior tail is not competing
    work: the service curve already charges complete and partial E handlers.
    Timer1 uses the per-release current blackout plus next gate prefix;
    its independent work-class/count envelope is still missing for the
    general workload. An optional independently bounded complete Timer1
    admission-blocked charge for the same window and scoped workload
    can tighten that term, not replace the per-release proof.
    """
    assert set(irq)=={"17","21","22","23","25","26","32"}
    assert admission==pending_admission_upper(irq,foreground)
    count=eligible_epoch_compare_upper(window,interval)
    episodes=count["pendingEpisodesUpper"]
    charges=admission["charges"]
    wire=demand.uart_wire_envelope(window)
    other=demand.ledger(irq,window,wire["rx"],wire["tx"],wire["empty"],lease_expiries=1)
    assert set(other["unknownDemand"])=={"advance","motionTimer1","foreground"}
    lower=admission["nonTimer1InvocationUpperCycles"]
    lower_carry=min(other["knownConditionalSumCycles"],
                    episodes*max(cost for v,cost in lower.items() if int(v)>21))
    timer1=episodes*(charges["currentTimer1BlackoutIncludingEntry"]+
                     charges["nextNormalTimer1PrefixIncludingEntry"])
    if timer1_blocked_upper is not None:
        assert type(timer1_blocked_upper) is int and timer1_blocked_upper>=0
        timer1=min(timer1,timer1_blocked_upper)
    fg=episodes*charges["oneForegroundBlackout"]
    resume=episodes*charges["twoResumedInstructions"]
    # Additional conservative selection/visibility allowance, not a
    # measured wait. The service curve now separately pays the complete
    # equality-to-OCF timer tick on every chunk; retain this old allowance.
    visibility=64*episodes
    e_own=lower["21"]
    cover=min(window,timer1+lower_carry+fg+resume+visibility)
    # Per-pending response already includes any E-own carry. Keep that
    # independent cover too; own-tail overlap makes it conservative for supply.
    response=admission["pendingToSelectionUpperCycles"]+64
    cover=min(cover,episodes*response)
    by_response=response_limited_lower_bound(window,interval,e_own,response,1)
    by_work=service_lower_bound(window,interval,e_own,cover,1)
    return dict(count,foregroundPendingBlockedUpperCycles=min(window,fg),
                timer1PendingBlockedUpperCycles=min(window,timer1),
                scopedTimer1BlockedOwnUpperCycles=timer1_blocked_upper,
                lowerPendingCarryUpperCycles=min(window,lower_carry),
                inFlightAndResumedUpperCycles=min(window,resume),
                flagVisibilityUpperCycles=min(window,visibility),
                competingPendingUnavailableUpperCycles=cover,
                conditionalTotalLowerOwnCycles=other["knownConditionalSumCycles"],
                conditionalPerPendingResponseUpperCycles=response,
                conditionalServiceByResponse=by_response,
                conditionalServiceByPendingWork=by_work,
                conditionalCompletePulseLower=max(by_response["completePulseLower"],
                                                  by_work["completePulseLower"]),
                foregroundAllWindowMaskUpperCycles=None,
                foregroundDemandUpperCycles=None,productionAdmission=None,
                premises=["continuous armed eligible fixed-sign epoch; no reset, disarm or period changes",
                          "reviewed normal Timer1 gate, IRQ ownership and flag visibility",
                          "terminal/reset/mechanical-block bypass excluded",
                          "reviewed PWM/UART and latched lease-event counts; full wire saturation envelope",
                          "one possible direction alignment and boundary partial service charged"],
                releaseProof=False)


def review_prepared_queue_source(root):
    """Fail closed if a reviewed arming/anchor/lead premise changes.

    The fingerprints bind narrow actual-source spans, ignoring only
    Arduino-generated #line directives. The linked math/anchor replays
    and compare-tail audit are separate prerequisites, not proof of
    arbitrary concurrent admission or correctness of changed owners.
    """
    # Named field masks preserve the historical wire values and bytewise predicates.
    # Bind the newly shared definitions as well as their callers; fresh linked timing required.
    # CU-040: exactly the released constant declarations/uses changed; all
    # capacity values and the wire/admission predicates remain identical.
    # CU-070 U1 removes only the decoded format-status alias. Wire fields,
    # extensionCount == 11 and reservedExtensionFields == 0xf800 are unchanged;
    # all queued profile/executor premises below retain their exact pins.
    spans=(
        ("GCodeFields.h","namespace GCodeFields {",None,
         "d9b08265e138b83aaf30ddd6affea9ed0a7e96a424bc3dcbad6345fbd3bba4e5"),
        # CU062 changes the fault veto only. The healthy path retains the
        # same E debt, Z correction and cadence. Remeasure the linked path.
        # A fractional downward target can hold one unit only below the
        # old lead. The same inhibit checks apply and a zero target releases
        # exactly. Bound the new mutation cost on the actual linked image.
        ("StepExecutor.cpp","inline void StepExecutor::updateAdvanceSteps",
         "\nvoid StepExecutor::stepSlowedZCompensation","f3008130d48502de61de68936aff22c064825852c985e4b35dd9aca8965509b2"),
        # Repeated physical-E waits admit interrupts around a protected
        # snapshot and retry at 1280. No new logical slot or queue owner.
        # The completion anchor still samples TCNT1 with IRQs closed.
        # Require new linked service, retirement and RX evidence.
        ("StepExecutor.cpp","        // A blocked slot must",
         "\n// A pause/direct-owner admission","e370c0369d7e2424f870fc3f524e7fe0637df48459168bf7860c4555adce2573"),
        # Task0044. An ordinary unpaired prepared slot starts at zero
        # or re-squares the mapped pair rate. With both new modes absent
        # the horizon stays positive, the old stop cap applies and the
        # finished entry retires exactly once. Bind the mode bits too.
        # Falling caps and the deferred stepsRemaining read occur only
        # after the ordinary-pair return. No live slot is revised here.
        # Grid/repeat execution and all linked costs require fresh proof.
        # Each ordinary saturated falling boundary forces the next
        # energy to before - drop. Its cap decreases by exactly drop.
        # Neither flattened horizon uses this carry. Re-arm, repeat
        # and transfer all reset it before reserving another exit.
        # For before <= target <= exit every cap is high enough. Also
        # allow before <= target when remaining-1 >= positive horizon.
        # That cap is UINT32_MAX and cannot set the braking latch.
        # Neither flattened horizon satisfies the distance predicate.
        # A cached peak at or below the reserved exit is also exact inside
        # the stopping horizon. A one-unit smaller exit excludes reuse.
        # Only the completed interior slot checks reuse. Both rates, exact
        # energy, scale, brake and horizon still gate it. Tag both recompute
        # and period loads as queueEnergyPlan on the new linked images.
        ("StepExecutor.cpp","PrintLine* StepExecutor::readyQueuedSuccessor",
         "\n// Isolate completion from step scheduling.","50f71778c83d2b14de6766eae96e6061f1166a3b42ed1d1941c574cb4bcde597"),
        ("StepExecutor.cpp","uint32_t StepExecutor::finishQueuedSegment",
         "\ntemplate<uint8_t forQueue>","e2334a6643d9c80fa52445cba8fcf55651bfb5561d13d74098b5015c23c3f029"),
        # ECMP eligibility narrows to queued forward XY deposition.
        # Base and optional extra remain under the same interrupt lock
        # before the next anchor. One normalized Q23 addition gives at
        # most one extra. Require fresh linked costs for every image.
        ("ExtrusionCompensation.h",None,None,"e4532dffbd2ffce74b481ca51168d4bbf7992992ed5caac1c9c7e1b07cef3ecd"),
        ("StepExecutor.cpp","    // Retain a real nested IRQ admission window",
         "\n    // The remaining path is a fixed-rate scan","9eb460202c7919180af91ccc9ac20e79935b183c14353e22418018d17adf6fb9"),
        # Task0043 observes activation/base slots and revokes learning only.
        # Its new bit32 is disjoint from the existing profile/intent flags;
        # geometry, rate limits, base stores and queue retirement stay owned
        # by the existing executor. Bind the previously uncovered activation
        # and new callees: caller hashes alone cannot preserve this premise.
        # These source lemmas do not transfer their new linked or mask costs.
        ("StepExecutor.cpp","void StepExecutor::initializeQueuedPath(PrintLine& move) {",
         "\nuint32_t StepExecutor::finishQueuedSegment","2b3a5780cd22bf3f5bbe01136d51062c06d5417f03a755abcd5d4c6915da62f6"),
        ("SenseOffsetMinimum.h",None,None,"f35808b81e05e6c7a18a4b6bded992440102169fc020fc140c6c362f12da1047"),
        ("SenseOffsetControl.h",None,None,"b5632538f18744825d4bef1b8ce4438afe0274e664a790932c1aaaec06fba3a4"),
        ("Motion.h","constexpr int FLAG_JOIN_EXTRUDING","\nenum DirectMovePhase",
         "b51deeb69d4daf5dd9fb8c2d21177594b55a39cc54ac755dbd8d8720eacd856f"),
        ("Motion.h",None,None,"d487ec07e984306e8fead30486e4a54c1702e4ba82cef26d715af7b2f18b3c00"),
        # Panel-jog adds a bounded pre-CMP IRQ admission window only on
        # the nonzero-remainder continuation, before the Z transaction.
        # Ordinary slot ownership and compare commits are unchanged;
        # stable-CMP work still uses its actual linked classes and costs.
        # The new first-direct-wait discard additionally requires a live
        # stopping direct owner with zero completed slots, not a queued
        # owner. Existing queued remainder and publication premises stay;
        # include the new branch cost in actual linked bounds.
        # Short unsplit intervals now reserve 32 more clocks after the
        # 128-clock guard. Keep the independent <128 compare-tail proof
        # and the original continuation calculation.
        # Timer1 admits up to three vectors after the temporary TOP.
        # A visible enabled E still outranks lower vectors at this point.
        # E may now become pending inside a lower vector admitted here.
        # The separate recheck is E-exclusive. Include the
        # first CLI and the recheck path for a visible pending E.
        # Bind both idle windows bracketing the completed Z transaction.
        # Neither changes a queue selection, correction or compare owner.
        # Costs are recomputed from each linked image.
        ("HAL.cpp","static inline __attribute__((always_inline)) uint16_t setTimer",
         "\n// Heater and secondary fan PWM",("d7a2d339632f9675a25096df11b3c95b5981192c0204f870d7ca40ee7574208c")),
        ("CompareDeadline.h","struct CompareDeadline",
         None,"b76a1b0b3433a560c5beb3118d4813e87b415723c87bd886ca3a818b29624603"),
        ("PreparedQueuedProfile.h","inline uint32_t boundedReducedEnergy",
         "\n// Given the last admitted boundary","7d2493e3d64a1028f4821b7969e203bcd352d93ff3084d4e509bb3a1c27c821a"),
        ("PreparedQueuedProfile.h","inline uint16_t continuationRate",
         "\n} // namespace PreparedQueuedProfile","c618015cef9f9879fecacad06c526c0bffc14ad51377436010d9332611bc6c2f"),
        ("PreparedDirectProfile.h","static inline uint32_t ceilEnergyPeriod",
         "\nstruct Limits","9b528d73b4ce11b82911fd2d017a78b306e2b2a6b7aaa3368314295ad9033459"),
        ("ExactQueuedPeriod.h",None,None,"86925ed7ff344e6d1071fdfd0bf3112c6ab138463b354ef0d127690bdc0d6d5a"),
        # The second resetClock can extend a reset's short cooldown to 40
        # ticks. The fixed-sign prepared epoch below excludes reset, terminal
        # and interval changes. Ordinary debt admission and pulse service
        # have identical owners. Reset starts have separate linked cases.
        # The pending-minus-lead observation is unchanged. trackLead
        # publishes exclusively through the existing signed setter.
        ("ExtrusionOutput.h",None,None,"ee2a36b444032f5aa1cc4af5dbad35a6d1ab37272508bcabc2e96cb26cda2cae"),
        # Guard-only full-header fingerprint rebind; narrow spans above are
        # byte-identical. Recompute linked costs, not predecessor timings.
        ("CmpCadence.h",None,None,"51823c8c58c59af660986f6819344908060774538fabc29b93893484768e2aa0"),
        ("ComparePhaseClock.h",None,None,"821666ee2384223fb1e65698e6c3797aaf1354a3e9fa08c246ded78f4f488e7c"),
        # Unified-jerk source epoch: the new guarded STEP deadline is
        # exclusive to guarded direct motion. In the queue instantiation
        # guardedAxis is false: the original checkQueuedStep/startPulse
        # and ledger path execute. The added ComparePhaseClock accessor
        # does not change age/retry semantics or state. XY correction
        # remains the original !guarded branch for every queue slot.
        # These exclusions are conditional, not a proof of the direct
        # guard or of the global arrival envelope.
        # Typed GPIO keeps the same read/write and guardedRise operands;
        # full-image linked timing is re-evaluated, never transferred.
        # Task0043 adds only a locked read of correction settlement.
        ("ZMotion.h",None,None,"bdc6e3751bd49aa716ea31020b3bd7e01e80e3b587d4639c93f218996a8aed4d"),
        # Same correction predicate, typed absolute with unchanged defined-domain
        # arithmetic; pin its new dependency and recompute linked costs.
        ("RMathBounds.h",None,None,"39e78022052af5f59409efe1482ab0a6f1e881b775c134cfdc38a08444cceb2e"),
        ("ZMotion.cpp",None,None,"dcd051e0d0adc9ae56f9e9690652aedac08eb6117b86252f2c0c1c5b80e4b3b4"),
        ("HAL.cpp","void ExtrusionOutput::serviceTimerCompare()",
         "\n// Inline the direction path","8c57dcc94ae4ef204674aed2aadcf9cb4dbc9fbe675353acc7519915086c3335"),
        # A locked settled Z target gives correctionRetryAt()==0.
        # All pending cases retain the complete ownership checks.
        ("StepExecutor.cpp","void StepExecutor::stepSlowedZCompensation()",
         "\n/**\n  Processes the moves from the queue","ad838aeb744a64ff4c0062f19b24106f3751eddc71b0edff5bd42b936e551f03"),
    )
    digests={}
    for filename,start,end,expected in spans:
        source=re.sub(r"^#line .*\n","",(root/filename).read_text(),flags=re.M)
        if start is not None:
            i=source.index(start)
            if end is None:
                if filename == "CompareDeadline.h":
                    # Preserve the historical span, excluding the remaining
                    # blank-line newline of the former include guard.
                    assert source.endswith("\n\n")
                    k=len(source)-1
                else:
                    # A new namespace-to-EOF pin includes its actual final
                    # newline, just like the same ACK-only source pin.
                    assert filename == "GCodeFields.h"
                    k=len(source)
            else:
                k=source.index(end,i+len(start))
            source=source[i:k]
        actual=hashlib.sha256(source.encode()).hexdigest()
        assert actual in (expected if isinstance(expected,tuple) else (expected,)),(str(root),filename,start,actual)
        digests[filename+":"+str(start)]=actual
    return dict(reviewed=True,sourceSpanSha256=digests,
                premises=["ordinary immutable prepared single-slot QUEUE, no refill, suspend or owner change",
                          "no FLAG_REPEAT, FLAG_REPEAT_DONE or FLAG_JOIN_GRID on any prepared entry",
                          "valid reduced target, exact integer energy root and quotient",
                          "base publication before next anchor; no early compare or temporary TOP wrap",
                          "one activation and retirement per entry, lead zero at normal final retirement",
                          "linked own-cost classes do not imply their future arrival rates"],
                releaseProof=False)


def queue_class_costs(timer1):
    """Group linked CFG work costs by the independent class predicates.

    All classes are retained, including direct/control work in 'other'.
    A future narrower cost predicate requires an independent exclusion
    proof. Do not equate observed class maxima with admitted arrivals.
    """
    p=timer1["conditionalOwnCpuBudget"]["pathBudget"]
    assert p["closedConditionalPaths"]
    costs={}
    for row in p["byAssumedMaxGroup"]["1"]["classes"]:
        k=queue_work_class(row["visitedLinkedWork"])
        old=costs.setdefault(k,dict(ownUpper=0,blockedUpper=0))
        old["ownUpper"]=max(old["ownUpper"],row["bodyUpperCycles"]+demand.ENTRY)
        old["blockedUpper"]=max(old["blockedUpper"],row["admissionBlockedBodyUpperCycles"]+demand.ENTRY)
    assert set(costs)=={"transition","planOnly","other"}
    return costs


def prepared_scope_rows(timer1,envelope):
    """Narrow only the explicitly admitted ready X/E fixture scope.

    Source-review fingerprints cover the Z owner, cadence, ordinary
    executor and Advance publication. X-only geometry never enters the
    Y-axis body; the linked skip topology and fixture flags are checked.
    No Z slot can reach the inlined
    stepPath reset; zero target/applied never reaches either nonzero CMP
    helper. Advance-disabled from zero lead never calls setLeadSteps.
    Do not exclude any path from the general linked CFG certificate.
    """
    p=timer1["conditionalOwnCpuBudget"]["pathBudget"]
    assert {'queueNominalY','queueNominalZ','cmpPendingWork','advanceLead'}<=set(p["landmarks"])
    assert envelope['zeroCorrectionXChainOther'] or envelope['stableCmpXChainOther']
    excluded={'directExecutor','directEnergyPlan','queueNominalY','queueNominalZ'}
    if envelope['zeroCorrectionXChainOther']:excluded.add('cmpPendingWork')
    if not envelope['advanceEnabled']:excluded.add('advanceLead')
    rows=p["byAssumedMaxGroup"]["1"]["classes"]
    result=[row for row in rows if not set(row['visitedLinkedWork'])&excluded]
    assert result and len(result)<len(rows)
    return result,sorted(excluded)


def refined_queue_cost(timer1,envelope):
    """Charge rare work only when its independent occurrence bound allows it.

    For each linked class, verify a component-wise covering cost. Both
    kinds of cost use identical class predicates; never infer arrival
    bounds from the measured replay count or from CPU residual.
    """
    rows,excluded=prepared_scope_rows(timer1,envelope)
    rows=[(set(row["visitedLinkedWork"]),row) for row in rows]
    rare={"queueScaleDivide","queueRestPeriod"}
    assert all("queueEnergyPlan" in tags for tags,_ in rows if tags&(rare|{"queueRecompute"}))
    result={}
    for metric in ("bodyUpperCycles","admissionBlockedBodyUpperCycles"):
        def cost(row):return row[metric]+demand.ENTRY
        base={}
        for category in ("planOnly","transition"):
            base[category]=max(cost(row) for tags,row in rows
                if queue_work_class(tags)==category and not tags&rare and
                    (category=="transition" or "queueRecompute" not in tags))
        ramp=max(0,max(cost(row)-base["planOnly"] for tags,row in rows
                       if queue_work_class(tags)=="planOnly" and "queueRecompute" in tags and not tags&rare))
        def regular(tags):
            category=queue_work_class(tags)
            return base[category]+ramp*int(category=="planOnly" and "queueRecompute" in tags)
        extra=max(0,max(cost(row)-regular(tags) for tags,row in rows if tags&rare))
        for tags,row in rows:
            if queue_work_class(tags)!="other":
                assert cost(row)<=regular(tags)+extra*int(bool(tags&rare))
        bound=(base["planOnly"]*envelope["queuePlanOnlyIntersectingUpper"]+
               base["transition"]*envelope["queueTransitionIntersectingUpper"]+
               ramp*envelope["queuePlanOnlyRecomputeUpper"]+
               extra*(envelope["queueScaleDivideUpper"]+envelope["queueRestPeriodUpper"]))
        result[metric]=dict(regularClassCosts=base,recomputeExtra=ramp,rareExtra=extra,
                            planAndTransitionUpperCycles=bound)
    return dict(result,excludedLinkedWork=excluded,otherTimer1CountUpper=None,productionAdmission=None,releaseProof=False)


def independent_queue_class_charge(timer1, envelope, window):
    costs=queue_class_costs(timer1)
    counts={"planOnly":envelope["queuePlanOnlyIntersectingUpper"],
            "transition":envelope["queueTransitionIntersectingUpper"]}
    other=envelope['zeroCorrectionXChainOther'] or envelope['stableCmpXChainOther']
    assert other is not None and envelope['remainingTimer1WorkClassCountUpper']==other['total']
    # Ready zero-correction X/E chains have no direct owner. Neither
    # a retry nor service-only/idle vector activates a segment or changes
    # Advance lead. After ordinary final retirement lead is zero; idle
    # onIdleTick cannot release it again. The fixture checks the tags.
    # Service-only and idle dispatch also exclude the queue executor.
    # Keep every data-dependent path within these necessary predicates.
    rows,_=prepared_scope_rows(timer1,envelope)
    forbidden={'motorWake','directionUpdate','advanceLead'}
    rows=[row for row in rows if queue_work_class(row['visitedLinkedWork'])=='other'
          and not set(row['visitedLinkedWork'])&forbidden]
    other_cost={}
    metrics=('bodyUpperCycles','admissionBlockedBodyUpperCycles')
    for reason in other['counts']:
        candidates=[row for row in rows if reason=='eWait' or 'queueExecutor' not in row['visitedLinkedWork']]
        assert candidates
        other_cost[reason]={metric:max(row[metric]+demand.ENTRY for row in candidates)
                            for metric in metrics}
    refined=refined_queue_cost(timer1,envelope)
    complete={metric:refined[metric]['planAndTransitionUpperCycles']+
        sum(other_cost[k][metric]*count for k,count in other['counts'].items()) for metric in metrics}
    phase_complete={};fixed_phase_complete={}
    fixed=envelope['fixedProfileWindowCounts']
    for metric in metrics:
        plan=refined[metric]['regularClassCosts']['planOnly']
        idle=other_cost['idleTail'][metric]
        old=plan*counts['planOnly']+idle*other['counts']['idleTail']
        shared=exclusive_plan_idle_charge(window,envelope['minimumArmedSlotPeriodCycles'],plan,idle)
        phase_complete[metric]=complete[metric]-old+min(old,shared)
        if fixed is not None:
            ramp=refined[metric]['recomputeExtra']
            correlated=max(plan*p+ramp*r+idle*i for p,r,i in fixed['planRampIdleCover'])
            alternative=complete[metric]-old-ramp*envelope['queuePlanOnlyRecomputeUpper']+correlated
            fixed_phase_complete[metric]=alternative
            phase_complete[metric]=min(phase_complete[metric],alternative)
    return dict(conditionalClassCounts=counts,linkedClassCosts=costs,
                phaseExclusiveTimer1ClassCharge=phase_complete,
                fixedProfilePlanRampIdleCharge=fixed_phase_complete if fixed is not None else None,
                planAndTransitionOwnUpper=sum(costs[k]["ownUpper"]*v for k,v in counts.items()),
                planAndTransitionBlockedUpper=sum(costs[k]["blockedUpper"]*v for k,v in counts.items()),
                refinedConditionalCharge=refined,
                conditionalStableCmpXChain=(dict(otherCounts=other['counts'],otherLinkedCosts=other_cost,
                    completeTimer1ClassCharge=complete,releaseProof=False) if envelope['stableCmpXChainOther'] else None),
                conditionalZeroCorrectionXChain=(dict(otherCounts=other['counts'],
                    otherLinkedCosts=other_cost,completeTimer1ClassCharge=complete,
                    releaseProof=False) if envelope['zeroCorrectionXChainOther'] else None),
                otherTimer1CountUpper=None,totalTimer1OwnUpper=None,
                totalTimer1BlockedUpper=None,productionAdmission=None,releaseProof=False)


def fixed_profile_joint_cover(q,fg,interval,e_own,row,rx_read_prefix):
    """Combine independent bounds for the same admitted fixed profile.

    No observed maximum is an arrival or cost input. The prepared chain
    scope excludes refill, suspension, mutable CMP and terminal/reset
    interventions. Saturated UART and the existing lower IRQ ledger
    remain conditional envelopes, not measured simultaneous traffic.
    The eligible-epoch supply is valid ONLY in a continuously armed
    high-debt fixed-sign subwindow of this profile, not for arbitrary
    signed debt. Foreground completion and full-window masks remain open.
    """
    e=row['independentFixedProfileECompareUpper']
    if e is None:return None
    n=row['windowCycles']
    env=row['independentPreparedChainEnvelope']
    phase=row['independentQueueClassCharge']['phaseExclusiveTimer1ClassCharge']
    assert env['fixedProfileDirectionEnvelope'] is not None
    assert env['remainingTimer1WorkClassCountUpper'] is not None
    t1_count=(env['queuePlanOnlyIntersectingUpper']+
              env['queueTransitionIntersectingUpper']+
              env['remainingTimer1WorkClassCountUpper'])
    t1_own=phase['bodyUpperCycles']
    e_count=e['upperServices']
    e_cycles=e_count*e_own
    known=t1_own+e_cycles+row['otherConditionalOwnCycles']
    admission=pending_admission_upper(q,fg)
    epoch=eligible_epoch_window(n,q,fg,admission,interval,
        timer1_blocked_upper=phase['admissionBlockedBodyUpperCycles'])
    result=dict(timer1IntersectingUpper=t1_count,timer1OwnUpperCycles=t1_own,
                timer1AdmissionBlockedUpperCycles=phase['admissionBlockedBodyUpperCycles'],
                timer0aIntersectingUpper=e_count,timer0aOwnUpperCycles=e_cycles,
                knownConditionalIrqOwnUpperCycles=known,
                remainingCyclesAfterConditionalIrqCharge=n-known,
                foregroundDemandUpperCycles=None,
                conditionalFixedSignEligibleEpoch=epoch,
                productionAdmission=None,releaseProof=False)
    rearm=q["22"]["eventCostDiagnostic"]["phaseAndRearmDiagnostic"]
    assert rearm['rearmMustPrecedeNextEquality']
    assert rearm['compareSpacingCycles']-rearm['compareFlagDelayCycles']==rearm['visibleFlagToNextEqualityCycles']==4032
    endpoints={1280:(25,rx_read_prefix,1279),
               4096:(22,rearm['bodyThroughOcr0bWriteUpperCycles']+demand.ENTRY,4031),
               16384:(23,demand.ENTRY,16383)}
    if n in endpoints:
        target,prefix,deadline=endpoints[n]
        result["conditionalPendingDeadlineCover"]=pending_deadline_cover(q,fg,deadline,
            t1_count,e_count,phase["admissionBlockedBodyUpperCycles"],e_cycles,target,prefix,
            motion_own=t1_own)
        result["conditionalPendingDeadlineCover"]['arrivalCountWindowCycles']=n
    if n==16384:
        # Preserve the old full-own response diagnostic independently.
        result['conditionalOverflowCover']=response_cover(q,fg,n-1,
            t1_count,e_count,t1_own,e_cycles,23)
    return result


def window_row(q,fg,motion_upper,e_own,latency,interval,w,rx_read_prefix):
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
             independentPreparedChainEnvelope=w["independentPreparedChainEnvelope"],
             independentFixedProfileECompareUpper=w["independentFixedProfileECompareUpper"],
             independentQueueClassCharge=independent_queue_class_charge(q["17"],w["independentPreparedChainEnvelope"],n),
             observedQueueWorkClassMaxima=w["observedQueueWorkClassMaxima"],
             observedClassHypotheticalEUnavailable=conditional_e_pending_unavailable(
                 n,q,fg,m["timer1Intersecting"],m["timer0Intersecting"],
                 m["cfgMotionAdmissionBlockedUpperCycles"],lower_count,other_cost),
             residualAfterObservedClassChargeAndOther=n-m["jointCfgChargeUpperCycles"]-other_cost,
             otherConditionalOwnCycles=other_cost,
             residualAfterObservedMotionAndOther= n-observed-other_cost,
             residualAfterFullPathChargeAndOther=n-conditional-other_cost,
             representativeRxBytesAt20k=n*20000//16000000,
             foregroundDemandUpper=None,productionAdmission=None)
    phase=row['independentQueueClassCharge']['phaseExclusiveTimer1ClassCharge']
    assert m['cfgMotionUpperCycles']<=phase['bodyUpperCycles']
    assert m['cfgMotionAdmissionBlockedUpperCycles']<=phase['admissionBlockedBodyUpperCycles']
    fixed=fixed_profile_joint_cover(q,fg,interval,e_own,row,rx_read_prefix)
    if fixed is not None:
        assert m['timer1Intersecting']<=fixed['timer1IntersectingUpper']
        assert m['timer0Intersecting']<=fixed['timer0aIntersectingUpper']
        assert observed<=fixed['timer1OwnUpperCycles']+fixed['timer0aOwnUpperCycles']
    row['independentFixedProfileJointCover']=fixed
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
    uart=read("task0032/uart-wire-bound.json")
    chain=read("task0032/linked-advance-debt.json")
    energy=read("task0032/linked-energy.json")
    tail=read("task0032/compare-tail.json")
    merge=summary["sha"]
    assert merge==irq["testedMerge"]==a73["merge"]==advance["testedMerge"]==transport["candidate_sha"]==chain["candidate_sha"]
    assert irq["sha256"]==a73["archiveSha256"]==advance["sha256"]==uart["archiveSha256"]
    assert uart["testedMerge"]==merge
    assert energy["candidate_sha"]==tail["candidate_sha"]==merge
    assert not a73["archiveFailures"]
    assert transport["uart_baud"]==250000 and transport["character_cycles"]==640
    result=dict(testedMerge=merge,archiveSha256=irq["sha256"],boards={},
                releaseProof=False,
                scope="Observed serial and nested traces plus independent conditional fixed-sign E epoch clock/pending cover; not a complete concurrent workload certificate",
                eligibleEpochCountArithmeticCases=eligible_epoch_self_test(),
                independentPreparedQueueArithmeticCases=prepared_queue_envelope_self_test(),
                rareWorkArithmeticCases=prepared_queue_rare_work_self_test(),
                transitionWindowArithmeticCases=transition_window_self_test(),
                zeroCorrectionOtherArithmeticCases=zero_correction_other_self_test(),
                stableCmpOtherArithmeticCases=stable_cmp_other_self_test(),
                phaseExclusiveArithmeticCases=exclusive_plan_idle_self_test(),
                fixedProfileWindowArithmeticCases=fixed_profile_self_test(),
                signedExcursionArithmeticCases=signed_excursion_self_test(),
                fixedPhaseArithmeticCases=fixed_phase_self_test(),
                fixedTransitionArithmeticCases=fixed_transition_self_test(),
                ackSpanArithmeticCases=demand.ack_span_self_test(),
                cumulativeJointOpenArithmeticCases=joint_open_self_test(),
                missing=["all-window motion work-class arrivals under nesting",
                         "physical E tracking and direction/lead demand under admitted workload",
                         "foreground parser/planner/thermal/DMS/LCD completion budget",
                         "Timer0 wrap-to-ack and UART RX FIFO service on final admitted envelope"])
    for board in demand.BOARDS:
        elf=hashlib.sha256((root/board/"build/Repetier.ino.elf").read_bytes()).hexdigest()
        assert elf==summary["targets"][board]["elf_sha256"]==a73["boards"][board]["hashes"]["build/Repetier.ino.elf"]
        assert elf==advance["boards"][board]["elfSha256"]==transport["boards"][board]["elf_sha256"]==chain["metadata"][board]["elf_sha256"]
        assert energy["boards"][board]["metadata"]["elf_sha256"]==elf
        assert 0<tail["boards"][board]["max_cycles"]<128
        source_review=review_prepared_queue_source(root/board/"build/sketch")
        q=irq["boards"][board];fg=a73["boards"][board]["foregroundMask"]
        rx_rows=transport["boards"][board]["rx"]
        assert rx_rows and all(x["reads"]==1 and x["last_read"] for x in rx_rows)
        # Actual structural walker includes vector entry and JMP.
        rx_read_prefix=max(max(x["last_read"]) for x in rx_rows)
        assert 0<rx_read_prefix<=transport["boards"][board]["rx_max_cycles"]

        assert uart["boards"][board]["elfSha256"]==elf
        ack_review=review_ack_only_source(root/board/"build/sketch")
        motion_upper=demand.motion_charge(q["17"],[dict(count=1,maxGroup=1)])[0]["chargedCycles"]
        e_own=advance["boards"][board]["ownInvocationUpperCycles"]
        latency=advance["boards"][board]["pendingAdmission"]["pendingToSelectionUpperCycles"]
        rows=[]
        for case in chain["boards"][board]["continuousChainCases"]:
            case_rows=[]
            for w in case["observedWindows"]:
                case_rows.append(window_row(q,fg,motion_upper,e_own,latency,case["intervalTicks"],w,rx_read_prefix))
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
                             observedPrimaryEdgeTiming=case['observedPrimaryEdgeTiming'],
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
            nw=[window_row(q,fg,motion_upper,e_own,latency,case["intervalTicks"],w,rx_read_prefix)
                for w in case["observedWindows"]]
            nested_rows.append(dict({k:v for k,v in case.items() if k!="observedWindows"},
                windows=nw,serialElapsedCycles=serial["elapsedCycles"],
                serialMaximumOutstandingAgeCycles=serial["maximumObservedOutstandingAgeCycles"],
                serialMaximumCompareResponseCycles=serial["maximumObservedCompareResponseCycles"],
                serialWindowMaxima=[w["observedMaxima"] for w in serial["observedWindows"]],
                scope="Actual nested T0A/T1 on prepared queue; excludes all other IRQs and foreground"))
        stable_cmp_rows=[dict({k:v for k,v in case.items() if k!='observedWindows'},
            windows=[window_row(q,fg,motion_upper,e_own,latency,case['intervalTicks'],w,rx_read_prefix)
                     for w in case['observedWindows']],
            scope='Stable admitted CMP target with actual nested E; no foreground or other IRQs')
            for case in chain['boards'][board]['stableCmpChainCases']]
        # These rows use only exact-image cost/gate evidence and explicit
        # calibration examples, never observed arrival or wait counts.
        interval=40 if board=="RF2000v2" else 36
        epochs=[eligible_epoch_window(w,q,fg,advance["boards"][board]["pendingAdmission"],interval)
                for w in (640,4096,16383,16384,160000)]
        result["boards"][board]=dict(elfSha256=elf,timer1FullPathUpperIncludingEntry=motion_upper,
            conditionalFixedSignEligibleEpochWindows=epochs,
            preparedQueueSourceReview=source_review,
            ackOnlySourceReviewedSpans=ack_review,
            conditionalAckOnlyUartWindows=ack_only_uart_windows(q),
            timer0aOwnUpperIncludingEntry=e_own,conditionalECompareResponse=latency,
            cases=rows,nestedCases=nested_rows,stableCmpCases=stable_cmp_rows)
    a.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
