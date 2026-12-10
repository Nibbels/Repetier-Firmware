#pragma once

#include <stdint.h>

namespace HotendTemperatureLimit {
// Preserve the former stock LCD ceiling. This is a setpoint reserve,
// not a measured overshoot bound or a replacement for heater safeguards.
constexpr uint16_t MarginC = 5;

constexpr uint16_t maximumTargetC(uint16_t cutoffC) {
    return cutoffC > MarginC ? uint16_t(cutoffC - MarginC) : 0;
}
}
