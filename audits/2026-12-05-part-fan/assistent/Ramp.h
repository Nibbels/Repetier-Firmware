#ifndef RFX000_FAN_WIZARD_RAMP_H
#define RFX000_FAN_WIZARD_RAMP_H

#include <stdint.h>

namespace partfan {

// Foreground panel logic. q() is a raw request for the single existing drive.
// nowMs is a monotonic wrapping millisecond clock; okDown is debounced.
class Ramp {
public:
    enum class Stage : uint8_t {
        Idle, ReleaseStart, FindStart, FindTop, RoughTop, Descend,
        CheckMinimum, RecoverRotor, Complete, Cancelled, TimedOut, NoRange
    };
    static constexpr uint16_t coarseStep = 4;
    static constexpr uint32_t responseMs = 30000UL;

    bool begin(uint32_t nowMs, uint8_t divisor, uint16_t ceiling, bool okDown = true) {
        if (active() || divisor < 1 || divisor > 7 || ceiling < 2 || ceiling > 256) return false;
        ceiling_ = ceiling;
        level_ = start_ = rough_ = top_ = minimum_ = failed_ = 0;
        // Three complete *nominal* PWM frames, at least 0.6 s for a panel user.
        const uint32_t threeFramesMs = (3UL * 65536UL * divisor + 999UL) / 1000UL;
        dwell_ = threeFramesMs > 600UL ? threeFramesMs : 600UL;
        previousDown_ = okDown;
        enter(okDown ? Stage::ReleaseStart : Stage::FindStart, nowMs);
        return true;
    }

    Stage stage() const { return stage_; }
    uint16_t q() const { return level_; }
    uint16_t startLevel() const { return start_; }
    uint16_t roughMaximum() const { return rough_; }
    uint16_t minimum() const { return minimum_; }
    uint32_t dwellMs() const { return dwell_; }

    bool active() const {
        return stage_ != Stage::Idle && stage_ != Stage::Complete && stage_ != Stage::Cancelled &&
               stage_ != Stage::TimedOut && stage_ != Stage::NoRange;
    }

    void abort() { if (active()) finish(Stage::Cancelled); }

    void update(uint32_t nowMs, bool okDown) {
        const bool pressed = okDown && !previousDown_;
        const bool released = !okDown && previousDown_;
        previousDown_ = okDown;
        if (!checkTime(nowMs)) return;
        switch (stage_) {
        case Stage::ReleaseStart:
            if (released) enter(Stage::FindStart, nowMs);
            break;
        case Stage::FindStart:
            if (pressed && level_) {
                start_ = level_;
                enter(Stage::FindTop, nowMs);
            } else if (due(nowMs)) rise(nowMs);
            break;
        case Stage::FindTop:
            if (released) {
                rough_ = level_;
                enter(Stage::RoughTop, nowMs);
            } else if (due(nowMs)) rise(nowMs);
            break;
        case Stage::Descend:
            if (pressed && level_ < top_) enter(Stage::CheckMinimum, nowMs);
            else if (due(nowMs)) {
                level_ = level_ > coarseStep ? level_ - coarseStep : 1;
                lastStep_ = nowMs;
                if (level_ == 1) enter(Stage::CheckMinimum, nowMs);
            }
            break;
        case Stage::CheckMinimum:
            if (pressed && due(nowMs)) {
                minimum_ = level_;
                finish(Stage::Complete);
            }
            break;
        case Stage::RecoverRotor:
            if (pressed) confirmRunning(nowMs);
            break;
        default: break;
        }
    }

    // Called after the rough top has been observed. It may also be supplied by
    // a separately confirmed upper adjustment within the same port envelope.
    bool beginMinimum(uint32_t nowMs, uint16_t top) {
        if (!checkTime(nowMs) || stage_ != Stage::RoughTop || top < 2 || top > ceiling_) return false;
        top_ = level_ = top;
        enter(Stage::Descend, nowMs);
        return true;
    }

    // One raw index per deliberate encoder step, with a new settling window.
    bool trimMinimum(uint32_t nowMs, int8_t increment) {
        if (!checkTime(nowMs) || stage_ != Stage::CheckMinimum ||
            (increment != 1 && increment != -1)) return false;
        const int next = int(level_) + increment;
        if (next < 1 || next >= int(top_)) return false;
        level_ = static_cast<uint16_t>(next);
        enter(Stage::CheckMinimum, nowMs);
        return true;
    }

    // Explicit user observation. Only a visibly rotating fan can yield a
    // holding point. Jump to the known restart level and require observation.
    bool reportStall(uint32_t nowMs) {
        if (!checkTime(nowMs) || (stage_ != Stage::Descend && stage_ != Stage::CheckMinimum)) return false;
        failed_ = level_;
        if (failed_ + 1 >= top_) {
            finish(Stage::NoRange);
        } else {
            level_ = start_ > top_ ? start_ : top_;
            enter(Stage::RecoverRotor, nowMs);
        }
        return true;
    }

    bool confirmRunning(uint32_t nowMs) {
        if (!checkTime(nowMs) || stage_ != Stage::RecoverRotor || !due(nowMs)) return false;
        const uint16_t retry = failed_ + 2 * coarseStep;
        level_ = retry < top_ ? retry : top_ - 1;
        enter(Stage::CheckMinimum, nowMs);
        return true;
    }

private:
    bool due(uint32_t nowMs) const { return nowMs - lastStep_ >= dwell_; }
    void finish(Stage end) { level_ = 0; stage_ = end; }
    void enter(Stage next, uint32_t nowMs) {
        stage_ = next;
        entered_ = lastStep_ = lastService_ = nowMs;
    }
    bool checkTime(uint32_t nowMs) {
        if (!active()) return false;
        // Limit operator-response time at the rail and in stationary stages.
        // A stage-wide bound also applies if a very slow service keeps stepping.
        const bool moving = stage_ == Stage::FindStart || stage_ == Stage::FindTop || stage_ == Stage::Descend;
        const uint32_t sweep = moving ? dwell_ * ((ceiling_ + coarseStep - 1) / coarseStep) : 0;
        if (nowMs - lastService_ >= responseMs || nowMs - lastStep_ >= responseMs ||
            nowMs - entered_ >= responseMs + sweep) {
            finish(Stage::TimedOut);
            return false;
        }
        lastService_ = nowMs;
        return true;
    }
    void rise(uint32_t nowMs) {
        if (level_ >= ceiling_) return;
        const uint16_t next = level_ + coarseStep;
        level_ = next < ceiling_ ? next : ceiling_;
        lastStep_ = nowMs;
    }
    Stage stage_ = Stage::Idle;
    uint16_t level_ = 0, ceiling_ = 0, start_ = 0, rough_ = 0, top_ = 0, minimum_ = 0, failed_ = 0;
    uint32_t dwell_ = 0, lastStep_ = 0, lastService_ = 0, entered_ = 0;
    bool previousDown_ = false;
};

} // namespace partfan
#endif
