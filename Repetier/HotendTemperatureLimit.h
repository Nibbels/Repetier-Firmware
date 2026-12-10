#pragma once

#include <stdint.h>

namespace HotendTemperatureLimit {
// Preserve the former stock LCD ceiling. This is a setpoint reserve,
// not a measured overshoot bound or a replacement for heater safeguards.
constexpr uint16_t MarginC = 5;

constexpr uint16_t maximumTargetC(uint16_t cutoffC) {
    return cutoffC > MarginC ? uint16_t(cutoffC - MarginC) : 0;
}

constexpr uint16_t commonMaximumTargetC(uint16_t firstCutoffC, uint16_t secondCutoffC) {
    return maximumTargetC(firstCutoffC < secondCutoffC ? firstCutoffC : secondCutoffC);
}
}
