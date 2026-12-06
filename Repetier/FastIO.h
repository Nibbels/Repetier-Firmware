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

#include <avr/io.h>
#include <stdint.h>

#if !defined(__AVR_ATmega2560__)
#error FastIO supports only the ATmega2560.
#endif

namespace Gpio {
namespace detail {

// ATmega2560 data-space addresses of PINx. DDRx and PORTx immediately
// follow PINx for each GPIO port, including the extended I/O ports.
// Keep one mapping for all Arduino Mega and RF extension pin numbers.
enum class Port : uint16_t {
    A = 0x20, B = 0x23, C = 0x26, D = 0x29,
    E = 0x2c, F = 0x2f, G = 0x32,
    H = 0x100, J = 0x103, K = 0x106, L = 0x109
};

// The AVR register is a volatile uint8_t lvalue. A host MMIO replay
// may supply the same lvalue interface without touching real hardware.
using Register = decltype(_SFR_MEM8(0));

template<Port P, uint8_t Bit>
struct PortPin {
    static_assert(Bit < 8, "GPIO bit out of range");
    static constexpr uint8_t bit = Bit;
    static constexpr uint8_t mask = uint8_t(1u << Bit);
    static constexpr uint16_t inputAddress = static_cast<uint16_t>(P);
    static constexpr uint16_t outputAddress = inputAddress + 2;
    static constexpr uint16_t ioAddress = outputAddress - 0x20;

    static inline __attribute__((always_inline)) Register inputRegister() {
        return _SFR_MEM8(inputAddress);
    }
    static inline __attribute__((always_inline)) Register outputRegister() {
        return _SFR_MEM8(outputAddress);
    }
    static inline __attribute__((always_inline)) Register directionRegister() {
        return _SFR_MEM8(inputAddress + 1);
    }
    static inline __attribute__((always_inline)) bool read() {
        return bool(inputRegister() & mask);
    }
    static inline __attribute__((always_inline)) void high() {
        outputRegister() |= mask;
    }
    static inline __attribute__((always_inline)) void low() {
        outputRegister() &= ~mask;
    }
    static inline __attribute__((always_inline)) void write(bool value) {
        if (value) high(); else low();
    }
    static inline __attribute__((always_inline)) void setInput() {
        directionRegister() &= ~mask;
    }
    static inline __attribute__((always_inline)) void setOutput() {
        directionRegister() |= mask;
    }
};

// GPIO primitives do not change IRQ state. The calling owner retains
// responsibility for serializing non-atomic shared-register updates.
} // namespace detail

// Deliberately incomplete for unsupported / absent (-1) pin numbers.
template<int Number> struct Pin;

template<> struct Pin<0> : detail::PortPin<detail::Port::E, 0> {};
template<> struct Pin<1> : detail::PortPin<detail::Port::E, 1> {};
template<> struct Pin<2> : detail::PortPin<detail::Port::E, 4> {};
template<> struct Pin<3> : detail::PortPin<detail::Port::E, 5> {};
template<> struct Pin<4> : detail::PortPin<detail::Port::G, 5> {};
template<> struct Pin<5> : detail::PortPin<detail::Port::E, 3> {};
template<> struct Pin<6> : detail::PortPin<detail::Port::H, 3> {};
template<> struct Pin<7> : detail::PortPin<detail::Port::H, 4> {};
template<> struct Pin<8> : detail::PortPin<detail::Port::H, 5> {};
template<> struct Pin<9> : detail::PortPin<detail::Port::H, 6> {};
template<> struct Pin<10> : detail::PortPin<detail::Port::B, 4> {};
template<> struct Pin<11> : detail::PortPin<detail::Port::B, 5> {};
template<> struct Pin<12> : detail::PortPin<detail::Port::B, 6> {};
template<> struct Pin<13> : detail::PortPin<detail::Port::B, 7> {};
template<> struct Pin<14> : detail::PortPin<detail::Port::J, 1> {};
template<> struct Pin<15> : detail::PortPin<detail::Port::J, 0> {};
template<> struct Pin<16> : detail::PortPin<detail::Port::H, 1> {};
template<> struct Pin<17> : detail::PortPin<detail::Port::H, 0> {};
template<> struct Pin<18> : detail::PortPin<detail::Port::D, 3> {};
template<> struct Pin<19> : detail::PortPin<detail::Port::D, 2> {};
template<> struct Pin<20> : detail::PortPin<detail::Port::D, 1> {};
template<> struct Pin<21> : detail::PortPin<detail::Port::D, 0> {};
template<> struct Pin<22> : detail::PortPin<detail::Port::A, 0> {};
template<> struct Pin<23> : detail::PortPin<detail::Port::A, 1> {};
template<> struct Pin<24> : detail::PortPin<detail::Port::A, 2> {};
template<> struct Pin<25> : detail::PortPin<detail::Port::A, 3> {};
template<> struct Pin<26> : detail::PortPin<detail::Port::A, 4> {};
template<> struct Pin<27> : detail::PortPin<detail::Port::A, 5> {};
template<> struct Pin<28> : detail::PortPin<detail::Port::A, 6> {};
template<> struct Pin<29> : detail::PortPin<detail::Port::A, 7> {};
template<> struct Pin<30> : detail::PortPin<detail::Port::C, 7> {};
template<> struct Pin<31> : detail::PortPin<detail::Port::C, 6> {};
template<> struct Pin<32> : detail::PortPin<detail::Port::C, 5> {};
template<> struct Pin<33> : detail::PortPin<detail::Port::C, 4> {};
template<> struct Pin<34> : detail::PortPin<detail::Port::C, 3> {};
template<> struct Pin<35> : detail::PortPin<detail::Port::C, 2> {};
template<> struct Pin<36> : detail::PortPin<detail::Port::C, 1> {};
template<> struct Pin<37> : detail::PortPin<detail::Port::C, 0> {};
template<> struct Pin<38> : detail::PortPin<detail::Port::D, 7> {};
template<> struct Pin<39> : detail::PortPin<detail::Port::G, 2> {};
template<> struct Pin<40> : detail::PortPin<detail::Port::G, 1> {};
template<> struct Pin<41> : detail::PortPin<detail::Port::G, 0> {};
template<> struct Pin<42> : detail::PortPin<detail::Port::L, 7> {};
template<> struct Pin<43> : detail::PortPin<detail::Port::L, 6> {};
template<> struct Pin<44> : detail::PortPin<detail::Port::L, 5> {};
template<> struct Pin<45> : detail::PortPin<detail::Port::L, 4> {};
template<> struct Pin<46> : detail::PortPin<detail::Port::L, 3> {};
template<> struct Pin<47> : detail::PortPin<detail::Port::L, 2> {};
template<> struct Pin<48> : detail::PortPin<detail::Port::L, 1> {};
template<> struct Pin<49> : detail::PortPin<detail::Port::L, 0> {};
template<> struct Pin<50> : detail::PortPin<detail::Port::B, 3> {};
template<> struct Pin<51> : detail::PortPin<detail::Port::B, 2> {};
template<> struct Pin<52> : detail::PortPin<detail::Port::B, 1> {};
template<> struct Pin<53> : detail::PortPin<detail::Port::B, 0> {};
template<> struct Pin<54> : detail::PortPin<detail::Port::F, 0> {};
template<> struct Pin<55> : detail::PortPin<detail::Port::F, 1> {};
template<> struct Pin<56> : detail::PortPin<detail::Port::F, 2> {};
template<> struct Pin<57> : detail::PortPin<detail::Port::F, 3> {};
template<> struct Pin<58> : detail::PortPin<detail::Port::F, 4> {};
template<> struct Pin<59> : detail::PortPin<detail::Port::F, 5> {};
template<> struct Pin<60> : detail::PortPin<detail::Port::F, 6> {};
template<> struct Pin<61> : detail::PortPin<detail::Port::F, 7> {};
template<> struct Pin<62> : detail::PortPin<detail::Port::K, 0> {};
template<> struct Pin<63> : detail::PortPin<detail::Port::K, 1> {};
template<> struct Pin<64> : detail::PortPin<detail::Port::K, 2> {};
template<> struct Pin<65> : detail::PortPin<detail::Port::K, 3> {};
template<> struct Pin<66> : detail::PortPin<detail::Port::K, 4> {};
template<> struct Pin<67> : detail::PortPin<detail::Port::K, 5> {};
template<> struct Pin<68> : detail::PortPin<detail::Port::K, 6> {};
template<> struct Pin<69> : detail::PortPin<detail::Port::K, 7> {};
template<> struct Pin<80> : detail::PortPin<detail::Port::J, 2> {};
template<> struct Pin<81> : detail::PortPin<detail::Port::J, 4> {};
template<> struct Pin<82> : detail::PortPin<detail::Port::J, 5> {};
template<> struct Pin<83> : detail::PortPin<detail::Port::J, 6> {};
template<> struct Pin<84> : detail::PortPin<detail::Port::J, 7> {};
template<> struct Pin<85> : detail::PortPin<detail::Port::H, 7> {};
template<> struct Pin<86> : detail::PortPin<detail::Port::H, 2> {};
template<> struct Pin<90> : detail::PortPin<detail::Port::E, 7> {};
template<> struct Pin<91> : detail::PortPin<detail::Port::E, 2> {};
template<> struct Pin<92> : detail::PortPin<detail::Port::D, 4> {};
template<> struct Pin<93> : detail::PortPin<detail::Port::D, 5> {};
template<> struct Pin<94> : detail::PortPin<detail::Port::D, 6> {};
template<> struct Pin<95> : detail::PortPin<detail::Port::G, 3> {};
template<> struct Pin<96> : detail::PortPin<detail::Port::G, 4> {};
template<> struct Pin<97> : detail::PortPin<detail::Port::E, 6> {};
template<> struct Pin<98> : detail::PortPin<detail::Port::J, 3> {};

} // namespace Gpio

// Temporary source adapters for the staged call-site migration.
// No duplicate register mapping or execution implementation.
#ifndef MASK
#define MASK(PIN) (1 << PIN)
#endif
#define READ(IO) Gpio::Pin<(IO)>::read()
#define WRITE(IO, v) Gpio::Pin<(IO)>::write(v)
#define SET_INPUT(IO) Gpio::Pin<(IO)>::setInput()
#define SET_OUTPUT(IO) Gpio::Pin<(IO)>::setOutput()
#define PULLUP(IO, v) Gpio::Pin<(IO)>::write(v)
#define IO_PORT(IO) Gpio::Pin<(IO)>::outputRegister()
#define IO_BIT(IO) Gpio::Pin<(IO)>::bit
