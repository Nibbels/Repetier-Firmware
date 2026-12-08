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
    const State phase = state_;
    if (phase < State::StartPending) {
        if (!(control & _BV(TWSTO))) {
            finish(phase == State::Stop ? State::Done :
                   phase == State::StopAfterAddressNack ? State::AddressNack : State::Error);
            return;
        }
    } else if (control & _BV(TWINT)) {
        lastEventAt_ = now;
        const uint8_t status = TW_STATUS;
        switch (phase) {
        case State::StartPending:
            if (status == TW_START || status == TW_REP_START) {
                const uint8_t address = addressByte_;
                state_ = address & 1 ? State::ReadAddress : State::WriteAddress;
                TWDR = address;
                TWCR = twiProceed;
                return;
            }
            break;
        case State::WriteAddress:
        case State::Transmit:
            if (status == static_cast<uint8_t>(phase)) {
                if (position_ < length_) {
                    state_ = State::Transmit;
                    TWDR = activeBuffer_[position_++];
                    TWCR = twiProceed;
                } else {
                    stop(State::Stop);
                }
                return;
            }
            if (phase == State::WriteAddress && status == TW_MT_SLA_NACK) {
                stop(State::StopAfterAddressNack);
                return;
            }
            break;
        case State::ReadAddress:
            if (status == TW_MR_SLA_ACK) {
                state_ = State::Receive;
                receiveByte();
                return;
            }
            break;
        case State::Receive: {
            const uint8_t pos = position_;
            const uint8_t length = length_;
            if (pos >= length)
                break;
            // pos < length <= 66: the increment is an exact byte-domain value.
            const uint8_t next = pos + 1;
            const bool last = next == length;
            if (status != (last ? TW_MR_DATA_NACK : TW_MR_DATA_ACK))
                break;
            position_ = next;
            activeBuffer_[pos] = TWDR;
            if (last)
                stop(State::Stop);
            else
                receiveByte();
            return;
        }
        default:
            break;
        }
        if (status == TW_MT_ARB_LOST) {
            TWCR = twiProceed;
            finish(State::Error);
        } else {
            stop(State::StopAfterError);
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

void TwiTransfer::cancel() {
    if (busy()) resetBus();
}

void TwiTransfer::finishActive() {
    if (active_)
        active_->wait();
}
