#pragma once
// Minimal compile-time pin fixture for the actual ZMotion class. No pin
// operation or physical movement is tested by this context-only replay.
#define INLINE inline
#define Z_ENDSTOP_DRIVE_OVER 0.5f
#define Z_MIN_PIN 1
#define Z_MAX_PIN 2
#define Z_DIR_PIN 3
#define Z_STEP_PIN 4
#define INVERT_Z_DIR false
#define LOW 0
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define MOTHERBOARD DEVICE_TYPE_RF1000
namespace Gpio {
template<unsigned PinNumber> struct Pin {
    static int read(){return 1;}
    static void write(bool){}
    static void low(){}
    static void high(){}
};
}
