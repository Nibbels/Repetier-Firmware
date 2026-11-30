#ifndef PRINT_JOB_H
#define PRINT_JOB_H

#include <stdint.h>

class PrintJob {
public:
    bool isPrinting() const { return !emergencyLocked() && phase_ == Phase::Printing; }

    bool isBusy() const {
        const Phase phase = phase_;
        return !emergencyLocked() && phase >= Phase::Printing && phase <= Phase::Draining;
    }

    bool commandsBlocked() const {
        return emergencyLocked() || phase_ >= Phase::Braking;
    }

    // Common actuator/admission guard, not a thermal diagnostic predicate.
    bool emergencyLocked() const { return terminal_ != Terminal::None; }
    bool thermalEmergency() const { return terminal_ == Terminal::Thermal; }
    bool transportEmergency() const { return terminal_ == Terminal::Transport; }
    bool motionEmergencyPending() const { return terminal_ == Terminal::MotionPending; }
    bool nonThermalEmergency() const {
        const Terminal terminal = terminal_;
        return terminal != Terminal::None && terminal != Terminal::Thermal;
    }
    bool beginMotionEmergency() {
        if(emergencyLocked())return false;
        // Timer1 must not overwrite the foreground-owned phase: a suspended
        // compare-and-store transition could erase that terminal publication.
        terminal_=Terminal::MotionPending;
        return true;
    }
    bool finishMotionEmergency() {
        if(!motionEmergencyPending())return false;
        // Keep the terminal latch set until reboot even after cleanup.
        terminal_=Terminal::MotionDisposed;
        return true;
    }
    // Caller holds interrupt lock, publish terminal admission before power revoke.
    bool beginTransportEmergency() {
        if(emergencyLocked())return false;
        terminal_=Terminal::Transport;
        return true;
    }
    // Caller holds the interrupt lock. Terminal for this boot, even if the
    // old job was idle or already waiting for its automatic output move.
    bool beginThermalEmergency() {
        // Promote a real subsequent thermal fault without repeating motion
        // cleanup. The thermal caller already revoked duty and latched evidence.
        const Terminal terminal=terminal_;
        const bool first=terminal==Terminal::None || terminal==Terminal::MotionPending;
        terminal_=Terminal::Thermal;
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

    bool isIdle() const { return !emergencyLocked() && phase_ == Phase::Idle; }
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

    bool stopBraking() const { return !emergencyLocked() && phase_ == Phase::Braking; }

    // Called with interrupts masked. Close new command admission before
    // requesting the distance-domain brake; keep the reserved path alive.
    bool beginStop(uint32_t now) {
        if (emergencyLocked() || (phase_ != Phase::Printing && phase_ != Phase::FilamentService))
            return false;
        phaseSince_ = now;
        phase_ = Phase::Braking;
        return true;
    }

    // Called with interrupts masked only after both motion owners and
    // the permitted physical E balance have settled.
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
    // These private phases are not persisted. Keep the busy and blocked
    // ranges contiguous, independently of terminal fault publication.
    enum class Phase : uint8_t { Idle, Printing, FilamentService, Braking, Draining, WaitingToOutput };
    enum class Terminal : uint8_t { None, MotionPending, MotionDisposed, Transport, Thermal };

    volatile Phase phase_ = Phase::Idle;
    uint32_t phaseSince_ = 0;
    // One monotonic fault owner for all terminal causes. Only the
    // locked terminal admission/cleanup methods write this byte, never
    // ordinary foreground phase transitions. Thermal promotion is final.
    volatile Terminal terminal_ = Terminal::None;
};

#endif // PRINT_JOB_H
