#pragma once
#include <stdint.h>

// Per-channel driver wake state used by StepExecutor::ensureMotorsReady,
// including the STEP and Z-compensation paths. Callers serialize wake state
// and SLEEPn GPIO transitions under the same short interrupt protection.
// awake_ records asserted SLEEPn; ready_ records settled electrical wake
// eligibility, not homing or permission to move. The global Printer
// all-steppers-disabled flag is a separate logical shutdown state (including
// board-fan/UI effects); queue admission can clear it before driver wake.
class MotorWake {
public:
    using Mask = uint8_t;
    static constexpr Mask physical = 0x1f; // X,Y,Z,E0,E1; caller filters fitted.
    // Firmware AVR millis (AvrClock.cpp) uses 1024us Timer0 overflows with occasional +2ms
    // increments (fractional correction). 26 reported ms can be only
    // 24*1024us if wake falls just before the first overflow. 27 reported
    // ms requires at least 26 overflows, hence >=25*1024us nominal elapsed.
    // Keep historical physical wait, tolerate late service, no spin.
    static constexpr uint32_t settleTicks = 27;
    Mask newChannels(Mask requested) const {
        return requested & physical & ~awake_;
    }
    // Call AFTER all newly selected SLEEPn signals have actually risen.
    // Repeated enable of already awake channels does not reset the deadline.
    void afterAsserted(Mask asserted, uint32_t now) {
        const Mask newly = newChannels(asserted);
        if (!newly) return;
        awake_ |= newly;
        // A shared pending-batch deadline conservatively delays earlier pending
        // channels if another joins. Already ready axes are never delayed.
        assertedAt_ = now;
    }
    void service(uint32_t now) {
        if (awake_ != ready_ && uint32_t(now - assertedAt_) >= settleTicks)
            ready_ = awake_;
    }
    // Revoke wake eligibility BEFORE lowering SLEEPn. A terminal fault
    // need not disable every driver; wake state is not a fault latch.
    void beforeDisable(Mask channels) {
        ready_ &= ~channels;
        awake_ &= ~channels;
    }
    // Read under the caller's disable/revocation protocol. Motion admission
    // and terminal guards remain the responsibility of the pulse owner.
    bool readyFor(Mask requested) const {
        return (requested & ready_) == requested;
    }
    Mask readyMask() const { return ready_; }
    // Single-byte observation from the foreground temperature service.
    Mask awakeMask() const volatile { return awake_; }
    // Clear the cached wake state only; this does not operate the GPIOs.
    void reset() { ready_ = awake_ = 0; assertedAt_ = 0; }
private:
    uint32_t assertedAt_ = 0;
    uint8_t awake_ = 0;
    volatile uint8_t ready_ = 0;
};
extern MotorWake motorWake;
#ifdef __AVR__
static_assert(sizeof(MotorWake)==6,"AVR MotorWake state layout");
#endif
