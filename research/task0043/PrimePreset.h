#pragma once

#include <stdint.h>

namespace SenseOffsetResearch {

// Test-only conversion of a supported prime reference into one job-local
// SenseOffset threshold. No choice of rate, allowance or ceiling is made here.
enum class Allowance : uint8_t { AddDigits, Percent };
struct PresetProposal { int16_t digits; bool clipped; };

inline bool proposePreset(int16_t reference, Allowance mode, uint16_t amount,
                          uint16_t ceiling, PresetProposal& result) {
    // Zero/rail and no headroom: no automatic replacement of user settings.
    // This ceiling is the admitted SenseOffset domain, not the prime brake
    // or a command to change independent pressure protection.
    if (!reference || reference == INT16_MIN || !ceiling || ceiling > INT16_MAX)
        return false;
    const uint32_t force = reference < 0 ? uint32_t(-int32_t(reference)) : uint32_t(reference);
    if (force >= ceiling) return false;
    uint32_t target;
    switch (mode) {
    case Allowance::AddDigits: target = force + amount; break;
    case Allowance::Percent:
        if (amount < 100) return false;
        target = force * uint32_t(amount) / 100;
        break;
    default: return false;
    }
    result = {int16_t(target > ceiling ? ceiling : target), target > ceiling};
    return true;
}

// The actual collector establishes numerical readiness and interpolation
// support. Producer integrity, context and final commit remain separate.
template<class Reference>
bool proposePresetAtRate(const Reference& ref, uint16_t rate, Allowance mode,
                         uint16_t amount, uint16_t ceiling, PresetProposal& result) {
    int16_t digits;
    return ref.estimate(rate, digits) && proposePreset(digits, mode, amount, ceiling, result);
}

} // namespace SenseOffsetResearch
