#!/usr/bin/env python3
"""Replay the real DRV8711 translation unit with a host GPIO/HAL trace stub.

Run: python3 tests/drv8711-trace.py
CXX may select the host compiler. This is not an AVR cycle/timing measurement.
"""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STUB = r'''
#pragma once
#include <cstdint>
#include <vector>
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
using Event = std::array<int, 3>;
using Trace = std::vector<Event>;
static Trace actual;
#include "MotorWake.h"
MotorWake motorWake;
enum { X_SCS_PIN=1, Y_SCS_PIN, Z_SCS_PIN, O0_SCS_PIN, O1_SCS_PIN,
       DRV_RESET1, DRV_SCLK, DRV_SDATI, DRV_SDATO, DRV_FAULT,
       X_STALL_PIN, Y_STALL_PIN, Z_STALL_PIN, O0_STALL_PIN, O1_STALL_PIN };
#include "Constants.h"
#define EXTRUDER_CURRENT_PAUSED 32
#define RF_MICRO_STEPS_XY 32
#define RF_MICRO_STEPS_E 64
#define MOTOR_CURRENT_NORMAL { 10, 20, 30, 40, 50 }
#define MOTOR_CURRENT_MAX { 100, 110, 120, 130, 140 }
#define MOTOR_CURRENT_MIN EXTRUDER_CURRENT_PAUSED
#define LOW 0
#define HIGH 1
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { actual.push_back({0, Number, value}); }
    static void high() { write(true); }
    static void low() { write(false); }
    static void setOutput() { actual.push_back({1, Number, 0}); }
};
}
#define PSTR(x) x
struct HAL { static void delayMicroseconds(int us) { actual.push_back({2, us, 0}); } };
struct InterruptProtectedBlock {
    bool active = true;
    InterruptProtectedBlock() { actual.push_back({3, 0, 0}); }
    void unprotect() { assert(active); active = false; actual.push_back({4, 0, 0}); }
    ~InterruptProtectedBlock() { if (active) unprotect(); }
};
struct Printer {
    static bool debugInfo() { return false; }
};
struct Com { template<typename T> static void printF(const char*, T) {} template<typename T> static void printFLN(const char*, T) {} };
'''
HARNESS = r'''
#include "Drv8711.cpp"
static Trace expected;
void writePin(int p, int v) { expected.push_back({0,p,v}); }
void output(int p) { expected.push_back({1,p,0}); }
void delay(int us) { expected.push_back({2,us,0}); }
void guard() { expected.push_back({3,0,0}); }
void restore() { expected.push_back({4,0,0}); }
void select(int p, int on) { guard(); writePin(p,on); restore(); }
void enable(int p) { select(p,1); }
void enableAll() { for (int p=5;p>=1;--p) enable(p); }
void disableAll() { for (int p=5;p>=1;--p) select(p,0); }
void configureSelects() {
    for (int p=5;p>=1;--p) { guard(); writePin(p,0); output(p); restore(); }
}
void tx(unsigned word) {
    for (unsigned mask=0x8000; mask; mask>>=1) {
        writePin(DRV_SDATI, !!(word&mask));
        writePin(DRV_SCLK,1); writePin(DRV_SCLK,0);
    }
}
void adjust(int p, int mode) {
    enable(p); tx(0x0e01 + 8*std::min(mode,8)); select(p,0);
}
void configureBus() {
    writePin(DRV_SCLK,0); output(DRV_SCLK);
    writePin(DRV_SDATI,0); output(DRV_SDATI);
}
void current(int p, int level) {
    if (p<1 || p>5) return;
    enable(p);
    tx(0x1100+level);
    select(p,0);
}
void check(const char* name) {
    if (actual != expected) {
        size_t i=0;
        while (i<actual.size() && i<expected.size() && actual[i]==expected[i]) ++i;
        std::fprintf(stderr,"%s: mismatch at event %zu (actual %zu, expected %zu)\n",name,i,actual.size(),expected.size());
        std::abort();
    }
    actual.clear(); expected.clear();
}
int main() {
    using Drv8711::MicrostepGroup;
    using Drv8711::MicrostepMode;
    for (unsigned n=0;n<=65535;++n) {
        const unsigned expectedMode=n==16?4:n==32?5:n==64?6:0;
        assert(Drv8711::modeValue(Drv8711::modeFromMicrosteps(n))==expectedMode);
    }
    for (unsigned m=0;m<256;++m) {
        assert(Drv8711::validMicrostepMode(m)==(m>=4 && m<=6));
        if(m>=4 && m<=6)
            assert(Drv8711::microstepsFromMode(static_cast<MicrostepMode>(m))==(1u<<m));
    }
    static_assert(fixedZMicrosteps==16, "physical Z resolution");
    static_assert(Drv8711::channelCount==5, "five physical channels");
    static_assert(Drv8711::minimumCurrent==32, "unchanged minimum");
    for (uint8_t axis=0;axis<5;++axis) {
        assert(Drv8711::factoryCurrent(axis)==10*(axis+1));
        assert(Drv8711::maximumCurrent(axis)==100+10*axis);
        assert(static_cast<uint8_t>(channelForAxis(axis))==axis+1);
    }
    for (unsigned d=0;d<256;++d) {
        const auto channel = static_cast<Channel>(d);
        setChipSelect<true>(channel); if (d>=1 && d<=5) enable(d); check("enable");
        setChipSelect<false>(channel); if (d>=1 && d<=5) select(d,0); check("disable");

    }
    setChipSelect<true, true>(Channel::E1); enableAll(); check("enable all");
    setChipSelect<false, true>(Channel::E1); disableAll(); check("disable all");
    for (unsigned w: {0u,1u,0x8000u,0xa55au,0xffffu}) { drv8711Transmit(w); tx(w); check("tx"); }
    for (auto group : {MicrostepGroup::XY, MicrostepGroup::E}) {
        const auto other=group==MicrostepGroup::XY?MicrostepGroup::E:MicrostepGroup::XY;
        const int first=group==MicrostepGroup::XY?1:4;
        for (int start=4;start<=6;++start) {
            Drv8711::setMicrostepMode(group,static_cast<MicrostepMode>(start));
            adjust(first,start); adjust(first+1,start); check("set initial group");
            for (int m=0;m<256;++m) {
                const auto before=Drv8711::microstepMode(group);
                const auto unaffected=Drv8711::microstepMode(other);
                const auto requested=static_cast<MicrostepMode>(m);
                Drv8711::setMicrostepMode(group,requested);
                if (m>=4 && m<=6) {
                    adjust(first,m); adjust(first+1,m);
                    assert(Drv8711::microstepMode(group)==requested);
                } else assert(Drv8711::microstepMode(group)==before);
                assert(Drv8711::microstepMode(other)==unaffected);
                check("group writes only its two physical channels");
                Drv8711::setMicrostepMode(group,static_cast<MicrostepMode>(start));
                adjust(first,start); adjust(first+1,start); check("restore initial group");
            }
        }
    }
    for (int d=1;d<=5;++d) {
        for (int level=0;level<256;++level) {
            Drv8711::setConfiguredCurrent(d-1,level);
            assert(Drv8711::configuredCurrent(d-1)==level && Drv8711::effectiveCurrent(d-1)==level);
            current(d,level); check("configured current");
        }
    }
    Drv8711::setExtruderStandby(true);
    for (int i=0;i<NUM_EXTRUDER;++i) current(4+i,32);
    check("standby on fitted tools");
    for (int i=0;i<NUM_EXTRUDER;++i) {
        Drv8711::setConfiguredCurrent(E_AXIS+i,105-i);
        assert(Drv8711::configuredCurrent(E_AXIS+i)==105-i);
        assert(Drv8711::effectiveCurrent(E_AXIS+i)==32);
    }
    Drv8711::setExtruderStandby(true);
    check("editing a standby current emits no normal torque write");
    Drv8711::setConfiguredCurrent(X_AXIS,101);
    current(1,101); check("independent X current");
    Drv8711::setExtruderStandby(false);
    for (int i=0;i<NUM_EXTRUDER;++i) current(4+i,105-i);
    check("restore latest normal settings");
    Drv8711::setExtruderStandby(false);
    check("standby release is idempotent");
    motorWake.afterAsserted(0x1f,0);
    motorWake.service(27);
    assert(motorWake.readyFor(0x1f));
    Drv8711::initialize();
    assert(motorWake.awakeMask()==0 && motorWake.readyMask()==0);
    writePin(DRV_RESET1,0); output(DRV_RESET1); configureBus(); configureSelects();
    for (int p=DRV_SDATO;p<=O1_STALL_PIN;++p) writePin(p,1);
    writePin(DRV_RESET1,1); delay(5000); writePin(DRV_RESET1,0); delay(5000);
    const int modes[]={5,5,4,6,6};
    assert(Drv8711::microstepMode(MicrostepGroup::XY)==MicrostepMode::Steps32);
    assert(Drv8711::microstepMode(MicrostepGroup::E)==MicrostepMode::Steps64);
    for (int p=1;p<=5;++p) adjust(p,modes[p-1]);
    const unsigned words[]={0x2020,0x4504,0x583c,0x60f0,0x7000};
    for (unsigned w:words) { enableAll(); tx(w); disableAll(); }
    for (int p=1;p<=5;++p) {
        assert(Drv8711::configuredCurrent(p-1)==10*p);
        if (p<=3+NUM_EXTRUDER) current(p,10*p);
    }
    check("init including BLANK omission");
    std::printf("DRV8711 trace passed: NUM_EXTRUDER=%d\n",NUM_EXTRUDER);
}
'''

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / 'Repetier.h').write_text(STUB)
    (work / 'Drv8711.cpp').write_bytes((ROOT / 'Repetier/Drv8711.cpp').read_bytes())
    (work / 'replay.cpp').write_text(HARNESS)
    for n in (1, 2):
        exe = work / 'replay'
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-fsigned-char',
                        f'-DNUM_EXTRUDER={n}', '-I', str(ROOT / 'Repetier'), str(work / 'replay.cpp'), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
