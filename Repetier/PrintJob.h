#ifndef PRINT_JOB_H
#define PRINT_JOB_H

#include <stdint.h>

class PrintJob {
public:
    bool isPrinting() const { return !motionFault_ && phase_ == Phase::Printing; }

    bool isBusy() const {
        const Phase phase = phase_;
        return !motionFault_ && (phase == Phase::Printing || phase == Phase::FilamentService || phase == Phase::Braking || phase == Phase::Draining);
    }

    bool commandsBlocked() const {
        const Phase phase = phase_;
        return motionFault_ || phase == Phase::Braking || phase == Phase::Draining || phase == Phase::WaitingToOutput
            || phase == Phase::ThermalEmergency || phase == Phase::TransportEmergency;
    }

    // Common actuator/admission guard, not a thermal diagnostic predicate.
    bool emergencyLocked() const {
        const Phase phase=phase_;
        return motionFault_ || phase==Phase::ThermalEmergency || phase==Phase::TransportEmergency;
    }
    bool thermalEmergency() const { return phase_==Phase::ThermalEmergency; }
    bool transportEmergency() const { return phase_==Phase::TransportEmergency; }
    bool motionEmergencyPending() const { return motionFault_==1; }
    bool nonThermalEmergency() const {
        const Phase phase=phase_;
        return phase!=Phase::ThermalEmergency && (motionFault_ || phase==Phase::TransportEmergency);
    }
    bool beginMotionEmergency() {
        if(emergencyLocked())return false;
        // Timer1 must not overwrite the foreground-owned phase: a suspended
        // compare-and-store transition could erase that terminal publication.
        motionFault_=1;
        return true;
    }
    bool finishMotionEmergency() {
        if(!motionEmergencyPending())return false;
        // Keep the terminal latch set until reboot even after cleanup.
        motionFault_=2;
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
        if(motionEmergencyPending())motionFault_=2;
        phase_=Phase::ThermalEmergency;
        return first;
    }
    void admitPrintMotion() {
        if (isIdle())
            phase_ = Phase::Printing;
    }
    void finishPrintMotion() {
        if (phase_ == Phase::Printing)
            phase_ = Phase::Idle;
    }

    bool isIdle() const { return !motionFault_ && phase_ == Phase::Idle; }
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

    bool stopBraking() const { return !motionFault_ && phase_ == Phase::Braking; }

    // Called with interrupts masked. Close new command admission before
    // requesting the distance-domain brake; keep the reserved path alive.
    bool beginStop(uint32_t now) {
        if (motionFault_ || (phase_ != Phase::Printing && phase_ != Phase::FilamentService))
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
        , ThermalEmergency, TransportEmergency, Braking
    };

    volatile Phase phase_ = Phase::Idle;
    uint32_t phaseSince_ = 0;
    // Independent monotonic ISR publication: 0 normal, 1 cleanup pending,
    // 2 cleanup complete. Foreground phase stores can never clear it.
    volatile uint8_t motionFault_ = 0;
};

#endif // PRINT_JOB_H
