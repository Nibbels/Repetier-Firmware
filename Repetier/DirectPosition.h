#ifndef DIRECT_POSITION_H
#define DIRECT_POSITION_H

#include <stdint.h>

// Direct motion has its own origin. A clipped move leaves the target at the
// displacement actually reached. Multi-byte accesses use the caller's timer lock.
class DirectPosition {
public:
    int32_t steps() const { return steps_; }
    int32_t target() const { return target_; }
    int32_t remaining() const { return target_ - steps_; }

    // The slot stores a signed magnitude and the endpoint in int32_t.
    // Check both before publishing any of a multi-axis request. The
    // foreground may use canRequest while the direct owner is idle.
    static bool requestFits(int32_t origin, int32_t distance) {
        if (distance == INT32_MIN) return false;
        return distance >= 0 ? origin <= INT32_MAX-distance
                             : origin >= INT32_MIN-distance;
    }
    bool canRequest(int32_t distance) const { return requestFits(steps_,distance); }
    void request(int32_t distance) { target_ = steps_ + distance; }
    void advance(int8_t direction) { steps_ += direction; }
    void stop() { target_ = steps_; }
    void restoreSettled(int32_t position) { target_ = steps_ = position; }
    void reset() { restoreSettled(0); }

private:
    volatile int32_t steps_ = 0;
    volatile int32_t target_ = 0;
};

#endif // DIRECT_POSITION_H
