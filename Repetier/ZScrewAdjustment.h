#pragma once

#include <stdint.h>

namespace ZScrewAdjustment {

// This is an estimate from the last successful scan, never a motion
// admission or a certificate of sufficient physical clearance.
enum class Status : uint8_t { Unmeasured, Estimate, NoWindow };
struct Advice {
    int32_t micrometres; // positive = screw out, bed down
    int32_t upperMicrometres; // optimistic reach, not allocated reserve
    Status status;
    float millimetres() const { return float(micrometres) * 0.001f; }
    float turns() const { return float(micrometres) * 0.002f; } // nominal M3 pitch
};

Advice current();
// Called only on a completed fit, before applying the learned offset.
// Capture the contemporaneous thermal readings and relative profile shape.
void capture(long topSteps, long reliefSteps, uint16_t probeTravelSteps);
// Publish only after successful scan completion (including S0).
void report();

} // namespace ZScrewAdjustment
