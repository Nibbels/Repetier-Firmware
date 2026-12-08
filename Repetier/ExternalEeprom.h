#pragma once

#include <stdint.h>

namespace ExternalEeprom {

constexpr uint16_t capacity = 32768;
constexpr uint8_t pageSize = 64;
// Board identification runs before runtime maintenance is enabled.
enum class Service : uint8_t { None, Mesh };
// A read is bounded to one page of bytes; it may cross a page boundary.
// A page write may not cross a physical programming-page boundary.
// Success means the EEPROM is ready, not that its data was verified.
bool readBlock(int device, unsigned int address, uint8_t* data, uint8_t length, Service service = Service::None);
bool writePage(int device, unsigned int address, const uint8_t* data, uint8_t length, Service service = Service::None);

bool writeByte(int device, unsigned int address, unsigned char value);
bool writeWord(int device, unsigned int address, unsigned short value);
bool readWord(int device, unsigned int address, unsigned short& value);
// The convenience overload returns 0xffff when the chip cannot be read.
unsigned short readWord(int device, unsigned int address);

} // namespace ExternalEeprom

