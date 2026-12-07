#pragma once
#include <stdint.h>

// Proposed CU-053 owner; not compiled into the firmware before scope release.
class MachineInactivity {
public:
    static constexpr uint8_t maximumQuanta = 72;
    static constexpr uint8_t defaultQuanta = 6;
    static constexpr uint16_t quantumSeconds = 300;
    static constexpr int32_t maximumStepperTimeoutSeconds = int32_t(maximumQuanta) * quantumSeconds;
    static constexpr bool validQuanta(uint32_t q) { return q <= maximumQuanta; }
    static constexpr uint16_t secondsFor(uint8_t q) { return uint16_t(q) * quantumSeconds; }
    static uint8_t nextQuanta(uint8_t q, int8_t increment) {
        const int16_t next = int16_t(q) + int16_t(increment);
        return next <= 0 ? 0 : next >= maximumQuanta ? maximumQuanta : uint8_t(next);
    }

    void recordActivity(uint32_t now) { lastActivity_ = now; }
    uint8_t motorPreference() const { return motorQuanta_; }
    uint8_t heatPreference() const { return heatQuanta_; }
    uint16_t effectiveMotorSeconds() const { return motorSeconds_; }

    // Only explicit boot/settings restore applies both saved preferences.
    bool restorePreferences(uint32_t motor, uint32_t heat) {
        if (!validQuanta(motor) || !validQuanta(heat)) return false;
        motorQuanta_ = uint8_t(motor);
        heatQuanta_ = uint8_t(heat);
        motorSeconds_ = secondsFor(motorQuanta_);
        return true;
    }
    // Only after verified menu persistence; unchanged edits are no-ops.
    bool setMotorPreference(uint32_t q) {
        if (!validQuanta(q)) return false;
        if (q != motorQuanta_) {
            motorQuanta_ = uint8_t(q);
            motorSeconds_ = secondsFor(motorQuanta_);
        }
        return true;
    }
    bool setHeatPreference(uint32_t q) {
        if (!validQuanta(q)) return false;
        heatQuanta_ = uint8_t(q);
        return true;
    }
    // M84 S changes only the effective seconds, not the preference or clock.
    bool setStepperTimeoutSeconds(int32_t seconds) {
        if (seconds < 0 || seconds > maximumStepperTimeoutSeconds) return false;
        motorSeconds_ = uint16_t(seconds);
        return true;
    }
    bool stepperTimeoutExpired(uint32_t now) const {
        return motorSeconds_ != 0 && uint32_t(now - lastActivity_) > uint32_t(motorSeconds_) * 1000UL;
    }
    bool heatTimeoutExpired(uint32_t now) const {
        return heatQuanta_ != 0 && uint32_t(now - lastActivity_) > uint32_t(heatQuanta_) * 300000UL;
    }

private:
    uint32_t lastActivity_ = 0;
    uint16_t motorSeconds_ = secondsFor(defaultQuanta);
    uint8_t motorQuanta_ = defaultQuanta;
    uint8_t heatQuanta_ = defaultQuanta;
};
