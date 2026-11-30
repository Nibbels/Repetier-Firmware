#ifndef PRINT_JOB_H
#define PRINT_JOB_H

#include <stdint.h>

class PrintJob {
public:
    bool isPrinting() const { return phase_ == Phase::Printing; }

    bool isBusy() const {
        const Phase phase = phase_;
        return phase == Phase::Printing || phase == Phase::FilamentService || phase == Phase::Braking || phase == Phase::Draining;
    }

    bool commandsBlocked() const {
        const Phase phase = phase_;
        return phase == Phase::Braking || phase == Phase::Draining || phase == Phase::WaitingToOutput
            || phase == Phase::ThermalEmergency || phase == Phase::TransportEmergency
            || phase == Phase::MotionEmergencyPending || phase == Phase::MotionEmergency
            ;
    }

    // Common actuator/admission guard, not a thermal diagnostic predicate.
    bool emergencyLocked() const {
        const Phase phase=phase_;
        return phase==Phase::ThermalEmergency || phase==Phase::TransportEmergency
            || phase==Phase::MotionEmergencyPending || phase==Phase::MotionEmergency;
    }
    bool thermalEmergency() const { return phase_==Phase::ThermalEmergency; }
    bool transportEmergency() const { return phase_==Phase::TransportEmergency; }
    bool motionEmergencyPending() const { return phase_==Phase::MotionEmergencyPending; }
    bool nonThermalEmergency() const {
        const Phase phase=phase_;
        return phase==Phase::TransportEmergency || phase==Phase::MotionEmergencyPending || phase==Phase::MotionEmergency;
    }
    bool beginMotionEmergency() {
        if(emergencyLocked())return false;
        phase_=Phase::MotionEmergencyPending;
        return true;
    }
    bool finishMotionEmergency() {
        if(!motionEmergencyPending())return false;
        phase_=Phase::MotionEmergency;
        return true;
    }
    // Caller holds interrupt lock, publish terminal admission before power revoke.
    bool beginTransportEmergency() {
        if(emergencyLocked())return false;
        phase_=Phase::TransportEmergency;
        return true;
    }
    // Caller holds the interrupt lock. Terminal for this boot, even if the
    // old job was idle or already waiting for its automatic output move.
    bool beginThermalEmergency() {
        // Promote a real subsequent thermal fault without repeating motion
        // cleanup. The thermal caller already revoked duty and latched evidence.
        if(thermalEmergency())return false;
        const bool first=!emergencyLocked() || motionEmergencyPending();
        phase_=Phase::ThermalEmergency;
        return first;
    }
    void admitPrintMotion() {
        if (phase_ == Phase::Idle)
            phase_ = Phase::Printing;
    }
    void finishPrintMotion() {
        if (phase_ == Phase::Printing)
            phase_ = Phase::Idle;
    }

    bool isIdle() const { return phase_ == Phase::Idle; }
    bool beginFilamentService() {
        if (!isIdle())
            return false;
        phase_ = Phase::FilamentService;
        return true;
    }
    void finishFilamentService() {
        if (phase_ == Phase::FilamentService)
            phase_ = Phase::Idle;
    }

    bool stopBraking() const { return phase_ == Phase::Braking; }

    // Called with interrupts masked. Close new command admission before
    // requesting the distance-domain brake; keep the reserved path alive.
    bool beginStop(uint32_t now) {
        if (phase_ != Phase::Printing && phase_ != Phase::FilamentService)
            return false;
        phaseSince_ = now;
        phase_ = Phase::Braking;
        return true;
    }

    // Called with interrupts masked only after the queued owner stopped.
    bool finishStop(uint32_t now) {
        if (!stopBraking()) return false;
        phaseSince_ = now;
        phase_ = Phase::Draining;
        return true;
    }

    void service(uint32_t now);
    // Outer Commands::commandLoop only, after old queued commands retire.
    void servicePendingOutput(uint32_t now);

private:
    enum class Phase : uint8_t { Idle, Printing, FilamentService, Draining, WaitingToOutput
        , ThermalEmergency, TransportEmergency, Braking, MotionEmergencyPending, MotionEmergency
    };

    volatile Phase phase_ = Phase::Idle;
    uint32_t phaseSince_ = 0;
};

#endif // PRINT_JOB_H
