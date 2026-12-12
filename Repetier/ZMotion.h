#pragma once

#include "DirectPosition.h"
#ifdef __AVR__
#include "ComparePhaseClock.h"
#include "CmpCadence.h"
#endif

// Execution and travel limits for the Z motor. The planner and bed/DMS
// calculations supply movement and correction requests in integer motor steps.
class ZMotion {
public:
    enum class Path : uint8_t { Queued, QueuedUntilEndstop, Direct, StoppableDirect, Scan };

    constexpr explicit ZMotion(float stepsPerMm)
        : minOvertravel_(uint16_t(stepsPerMm * Z_ENDSTOP_DRIVE_OVER)),
          queueWaitSteps_(uint16_t(stepsPerMm) >> 2) {}
    ZMotion(const ZMotion&) = delete;
    ZMotion& operator=(const ZMotion&) = delete;

    int32_t motorSteps() const {
        InterruptProtectedBlock lock;
        return motorSteps_;
    }
    int32_t nominalSteps() const {
        InterruptProtectedBlock lock;
        return nominalStepsLocked();
    }
    // Caller holds the short XYZ snapshot transaction, not interpolation.
    int32_t nominalStepsLocked() const { return nominalSteps_; }
    int32_t motorOffsetSteps() const {
        InterruptProtectedBlock lock;
        const int32_t motor = motorSteps_;
        const int32_t nominal = nominalSteps_;
        lock.unprotect();
        return motor - nominal;
    }
    int32_t scanSteps() const {
        InterruptProtectedBlock lock;
        return scanSteps_;
    }
    INLINE bool hasQueuedOvertravel() const { return queuedOvertravel_ != 0; }
    bool isHomed() const { return homed_; }
    int32_t maxSteps() const { return maxSteps_; }
    uint16_t minOvertravel() const { return minOvertravel_; }
    const DirectPosition& directPosition() const { return direct_; }

    // Reference changes are paired with planner state under the caller's lock.
    void setNominalSteps(int32_t steps) { nominalSteps_ = steps; }
    void setMotorReference(int32_t steps) { motorSteps_ = steps; }
    void rescaleMotorReference(float ratio) { motorSteps_ *= ratio; }
    void configureTravel(float stepsPerMm, float axisLengthMm);
    void setHomed(bool homed) {
        InterruptProtectedBlock lock;
        homed_ = homed;
        if (!homed)
            queuedOvertravel_ = 0;
    }

    void requestDirectMove(int32_t steps) { direct_.request(steps); }
    void stopDirectMove() { direct_.stop(); }
    void transferJogToNominal(int32_t origin, int32_t displacement) {
        direct_.restoreSettled(origin);
        nominalSteps_ += displacement;
    }
    void resetDirectPosition() { direct_.reset(); }
    void clearScanAndCorrection() {
        scanSteps_ = 0;
        appliedCorrection_ = correctionTarget_ = 0;
    }

    // Read-only view for guarded publications and the correction executor.
    const volatile char& compensationEnabled() const { return compensationEnabled_; }
    void enableCompensation() { compensationEnabled_ = true; }
    // Caller closes the joint Z/ECMP publication transaction.
    void disableCompensationLocked() {
        compensationEnabled_ = false;
        requestCorrection(0);
    }

    // The caller publishes this under the same lock as the extrusion correction.
    void requestCorrection(int32_t steps) { correctionTarget_ = steps; }
    int32_t correctionTarget() const { return correctionTarget_; }
    // Caller holds the short correction publication/execution lock.
    bool correctionSettledLocked() const { return appliedCorrection_ == correctionTarget_; }
    // Direct foreground diagnostics require no deferred correction, even
    // one currently clipped by a travel limit (it could become movable).
    bool correctionCleared() const {
        InterruptProtectedBlock lock;
        return correctionTarget_ == 0 && appliedCorrection_ == 0;
    }

    static INLINE bool minSwitchHit() { return Gpio::Pin<Z_MIN_PIN>::read() == LOW; }
    bool maxEndstopHit() const {
#if MOTHERBOARD == DEVICE_TYPE_RF1000
        InterruptProtectedBlock lock;
#endif
        return atUpperEndstop();
    }
    bool manualStepExceedsMinimum(int32_t steps) const {
        return steps < 0 && minSwitchHit() && motorSteps() + steps < -int32_t(minOvertravel_);
    }

#ifdef __AVR__
    // Only Timer1, with IRQs closed. OCR/TIFR1 have a single owner.
    uint32_t correctionRetryAt() const;
    static INLINE void accountCompare(uint16_t previousTop) {
        physicalClock_.onCompare(previousTop);
    }
    static INLINE void observeTopWrite() {
        physicalClock_.afterTopWrite(TIFR1 & _BV(OCF1A));
    }
    // The guarded single-axis owner excludes queue and CMP. Recording
    // an XY guard edge in this clock is conservative for physical Z:
    // it can only reduce the age since the last Z edge. While a guard
    // owns XY it also bounds that axis's previous physical edge.
    static uint32_t prepareGuardedEdge(uint16_t period);
    static uint32_t guardedRise(volatile uint8_t* port, uint8_t bitMask,
                                uint16_t period, uint32_t earliest);
    // Zero = admitted. Otherwise return a compare-relative retry time.
    // The sample precedes all logical mutations of a potentially Z slot.
    static INLINE uint32_t physicalRetryAt(uint16_t minimumTicks) {
        const uint16_t phase = TCNT1;
        const bool pending = TIFR1 & _BV(OCF1A);
        // If a match separated the first phase and flag observations,
        // re-sample after that flag. Never credit a pending compare.
        return physicalClock_.retryAt(pending ? uint16_t(TCNT1) : phase, pending, minimumTicks);
    }
#endif
    static INLINE void finishPulse() { Gpio::Pin<Z_STEP_PIN>::low(); }

    // Timer1 owns path steps. A false result terminates this axis of the segment.
    bool stepPath(Path path, int8_t direction
#ifdef __AVR__
                  , uint16_t guardedPeriod=0, uint32_t* retry=nullptr
#endif
    );
    int32_t stepCorrection();
    bool correctionCanMove() const;
    bool correctionDelaysQueue() const;

    bool scanInProgress() const { return scanInProgress_; }

    void setScanInProgress(bool active) { scanInProgress_ = active; }

private:
    static INLINE bool directionIsPositive() { return (Gpio::Pin<Z_DIR_PIN>::read() != 0) ^ INVERT_Z_DIR; }
    static INLINE void setDirection(bool positive) {
        Gpio::Pin<Z_DIR_PIN>::write(positive != INVERT_Z_DIR);
    }

    enum class Step : uint8_t { Pulse, Suppressed, Stop };

    INLINE bool atUpperEndstop() const {
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
        return Gpio::Pin<Z_MAX_PIN>::read() == LOW;
#else
        return atSoftwareMaximum();
#endif
    }
    bool atSoftwareMaximum() const { return motorSteps_ >= maxSteps_; }
    bool atMinOvertravel() const { return motorSteps_ <= -int32_t(minOvertravel_); }
    bool correctionLimited(bool positive) const;
    bool balanceOpposingCorrection(int8_t direction);
    Step checkQueuedStep(int8_t direction, bool abortAtEndstop);
    Step checkDirectStep(int8_t direction, bool stopAtMinSwitch);
    Step recoverQueuedOvertravel();

    int32_t pendingCorrection() const { return correctionTarget_ - appliedCorrection_; }
    // Timer1 is the sole physical pulse owner. Caller has closed the IRQ
    // admission window; DIR, rise and applied motor ledger are one transaction.
    INLINE void startPulse(int8_t direction) {
        if (directionIsPositive() != (direction > 0)) {
            setDirection(direction > 0);
#ifdef __AVR__
            // Preserve the audited additional two cycles on a changed DIR.
            __builtin_avr_delay_cycles(2);
#endif
        }
        Gpio::Pin<Z_STEP_PIN>::high();
        motorSteps_ += direction;
#ifdef __AVR__
        const uint16_t phase = TCNT1;
        const bool pending = TIFR1 & _BV(OCF1A);
        physicalClock_.afterPhysicalEdge(pending ? uint16_t(TCNT1) : phase, pending);
#endif
    }

#ifdef __AVR__
    // A single-axis accelerated guard can request the full period.
    // Retry means no pulse or position advance has occurred.
    static constexpr uint16_t guardedEdgeLead = 9;
    uint32_t startGuardedPulse(int8_t direction, uint16_t period, uint32_t earliest);
    static ComparePhaseClock physicalClock_;
    static CmpCadence correctionCadence_;
#endif
    volatile int32_t motorSteps_ = 0;
    volatile int32_t nominalSteps_ = 0;
    volatile int32_t queuedOvertravel_ = 0;
    volatile int32_t correctionTarget_ = 0;
    volatile int32_t appliedCorrection_ = 0;
    DirectPosition direct_;
    volatile int32_t scanSteps_ = 0;
    volatile int32_t maxSteps_ = 0;
    volatile uint16_t minOvertravel_;
    volatile uint16_t queueWaitSteps_;
    volatile bool scanInProgress_ = false;
    volatile bool homed_ = false;
    volatile char compensationEnabled_ = false;
};

