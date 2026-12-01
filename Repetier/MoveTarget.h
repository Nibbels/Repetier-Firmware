#ifndef MOVE_TARGET_H
#define MOVE_TARGET_H

#include <stdint.h>

// queueFloatCoordinates leaves an axis or feedrate unchanged at this sentinel.
constexpr float IGNORE_COORDINATE = 99999.0f;

// Retained machine coordinates in millimetres and the G-code work offset.
class MoveTarget {
public:
    float machineMM(uint8_t axis) const { return machineMM_[axis]; }
    float remainderMM(uint8_t axis) const { return remainderMM_[axis]; }
    float workOffsetMM(uint8_t axis) const { return workOffsetMM_[axis]; }

    void setMachineMM(uint8_t axis, float mm, float remainder = 0.0f) {
        machineMM_[axis] = mm;
        remainderMM_[axis] = remainder;
    }

    struct Coordinate { float mm, remainder; };

    // Preview the exact historical binary32 TwoSum, without changing
    // either half of the retained coordinate. Foreground may validate
    // every supplied axis before publishing any of them.
    Coordinate previewRelative(uint8_t axis, float distance) const {
        const float previous = machineMM_[axis];
        if (distance == 0.0f)
            return {previous, remainderMM_[axis]};
        const float sum = previous + distance;
        const float added = sum - previous;
        const float error = (previous - (sum - added)) + (distance - added);
        const float remainder = remainderMM_[axis] + error;
        const float target = sum + remainder;
        return {target, remainder - (target - sum)};
    }

    Coordinate previewGCodeMM(uint8_t axis, float mm, bool relative) const {
        return relative ? previewRelative(axis, mm)
                        : Coordinate{mm - workOffsetMM_[axis], 0.0f};
    }

    void addMM(uint8_t axis, float distance) {
        if (distance == 0.0f) return;
        const auto target = previewRelative(axis, distance);
        setMachineMM(axis, target.mm, target.remainder);
    }

    void setFromGCodeMM(uint8_t axis, float mm, bool relative) {
        if (relative && mm == 0.0f) return;
        const auto target = previewGCodeMM(axis, mm, relative);
        setMachineMM(axis, target.mm, target.remainder);
    }

    void setWorkOffsetMM(uint8_t axis, float offset) { workOffsetMM_[axis] = offset; }

private:
    volatile float machineMM_[4] = {};
    float remainderMM_[4] = {};
    float workOffsetMM_[3] = {};
};

#endif
