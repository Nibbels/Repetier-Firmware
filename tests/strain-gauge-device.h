#pragma once

// Host MCP342x model and production gauge state machine.
#include "StrainGauge.h"

#define I2C_ADDRESS_STRAIN_GAUGE 0x49
#include "RMathBounds.h"
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };

namespace {
struct {
    bool disconnected = false;
    bool continuous = true;
    bool stuckBusy = false;
    bool checkedReady = false;
    uint32_t readyAt = 0;
    uint16_t conversionMs = 125;
    int16_t result = -32000;
    int16_t nextResult = -32000;
    unsigned requests = 0;
    unsigned configurations = 0;
    std::vector<uint32_t> triggers;

    bool busy(uint32_t now) {
        if (stuckBusy || static_cast<int32_t>(now - readyAt) < 0)
            return true;
        result = nextResult;
        return false;
    }
} adc;
}

TwiTransfer* TwiTransfer::active_ = nullptr;

bool TwiTransfer::write(uint8_t address, const uint8_t* bytes, uint8_t length, uint32_t now) {
    assert(address == I2C_ADDRESS_STRAIN_GAUGE && !active_ && length == 1);
    active_ = this;
    ++adc.requests;
    state_ = adc.disconnected ? State::Error : State::Done;
    if (adc.disconnected)
        return true;
    if (bytes[0] == 0x1c) {
        adc.continuous = false;
        ++adc.configurations;
    } else {
        assert(bytes[0] == 0x9c && !adc.continuous && !adc.busy(now));
        adc.readyAt = now + adc.conversionMs;
        adc.checkedReady = false;
        adc.triggers.push_back(now);
        adc.nextResult = -2000 + static_cast<int16_t>(adc.triggers.size());
    }
    return true;
}

bool TwiTransfer::read(uint8_t address, uint8_t length, uint32_t now) {
    assert(address == I2C_ADDRESS_STRAIN_GAUGE && !active_ && length == 3);
    active_ = this;
    ++adc.requests;
    state_ = adc.disconnected ? State::Error : State::Done;
    const bool ready = !adc.busy(now);
    // Simulate ST switching to ready after the two output bytes were read.
    const uint16_t value = ready && adc.checkedReady ? adc.result : -32768;
    bytes_[0] = value >> 8;
    bytes_[1] = value & 0xff;
    bytes_[2] = adc.continuous ? 0x8c : ready ? 0x1c : 0x9c;
    adc.checkedReady = ready;
    return true;
}

void TwiTransfer::service(uint32_t) {
    if (busy())
        active_ = nullptr;
}

void TwiTransfer::cancel() {
    if (busy()) {
        state_ = State::Error;
        active_ = nullptr;
    }
}

#include "strain-gauge-firmware.inc"
