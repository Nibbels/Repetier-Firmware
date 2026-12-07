#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>

#include "../Repetier/MachineInactivity.h"

int main() {
    MachineInactivity inactivity(6000, 15000);
    assert(inactivity.stepperTimeout() == 6000 && inactivity.shutdownTimeout() == 15000);

    inactivity.recordActivity(1000);
    assert(!inactivity.stepperTimeoutExpired(7000));
    assert(inactivity.stepperTimeoutExpired(7001));
    assert(!inactivity.shutdownTimeoutExpired(16000));
    assert(inactivity.shutdownTimeoutExpired(16001));

    inactivity.recordActivity(16001);
    assert(!inactivity.stepperTimeoutExpired(16001) && !inactivity.shutdownTimeoutExpired(16001));

    inactivity.setStepperTimeout(0);
    inactivity.setShutdownTimeout(0);
    assert(!inactivity.stepperTimeoutExpired(600000) && !inactivity.shutdownTimeoutExpired(600000));

    inactivity.setStepperTimeout(20);
    inactivity.setShutdownTimeout(50);
    inactivity.recordActivity(UINT32_MAX - 20);
    assert(!inactivity.stepperTimeoutExpired(UINT32_MAX));
    assert(inactivity.stepperTimeoutExpired(0));
    assert(!inactivity.shutdownTimeoutExpired(29));
    assert(inactivity.shutdownTimeoutExpired(30));
    // The limit belongs to the live owner, not to the wire format or EEPROM.
    static_assert(MachineInactivity::maximumStepperTimeoutSeconds == 3600, "owner-approved maximum");
    static_assert(MachineInactivity::maximumStepperTimeoutMs == 3600000UL, "milliseconds");
    MachineInactivity legacy(UINT32_MAX, 7200000UL);
    assert(legacy.stepperTimeout() == 3600000UL && legacy.shutdownTimeout() == 7200000UL);
    legacy.setStepperTimeout(3600001UL);
    assert(legacy.stepperTimeout() == 3600000UL);
    legacy.setStepperTimeout(1);
    assert(legacy.stepperTimeout() == 1);
    for (int32_t invalid : {INT32_MIN, int32_t(-1), int32_t(3601),
                            int32_t(2147484), int32_t(4294967), int32_t(4294968), INT32_MAX}) {
        assert(!legacy.setStepperTimeoutSeconds(invalid));
        assert(legacy.stepperTimeout() == 1 && legacy.shutdownTimeout() == 7200000UL);
    }
    const uint32_t activity = UINT32_MAX - 1000;
    for (int32_t seconds = 0; seconds <= 3600; ++seconds) {
        assert(legacy.setStepperTimeoutSeconds(seconds));
        const uint32_t duration = uint32_t(seconds) * 1000UL;
        assert(legacy.stepperTimeout() == duration);
        legacy.recordActivity(activity);
        assert(!legacy.stepperTimeoutExpired(activity));
        assert(!legacy.stepperTimeoutExpired(activity + duration));
        assert(legacy.stepperTimeoutExpired(activity + duration + 1) == (seconds != 0));
        assert(!legacy.shutdownTimeoutExpired(activity + duration + 1));
    }
    std::puts("Machine inactivity replay passed (all 3601 seconds, legacy clamp, invalid inputs, rollover)");
}
