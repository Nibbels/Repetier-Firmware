#include "Repetier.h"

#ifdef __AVR__
ComparePhaseClock ZMotion::physicalClock_;
CmpCadence ZMotion::correctionCadence_;
#endif

void ZMotion::configureTravel(float stepsPerMm, float axisLengthMm) {
    const int32_t maximum = int32_t(stepsPerMm * axisLengthMm);
    const uint16_t overtravel = uint16_t(stepsPerMm * Z_ENDSTOP_DRIVE_OVER);
    const uint16_t waitSteps = uint16_t(stepsPerMm) >> 2;

    InterruptProtectedBlock lock;
    maxSteps_ = maximum;
    minOvertravel_ = overtravel;
    queueWaitSteps_ = waitSteps;
}

bool ZMotion::correctionLimited(bool positive) const {
    if (!positive)
        return isHomed() ? atMinOvertravel() : minSwitchHit();

    if (atSoftwareMaximum())
        return true;
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
    return atUpperEndstop();
#else
    return false;
#endif
}

bool ZMotion::correctionCanMove() const {
    const int32_t pending = pendingCorrection();
    return pending && !correctionLimited(pending > 0);
}

bool ZMotion::correctionDelaysQueue() const {
    const bool compensationEnabled = compensationEnabled_;
    const int32_t target = correctionTarget_;
    const int32_t pending = target - appliedCorrection_;
    if (!pending)
        return false;

    // Preserve the enabled 0.25 mm queue catch-up policy. For explicit
    // switch-off, unwind any feasible residual regardless of last DIR.
    if (compensationEnabled && (!target || abs(pending) <= queueWaitSteps_))
        return false;
    return !correctionLimited(pending > 0);
}

#ifdef __AVR__
uint32_t ZMotion::correctionRetryAt() const {
    const int32_t pending = pendingCorrection();
    if (!pending || correctionLimited(pending > 0))
        return 0;
    const uint16_t phase = TCNT1;
    if (TIFR1 & _BV(OCF1A))
        return 0; // no speculative credit for an ambiguous compare
    const uint32_t elapsed = physicalClock_.elapsedLowerBound(phase, false);
    const uint8_t level = correctionCadence_.level(pending, elapsed);
    const uint32_t retry = physicalClock_.retryAt(phase, false, CmpCadence::ticks(level));
    return retry ? retry : uint32_t(phase) + 1U;
}
#endif

int32_t ZMotion::stepCorrection() {
    const int32_t pending = pendingCorrection();
    if (!pending) {
#ifdef __AVR__
        correctionCadence_.reset();
#endif
        return 0;
    }
#ifdef __AVR__
    // Timer1 is excluded throughout, with IRQs closed during the coherent
    // counter/flag read and the ensuing physical STEP transaction.
    const uint16_t phase = TCNT1;
    if (TIFR1 & _BV(OCF1A))
        return 0;
    const uint32_t elapsed = physicalClock_.elapsedLowerBound(phase, false);
    const uint8_t level = correctionCadence_.level(pending, elapsed);
    if (elapsed < CmpCadence::ticks(level))
        return 0;
#endif
    if (correctionLimited(pending > 0)) {
#ifdef __AVR__
        correctionCadence_.reset();
#endif
        return 0;
    }

    const int8_t direction = pending > 0 ? 1 : -1;
    startPulse(direction);
    appliedCorrection_ += direction;
#ifdef __AVR__
    correctionCadence_.emitted(pending, level);
#endif
    return pending;
}

bool ZMotion::balanceOpposingCorrection(int8_t direction) {
    const int32_t pending = pendingCorrection();
    if (!pending || (pending > 0) == (direction > 0))
        return false;
    // Keep the retreat step available when the pending correction is blocked.
    if (correctionLimited(pending > 0))
        return false;

    appliedCorrection_ -= direction;
    return true;
}

ZMotion::Step ZMotion::recoverQueuedOvertravel() {
    if (!queuedOvertravel_)
        return Step::Pulse;

    --queuedOvertravel_;
    return Step::Suppressed;
}

ZMotion::Step ZMotion::checkQueuedStep(int8_t direction, bool abortAtEndstop) {
    if (atUpperEndstop()) {
        if (direction < 0) {
            if (minSwitchHit()) {
                queuedOvertravel_ = 0;
                return Step::Stop;
            }
            return recoverQueuedOvertravel();
        }
        if (abortAtEndstop) {
            queuedOvertravel_ = 0;
            return Step::Stop;
        }
        ++queuedOvertravel_;
        return Step::Suppressed;
    }

    if (!minSwitchHit()) {
        // Also consume previously suppressed steps if the upper contact reopens.
        return recoverQueuedOvertravel();
    }

    if (direction < 0 && (!isHomed() || atMinOvertravel())) {
        queuedOvertravel_ = 0;
        return Step::Stop;
    }
    return Step::Pulse;
}

ZMotion::Step ZMotion::checkDirectStep(int8_t direction, bool stopAtMinSwitch) {
    if (atUpperEndstop()) {
        if (direction < 0) {
            if (minSwitchHit())
                return Step::Stop;
            return Step::Pulse;
        }
        direct_.stop();
        return Step::Stop;
    }
    if (direction > 0 || !minSwitchHit())
        return Step::Pulse;
    if (stopAtMinSwitch || !isHomed() || atMinOvertravel())
        return Step::Stop;
    return Step::Pulse;
}

// With AVR LTO, keep the hot Z path in the specialized step executor.
#ifdef __AVR__
// Use a fixed instruction sequence between the low-byte phase read and
// STEP. Both LDS and STS are two-cycle memory accesses. The success path
// has nine cycles between those accesses (including the skipped RJMP).
// Store a conservative timestamp one tick later than the edge. Thus a
// stable CTC period P+1 is admitted, but a delayed predecessor cannot
// cause an early next edge. The exact linked fixture must check both
// GPIO mappings and this instruction path after changes.
#define RF_GUARD_PORT_(pin) DIO ## pin ## _WPORT
#define RF_GUARD_PORT(pin) RF_GUARD_PORT_(pin)
#define RF_GUARD_BIT_(pin) DIO ## pin ## _PIN
#define RF_GUARD_BIT(pin) RF_GUARD_BIT_(pin)
// Timer1 alone owns the phase clock. No other admitted interrupt
// changes its age, and no other owner can emit Z. Prepare the deadline
// in the existing open endstop-check window, not in the STEP transaction.
uint32_t ZMotion::prepareGuardedEdge(uint16_t period) {
    uint32_t earliest = uint32_t(physicalClock_.edgeDeadline(period) - guardedEdgeLead);
    uint8_t mask = earliest >> 24;
    // Equalize the phase for negative/positive deadlines. A two-cycle
    // path difference previously caused repeated retries after lateness.
    asm volatile(
        "lsl %[mask]\n\t"
        "sbc %[mask],%[mask]\n\t"
        "com %[mask]\n\t"
        "and %A[earliest],%[mask]\n\t"
        "and %B[earliest],%[mask]\n\t"
        "and %C[earliest],%[mask]\n\t"
        "and %D[earliest],%[mask]"
        : [earliest] "+&r"(earliest), [mask] "+&r"(mask) :: "cc");
    return earliest;
}
uint32_t __attribute__((noinline,noclone)) ZMotion::startGuardedPulse(int8_t direction, uint16_t period, uint32_t earliest) {
    if (earliest > 65535UL)
        return earliest;
    const uint16_t threshold = uint16_t(earliest);
    if (directionIsPositive() != (direction > 0)) {
        setDirection(direction > 0);
        __builtin_avr_delay_cycles(2);
    }
    const uint8_t high = RF_GUARD_PORT(Z_STEP_PIN) | _BV(RF_GUARD_BIT(Z_STEP_PIN));
    uint16_t phase;
    uint8_t emitted;
    asm volatile(
        "clr %[emitted]\n\t"
        "lds %A[phase],%[counter]\n\t"
        "lds %B[phase],%[counter]+1\n\t"
        "sbic %[flags],%[match]\n\t"
        "rjmp 1f\n\t"
        "cp %A[phase],%A[threshold]\n\t"
        "cpc %B[phase],%B[threshold]\n\t"
        "brlo 1f\n\t"
        "sts %[port],%[high]\n\t"
        "inc %[emitted]\n\t"
        "1:\n\t"
        : [phase] "=&r"(phase), [emitted] "=&r"(emitted)
        : [counter] "n"(_SFR_MEM_ADDR(TCNT1)), [flags] "I"(_SFR_IO_ADDR(TIFR1)),
          [match] "I"(OCF1A), [threshold] "r"(threshold),
          [port] "n"(_SFR_MEM_ADDR(RF_GUARD_PORT(Z_STEP_PIN))), [high] "r"(high)
        : "cc", "memory");
    if (!emitted) {
        // A compare may have separated the phase and flag observations.
        // Never repay ambiguous time; the next attempt rechecks the guard.
        return (TIFR1 & _BV(OCF1A)) ? uint32_t(TCNT1) + period
                                  : uint32_t(threshold);
    }
    motorSteps_ += direction;
    const bool pending = TIFR1 & _BV(OCF1A);
    physicalClock_.afterPhysicalEdge(pending ? uint16_t(TCNT1) : uint16_t(phase+guardedEdgeLead+1), pending);
    return 0;
}
#undef RF_GUARD_BIT
#undef RF_GUARD_BIT_
#undef RF_GUARD_PORT
#undef RF_GUARD_PORT_
#endif

#if defined(__AVR__)
__attribute__((always_inline))
#endif
bool ZMotion::stepPath(Path path, int8_t direction
#ifdef __AVR__
                       , uint16_t guardedPeriod, uint32_t* retry
#endif
) {
#ifdef __AVR__
    // A nominal/scan path owns Z now, even if a geometric cancellation
    // suppresses its physical edge. Resume autonomous CMP from rest.
    correctionCadence_.reset();
#endif
    if (path == Path::Scan) {
        // Scan travel uses the same physical pulse/position owner, but
        // must never balance compensation or consume direct/nominal debt.
        if (direction > 0 ? atUpperEndstop() : (!isHomed() || atMinOvertravel()))
            return false;
        HAL::allowInterrupts();
        asm volatile("nop" ::: "memory");
        HAL::forbidInterrupts();
        startPulse(direction);
        scanSteps_ += direction;
        return true;
    }
    const bool queued = path == Path::Queued || path == Path::QueuedUntilEndstop;
    Step result = Step::Suppressed;
    if (!balanceOpposingCorrection(direction)) {
        // Timer1 is disabled for this ISR. Other timers may run during the
        // endstop check. Close the window before physical DIR/STEP/ledger.
        HAL::allowInterrupts();
#ifdef __AVR__
        const uint32_t guardedDeadline = guardedPeriod ? prepareGuardedEdge(guardedPeriod) : 0;
        // Force preparation before the final directional check and IRQ close.
        asm volatile("" : : "r"(guardedDeadline) : "memory");
#endif
        result = queued ? checkQueuedStep(direction, path == Path::QueuedUntilEndstop)
                        : checkDirectStep(direction, path == Path::StoppableDirect);
        HAL::forbidInterrupts();
        if (result == Step::Pulse) {
#ifdef __AVR__
            if (guardedPeriod) {
                // A competing emergency can publish while preparing. Do
                // not issue the edge after that admission was withdrawn.
                if (Printer::blockAll || Printer::printJob.commandsBlocked() || !isHomed())
                    return false;
                *retry = startGuardedPulse(direction, guardedPeriod, guardedDeadline);
                if (*retry) return true;
            } else
#endif
                startPulse(direction);
        }
    }

    if (queued) {
        // A clipped queue step still advances the nominal path.
        nominalSteps_ += direction;
    } else if (result != Step::Stop) {
        direct_.advance(direction);
    }
    return result != Step::Stop;
}

