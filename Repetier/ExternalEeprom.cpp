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
#include "Eeprom.h"

namespace ExternalEeprom {
namespace {
// AT24C256C tWR <= 5 ms; retain a 10 ms retry window. A 66-byte
// write at 100 kHz needs about 6.03 ms on the wire, excluding service.
constexpr uint32_t writeReadyTimeoutMs = 10;
constexpr uint8_t transactionTimeoutMs = 12;

// The synchronous EEPROM owner controls the total deadline and the
// restricted maintenance visits. The shared TWI state machine owns only
// bus events and its per-event timeout; no runtime callback is needed.
bool waitBounded(TwiTransfer& transfer, uint32_t started, Service service) {
    uint32_t servicedAt = started;
    while (transfer.busy()) {
        const uint32_t now = HAL::timeInMilliseconds();
        transfer.service(now);
        if (!transfer.busy())
            break;
        if (now - started >= transactionTimeoutMs) {
            transfer.cancel();
            return false;
        }
        if (service == Service::Mesh && now != servicedAt) {
            servicedAt = now;
            if (!EEPROM::serviceMeshIO()) {
                transfer.cancel();
                return false;
            }
        }
    }
    return transfer.succeeded();
}

bool validRange(unsigned int address, uint8_t length) {
    return length && length <= pageSize && address <= uint32_t(capacity) - length;
}

// Retry only an address NACK followed by a completed STOP. Never replay
// an uncertain data write, arbitration loss or timed-out transfer.
bool writeWhenReady(TwiTransfer& transfer, uint8_t device, uint8_t* bytes, uint8_t length,
                    Service service) {
    TwiTransfer::finishActive();
    const uint32_t started = HAL::timeInMilliseconds();
    uint32_t now = started, servicedAt = started;
    do {
        if (!(length ? transfer.writeBuffer(device, bytes, length, now) : transfer.probe(device, now)))
            return false;
        if (waitBounded(transfer, now, service))
            return true;
        if (!transfer.addressNacked())
            return false;
        now = HAL::timeInMilliseconds();
        if (now - started >= writeReadyTimeoutMs)
            return false;
        if (service == Service::Mesh && now != servicedAt) {
            servicedAt = now;
            if (!EEPROM::serviceMeshIO())
                return false;
            // Restricted maintenance may have started a DMS transfer.
            TwiTransfer::finishActive();
            now = HAL::timeInMilliseconds();
        }
    } while (now - started < writeReadyTimeoutMs);
    return false;
}

bool writeFrame(int device, uint8_t* bytes, uint8_t length, Service service) {
    TwiTransfer transfer;
    // STOP starts internal programming. Require readiness before reporting
    // success; read-back verification remains the caller's responsibility.
    return writeWhenReady(transfer, device, bytes, length, service)
        && writeWhenReady(transfer, device, nullptr, 0, service);
}
}

bool writeByte(int addressI2C, unsigned int addressEEPROM, unsigned char data) {
    if (!validRange(addressEEPROM, 1))
        return false;
    uint8_t bytes[] = {uint8_t(addressEEPROM >> 8), uint8_t(addressEEPROM), data};
    return writeFrame(addressI2C, bytes, sizeof(bytes), Service::None);
}

bool writeWord(int addressI2C, unsigned int addressEEPROM, unsigned short data) {
    // Preserve legacy byte-wise ordering until format-9 metadata retires.
    return validRange(addressEEPROM, 2)
        && writeByte(addressI2C, addressEEPROM, uint8_t(data >> 8))
        && writeByte(addressI2C, addressEEPROM + 1, uint8_t(data));
}

bool writePage(int device, unsigned int address, const uint8_t* data, uint8_t length, Service service) {
    if (!data || !validRange(address, length) || (address % pageSize) + length > pageSize)
        return false;
    // Local to the synchronous EEPROM writer, never in the persistent DMS
    // object. No read/verify result is published by this transport.
    uint8_t frame[2 + pageSize] = {uint8_t(address >> 8), uint8_t(address)};
    for (uint8_t i = 0; i < length; ++i)
        frame[i + 2] = data[i];
    return writeFrame(device, frame, length + 2, service);
}

bool readBlock(int device, unsigned int address, uint8_t* data, uint8_t length, Service service) {
    if (!data || !validRange(address, length))
        return false;
    uint8_t bytes[] = {uint8_t(address >> 8), uint8_t(address)};
    TwiTransfer transfer;
    if (!writeWhenReady(transfer, device, bytes, sizeof(bytes), service))
        return false;
    const uint32_t now = HAL::timeInMilliseconds();
    return transfer.readBuffer(device, data, length, now)
        && waitBounded(transfer, now, service);
}

bool readWord(int addressI2C, unsigned int addressEEPROM, unsigned short& data) {
    uint8_t bytes[2];
    if (!readBlock(addressI2C, addressEEPROM, bytes, sizeof(bytes)))
        return false;
    data = (uint16_t(bytes[0]) << 8) | bytes[1];
    return true;
}

unsigned short readWord(int addressI2C, unsigned int addressEEPROM) {
    unsigned short data;
    return readWord(addressI2C, addressEEPROM, data) ? data : 0xffff;
}

} // namespace ExternalEeprom
