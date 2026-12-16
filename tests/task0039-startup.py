#!/usr/bin/env python3
"""Replay the actual application peripheral initializer against W1C MMIO.

This checks ordering and the reset/boot-handoff register contract, not
electrical pin bias, asynchronous Timer2, oscillator/fuse faults or timing.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "Repetier/FirmwareMain.cpp").read_text()
start = source.index("void initializeAvrPeripherals()")
actual = source[start:].replace("int main()", "int firmwareMain()", 1)
PROGRAM = r"""
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
#include <utility>
#include <initializer_list>
using Write = std::pair<std::string, unsigned>;
std::vector<Write> writes;
bool irq;
struct Register {
    const char* name;
    unsigned value = 0;
    unsigned w1c;
    Register(const char* n, unsigned mask=0) : name(n), w1c(mask) {}
    Register& operator=(unsigned bits) {
        assert(!irq);
        writes.emplace_back(name, bits);
        value = (bits & ~w1c) | (value & w1c & ~bits);
        return *this;
    }
};
#define _BV(n) (1u << (n))
#define TREG(n) \
    Register TIMSK##n("TIMSK" #n), TCCR##n##A("TCCR" #n "A"), \
        TCCR##n##B("TCCR" #n "B"), TCNT##n("TCNT" #n); \
    Register TIFR##n("TIFR" #n, 0xff); \
    enum {TOV##n=0, OCF##n##A=1, OCF##n##B=2, OCF##n##C=3, ICF##n=5, \
          CS##n##0=0, CS##n##1=1, CS##n##2=2, WGM##n##0=0}
TREG(0); TREG(1); TREG(2); TREG(3); TREG(4); TREG(5);
Register TCCR1C("TCCR1C"), TCCR3C("TCCR3C"), TCCR4C("TCCR4C"), TCCR5C("TCCR5C");
Register OCR0B("OCR0B");
Register ADCSRA("ADCSRA", 0x10), UCSR0B("UCSR0B");
enum { TOIE0=0, ADEN=7, ADIF=4, ADPS2=2, ADPS1=1, ADPS0=0 };
void cli() { irq=false; writes.emplace_back("CLI", 0); }
std::vector<Register*> registers = {
    &TIMSK0,&TCCR0A,&TCCR0B,&TCNT0,&OCR0B,&TIFR0,
    &TIMSK1,&TCCR1A,&TCCR1B,&TCCR1C,&TCNT1,&TIFR1,
    &TIMSK2,&TCCR2A,&TCCR2B,&TCNT2,&TIFR2,
    &TIMSK3,&TCCR3A,&TCCR3B,&TCCR3C,&TCNT3,&TIFR3,
    &TIMSK4,&TCCR4A,&TCCR4B,&TCCR4C,&TCNT4,&TIFR4,
    &TIMSK5,&TCCR5A,&TCCR5B,&TCCR5C,&TCNT5,&TIFR5,
    &ADCSRA,&UCSR0B
};
const std::vector<Write> expected = {
    {"CLI",0}, {"TIMSK0",0}, {"TCCR0B",0}, {"TCCR0A",0}, {"TCNT0",0}, {"OCR0B",159}, {"TIFR0",7},
    {"TIMSK1",0}, {"TCCR1B",0}, {"TCCR1A",0}, {"TCCR1C",0}, {"TCNT1",0}, {"TIFR1",47}, {"TCCR1A",1}, {"TCCR1B",3},
    {"TIMSK2",0}, {"TCCR2B",0}, {"TCCR2A",0}, {"TCNT2",0}, {"TIFR2",7}, {"TCCR2A",1}, {"TCCR2B",4},
    {"TIMSK3",0}, {"TCCR3B",0}, {"TCCR3A",0}, {"TCCR3C",0}, {"TCNT3",0}, {"TIFR3",47}, {"TCCR3A",1}, {"TCCR3B",3},
    {"TIMSK4",0}, {"TCCR4B",0}, {"TCCR4A",0}, {"TCCR4C",0}, {"TCNT4",0}, {"TIFR4",47}, {"TCCR4A",1}, {"TCCR4B",3},
    {"TIMSK5",0}, {"TCCR5B",0}, {"TCCR5A",0}, {"TCCR5C",0}, {"TCNT5",0}, {"TIFR5",47}, {"TCCR5A",1}, {"TCCR5B",3},
    {"ADCSRA",0x97}, {"UCSR0B",0}, {"TCCR0B",3}, {"TIMSK0",1}
};
unsigned phase;
namespace Printer {
void setup() {
    assert(!irq && writes==expected && phase==0);
    assert(TIMSK0.value==1 && TCCR0A.value==0 && TCCR0B.value==3 && TCNT0.value==0);
    assert(!(TIFR0.value & 7));
    assert(TIMSK1.value==0 && TIMSK2.value==0 && TIMSK3.value==0 && TIMSK4.value==0 && TIMSK5.value==0);
    assert(ADCSRA.value==0x87 && UCSR0B.value==0);
    phase=1;
}
}
void initRF() { assert(phase==1); phase=2; }
struct End {};
namespace Commands {
void commandLoop() {
    assert(phase>=2 && writes==expected);
    if (++phase==5) throw End{};
}
}
#include "actual.inc"
int main() {
    for (unsigned pattern=0; pattern<256; ++pattern) {
        for (auto r : registers) r->value=pattern;
        for (bool inheritedIrq : {false,true}) {
            irq=inheritedIrq;
            phase=0;
            writes.clear();
            try { firmwareMain(); assert(false); }
            catch (const End&) { assert(phase==5); }
        }
    }
}
"""
with TemporaryDirectory(prefix="rfx-native-startup-") as directory:
    build = Path(directory)
    (build / "actual.inc").write_text(actual)
    (build / "test.cpp").write_text(PROGRAM)
    exe = build / "test"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=gnu++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", str(build / "test.cpp"),
                    "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
