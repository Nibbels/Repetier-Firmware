#pragma once

#include <stdint.h>

// One small hardware I2C transaction. The foreground owns the bus and advances
// each completed byte. Callers may do other work while a byte is in flight.
class TwiTransfer {
public:
    TwiTransfer() = default;
    TwiTransfer(const TwiTransfer&) = delete;
    TwiTransfer& operator=(const TwiTransfer&) = delete;

    static void beginBus();
    static void finishActive();

    bool write(uint8_t address, const uint8_t* bytes, uint8_t length, uint32_t now);
    bool read(uint8_t address, uint8_t length, uint32_t now);
    // Borrowed foreground buffer, valid until the transfer has completed.
    // Ordinary asynchronous DMS transfers still own their three bytes.
    bool writeBuffer(uint8_t address, uint8_t* bytes, uint8_t length, uint32_t now);
    bool readBuffer(uint8_t address, uint8_t* bytes, uint8_t length, uint32_t now);
    // Address-only write transaction; no data byte or EEPROM write cycle.
    bool probe(uint8_t address, uint32_t now);
    void service(uint32_t now);
    bool wait();
    // A caller with an absolute deadline may cancel its own active frame.
    void cancel();

    bool busy() const { return active_ == this; }
    bool succeeded() const { return state_ == State::Done; }
    // True only after a slave-address NACK and a completed STOP.
    bool addressNacked() const { return state_ == State::AddressNack; }
    uint8_t byteAt(uint8_t index) const { return bytes_[index]; }

private:
    // Moving phases use the expected normal hardware status. Terminal and
    // pending STOP values stay below the first START status.
    enum class State : uint8_t {
        Error = 0, Stop = 2, StopAfterError, Done, StopAfterAddressNack, AddressNack,
        StartPending = 0x08, WriteAddress = 0x18, Transmit = 0x28,
        ReadAddress = 0x40, Receive = 0x50
    };
    static TwiTransfer* active_;
    static uint8_t* activeBuffer_; // one borrowed/owned buffer for the whole bus
    static constexpr uint8_t maxBufferLength = 66;

    // Validate before narrowing. A constant valid device address needs no
    // runtime address check in the shared wire-admission routine.
    bool start(uint16_t addressByte, uint8_t* bytes, uint8_t length, uint32_t now) {
        return addressByte <= UINT8_MAX
            && startWire(static_cast<uint8_t>(addressByte), bytes, length, now);
    }
    bool startWire(uint8_t addressByte, uint8_t* bytes, uint8_t length, uint32_t now);
    void stop(State pending);
    void finish(State result);
    void resetBus();
    void receiveByte();

    uint32_t lastEventAt_ = 0;
    uint8_t bytes_[3]{};
    uint8_t addressByte_ = 0;
    uint8_t length_ = 0;
    uint8_t position_ = 0;
    State state_ = State::Error;
};

