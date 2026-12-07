#include "Repetier.h"
#include "HotendCoolers.h"

#define HAS_HOTEND0_COOLER (EXT0_EXTRUDER_COOLER_PIN >= 0)
#define HAS_SEPARATE_HOTEND1_COOLER (NUM_EXTRUDER > 1 && EXT1_EXTRUDER_COOLER_PIN >= 0 && EXT1_EXTRUDER_COOLER_PIN != EXT0_EXTRUDER_COOLER_PIN)

namespace HotendCoolers {
namespace {
uint8_t configuredSpeed[NUM_EXTRUDER] = {
    EXT0_EXTRUDER_COOLER_SPEED,
#if NUM_EXTRUDER > 1
    EXT1_EXTRUDER_COOLER_SPEED
#endif
};

// State follows physical connectors. Two tools sharing a pin have a single PWM frame.
#if HAS_HOTEND0_COOLER
volatile uint8_t hotend0CoolerDuty;
uint8_t frame0;
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
volatile uint8_t hotend1CoolerDuty;
uint8_t frame1;
#endif

#if HAS_HOTEND0_COOLER || HAS_SEPARATE_HOTEND1_COOLER
uint8_t request(uint8_t tool, uint8_t autotuneController) {
    const TemperatureController& tc = extruder[tool].tempControl;
    // A cold target alone cannot prove that the heatsink has cooled.
    if (!tc.displayReadingFresh())
        return 255;
    if (autotuneController != tool && tc.currentTemperatureC < EXTRUDER_FAN_COOL_TEMP
        && tc.targetTemperatureC < EXTRUDER_FAN_COOL_TEMP)
        return 0;
    return configuredSpeed[tool];
}
#endif
}

uint8_t speed(uint8_t tool) { return configuredSpeed[tool]; }
void restoreSpeed(uint8_t tool, uint8_t value) { configuredSpeed[tool] = value; }

void initialize() {
#if HAS_HOTEND0_COOLER
    Gpio::Pin<EXT0_EXTRUDER_COOLER_PIN>::setOutput();
    Gpio::Pin<EXT0_EXTRUDER_COOLER_PIN>::low();
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
    Gpio::Pin<EXT1_EXTRUDER_COOLER_PIN>::setOutput();
    Gpio::Pin<EXT1_EXTRUDER_COOLER_PIN>::low();
#endif
}

void refresh(uint8_t autotuneController) {
#if HAS_HOTEND0_COOLER || HAS_SEPARATE_HOTEND1_COOLER
    if (Printer::isAnyTempsensorDefect())
        return; // The fault latch has already published full duty to every wired output.
#if HAS_HOTEND0_COOLER
    uint8_t duty = request(0, autotuneController);
#if NUM_EXTRUDER > 1 && EXT1_EXTRUDER_COOLER_PIN == EXT0_EXTRUDER_COOLER_PIN
    const uint8_t second = request(1, autotuneController);
    if (second > duty) duty = second;
#endif
    hotend0CoolerDuty = duty;
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
    hotend1CoolerDuty = request(1, autotuneController);
#endif
#else
    (void)autotuneController;
#endif
}

void forceFull() {
#if HAS_HOTEND0_COOLER
    hotend0CoolerDuty = 255;
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
    hotend1CoolerDuty = 255;
#endif
}

void holdPinsHighForReset() {
#if HAS_HOTEND0_COOLER
    Gpio::Pin<EXT0_EXTRUDER_COOLER_PIN>::high();
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
    Gpio::Pin<EXT1_EXTRUDER_COOLER_PIN>::high();
#endif
}

void beginPwmFrame() {
#if HAS_HOTEND0_COOLER
    frame0 = hotend0CoolerDuty;
    if (frame0) Gpio::Pin<EXT0_EXTRUDER_COOLER_PIN>::high();
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
    frame1 = hotend1CoolerDuty;
    if (frame1) Gpio::Pin<EXT1_EXTRUDER_COOLER_PIN>::high();
#endif
}

void applyOffEdges(uint8_t phase) {
#if !HAS_HOTEND0_COOLER && !HAS_SEPARATE_HOTEND1_COOLER
    (void)phase;
#endif
#if HAS_HOTEND0_COOLER
    if (frame0 == phase && frame0 != 255) Gpio::Pin<EXT0_EXTRUDER_COOLER_PIN>::low();
#endif
#if HAS_SEPARATE_HOTEND1_COOLER
    if (frame1 == phase && frame1 != 255) Gpio::Pin<EXT1_EXTRUDER_COOLER_PIN>::low();
#endif
}
}
