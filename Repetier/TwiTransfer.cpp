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
    Gpio::Pin<TWI_SDA_PIN>::setInput();
    Gpio::Pin<TWI_SDA_PIN>::high();
    Gpio::Pin<TWI_SCL_PIN>::setInput();
    Gpio::Pin<TWI_SCL_PIN>::high();
    TWSR = 0;
    TWBR = (F_CPU / twiClockHz - 16) / 2;
    TWCR = _BV(TWEN);
}

bool TwiTransfer::start(uint16_t addressByte, uint8_t* bytes, uint8_t length, uint32_t now) {
    // Reject a non-7-bit public address before narrowing the shifted byte.
    if (active_ || !bytes || length > maxBufferLength || addressByte > UINT8_MAX)
        return false;
    activeBuffer_ = bytes;
    active_ = this;
    addressByte_ = static_cast<uint8_t>(addressByte);
    length_ = length;
    position_ = 0;
    lastEventAt_ = now;
    state_ = State::StartPending;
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
    if (state_ != State::StartPending && state_ < State::WriteAddress) {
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
            if (state_ != State::StartPending)
                break;
            TWDR = addressByte_;
            state_ = addressByte_ & 1 ? State::ReadAddress : State::WriteAddress;
            TWCR = twiProceed;
            return;
        case TW_MT_SLA_ACK:
            if (state_ != State::WriteAddress)
                break;
            state_ = State::Transmit;
            // fall through
        case TW_MT_DATA_ACK:
            if (state_ != State::Transmit)
                break;
            if (position_ < length_) {
                TWDR = activeBuffer_[position_++];
                TWCR = twiProceed;
            } else {
                stop(State::Stop);
            }
            return;
        case TW_MT_SLA_NACK:
            if (state_ != State::WriteAddress)
                break;
            stop(State::StopAfterAddressNack);
            return;
        case TW_MR_SLA_ACK:
            if (state_ != State::ReadAddress)
                break;
            state_ = State::Receive;
            receiveByte();
            return;
        case TW_MR_DATA_ACK:
            if (state_ != State::Receive || position_ + 1 >= length_)
                break;
            activeBuffer_[position_++] = TWDR;
            receiveByte();
            return;
        case TW_MR_DATA_NACK:
            if (state_ != State::Receive || position_ + 1 != length_)
                break;
            activeBuffer_[position_++] = TWDR;
            stop(State::Stop);
            return;
        case TW_MT_ARB_LOST:
            TWCR = twiProceed;
            finish(State::Error);
            return;
        default:
            break;
        }
        stop(State::StopAfterError);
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

void TwiTransfer::cancel() {
    if (busy()) resetBus();
}

void TwiTransfer::finishActive() {
    if (active_)
        active_->wait();
}
