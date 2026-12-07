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

#include "HAL.h"
#include "ExternalEeprom.h"
#include "TwiTransfer.h"

namespace ExternalEeprom {
namespace {
// AT24C256C tWR <= 5 ms; retain the old 10 ms budget for board
// variants, clock quantization and recovery after an MCU-only reset.
// Retry only an address NACK followed by a completed STOP. Never replay
// an uncertain data write, arbitration loss or timed-out transfer.
constexpr uint32_t writeReadyTimeoutMs = 10;

bool writeWhenReady(TwiTransfer& transfer, uint8_t device, const uint8_t* bytes, uint8_t length) {
    const uint32_t started = HAL::timeInMilliseconds();
    uint32_t now = started;
    do {
        if (!(length ? transfer.write(device, bytes, length, now) : transfer.probe(device, now)))
            return false;
        if (transfer.wait())
            return true;
        if (!transfer.addressNacked())
            return false;
        now = HAL::timeInMilliseconds();
    } while (now - started < writeReadyTimeoutMs);
    return false;
}
}

bool writeByte(int addressI2C, unsigned int addressEEPROM, unsigned char data) {
    TwiTransfer::finishActive();
    const uint8_t bytes[] = {uint8_t(addressEEPROM >> 8), uint8_t(addressEEPROM), data};
    TwiTransfer transfer;
    // STOP starts internal programming. Require readiness before reporting
    // success; read-back verification remains the caller's responsibility.
    return writeWhenReady(transfer, addressI2C, bytes, sizeof(bytes))
        && writeWhenReady(transfer, addressI2C, nullptr, 0);
}

bool writeWord(int addressI2C, unsigned int addressEEPROM, unsigned short data) {
    // Preserve the established byte-wise persistence/tear ordering of
    // mesh selectors, format and fold intent. Do not page-write metadata.
    return writeByte(addressI2C, addressEEPROM, uint8_t(data >> 8))
        && writeByte(addressI2C, addressEEPROM + 1, uint8_t(data));
}

bool readWord(int addressI2C, unsigned int addressEEPROM, unsigned short& data) {
    TwiTransfer::finishActive();
    const uint8_t bytes[] = {uint8_t(addressEEPROM >> 8), uint8_t(addressEEPROM)};
    TwiTransfer transfer;
    if (!writeWhenReady(transfer, addressI2C, bytes, sizeof(bytes))
        || !transfer.read(addressI2C, 2, HAL::timeInMilliseconds()) || !transfer.wait())
        return false;
    data = (uint16_t(transfer.byteAt(0)) << 8) | transfer.byteAt(1);
    return true;
}

unsigned short readWord(int addressI2C, unsigned int addressEEPROM) {
    unsigned short data;
    return readWord(addressI2C, addressEEPROM, data) ? data : 0xffff;
}

} // namespace ExternalEeprom
