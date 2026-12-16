#pragma once

#include <stdint.h>

// The fast key owner records complete presses. Foreground may consume one pending
// click after motion settles; a hold is eligible only while the same key is down.
class PanelJogKeys {
public:
    enum class State : uint8_t { Off, Leaving, WaitNeutral, Ready, Press, Hold };
    static constexpr uint16_t HoldMs = 250;

    bool active() const { return state_ >= State::WaitNeutral; }
    bool leaving() const { return state_ == State::Leaving; }
    bool braking() const { return brake_; }
    void acknowledgeBrake() { brake_ = false; }
    bool holding(int raw) const { return state_ == State::Hold && raw; }
    void enter(int raw) { disarm(raw); }
    void leave(int raw) {
        clear();
        state_ = raw ? State::Leaving : State::Off;
    }
    void disarm(int raw) {
        clear();
        state_ = raw ? State::WaitNeutral : State::Ready;
    }

    void edge(int previous, int next, uint32_t now, const volatile uint32_t& started, uint8_t debounceMs) {
        const State state = state_;
        if (state == State::Leaving) {
            if (!next) state_ = State::Off;
        } else if (state >= State::WaitNeutral) {
            if (state == State::Hold) brake_ = true;
            if (!next) {
                // Only a possible tap needs the old timestamp. In particular,
                // releasing a held key must request the brake without this work.
                if (state == State::Press && !tap_) {
                    const uint32_t elapsed = now - started;
                    if (elapsed > debounceMs && elapsed < HoldMs) tap_ = previous;
                }
                state_ = State::Ready;
            } else if (!previous && state == State::Ready) {
                state_ = State::Press;
            } else {
                // A chord or direct key change cannot become a fresh tap or hold.
                tap_ = 0;
                state_ = State::WaitNeutral;
            }
        }
    }

    // Only called when the motor owner can accept the next move. A late poll
    // after release never turns an unserviced long press into an unheld move.
    int take(int raw, uint32_t elapsed, bool& held) {
        if (state_ == State::Press && raw && elapsed >= HoldMs) {
            state_ = State::Hold;
            tap_ = 0;
            held = true;
            return raw;
        }
        const int tap = tap_;
        tap_ = 0;
        held = false;
        return tap;
    }
private:
    void clear() { tap_ = 0; brake_ = false; }
    volatile State state_ = State::Off;
    volatile bool brake_ = false;
    volatile int tap_ = 0;
};

