#include "AssistedSetup.h"
#include "Trim.h"

// Standalone object only. Symbol sizes expose object layout without linking a
// printer image. Entry points let avr-nm/avr-objdump inspect real emitted code.
extern "C" {
uint8_t wizard_instance_bytes[sizeof(partfan::AssistedSetup)];
uint8_t original_owner_bytes[sizeof(partfan::CalibratedFan)];
bool fan_gate_tick(partfan::AssistedSetup& setup) { return setup.tick(); }
void fan_panel_poll(partfan::AssistedSetup& setup, uint32_t now,
                    partfan::KeyLevel level, uint32_t stamp) {
    setup.poll(now, level, stamp);
}
bool fan_begin(partfan::AssistedSetup& setup, uint32_t now, uint8_t divisor, uint16_t ceiling) {
    return setup.begin(now, divisor, ceiling);
}
bool fan_compare(partfan::AssistedSetup& setup, uint32_t now, bool portMaximum, uint16_t dwell) {
    return setup.compareUpper(now, portMaximum, dwell);
}
bool fan_trim(const partfan::Profile& profile, uint16_t lo, uint16_t hi, partfan::TrimPlan& plan) {
    return partfan::planTrim(profile, lo, hi, plan);
}
}
