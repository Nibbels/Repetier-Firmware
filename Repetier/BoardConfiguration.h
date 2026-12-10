#pragma once

// Resolve user configuration, model defaults and physical connector assignments.
#include "Constants.h"

//https://gcc.gnu.org/onlinedocs/cpp/Stringizing.html#Stringizing for using number-#defines in string-#defines
#define xstr(a) str(a)
#define str(a) #a

#include "Configuration.h"

#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#elif MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
#include "RF2000.h"
#else
#error Unsupported RFx000 model
#endif

#ifndef EXT0_HOTEND_PROFILE
#define EXT0_HOTEND_PROFILE DEFAULT_HOTEND_PROFILE
#endif
#ifndef EXT1_HOTEND_PROFILE
#define EXT1_HOTEND_PROFILE DEFAULT_HOTEND_PROFILE
#endif
#ifndef EXT0_TEMPSENSOR_TYPE
#define EXT0_TEMPSENSOR_TYPE DEFAULT_HOTEND_SENSOR_TYPE
#endif
#ifndef EXT1_TEMPSENSOR_TYPE
#define EXT1_TEMPSENSOR_TYPE DEFAULT_HOTEND_SENSOR_TYPE
#endif

#include "HotendTemperatureLimit.h"

// Validate the installed profiles before any live controller or EEPROM load.
// Above-cutoff detection must remain inside the independent sensor domain.
static_assert(UI_SET_MIN_EXTRUDER_TEMP >= MAX_ROOM_TEMPERATURE && MAX_ROOM_TEMPERATURE > 0,
              "Hotend selectable minimum must permit active heating");
static_assert(EXT0_HOTEND_PROFILE.maxTemperatureC < MAX_DEFECT_TEMPERATURE &&
              HotendTemperatureLimit::maximumTargetC(EXT0_HOTEND_PROFILE.maxTemperatureC) >= UI_SET_MIN_EXTRUDER_TEMP,
              "Invalid E0 hotend temperature domain");
#if NUM_EXTRUDER > 1
static_assert(EXT1_HOTEND_PROFILE.maxTemperatureC < MAX_DEFECT_TEMPERATURE &&
              HotendTemperatureLimit::maximumTargetC(EXT1_HOTEND_PROFILE.maxTemperatureC) >= UI_SET_MIN_EXTRUDER_TEMP,
              "Invalid E1 hotend temperature domain");
#endif

namespace HotendProfiles {
// A/B preferences are shared by all fitted tools; absent E1 cannot constrain E0.
constexpr uint16_t commonMaximumTargetC =
#if NUM_EXTRUDER > 1
    HotendTemperatureLimit::commonMaximumTargetC(EXT0_HOTEND_PROFILE.maxTemperatureC,
                                               EXT1_HOTEND_PROFILE.maxTemperatureC);
#else
    HotendTemperatureLimit::maximumTargetC(EXT0_HOTEND_PROFILE.maxTemperatureC);
#endif
}

#include "Pins.h"

