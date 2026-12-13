#pragma once

#include <stdint.h>

class PrintJob {
public:
    bool isPrinting() const {
        const Phase phase = phase_;
        return !emergencyLocked() && (phase == Phase::Printing || phase == Phase::FinishingPrint);
    }

    bool isBusy() const {
        const Phase phase = phase_;
        return !emergencyLocked() && phase >= Phase::Printing && phase <= Phase::CancellingStoppedOutput;
    }

    bool commandsBlocked() const {
        return emergencyLocked() || phase_ >= Phase::Braking;
    }

    // Post-Stop presentation owns motion, but the old host stream must
    // remain in drain mode until that physical owner has left.
    bool hostCommandsBlocked() const {
        return commandsBlocked() || phase_ == Phase::PresentingStopped;
    }

    // Non-tail completion and Stop own machine-changing panel actions and
    // new heater targets. FinishingPrint still permits its pressure pause
    // and temperature restoration. Transport and motion have separate gates.
    bool externalChangesBlocked() const {
        return emergencyLocked() || phase_ >= Phase::FinishingIdle;
    }

    // Every fault fences ordinary actuation. Only the terminal subset
    // owns the restricted host, display and reset protocol.
    bool machineFaulted() const { return terminal_ != Terminal::None; }
    bool emergencyLocked() const { return terminalProtocol(terminal_); }
    bool settingsFault() const { return terminal_ == Terminal::Settings; }
    bool retreatReady() const { return terminal_ == Terminal::MechanicalReady; }
    bool retreatActive() const { return terminal_ == Terminal::MechanicalActive; }
    bool mechanicalDone() const { return terminal_ == Terminal::MechanicalDone; }
    bool mayDisableMotors() const {
        const Terminal t=terminal_;
        return t==Terminal::None || t==Terminal::MechanicalDone;
    }

    // All transitions run under the caller's saved interrupt lock.
    bool beginMechanicalStop() {
        if (machineFaulted()) return false;
        terminal_=Terminal::MechanicalReady;
        return true;
    }
    bool beginRetreat() {
        if (!retreatReady()) return false;
        terminal_=Terminal::MechanicalActive;
        return true;
    }
    void endRetreat() {
        const Terminal t=terminal_;
        if (t==Terminal::MechanicalReady || t==Terminal::MechanicalActive)
            terminal_=Terminal::MechanicalDone;
    }
    bool beginSettingsFault() {
        if (emergencyLocked() || settingsFault()) return false;
        terminal_=Terminal::Settings;
        return true;
    }
    bool thermalEmergency() const { return terminal_ == Terminal::Thermal; }
    bool transportEmergency() const { return terminal_ == Terminal::Transport; }
    bool diagnosticStorageEmergency() const { return terminal_ == Terminal::DiagnosticStorage; }
    bool heatWaitEmergency() const { return terminal_ == Terminal::HeatWait; }
    bool motionEmergencyPending() const { return terminal_ == Terminal::MotionPending; }
    bool nonThermalEmergency() const {
        const Terminal terminal = terminal_;
        return terminalProtocol(terminal) && terminal != Terminal::Thermal;
    }
    bool beginMotionEmergency() {
        if(emergencyLocked())return false;
        // A late motion report can claim the terminal protocol, but a
        // settings cut already retired all motion under the same lock.
        if (settingsFault()) {
            terminal_=Terminal::MotionDisposed;
            return false;
        }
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
    bool beginTransportEmergency() { return beginForegroundEmergency(Terminal::Transport); }
    bool beginDiagnosticStorageEmergency() { return beginForegroundEmergency(Terminal::DiagnosticStorage); }
    bool beginHeatWaitEmergency() { return beginForegroundEmergency(Terminal::HeatWait); }
    // Caller holds the interrupt lock. Terminal for this boot, even if the
    // old job was idle or already waiting for its automatic output move.
    bool beginThermalEmergency() {
        // Promote a real subsequent thermal fault without repeating motion
        // cleanup. The thermal caller already revoked duty and latched evidence.
        const Terminal terminal=terminal_;
        const bool first=terminal==Terminal::MotionPending ||
            (!terminalProtocol(terminal) && terminal!=Terminal::Settings);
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
    bool stopBraking() const {
        const Phase phase = phase_;
        return !emergencyLocked() && (phase == Phase::Braking || phase == Phase::BrakingOutput);
    }

    // One foreground owner from tail admission through physical presentation.
    // The terminal byte remains independent; ordinary stores cannot clear it.
    bool beginCompletion() {
        if (emergencyLocked()) return false;
        if (phase_ == Phase::Printing) phase_ = Phase::FinishingPrint;
        else if (phase_ == Phase::Idle) phase_ = Phase::FinishingIdle;
        else return false;
        return true;
    }
    bool finishing() const {
        const Phase phase = phase_;
        return !emergencyLocked() && (phase == Phase::FinishingPrint || phase == Phase::FinishingIdle);
    }
    // Panel only: reserve an idle completion, then return to the outer loop.
    bool requestPresentation();
    bool outputRequested() const { return !emergencyLocked() && phase_ == Phase::OutputRequested; }
    bool beginPresentation() {
        if (!finishing()) return false;
        phase_ = Phase::Presenting;
        return true;
    }
    bool presenting() const {
        const Phase phase = phase_;
        return !emergencyLocked() && (phase == Phase::Presenting || phase == Phase::PresentingStopped);
    }
    bool completionActive() const {
        const Phase phase = phase_;
        return !emergencyLocked() &&
            ((phase >= Phase::FinishingPrint && phase <= Phase::PresentingStopped) ||
             phase == Phase::CancellingStoppedOutput);
    }
    // Called only by the owning foreground frame after its moves settle.
    // A Stop/terminal transition supersedes that frame's ordinary release.
    void leaveCompletion() {
        if (emergencyLocked()) return;
        if (phase_ == Phase::FinishingPrint) phase_ = Phase::Printing;
        else if (phase_ == Phase::FinishingIdle || presenting() ||
                 phase_ == Phase::CancellingStoppedOutput) phase_ = Phase::Idle;
    }

    void finishAndPresent();

    // Called with interrupts masked. Close new command admission before
    // requesting the distance-domain brake; keep the reserved path alive.
    bool beginStop() {
        if (emergencyLocked()) return false;
        switch (phase_) {
        case Phase::Printing:
        case Phase::FinishingPrint:
            phase_ = Phase::Braking; // stopped tail can still be presented once
            return true;
        case Phase::FinishingIdle:
        case Phase::OutputRequested:
        case Phase::Presenting:
            phase_ = Phase::BrakingOutput; // cancel output without starting another presentation
            return true;
        case Phase::PresentingStopped:
            // Already notified the host and drained its old FIFO. Cancel
            // the owned physical move without another Stop report or park.
            phase_ = Phase::CancellingStoppedOutput;
            return true;
        default:
            return false;
        }
    }

    // Called with interrupts masked only after both motion owners and
    // the permitted physical E balance have settled. The drain clock starts
    // here, not at the (potentially much earlier) braking admission.
    bool finishStop(uint32_t now) {
        if (!stopBraking()) return false;
        phaseSince_ = now;
        phase_ = phase_ == Phase::Braking ? Phase::Draining : Phase::DrainingOutput;
        return true;
    }

    void service(uint32_t now);
    // Outer Commands::commandLoop only. Stop waits for old FIFO retirement;
    // an idle panel request precedes newly arriving host commands.
    void servicePendingOutput(uint32_t now);

private:
    // Signed thresholds preserve the existing modular elapsed-time comparison.
    static constexpr int32_t drainDelayMs = 2000;
    static constexpr int32_t outputDelayMs = 1000;

    // These private phases are not persisted. Keep the busy and blocked
    // ranges contiguous, independently of terminal fault publication.
    enum class Phase : uint8_t {
        Idle, Printing, FinishingPrint, FinishingIdle, OutputRequested,
        Presenting, PresentingStopped,
        Braking, BrakingOutput, Draining, DrainingOutput, CancellingStoppedOutput,
        WaitingToOutput, WaitingToIdle
    };
    // Preserve the established AVR observer values of the first seven
    // entries. Local restart remains possible in the final four states.
    enum class Terminal : uint8_t {
        None, MotionPending, MotionDisposed, Transport, Thermal, DiagnosticStorage, HeatWait,
        Settings, MechanicalReady, MechanicalActive, MechanicalDone
    };
    static bool terminalProtocol(Terminal t) {
        return t!=Terminal::None && t<=Terminal::HeatWait;
    }
    bool beginForegroundEmergency(Terminal reason) {
        if(emergencyLocked())return false;
        terminal_=reason;
        return true;
    }

    void runCompletion(bool selectionBoundary);
    void presentObject(bool showerrors);

    volatile Phase phase_ = Phase::Idle;
    uint32_t phaseSince_ = 0;
    // One monotonic fault owner for all terminal causes. Only the
    // locked terminal admission/cleanup methods write this byte, never
    // ordinary foreground phase transitions. Thermal promotion is final.
    volatile Terminal terminal_ = Terminal::None;
};

