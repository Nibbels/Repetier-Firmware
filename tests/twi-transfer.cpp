#include <cassert>
#include <cstdint>
#include "TwiTransfer.h"

constexpr uint8_t TWINT = 7, TWEA = 6, TWSTA = 5, TWSTO = 4, TWEN = 2, TWIE = 0;
constexpr uint8_t TW_START = 0x08, TW_REP_START = 0x10, TW_MT_SLA_ACK = 0x18, TW_MT_SLA_NACK = 0x20;
constexpr uint8_t TW_MT_DATA_ACK = 0x28, TW_MT_DATA_NACK = 0x30, TW_MT_ARB_LOST = 0x38, TW_MR_SLA_ACK = 0x40;
constexpr uint8_t TW_MR_DATA_ACK = 0x50, TW_MR_DATA_NACK = 0x58;
#define _BV(bit) (1 << (bit))
#define TW_STATUS (TWSR & 0xf8)
constexpr uint32_t F_CPU = 16000000;
uint8_t DDRD = 0xff, PORTD = 0;

uint8_t TWSR = 0xff, TWBR = 0, TWDR = 0;
struct ControlRegister {
    uint8_t value = 0;
    operator uint8_t() const { return value; }
    void operator=(uint8_t bits) {
        assert(!(bits & _BV(TWIE)));
        value = bits & ~_BV(TWINT);
    }
} TWCR;

void setInput(uint8_t pin) {
    assert(pin == 20 || pin == 21);
    DDRD &= static_cast<uint8_t>(~_BV(21 - pin));
}
void pullup(uint8_t pin, bool enabled) {
    assert((pin == 20 || pin == 21) && enabled);
    const uint8_t bit = _BV(21 - pin);
    assert(!(DDRD & bit)); // release the output before enabling its pull-up
    PORTD |= bit;
}
constexpr uint8_t TWI_SDA_PIN = 20, TWI_SCL_PIN = 21;
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { pullup(Number,value); }
    static void high() { write(true); }
    static void low() { write(false); }
    static void setInput() { ::setInput(Number); }
};
}
uint32_t millis() { return 0; }

#include "twi-transfer-firmware.inc"

void event(TwiTransfer& transfer, uint8_t status, uint8_t data = 0, uint32_t now = 0) {
    TWCR.value = _BV(TWEN) | _BV(TWINT);
    TWDR = data;
    TWSR = status;
    transfer.service(now);
}

void stopComplete(TwiTransfer& transfer) {
    assert(transfer.busy() && (TWCR & _BV(TWSTO)));
    TWCR.value &= ~_BV(TWSTO);
    transfer.service(0);
    assert(!transfer.busy());
}

int main() {
    // Exhaust every initial DDR/latch combination; never touch other pins.
    for (unsigned ddr = 0; ddr < 256; ++ddr) {
        for (unsigned port = 0; port < 256; ++port) {
            DDRD = ddr;
            PORTD = port;
            TwiTransfer::beginBus();
            assert(DDRD == (ddr & 0xfc) && PORTD == (port | 3));
            assert(TWSR == 0 && TWBR == 72 && TWCR == _BV(TWEN));
        }
    }
    TwiTransfer adc, eeprom;
    assert(adc.read(0x49, 3, 0) && adc.busy());
    assert(!eeprom.read(0x50, 1, 0));
    adc.service(2);
    assert(adc.busy() && (TWCR & _BV(TWSTA)));
    event(adc, TW_START, 0, 5); // The hardware finished while the foreground was elsewhere.
    assert(TWDR == 0x93);
    event(adc, TW_MR_SLA_ACK);
    assert(TWCR & _BV(TWEA));
    event(adc, TW_MR_DATA_ACK, 0xfe);
    assert(TWCR & _BV(TWEA));
    event(adc, TW_MR_DATA_ACK, 0xdc);
    assert(!(TWCR & _BV(TWEA)));
    event(adc, TW_MR_DATA_NACK, 0x1c);
    assert(!eeprom.read(0x50, 1, 0));
    stopComplete(adc);
    assert(adc.succeeded() && adc.byteAt(0) == 0xfe && adc.byteAt(1) == 0xdc && adc.byteAt(2) == 0x1c);

    // A one-byte caller may go out of scope immediately after write().
    // The later bus events must use the owned buffer, not the caller address.
    {
        uint8_t command = 0x9c;
        assert(adc.write(0x49, &command, 1, 0));
        command = 0;
        assert(command == 0);
    }
    event(adc, TW_START);
    assert(TWDR == 0x92);
    event(adc, TW_MT_SLA_ACK);
    assert(TWDR == 0x9c);
    event(adc, TW_MT_DATA_ACK);
    stopComplete(adc);
    assert(adc.succeeded());

    const uint8_t bytes[] = {0x12, 0x34, 0x56};
    assert(eeprom.write(0x50, bytes, sizeof(bytes), 0));
    event(eeprom, TW_START);
    assert(TWDR == 0xa0);
    event(eeprom, TW_MT_SLA_ACK);
    assert(TWDR == 0x12);
    event(eeprom, TW_MT_DATA_ACK);
    assert(TWDR == 0x34);
    event(eeprom, TW_MT_DATA_ACK);
    assert(TWDR == 0x56);
    event(eeprom, TW_MT_DATA_ACK);
    stopComplete(eeprom);
    assert(eeprom.succeeded() && adc.succeeded());

    assert(eeprom.read(0x50, 1, 0));
    event(eeprom, TW_START);
    event(eeprom, TW_MR_SLA_ACK);
    assert(!(TWCR & _BV(TWEA)));
    event(eeprom, TW_MR_DATA_NACK, 0x42);
    stopComplete(eeprom);
    assert(eeprom.succeeded() && eeprom.byteAt(0) == 0x42);

    assert(eeprom.write(0x50, bytes, sizeof(bytes), 0));
    event(eeprom, TW_START);
    event(eeprom, TW_MT_SLA_NACK);
    assert(!eeprom.addressNacked()); // STOP not yet completed.
    stopComplete(eeprom);
    assert(!eeprom.succeeded() && eeprom.addressNacked());

    // ACK polling must send only SLA+W, then STOP. A failed STOP is not
    // a retryable address NACK. Existing zero-length read/write rejection
    // stays intact; the separate probe API is the only empty transaction.
    assert(!eeprom.write(0x50, nullptr, 0, 0) && !eeprom.read(0x50, 0, 0));
    assert(eeprom.probe(0x50, 0));
    event(eeprom, TW_START);
    assert(TWDR == 0xa0);
    event(eeprom, TW_MT_SLA_ACK);
    stopComplete(eeprom);
    assert(eeprom.succeeded() && !eeprom.addressNacked());

    assert(eeprom.probe(0x50, 0));
    event(eeprom, TW_START);
    event(eeprom, TW_MT_SLA_NACK);
    eeprom.service(3); // STOP stuck.
    assert(!eeprom.busy() && !eeprom.succeeded() && !eeprom.addressNacked());

    assert(eeprom.write(0x50, bytes, sizeof(bytes), 0));
    event(eeprom, TW_START);
    event(eeprom, TW_MT_SLA_ACK);
    event(eeprom, TW_MT_DATA_NACK);
    stopComplete(eeprom);
    assert(!eeprom.succeeded() && !eeprom.addressNacked());

    assert(eeprom.read(0x50, 2, 0));
    event(eeprom, TW_START);
    event(eeprom, TW_MR_SLA_ACK);
    assert(TWCR & _BV(TWEA));
    event(eeprom, TW_MR_DATA_ACK, 0x12);
    assert(!(TWCR & _BV(TWEA)));
    event(eeprom, TW_MR_DATA_NACK, 0x34);
    stopComplete(eeprom);
    assert(eeprom.succeeded() && eeprom.byteAt(0) == 0x12 && eeprom.byteAt(1) == 0x34);

    assert(adc.read(0x49, 3, UINT32_MAX - 1));
    adc.service(0);
    assert(adc.busy());
    adc.service(1);
    assert(!adc.busy() && !adc.succeeded() && TWCR == _BV(TWEN));
    assert(adc.read(0x49, 3, 2));
    event(adc, TW_MT_ARB_LOST);
    assert(!adc.busy() && !adc.succeeded() && !(TWCR & _BV(TWSTO)));
}
