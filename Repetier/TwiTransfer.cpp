#include "TwiTransfer.h"
#include "AvrClock.h" // millis() until the owned clock migration
#include "BoardConfiguration.h"
#include "FastIO.h"
#include <util/twi.h>

namespace {
constexpr uint8_t twiProceed = _BV(TWINT) | _BV(TWEN);
constexpr uint32_t twiClockHz = 100000;
constexpr uint32_t twiTimeoutMs = 3;
}

TwiTransfer* TwiTransfer::active_ = nullptr;
uint8_t* TwiTransfer::activeBuffer_ = nullptr;

void TwiTransfer::beginBus() {
    // ATmega2560 hardware TWI: D20/PD1 (SDA), D21/PD0 (SCL).
    // Both are low-I/O bits; native single-bit writes preserve other port pins.
    SET_INPUT(TWI_SDA_PIN);
    PULLUP(TWI_SDA_PIN, true);
    SET_INPUT(TWI_SCL_PIN);
    PULLUP(TWI_SCL_PIN, true);
    TWSR = 0;
    TWBR = (F_CPU / twiClockHz - 16) / 2;
    TWCR = _BV(TWEN);
}

bool TwiTransfer::start(uint8_t addressByte, uint8_t* bytes, uint8_t length, uint32_t now) {
    if (active_ || !bytes || length > maxBufferLength)
        return false;
    activeBuffer_ = bytes;
    active_ = this;
    addressByte_ = addressByte;
    length_ = length;
    position_ = 0;
    lastEventAt_ = now;
    state_ = State::Moving;
    TWCR = twiProceed | _BV(TWSTA);
    return true;
}

bool TwiTransfer::write(uint8_t address, const uint8_t* bytes, uint8_t length, uint32_t now) {
    if (!bytes || !length || length > sizeof(bytes_) || !start(address << 1, bytes_, length, now))
        return false;
    for (uint8_t i = 0; i < length; ++i)
        bytes_[i] = bytes[i];
    return true;
}

bool TwiTransfer::read(uint8_t address, uint8_t length, uint32_t now) {
    return length && length <= sizeof(bytes_) && start((address << 1) | 1, bytes_, length, now);
}

bool TwiTransfer::writeBuffer(uint8_t address, uint8_t* bytes, uint8_t length, uint32_t now) {
    return length && start(address << 1, bytes, length, now);
}

bool TwiTransfer::readBuffer(uint8_t address, uint8_t* bytes, uint8_t length, uint32_t now) {
    return length && start((address << 1) | 1, bytes, length, now);
}

bool TwiTransfer::probe(uint8_t address, uint32_t now) {
    return start(address << 1, bytes_, 0, now);
}

void TwiTransfer::stop(State pending) {
    state_ = pending;
    TWCR = twiProceed | _BV(TWSTO);
}

void TwiTransfer::finish(State result) {
    state_ = result;
    activeBuffer_ = nullptr;
    active_ = nullptr;
}

void TwiTransfer::resetBus() {
    TWCR = 0;
    TWCR = _BV(TWEN);
    finish(State::Error);
}

void TwiTransfer::receiveByte() {
    // NACK the last byte to terminate a master read.
    TWCR = position_ + 1 < length_ ? twiProceed | _BV(TWEA) : twiProceed;
}

void TwiTransfer::service(uint32_t now) {
    if (!busy())
        return;

    const uint8_t control = TWCR;
    if (state_ != State::Moving) {
        if (!(control & _BV(TWSTO))) {
            finish(state_ == State::Stop ? State::Done :
                   state_ == State::StopAfterAddressNack ? State::AddressNack : State::Error);
            return;
        }
    } else if (control & _BV(TWINT)) {
        lastEventAt_ = now;
        switch (TW_STATUS) {
        case TW_START:
        case TW_REP_START:
            TWDR = addressByte_;
            TWCR = twiProceed;
            break;
        case TW_MT_SLA_ACK:
        case TW_MT_DATA_ACK:
            if (position_ < length_) {
                TWDR = activeBuffer_[position_++];
                TWCR = twiProceed;
            } else {
                stop(State::Stop);
            }
            break;
        case TW_MT_SLA_NACK:
            stop(State::StopAfterAddressNack);
            break;
        case TW_MR_SLA_ACK:
            receiveByte();
            break;
        case TW_MR_DATA_ACK:
            if (position_ + 1 >= length_) {
                stop(State::StopAfterError);
                break;
            }
            activeBuffer_[position_++] = TWDR;
            receiveByte();
            break;
        case TW_MR_DATA_NACK:
            if (position_ < length_)
                activeBuffer_[position_++] = TWDR;
            else {
                stop(State::StopAfterError);
                break;
            }
            stop(position_ == length_ ? State::Stop : State::StopAfterError);
            break;
        case TW_MT_ARB_LOST:
            TWCR = twiProceed;
            finish(State::Error);
            break;
        default:
            stop(State::StopAfterError);
            break;
        }
        return;
    }

    // Progress already signalled by the hardware takes precedence over time
    // spent elsewhere in the foreground. Reset only when the bus is stuck.
    if (now - lastEventAt_ >= twiTimeoutMs)
        resetBus();
}

bool TwiTransfer::wait() {
    while (busy())
        service(millis());
    return succeeded();
}

bool TwiTransfer::waitBounded(uint32_t started, uint8_t timeoutMs, bool (*progress)()) {
    uint32_t servicedAt = started;
    while (busy()) {
        const uint32_t now = millis();
        service(now);
        if (!busy())
            break;
        if (now - started >= timeoutMs) {
            resetBus();
            return false;
        }
        // No repeated expensive foreground services within the same ms.
        if (progress && now != servicedAt) {
            servicedAt = now;
            if (!progress()) {
                if (busy()) resetBus();
                return false;
            }
        }
    }
    return succeeded();
}

void TwiTransfer::finishActive() {
    if (active_)
        active_->wait();
}
