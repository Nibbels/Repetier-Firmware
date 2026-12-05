#ifndef RFX000_RESEARCH_FAN_ASSISTED_SETUP_H
#define RFX000_RESEARCH_FAN_ASSISTED_SETUP_H

#include "Calibration.h"
#include "GestureKey.h"
#include "Ramp.h"
#include "UpperComparison.h"

namespace partfan {

// Foreground reference adapter. The owner's separate timer tick() remains the
// only gate writer. Feed poll() even if there is no new LCD action. The panel
// dispatches commands only for the currently visible, completely drawn prompt.
class AssistedSetup {
public:
    enum class Step : uint8_t { Idle, Ramping, ChooseUpper, Comparing, RestartTrial, Stopping };
    enum class Result : uint8_t { None, Saved, Cancelled, TimedOut, NoRange, Inconsistent };

    bool install(const Profile& profile) { return step_ == Step::Idle && fan_.install(profile); }
    bool hasProfile() const { return fan_.hasProfile(); }
    const Profile& active() const { return fan_.active(); }
    bool tick() { return fan_.tick(); }
    // Host, panel, and stop callers use this same gateway. Until completion or
    // rollback has finished a later positive cannot override a pending stop.
    bool request(uint8_t speed) {
        if (step_ == Step::Idle) return fan_.request(speed);
        if (speed) return false;
        cancel();
        return true;
    }
    Step step() const { return step_; }
    Result result() const { return result_; }
    const Ramp& ramp() const { return ramp_; }
    const UpperComparison& comparison() const { return comparison_; }

    bool begin(uint32_t now, uint8_t divisor, uint16_t ceiling) {
        if (step_ != Step::Idle) return false;
        if (fan_.hasProfile()) {
            const Profile& profile = fan_.active();
            if (divisor != profile.divisor || ceiling != profile.ceiling || !fan_.begin()) return false;
        } else if (!fan_.beginUncalibrated(divisor, ceiling)) return false;
        if (!ramp_.begin(now, divisor, ceiling)) {
            fan_.cancel();
            step_ = Step::Stopping;
            return false;
        }
        keys_.reset();
        okDown_ = true; // Consume the menu-selection press and its release.
        ceiling_ = ceiling;
        lastPoll_ = lastResponse_ = now;
        result_ = Result::None;
        step_ = Step::Ramping;
        return true;
    }

    void poll(uint32_t now, KeyLevel level, uint32_t lastEdge) {
        if (step_ == Step::Stopping) {
            if (fan_.service()) step_ = Step::Idle;
            return;
        }
        if (step_ == Step::Idle) return;
        const KeyEvent event = keys_.sample(level, lastEdge, now);
        if (event == KeyEvent::Back || event == KeyEvent::Interrupted) {
            cancel();
            return;
        }
        // Never consume a missed series of presentations or leave an
        // unattended comparison/confirmation running after the operator leaves.
        if (now - lastPoll_ >= Ramp::responseMs ||
            (step_ != Step::Ramping && now - lastResponse_ >= responseTimeout)) {
            finish(Result::TimedOut);
            return;
        }
        lastPoll_ = now;
        if (step_ == Step::Comparing) {
            comparison_.service(now);
            if (!fan_.dial(comparison_.level())) cancel();
            return;
        }
        if (step_ != Step::Ramping) return;
        if (event == KeyEvent::OkDown) okDown_ = true;
        if (event == KeyEvent::OkUp ||
            (ramp_.stage() == Ramp::Stage::ReleaseStart && keys_.armed())) okDown_ = false;
        const Ramp::Stage previous = ramp_.stage();
        ramp_.update(now, okDown_);
        if (previous == Ramp::Stage::FindStart && ramp_.stage() == Ramp::Stage::FindTop &&
            !fan_.rotorStarted()) { cancel(); return; }
        publishRamp(now);
    }

    bool beginLower(uint32_t now) {
        return step_ == Step::Ramping && ramp_.beginMinimum(now, ramp_.roughMaximum()) && publishRamp(now);
    }
    bool refineMinimum(uint32_t now, int8_t delta) {
        return step_ == Step::Ramping && ramp_.trimMinimum(now, delta) && publishRamp(now);
    }
    bool stalled(uint32_t now) {
        if (step_ == Step::Comparing) { finish(Result::NoRange); return true; }
        return step_ == Step::Ramping && ramp_.reportStall(now) && publishRamp(now);
    }

    // Personal maximum: no reference-level excursion. The optional alternative
    // below may compare against the port ceiling only after an explicit choice.
    uint16_t desiredMaximum() const { return desiredMaximum_; }
    bool refineMaximum(uint32_t now, int8_t delta) {
        if (step_ != Step::ChooseUpper || (delta != -1 && delta != 1)) return false;
        const int next = int(desiredMaximum_) + delta;
        if (next <= int(ramp_.minimum()) || next > int(ceiling_) || !fan_.dial(next)) return false;
        desiredMaximum_ = static_cast<uint16_t>(next);
        previewChanged_ = true;
        lastResponse_ = now;
        return true;
    }
    bool useRoughTop(uint32_t now) {
        if (step_ != Step::ChooseUpper || (previewChanged_ && now - lastResponse_ < ramp_.dwellMs())) return false;
        return prepareTrial(desiredMaximum_, now);
    }
    bool compareUpper(uint32_t now, bool usePortCeiling, uint16_t dwellMs) {
        const uint16_t reference = usePortCeiling ? ceiling_ : desiredMaximum_;
        const uint16_t tolerance = (reference - ramp_.minimum() + 31) / 32;
        if (step_ != Step::ChooseUpper || dwellMs < 2000 || dwellMs > 10000 ||
            !comparison_.begin(ramp_.minimum(), reference, ceiling_, dwellMs, now, tolerance)) return false;
        lastResponse_ = now;
        step_ = Step::Comparing;
        if (fan_.dial(comparison_.level())) return true;
        cancel(); return false;
    }
    bool answer(uint32_t now, UpperComparison::Answer observation, bool questionVisible) {
        if (step_ != Step::Comparing || !questionVisible || !comparison_.answer(observation, now)) return false;
        lastResponse_ = now;
        switch (comparison_.outcome()) {
        case UpperComparison::Outcome::Comparing:
            if (fan_.dial(comparison_.level())) return true;
            cancel(); return false;
        case UpperComparison::Outcome::Inconsistent: finish(Result::Inconsistent); return true;
        case UpperComparison::Outcome::NoContrast: finish(Result::NoRange); return true;
        default: return prepareTrial(comparison_.result(), now);
        }
    }

    bool startMinimumAfterStandstill(uint32_t now, uint16_t qualifiedKickTicks = 0) {
        if (step_ != Step::RestartTrial || !fan_.startTrialAfterStandstill(qualifiedKickTicks)) return false;
        lastResponse_ = now;
        return true;
    }
    bool sawStart(uint32_t now) {
        if (step_ != Step::RestartTrial || !fan_.confirmTestStart()) return false;
        lastResponse_ = now;
        return true;
    }
    bool repeatMinimum(uint32_t now) {
        if (step_ != Step::RestartTrial || !fan_.repeatTrial()) return false;
        lastResponse_ = now;
        return true;
    }
    bool sawSustainedRunning(uint32_t now) {
        if (step_ != Step::RestartTrial || !fan_.confirmStableRunning()) return false;
        lastResponse_ = now;
        result_ = Result::Saved; // Verified RAM profile. Durable publication belongs to the integrator.
        step_ = Step::Stopping;
        return true;
    }
    void cancel() { if (step_ != Step::Idle && step_ != Step::Stopping) finish(Result::Cancelled); }

private:
    static constexpr uint32_t responseTimeout = 60000UL;
    bool publishRamp(uint32_t now) {
        switch (ramp_.stage()) {
        case Ramp::Stage::Complete:
            // Leave the running fan at the observed minimum for an optional A/B.
            // The component's neutral terminal q is not a new speed observation.
            lastResponse_ = now;
            desiredMaximum_ = ramp_.roughMaximum();
            previewChanged_ = false;
            step_ = Step::ChooseUpper;
            return true;
        case Ramp::Stage::TimedOut: finish(Result::TimedOut); return false;
        case Ramp::Stage::NoRange: finish(Result::NoRange); return false;
        case Ramp::Stage::Cancelled: cancel(); return false;
        default:
            if (fan_.dial(ramp_.q())) return true;
            cancel(); return false;
        }
    }
    bool prepareTrial(uint16_t upper, uint32_t now) {
        // Replay the two actually observed endpoints into the one existing
        // calibration owner. It then stops the fan for a genuine cold start.
        if (!fan_.dial(upper) || !fan_.reachedUsefulMaximum() ||
            !fan_.dial(ramp_.minimum()) || !fan_.holdsAtMinimum()) { cancel(); return false; }
        lastResponse_ = now;
        step_ = Step::RestartTrial;
        return true;
    }
    void finish(Result outcome) {
        ramp_.abort();
        comparison_.cancel();
        fan_.cancel();
        result_ = outcome;
        step_ = Step::Stopping;
    }

    CalibratedFan fan_;
    Ramp ramp_;
    UpperComparison comparison_;
    GestureKey keys_;
    Step step_ = Step::Idle;
    Result result_ = Result::None;
    uint16_t ceiling_ = 0, desiredMaximum_ = 0;
    uint32_t lastPoll_ = 0, lastResponse_ = 0;
    bool okDown_ = false, previewChanged_ = false;
};

} // namespace partfan
#endif
