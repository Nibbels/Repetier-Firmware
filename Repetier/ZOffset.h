#pragma once

#include <stdint.h>
#include "BedMeshProfile.h"

// Foreground owner of the calibrated reference, user adjustment and live
// SenseOffset. Publish only whole-step totals to the compensation path.
class ZOffset {
public:
    static constexpr int32_t maxManualMicrometers = BedMeshProfile::manualLimitMicrometers;

    constexpr ZOffset() = default;
    ZOffset(const ZOffset&) = delete;
    ZOffset& operator=(const ZOffset&) = delete;

    int32_t manualMicrometers() const { return saved_.manualMicrometers; }
    int16_t senseMicrometers() const { return senseMicrometers_; }
    int32_t effectiveSteps() const { return effectiveSteps_; }
    BedMeshProfile::Offset persistentOffset() const { return saved_; }

    bool canSetPersistentOffset(const BedMeshProfile::Offset& offset, int16_t sense, float stepsPerMm) const {
        // Leave headroom for every future admitted user and live edit.
        // This is a numeric guard, not the physical mesh-height admission.
        constexpr int32_t headroom = (maxManualMicrometers + int32_t(INT16_MAX))
            * BedMeshProfile::finePerMicrometer;
        if (offset.referenceFine < INT32_MIN + headroom || offset.referenceFine > INT32_MAX - headroom)
            return false;
        int32_t steps;
        return sense >= 0 && offset.effectiveSteps(sense, stepsPerMm, steps);
    }

    bool setPersistentOffset(const BedMeshProfile::Offset& offset, int16_t sense, float stepsPerMm) {
        return canSetPersistentOffset(offset, sense, stepsPerMm) && publish(offset, sense, stepsPerMm);
    }
    bool setPersistentOffset(const BedMeshProfile::Offset& offset, float stepsPerMm) {
        return setPersistentOffset(offset, senseMicrometers_, stepsPerMm);
    }

    bool setManualMicrometers(int32_t micrometers, float stepsPerMm) {
        auto next = saved_;
        next.manualMicrometers = micrometers;
        return publish(next, senseMicrometers_, stepsPerMm);
    }

    class SenseIncrement {
        friend class ZOffset;
        SenseIncrement(int16_t micrometers, int32_t steps) : micrometers(micrometers), steps(steps) {}

        int16_t micrometers;
        int32_t steps;
    };

    SenseIncrement prepareSenseIncrement(uint8_t increment, int16_t limit, float stepsPerMm) const {
        // A reduced cap limits future lifts; it never withdraws clearance
        // already applied. Zero requests also preserve the current target.
        if (!increment || senseMicrometers_ >= limit)
            return SenseIncrement(senseMicrometers_, effectiveSteps_);
        const int32_t next = int32_t(senseMicrometers_) + increment;
        const int16_t bounded = next < limit ? int16_t(next) : limit;
        int32_t steps;
        if (bounded < 0 || !saved_.effectiveSteps(bounded, stepsPerMm, steps))
            return SenseIncrement(senseMicrometers_, effectiveSteps_);
        return SenseIncrement(bounded, steps);
    }

    // This remains only two integer stores in the existing IRQ-masked
    // publication window. Conversion/rounding stays in foreground prepare.
    void applySenseIncrement(const SenseIncrement& increment) {
        senseMicrometers_ = increment.micrometers;
        effectiveSteps_ = increment.steps;
    }

    bool clearSenseOffset(float stepsPerMm) {
        return publish(saved_, 0, stepsPerMm);
    }

    void prepareBedButton(int16_t deltaMicrometers, int32_t manualLimit,
                          BedMeshProfile::Offset& next, int16_t& sense) const {
        next = saved_;
        int32_t manual = next.manualMicrometers + deltaMicrometers;
        sense = senseMicrometers_;
        // Snap an edit that crosses zero before transferring any live correction.
        if ((manual > 0 && manual < deltaMicrometers) || (manual < 0 && manual > deltaMicrometers))
            manual = 0;

        if (deltaMicrometers < 0) {
            const int32_t reduction = -int32_t(deltaMicrometers);
            const int16_t fromSense = sense < reduction ? sense : int16_t(reduction);
            sense -= fromSense;
            manual += fromSense;
        }

        if (manual < -manualLimit)
            manual = -manualLimit;
        if (manual > manualLimit)
            manual = manualLimit;
        next.manualMicrometers = manual;
    }

    bool adjustWithBedButton(int16_t deltaMicrometers, int32_t manualLimit, float stepsPerMm) {
        BedMeshProfile::Offset next;
        int16_t sense;
        prepareBedButton(deltaMicrometers, manualLimit, next, sense);
        return publish(next, sense, stepsPerMm);
    }

    bool refreshSteps(float stepsPerMm) {
        return publish(saved_, senseMicrometers_, stepsPerMm);
    }

private:
    bool publish(const BedMeshProfile::Offset& offset, int16_t sense, float stepsPerMm) {
        int32_t steps;
        if (sense < 0 || !offset.effectiveSteps(sense, stepsPerMm, steps))
            return false;
        saved_ = offset;
        senseMicrometers_ = sense;
        effectiveSteps_ = steps;
        return true;
    }

    BedMeshProfile::Offset saved_{0, 0};
    int16_t senseMicrometers_ = 0;
    int32_t effectiveSteps_ = 0;
};
