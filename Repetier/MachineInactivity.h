#pragma once

#include <stdint.h>

class MachineInactivity {
public:
    static constexpr int32_t maximumStepperTimeoutSeconds = 3600;
    static constexpr uint32_t maximumStepperTimeoutMs = uint32_t(maximumStepperTimeoutSeconds) * 1000UL;

    static constexpr uint32_t boundedStepperTimeout(uint32_t duration) {
        return duration <= maximumStepperTimeoutMs ? duration : maximumStepperTimeoutMs;
    }
    constexpr MachineInactivity(uint32_t stepperTimeout, uint32_t shutdownTimeout)
        : stepperTimeout_(boundedStepperTimeout(stepperTimeout)), shutdownTimeout_(shutdownTimeout) {}

    void recordActivity(uint32_t now) { lastActivity_ = now; }

    uint32_t stepperTimeout() const { return stepperTimeout_; }
    uint32_t shutdownTimeout() const { return shutdownTimeout_; }
    // Loading an older valid EEPROM record must not reset other system settings.
    void setStepperTimeout(uint32_t duration) { stepperTimeout_ = boundedStepperTimeout(duration); }
    // Host seconds are signed and must be checked before multiplication.
    bool setStepperTimeoutSeconds(int32_t seconds) {
        if (seconds < 0 || seconds > maximumStepperTimeoutSeconds) return false;
        stepperTimeout_ = uint32_t(seconds) * 1000UL;
        return true;
    }
    void setShutdownTimeout(uint32_t duration) { shutdownTimeout_ = duration; }

    bool stepperTimeoutExpired(uint32_t now) const {
        return stepperTimeout_ != 0 && now - lastActivity_ > stepperTimeout_;
    }
    bool shutdownTimeoutExpired(uint32_t now) const {
        return shutdownTimeout_ != 0 && now - lastActivity_ > shutdownTimeout_;
    }

private:
    uint32_t stepperTimeout_;
    uint32_t shutdownTimeout_;
    uint32_t lastActivity_ = 0;
};

