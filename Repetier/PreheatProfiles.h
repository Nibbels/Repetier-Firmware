#pragma once

#include <stdint.h>
#include "BedTemperatureLimit.h"

class PreheatProfiles {
public:
    enum class Profile : uint8_t { A, B };
    enum class Heater : uint8_t { Bed, Hotend };

    struct Temperatures {
        int16_t bed;
        int16_t hotend;
    };

    // Bed preferences are independent of the commissioned live bed limit.
    // Hotend preferences use the common domain of the statically fitted tools.
    // Validate signed live loads and unsigned EEPROM words before narrowing.
    static constexpr bool validStoredTemperature(int32_t temperature, Heater heater) {
        return temperature == 0 || (heater == Heater::Bed
            ? temperature >= UI_SET_MIN_HEATED_BED_TEMP && temperature <= BedTemperatureLimit::MaximumStoredTargetC
            : temperature >= UI_SET_MIN_EXTRUDER_TEMP && temperature <= HotendProfiles::commonMaximumTargetC);
    }

    constexpr PreheatProfiles()
        : beds_{PREHEAT_A_BED_C, PREHEAT_B_BED_C},
          hotends_{PREHEAT_A_HOTEND_C, PREHEAT_B_HOTEND_C} {}

    Temperatures get(Profile profile) const {
        const uint8_t i=static_cast<uint8_t>(profile);
        return {beds_[i], hotends_[i]};
    }
    void restoreDefaults() {
        beds_[0]=PREHEAT_A_BED_C; beds_[1]=PREHEAT_B_BED_C;
        hotends_[0]=PREHEAT_A_HOTEND_C; hotends_[1]=PREHEAT_B_HOTEND_C;
    }
    bool readStored(Profile profile, Temperatures temperatures);
    bool adjust(Profile profile, Heater heater, int8_t increment);

private:
    // All supported stored bed values are zero or validated nonnegative temperatures;
    // readStored uses the absolute stored limit, adjust the commissioned live limit.
    // Keep the public int16_t and EEPROM/protocol field widths unchanged.
    // Retain full-width storage for a custom configuration outside the
    // supported profiles' byte range instead of imposing a new limit.
#if PREHEAT_A_BED_C >= 0 && PREHEAT_A_BED_C <= 255 && \
    PREHEAT_B_BED_C >= 0 && PREHEAT_B_BED_C <= 255 && \
    UI_SET_MIN_HEATED_BED_TEMP >= 0
    using BedStorage = uint8_t;
#else
    using BedStorage = int16_t;
#endif
    BedStorage beds_[2];
    int16_t hotends_[2];
};

static_assert(PreheatProfiles::validStoredTemperature(PREHEAT_A_HOTEND_C, PreheatProfiles::Heater::Hotend),
              "Preheat A hotend factory target exceeds the fitted profile domain");
static_assert(PreheatProfiles::validStoredTemperature(PREHEAT_B_HOTEND_C, PreheatProfiles::Heater::Hotend),
              "Preheat B hotend factory target exceeds the fitted profile domain");

