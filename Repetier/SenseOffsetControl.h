#pragma once

#include <stdint.h>
#include "SenseOffsetSettings.h"

// First-layer pressure learning. ZOffset owns the resulting clearance.
class SenseOffsetControl {
public:
    struct Limits {
        int16_t thresholdDigits;
        int16_t maxMicrometers;
    };
    struct Decision {
        bool completed;
        uint8_t increment;
    };

    // Selected positive force domain. Context eligibility is independent.
    static constexpr int16_t minimumThresholdDigits = SenseOffsetSettings::minimumThresholdDigits;
    static constexpr int16_t standardThresholdDigits = SenseOffsetSettings::standardThresholdDigits;
    static constexpr bool validSelectionDigits(int32_t value) {
        return SenseOffsetSettings::validSelectionDigits(value);
    }
    static constexpr bool validMaximumMicrometers(int32_t value) {
        return SenseOffsetSettings::validMaximumMicrometers(value);
    }

    // One live panel key press, starting from a valid selected P.
    static int16_t thresholdAfterPanelStep(int16_t digits, bool increase) {
        const int16_t step = digits >= 2000 ? 250 : 100;
        const int32_t next = int32_t(digits) + (increase ? step : -step);
        if (next < minimumThresholdDigits)
            return minimumThresholdDigits;
        if (next > EMERGENCY_PAUSE_DIGITS_MAX)
            return EMERGENCY_PAUSE_DIGITS_MAX;
        return int16_t(next);
    }

    constexpr explicit SenseOffsetControl(int16_t maxMicrometers)
        : maxMicrometers_(maxMicrometers) {}
    SenseOffsetControl(const SenseOffsetControl&) = delete;
    SenseOffsetControl& operator=(const SenseOffsetControl&) = delete;

    Limits limits() const {
        InterruptProtectedBlock lock;
        return selectedLocked();
    }

    // The caller holds the step interrupt lock while committing the increment.
    bool limitsMatch(const Limits& limits) const {
        const auto selected = selectedLocked();
        return selected.thresholdDigits == limits.thresholdDigits && selected.maxMicrometers == limits.maxMicrometers;
    }

    bool setThresholdDigits(int32_t digits) {
        if (!validSelectionDigits(digits))
            return false;
        InterruptProtectedBlock lock;
        revokeObservationLocked();
        thresholdDigits_ = int16_t(digits);
        resetWindow();
        return true;
    }

    // One saved P/S pair; live panel P never writes this pair. There is no
    // separate volatile cap. Reducing the cap limits only future increments.
    bool publishStoredLimits(int32_t digits, int32_t micrometers) {
        if (!validSelectionDigits(digits) || !validMaximumMicrometers(micrometers))
            return false;
        InterruptProtectedBlock lock;
        revokeObservationLocked();
        storedDigits_ = int16_t(digits);
        maxMicrometers_ = int16_t(micrometers);
        resetWindow();
        return true;
    }

    Limits storedLimits() const {
        InterruptProtectedBlock lock;
        return {storedDigits_, maxMicrometers_};
    }

    // Accepted Stop, regular completion or successful full settings load.
    // Homing, compensation suspension and ordinary idle gaps preserve P.
    void beginSelection() {
        InterruptProtectedBlock lock;
        revokeObservationLocked();
        thresholdDigits_ = inheritDefault;
        resetWindow();
    }

    // The observation transaction is shared with actual segment/context
    // owners. Every caller holds the short interrupt lock. Revocation is
    // sticky until the owner retires the old observation; an equal endpoint
    // after an interruption cannot restore its authority.
    bool beginObservationLocked() {
        if (observation_ != Observation::Idle) return false;
        observation_ = Observation::Collecting;
        positiveSteps_ = 0;
        return true;
    }
    bool prepareObservationLocked() {
        if (observation_ != Observation::Collecting) return false;
        observation_ = Observation::Prepared;
        return true;
    }
    void revokeObservationLocked() {
        if (observation_ != Observation::Idle) observation_ = Observation::Revoked;
        evidence_ = (evidence_ | NumericDirty | CallInterrupted) & ~(Counting | Submitted | Confirmed);
        inLearningRange_ = false;
        // A not-yet-consumed settlement must be observed again after the
        // interruption. An already open one-shot gate stays open.
        if (zStage_ == ZStage::Fresh) zStage_ = ZStage::Apply;
    }
    bool takeObservationLocked() {
        const bool valid = observation_ == Observation::Prepared;
        observation_ = Observation::Idle;
        positiveSteps_ = 0;
        return valid;
    }
    void discardObservationLocked() {
        observation_ = Observation::Idle;
        positiveSteps_ = 0;
    }

    bool inLearningRange() const { return inLearningRange_ && !(evidence_ & NumericDirty); }
    // Foreground only, including the half-window retained after a zero or
    // capped decision whose observation authority has already been retired.
    bool hasNumericHistory() const { return count_ != 0; }

    // Only the foreground consumes this obligation. An interrupt arriving
    // after the take sets a new dirty bit; it never touches the numeric window.
    bool takeNumericResetLocked() {
        const bool dirty = evidence_ & NumericDirty;
        evidence_ &= ~NumericDirty;
        return dirty;
    }

    // Driver-call and demand evidence. The driver itself runs unmasked; no
    // base step admitted inside its service call contributes to this bound.
    void beginServiceLocked() { evidence_ &= ~(Counting | CallInterrupted); }
    bool serviceCleanLocked() const { return !(evidence_ & (NumericDirty | CallInterrupted)); }
    bool collectingLocked() const { return observation_ == Observation::Collecting; }
    void submittedLocked() {
        evidence_ &= ~(Submitted | Confirmed | Counting);
        if (serviceCleanLocked()) evidence_ |= Submitted;
    }
    bool confirmLocked() {
        if (!serviceCleanLocked() || !(evidence_ & Submitted) || (evidence_ & Confirmed)) return false;
        evidence_ |= Confirmed;
        return true;
    }
    bool confirmedLocked() const { return evidence_ & Confirmed; }
    void closeApertureLocked() { evidence_ &= ~(Submitted | Confirmed | Counting); }
    void resumeCountingLocked() {
        if (serviceCleanLocked() && confirmedLocked() && collectingLocked()) evidence_ |= Counting;
    }
    void positiveBaseStepLocked() {
        if ((evidence_ & Counting) && positiveSteps_ != UINT8_MAX) ++positiveSteps_;
    }
    uint8_t positiveStepsLocked() const { return positiveSteps_; }

    // A logical offset change requires an actual coupled CMP publication,
    // physical application, then a later conversion start. Ordinary mesh
    // tracking does not re-arm this one-shot barrier once it is open.
    void suspendOffsetEditLocked() {
        revokeObservationLocked();
        zStage_ = ZStage::Editing;
    }
    void expectOffsetLocked(int32_t effectiveSteps) {
        revokeObservationLocked();
        expectedOffset_ = effectiveSteps;
        zStage_ = ZStage::Publish;
    }
    void requireOffsetPublicationLocked() {
        revokeObservationLocked();
        if (zStage_ != ZStage::Editing) zStage_ = ZStage::Publish;
    }
    void targetPublishedLocked(int32_t usedOffset) {
        if (zStage_ == ZStage::Publish && usedOffset == expectedOffset_) zStage_ = ZStage::Apply;
    }
    void observeSettlementLocked(uint32_t now, bool applied) {
        if (zStage_ == ZStage::Apply && applied) {
            settledAt_ = now;
            zStage_ = ZStage::Fresh;
        }
    }
    bool admitConversionLocked(uint32_t startedAt) {
        if (zStage_ == ZStage::Fresh && int32_t(startedAt - settledAt_) > 0) zStage_ = ZStage::Open;
        return zStage_ == ZStage::Open;
    }
    bool offsetReadyLocked() const { return zStage_ == ZStage::Open; }
    bool offsetEditingLocked() const { return zStage_ == ZStage::Editing; }

    void resetWindow() {
        sum_ = 0;
        count_ = 0;
        previousAverage_ = 0;
        inLearningRange_ = false;
    }

    // Foreground only. Each completed decision retires its demand evidence,
    // including a zero request. The first uses ten fresh conversions, later
    // decisions five; an actual S/context change resets this entire history.
    Decision observe(int16_t digits, int16_t clearanceMicrometers, const Limits& limits) {
        inLearningRange_ = true;
        sum_ += digits;
        if (++count_ < 10)
            return {false, 0};

        const int16_t average = sum_ / count_;
        // Retain half the window. The bounded sum fits exactly in an AVR float,
        // so integer division preserves the former truncation in both signs.
        sum_ /= 2;
        count_ /= 2;

        const int16_t magnitude = average < 0 ? int16_t(-uint16_t(average)) : average;
        const bool falling = magnitude < previousAverage_;
        previousAverage_ = magnitude;
        if (magnitude <= limits.thresholdDigits)
            return {true, 0};
        if (falling)
            return {true, 1};

        const float threshold = limits.thresholdDigits;
        uint8_t increment = 1;
        if (magnitude > threshold * 1.1) {
            float excess = magnitude / threshold - 1;
            if (excess > 2.0f)
                excess = 2.0f;
            increment += int16_t(excess * 12);
        }

        const float fractionUsed = float(clearanceMicrometers) / limits.maxMicrometers;
        if (fractionUsed >= 0.33 && magnitude < threshold * 1.1)
            return {true, 0};
        if (fractionUsed >= 0.25)
            increment -= int16_t(fractionUsed * (increment - 1));
        return {true, increment};
    }

private:
    enum class Observation : uint8_t { Idle, Collecting, Prepared, Revoked };
    enum Evidence : uint8_t { NumericDirty = 1, CallInterrupted = 2, Counting = 4, Submitted = 8, Confirmed = 16 };
    enum class ZStage : uint8_t { Editing, Publish, Apply, Fresh, Open };
    static constexpr int16_t inheritDefault = -1;
    Limits selectedLocked() const {
        return {thresholdDigits_ == inheritDefault ? storedDigits_ : thresholdDigits_, maxMicrometers_};
    }

    volatile int16_t thresholdDigits_ = inheritDefault;
    volatile int16_t maxMicrometers_;
    volatile int16_t storedDigits_ = standardThresholdDigits;
    volatile Observation observation_ = Observation::Idle;
    volatile uint8_t evidence_ = 0;
    volatile uint8_t positiveSteps_ = 0;
    volatile bool inLearningRange_ = false;
    volatile ZStage zStage_ = ZStage::Publish;
    int32_t expectedOffset_ = 0;
    uint32_t settledAt_ = 0;
    int32_t sum_ = 0;
    int16_t previousAverage_ = 0;
    uint8_t count_ = 0;
};

