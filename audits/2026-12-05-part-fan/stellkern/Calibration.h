#ifndef RFX000_RESEARCH_FAN_CALIBRATION_H
#define RFX000_RESEARCH_FAN_CALIBRATION_H

#include "PartFanDrive.h"

namespace partfan {

// Serialized, host-side reference. The panel calls observation methods only
// after the operator has actually seen the event, allowing time to settle.
// A real integration admits calibration only while the printer is idle.
class CalibratedFan {
public:
    enum class Stage : uint8_t {
        Idle, FindStart, FindMaximum, FindMinimum, WaitForRunning, WaitForRest,
        CheckStart, CheckHold, Stopping
    };

    bool install(const Profile& profile) {
        if (stage_ != Stage::Idle || !drive_.configure(profile)) return false;
        active_ = profile;
        installed_ = true;
        return true;
    }

    Stage stage() const { return stage_; }
    bool hasProfile() const { return installed_; }
    const Profile& active() const { return active_; }
    uint16_t level() const { return dial_; }

    // S=0 also cancels a calibration or a pending candidate start immediately.
    bool request(uint8_t speed) {
        if (stage_ == Stage::Stopping) service();
        if (stage_ == Stage::Idle) return (speed == 0 || installed_) && drive_.request(speed);
        if (speed) return false;
        cancel();
        return true;
    }

    bool begin() {
        if (stage_ == Stage::Stopping) service();
        return installed_ && beginSweep(active_);
    }

    // First setup needs only a qualified wiring window. This temporary linear
    // envelope admits raw panel requests; it never becomes the active profile.
    bool beginUncalibrated(uint16_t divisor, uint16_t ceiling) {
        if (stage_ == Stage::Stopping) service();
        if (installed_ || stage_ != Stage::Idle) return false;
        Profile sweep;
        return makeLinear(sweep, 1, ceiling, divisor, ceiling) && beginSweep(sweep);
    }

    // Panel encoder supplies a bounded drive index. Actual movement is observed
    // at the nozzle, with kick disabled throughout the raw sweep.
    bool dial(uint16_t level) {
        switch (stage_) {
        case Stage::FindStart:
            if (level < dial_) return false;
            break;
        case Stage::FindMaximum:
            // Some rotors start above the useful upper running level. Allow
            // backing down once the operator has observed rotation.
            if (!level) return false;
            break;
        case Stage::FindMinimum:
            if (level > dial_) return false;
            break;
        default: return false;
        }
        if (!drive_.calibrationRequest(level)) return false;
        dial_ = level;
        return true;
    }

    bool rotorStarted() {
        if (stage_ != Stage::FindStart || !dial_ || !emitted_) return false;
        start_ = dial_;
        stage_ = Stage::FindMaximum;
        return true;
    }

    bool reachedUsefulMaximum() {
        if (stage_ != Stage::FindMaximum || dial_ < 2) return false;
        maximum_ = dial_;
        stage_ = Stage::FindMinimum;
        return true;
    }

    // A fan can need a higher level to restart than its useful running maximum.
    bool retryMinimum() {
        const uint16_t restart = start_ > maximum_ ? start_ : maximum_;
        if (stage_ != Stage::FindMinimum || !drive_.calibrationRequest(restart)) return false;
        dial_ = restart;
        emitted_ = false;
        stage_ = Stage::WaitForRunning;
        return true;
    }

    bool confirmRunningAgain() {
        if (stage_ != Stage::WaitForRunning || !emitted_ || !drive_.calibrationRequest(maximum_)) return false;
        dial_ = maximum_;
        stage_ = Stage::FindMinimum;
        return true;
    }

    bool holdsAtMinimum() {
        if (stage_ != Stage::FindMinimum || !dial_ || dial_ >= maximum_) return false;
        minimum_ = dial_;
        return stopForTrial();
    }

    // Reset the physical output before each new attempt. The caller confirms
    // actual rotor standstill; a LOW tick alone cannot establish that fact.
    bool repeatTrial() {
        if (stage_ != Stage::CheckStart && stage_ != Stage::CheckHold) return false;
        return stopForTrial();
    }

    // 0 tries a natural start. A positive duration is supplied by the test
    // operator or a qualified wiring profile, never inferred from the nameplate.
    // Only the observed complete start + hold can admit it to the active profile.
    bool startTrialAfterStandstill(uint16_t kickTicks = 0) {
        if (stage_ != Stage::WaitForRest || !servicedOff_) return false;
        Profile candidate;
        const Profile& window = drive_.configuredProfile();
        if (!makeLinear(candidate, minimum_, maximum_, window.divisor, window.ceiling)) return false;
        if (kickTicks) {
            candidate.kickLevel = start_;
            candidate.kickTicks = kickTicks;
        }
        if (!drive_.configure(candidate) || !drive_.request(1)) return false;
        // This is a minimum digital observation window. The user must still
        // wait long enough for mechanical settling at the running minimum.
        remaining_ = kickTicks + 256u * candidate.divisor;
        emitted_ = false;
        stage_ = Stage::CheckStart;
        return true;
    }

    bool confirmTestStart() {
        if (stage_ != Stage::CheckStart || !emitted_) return false;
        stage_ = Stage::CheckHold;
        return true;
    }

    bool confirmStableRunning() {
        if (stage_ != Stage::CheckHold || remaining_ != 0) return false;
        active_ = drive_.configuredProfile();
        installed_ = true;
        cancel();
        return true;
    }

    void cancel() {
        drive_.request(0);
        if (stage_ != Stage::Idle) stage_ = Stage::Stopping;
    }

    // Called by the foreground after timer service; no fake or duplicate tick.
    // The last committed profile is restored after unsuccessful trials.
    bool service() {
        if (stage_ != Stage::Stopping || !drive_.idle()) return false;
        if (installed_ && !drive_.configure(active_)) return false;
        stage_ = Stage::Idle;
        return true;
    }

    bool tick() {
        const bool high = drive_.tick();
        if (stage_ == Stage::WaitForRest && !high) servicedOff_ = true;
        if (high && (stage_ == Stage::FindStart || stage_ == Stage::WaitForRunning ||
                     stage_ == Stage::CheckStart)) emitted_ = true;
        if (stage_ == Stage::CheckStart || stage_ == Stage::CheckHold) {
            if (remaining_) --remaining_;
        }
        return high;
    }

private:
    bool beginSweep(const Profile& profile) {
        if (stage_ != Stage::Idle || !drive_.configure(profile)) return false;
        dial_ = start_ = maximum_ = minimum_ = 0;
        emitted_ = false;
        stage_ = Stage::FindStart;
        return true;
    }

    bool stopForTrial() {
        drive_.request(0);
        servicedOff_ = false;
        stage_ = Stage::WaitForRest;
        return true;
    }

    Drive drive_;
    Profile active_ = {};
    uint16_t dial_ = 0, start_ = 0, maximum_ = 0, minimum_ = 0;
    uint16_t remaining_ = 0;
    bool installed_ = false, servicedOff_ = false, emitted_ = false;
    Stage stage_ = Stage::Idle;
};

} // namespace partfan

#endif
