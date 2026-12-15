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

#pragma once

#include <stdint.h>

// The USB bridge on the RFx000 boards is wired to USART0.
class UsbSerial {
    static constexpr uint16_t receiveBufferSize = 256;
    static constexpr uint8_t transmitBufferSize = 64;

public:
    static constexpr uint8_t receiveCapacity = receiveBufferSize - 1;
    // Extra storage absorbs temporary stalls. It does not grant wire credit
    // or extend the foreground's per-visit processing budget.
    static constexpr uint8_t hostReceiveCredit = 127;
    static constexpr uint8_t receiveVisitLimit = 127;
    static_assert(hostReceiveCredit <= receiveCapacity && receiveVisitLimit <= receiveCapacity,
                  "RX limits must fit in the usable ring");
    static constexpr uint8_t transmitCapacity = transmitBufferSize - 1;

    static void begin();
    static uint8_t lossFlags() { return lossFlags_ & 0x7f; }
    static uint16_t transmitRetired();
    static bool resyncPending() { return (lossFlags_ & 0x80)!=0; }
    static bool tryWriteResendSpan(const char*,uint8_t,uint8_t);
    static bool available();
    static int read();

    // The foreground is the sole consumer. This view stays valid until the
    // next foreground read or resync. The RX ISR never overwrites unread bytes.
    struct ReceiveSnapshot {
        uint8_t tail, size;
        uint8_t operator[](uint8_t offset) const {
            return rx_.bytes[(tail + offset) & (receiveBufferSize - 1)];
        }
    };
    static ReceiveSnapshot snapshotReceive() {
        const uint8_t tail = rx_.tail;
        const uint8_t size = (rx_.head - tail) & (receiveBufferSize - 1);
        asm volatile("" ::: "memory");
        return {tail, size};
    }
    static void write(uint8_t byte);
    // Normal Stop waits with the existing per-byte progress budget, then
    // publishes a whole line. Terminal reporting never calls this method.
    static bool writeStopLine(const char* bytes, uint8_t count);
    // Single foreground producer, like write(). Never wait for TX space.
    // False means no byte was accepted; retry from the same log cursor.
    static bool tryWrite(uint8_t byte);
    // Whole short diagnostic record or nothing. No partially published line.
    static bool tryWriteSpan(const char* bytes, uint8_t count);
    static uint8_t transmitFree(); // snapshot; only ISR consumes
    static void flush();
    static bool blockingTxFailed(){return blockingTxFailed_;}
    static bool transportFailed(){return blockingTxFailed() || lossFlags();}

    static void receiveInterrupt();
    static void transmitInterrupt();

private:
    template <uint16_t Size>
    struct Ring {
        static_assert(Size >= 2 && (Size & (Size - 1)) == 0, "UART ring size must be a power of two >= 2");
        static_assert(Size <= 256, "UART ring indices must fit in one byte");
        uint8_t bytes[Size];
        volatile uint8_t head;
        volatile uint8_t tail;

        static uint8_t next(uint8_t index) {
            return (index + 1) & (Size - 1);
        }
    };

    static uint16_t txPublished_;
    static volatile uint8_t resyncTxMarker_;
    static volatile uint8_t lossFlags_;
    static Ring<receiveBufferSize> rx_;
    static Ring<transmitBufferSize> tx_;
    static bool blockingTxFailed_;
};

