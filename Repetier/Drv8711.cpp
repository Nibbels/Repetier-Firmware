/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

#include "Repetier.h"
#include "Drv8711.h"

namespace {

// Configuration shadow, not a readback of the write-only driver registers.
// Only foreground setup, persistence and panel settings access these bytes.
uint8_t configuredCurrents[Drv8711::channelCount] = { 0 };
bool extruderStandby = false;
// X, Y, E0 and E1 have configurable modes. Z has no RAM slot.
uint8_t adjustableModes[Drv8711::channelCount - 1] = { 0 };

uint8_t adjustableModeIndex(uint8_t axis) {
    return axis < Z_AXIS ? axis : axis - 1;
}

constexpr uint8_t drv8711MicroSteps_2_ModeValue(unsigned microsteps) {
    return microsteps < 2 ? 0 : 1 + drv8711MicroSteps_2_ModeValue(microsteps >> 1);
}
constexpr uint8_t zMode = drv8711MicroSteps_2_ModeValue(fixedZMicrosteps);

enum class Channel : uint8_t { X = 1, Y, Z, E0, E1 };
static_assert(static_cast<int>(Channel::E1) == Drv8711::channelCount &&
              E_AXIS + 2 == Drv8711::channelCount, "DRV8711 channel mapping");
enum class Register : uint8_t {
    Control = 0,
    Torque = 1,
    OffTime = 2,
    Decay = 4,
    Stall = 5,
    Drive = 6,
    Status = 7
};

constexpr uint16_t writeWord(Register address, uint16_t data) {
    return (static_cast<uint16_t>(address) << 12) | data;
}

constexpr uint8_t clampedMode(uint8_t mode) {
    return mode > 8 ? 8 : mode;
}

Channel channelForAxis(uint8_t axis) {
    return static_cast<Channel>(axis + 1);
}

void configureSerialOutputs() {
    Gpio::Pin<DRV_SCLK>::low();
    Gpio::Pin<DRV_SCLK>::setOutput();
    Gpio::Pin<DRV_SDATI>::low();
    Gpio::Pin<DRV_SDATI>::setOutput();
}

// Chip selects on extended I/O require a read-modify-write. PORTL is
// shared with motion pins; protect ONLY the single GPIO update, not the frame.
// The guard restores the caller's SREG (it never unconditionally enables IRQs).
template<int PinNumber>
inline __attribute__((always_inline)) void setSelectPin(bool select) {
    InterruptProtectedBlock guard;
    Gpio::Pin<PinNumber>::write(select);
}

// Configure inactive selects once, before the first transaction. Keep each
// latch/direction update indivisible with respect to other PORTL users.
template<int PinNumber>
inline __attribute__((always_inline)) void initializeSelectPin() {
    InterruptProtectedBlock guard;
    Gpio::Pin<PinNumber>::low();
    Gpio::Pin<PinNumber>::setOutput();
}

void configureChipSelects() {
    initializeSelectPin<O1_SCS_PIN>();
    initializeSelectPin<O0_SCS_PIN>();
    initializeSelectPin<Z_SCS_PIN>();
    initializeSelectPin<Y_SCS_PIN>();
    initializeSelectPin<X_SCS_PIN>();
}

template <bool Select, bool Broadcast = false>
void setChipSelect(Channel channel) {
    // Broadcast starts at E1 and visits the pins in their original order.
    switch (channel) {
    case Channel::E1:
        setSelectPin<O1_SCS_PIN>(Select);
        if (!Broadcast)
            return;
        // fall through
    case Channel::E0:
        setSelectPin<O0_SCS_PIN>(Select);
        if (!Broadcast)
            return;
        // fall through
    case Channel::Z:
        setSelectPin<Z_SCS_PIN>(Select);
        if (!Broadcast)
            return;
        // fall through
    case Channel::Y:
        setSelectPin<Y_SCS_PIN>(Select);
        if (!Broadcast)
            return;
        // fall through
    case Channel::X:
        setSelectPin<X_SCS_PIN>(Select);
        break;
    }
}

// TI SLVSC40H sections 6.6 and 7.5: SCLK <=4 MHz, high/low >=25 ns,
// SDATI setup >=5 ns, hold >=1 ns; SCS inactive >=100 ns. The supported
// 16 MHz AVR boards use atomic SBI/CBI on PD5/PD6. No ISR owns this bus.
// Foreground alone selects/transmits; IRQs may extend an interval, not
// change a bit or introduce an edge. Verify linked instructions in CI.
static inline void serialTimingMargin() {
    __asm__ __volatile__("nop\n\tnop" ::: "memory");
}

void drv8711Transmit(uint16_t command) {
    // Shift by a fixed one bit instead of recalculating (1 << i) on AVR.
    for (uint8_t remaining = 16; remaining; --remaining) {
        Gpio::Pin<DRV_SDATI>::write(command & 0x8000U);
        Gpio::Pin<DRV_SCLK>::high();
        serialTimingMargin();
        Gpio::Pin<DRV_SCLK>::low();
        command <<= 1;
    }
}

template <bool Broadcast = false>
void writeRegister(Channel channel, Register address, uint16_t data) {
    setChipSelect<true, Broadcast>(channel);
    drv8711Transmit(writeWord(address, data));
    setChipSelect<false, Broadcast>(channel);
    // Two cycles at 16 MHz alone satisfy the 100 ns inactive minimum.
    serialTimingMargin();
}

void broadcastRegister(Register address, uint16_t data) {
    writeRegister<true>(Channel::E1, address, data);
}

void adjustMicroSteps(Channel channel, uint8_t mode) {
    // MODE occupies bits 3–6. Keep the configured enable, gain and dead time.
    writeRegister(channel, Register::Control, 0x0E01 | (clampedMode(mode) << 3));
}

void writeMotorCurrent(Channel channel, uint8_t level) {
    // Above the motor's saturation current, additional current adds heat.
    writeRegister(channel, Register::Torque, 0x0100 | level);
}

} // namespace

unsigned short drv8711ModeValue_2_MicroSteps(uint8_t modeValue) {
    return 1U << clampedMode(modeValue);
}

namespace Drv8711 {

uint8_t configuredCurrent(uint8_t axis) {
    return configuredCurrents[axis];
}

uint8_t effectiveCurrent(uint8_t axis) {
    return axis >= E_AXIS && extruderStandby ? EXTRUDER_CURRENT_PAUSED : configuredCurrents[axis];
}

void setConfiguredCurrent(uint8_t axis, uint8_t level) {
    configuredCurrents[axis] = level;
    if (axis < E_AXIS || !extruderStandby)
        writeMotorCurrent(channelForAxis(axis), level);
}

void setExtruderStandby(bool standby) {
    if (extruderStandby == standby)
        return;
    extruderStandby = standby;
    for (uint8_t axis = E_AXIS; axis < E_AXIS + NUM_EXTRUDER; ++axis)
        writeMotorCurrent(channelForAxis(axis), effectiveCurrent(axis));
}

uint8_t microstepMode(uint8_t axis) {
    return axis == Z_AXIS ? zMode : adjustableModes[adjustableModeIndex(axis)];
}

void setMicrostepMode(uint8_t axis, uint8_t mode) {
    if (axis == Z_AXIS)
        return;
    adjustableModes[adjustableModeIndex(axis)] = mode;
    adjustMicroSteps(channelForAxis(axis), mode);
}

} // namespace Drv8711

void drv8711Init() {
    motorWake.reset(); // boot before motion timer setup
    extruderStandby = false;
    Gpio::Pin<DRV_RESET1>::low();
    Gpio::Pin<DRV_RESET1>::setOutput();
    configureSerialOutputs();
    configureChipSelects();

    // Configure the inputs as pullups.
    Gpio::Pin<DRV_SDATO>::high();
    Gpio::Pin<DRV_FAULT>::high();
    Gpio::Pin<X_STALL_PIN>::high();
    Gpio::Pin<Y_STALL_PIN>::high();
    Gpio::Pin<Z_STALL_PIN>::high();
    Gpio::Pin<O0_STALL_PIN>::high();
    Gpio::Pin<O1_STALL_PIN>::high();

    // Reset all DRV8711s (active high).
    Gpio::Pin<DRV_RESET1>::high();
    HAL::delayMicroseconds(5000);
    Gpio::Pin<DRV_RESET1>::low();
    HAL::delayMicroseconds(5000);

    // Program all five channels in connector order, before motion is enabled.
    for (uint8_t axis = 0; axis < Drv8711::channelCount; ++axis) {
        if (axis == Z_AXIS) {
            adjustMicroSteps(Channel::Z, zMode);
        } else {
            constexpr uint8_t xyMode = drv8711MicroSteps_2_ModeValue(RF_MICRO_STEPS_XY);
            constexpr uint8_t eMode = drv8711MicroSteps_2_ModeValue(RF_MICRO_STEPS_E);
            Drv8711::setMicrostepMode(axis, axis < E_AXIS ? xyMode : eMode);
        }
    }

    // TOFF = 0x20 (16 us) suppresses audible chirping. PWMMODE = 0 uses the indexer.
    broadcastRegister(Register::OffTime, 0x020);

    // Leave BLANK (0x03) at its hardware reset defaults, TBLANK = 0x80 and ABT = 0.
    // The legacy command 0xB2D7 was a read. Writing BLANK can change motor behavior.

    // DECMOD = 5 (automatic mixed decay), TDECAY = 0x04 (2 us).
    broadcastRegister(Register::Decay, 0x504);

    broadcastRegister(Register::Stall, 0x83C);

    broadcastRegister(Register::Drive, 0x0F0);

    broadcastRegister(Register::Status, 0x000);

    // Initialize the saved defaults for all channels, then program the fitted motors.
    const unsigned short currents[] = MOTOR_CURRENT_NORMAL;
    configuredCurrents[X_AXIS] = currents[X_AXIS];
    configuredCurrents[Y_AXIS] = currents[Y_AXIS];
    configuredCurrents[Z_AXIS] = currents[Z_AXIS];
    configuredCurrents[E_AXIS] = currents[E_AXIS];
    configuredCurrents[E_AXIS + 1] = currents[E_AXIS + 1];

    for (uint8_t axis = 0; axis < 3 + NUM_EXTRUDER; axis++) {
        writeMotorCurrent(channelForAxis(axis), configuredCurrents[axis]);
    }
}
