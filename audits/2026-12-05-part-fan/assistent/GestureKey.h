#ifndef RFX000_RESEARCH_FAN_GESTURE_KEY_H
#define RFX000_RESEARCH_FAN_GESTURE_KEY_H

#include <stdint.h>

namespace partfan {

enum class KeyLevel : uint8_t { None, Ok, Back, Other };
enum class KeyEvent : uint8_t { None, OkDown, OkUp, Back, Interrupted };

// Foreground consumer of the UI scanner's coherent (action, lastButtonStart)
// snapshot. Take nowMs after that snapshot. Feed levels even when no generic
// executeAction() was dispatched. Other includes the direction keys and all
// remaining scan actions. The scanner already selects a single action; the
// caller cannot reconstruct simultaneous keys or edges it never sampled.
class GestureKey {
public:
    // Use once on entry to a gesture. A held key which opened the dialogue
    // must return to a stable neutral level before a fresh OK gesture starts.
    void reset() {
        state_ = State::WaitNeutral;
        interrupted_ = backReported_ = false;
    }

    // True when a stable neutral level has armed the next fresh OK press.
    // During a held gesture and after a reported Back this is false.
    bool armed() const { return state_ == State::Ready; }

    // If OK was previously confirmed and the next sample is neutral, the
    // scanner's (level, timestamp) cannot distinguish a simple release from
    // an entirely unobserved OK -> Other -> neutral sequence. OkUp means
    // observed stable neutral following that hold, not a history of all edges.
    KeyEvent sample(KeyLevel level, uint32_t lastRawEdgeMs, uint32_t nowMs) {
        if (state_ == State::Holding) {
            // A different key has taken ownership or another OK edge appeared
            // without a confirmed release. Never turn either into OkUp.
            if (level == KeyLevel::Other || level == KeyLevel::Back ||
                (level == KeyLevel::Ok && lastRawEdgeMs != pressEdgeMs_))
                interrupted_ = true;
        }
        if (nowMs - lastRawEdgeMs <= debounceMs) return KeyEvent::None;

        if (level == KeyLevel::Back) {
            state_ = State::WaitNeutral;
            interrupted_ = false;
            if (backReported_) return KeyEvent::None;
            backReported_ = true;
            return KeyEvent::Back;
        }
        backReported_ = false;

        if (interrupted_) {
            state_ = level == KeyLevel::None ? State::Ready : State::WaitNeutral;
            interrupted_ = false;
            return KeyEvent::Interrupted;
        }
        if (level == KeyLevel::None) {
            const bool released = state_ == State::Holding;
            state_ = State::Ready;
            return released ? KeyEvent::OkUp : KeyEvent::None;
        }
        if (level == KeyLevel::Other) {
            state_ = State::WaitNeutral;
            return KeyEvent::None;
        }
        if (state_ == State::Ready) {
            state_ = State::Holding;
            pressEdgeMs_ = lastRawEdgeMs;
            return KeyEvent::OkDown;
        }
        return KeyEvent::None;
    }

private:
    enum class State : uint8_t { WaitNeutral, Ready, Holding };
    static constexpr uint8_t debounceMs = 10; // UI_KEY_BOUNCETIME at the audit ref
    State state_ = State::WaitNeutral;
    uint32_t pressEdgeMs_ = 0;
    bool interrupted_ = false;
    bool backReported_ = false;
};

} // namespace partfan

#endif
