#!/usr/bin/env python3
"""Exercise the actual panel sensor and heater-power edits.

The independent adjacency pairs specify the existing user-visible sensor cycle.
Also check its admission guards and invalidate-before-persist ordering.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

fw = Path(__file__).resolve().parents[1] / "Repetier"
source = (fw / "UiSettings.cpp").read_text()
header = (fw / "Ui.h").read_text()
start = source.index("__attribute__((noinline)) void UIDisplay::changeHeaterSetting(")
opening = source.index("{", start)
depth = 1
end = opening + 1
while depth:
    depth += (source[end] == "{") - (source[end] == "}")
    end += 1
body = source[start:end]
control = (fw / "TemperatureControl.cpp").read_text()
power = control[control.index("bool TemperatureController::adjustPidPowerLimit("):
                control.index("void TemperatureController::invalidatePidCalibration(")]
defs = "\n".join(re.search(r"^constexpr int UI_ACTION_" + name + r" = \d+;", header, re.M)[0]
                 for name in ("CHOOSE_DMIN", "CHOOSE_DMAX", "CHOOSE_PIDMAX", "CHOOSE_SENSOR"))
increment = re.search(r"^#define INCREMENT_MIN_MAX[^\n]+", source, re.M)[0]

harness = r'''
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
#define PROGMEM
#define pgm_read_byte(p) (*(p))
#include "defs.inc"
#include "PidPower.h"
#include "TemperatureSensorCatalog.h"
template<class T, class L, class H> T constrain(T v,L lo,H hi) {
    return v < lo ? lo : v > hi ? hi : v;
}
constexpr uint8_t NUM_TEMPERATURE_LOOPS = NUM_EXTRUDER + 1;
enum Event { Invalidate, Refresh, Store };
std::vector<Event> events;
bool tuning;
unsigned storedHeater;
uint8_t storedType, storedPower;
struct TemperatureController {
    uint8_t sensorType=0,pidDriveMin=0,pidDriveMax=0,pidMax=0;
    static bool autotuneActive() { return tuning; }
    void invalidatePidCalibration() { events.push_back(Invalidate); }
    void configureSensor(uint8_t type) { invalidatePidCalibration(); sensorType=type; }
    void updateTempControlVars() { events.push_back(Refresh); }
    bool adjustPidPowerLimit(int8_t increment);
};
#include "power.inc"
TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
namespace EEPROM {
void storeDriveLimit(uint8_t,bool,uint8_t) { assert(false); }
void storePidCalibration(uint8_t heater) {
    events.push_back(Store); storedHeater=heater;
    storedType=controllers[heater].sensorType;
    storedPower=controllers[heater].pidMax;
}
}
struct UIDisplay {
    uint8_t menuLevel=4,menuPos[6]={};
    void changeHeaterSetting(int,int8_t);
};
#include "body.inc"
struct Edge { uint8_t from,to; };
constexpr Edge forward[]={{3,8},{8,13},{13,1},{1,3}};
constexpr Edge backward[]={{3,1},{1,13},{13,8},{8,3}};
uint8_t expected(uint8_t current,bool bed,int increment) {
    if(bed) return current==3 ? 4 : 3;
    const Edge* edges=increment>0 ? forward : backward;
    for(unsigned i=0;i<4;++i) if(edges[i].from==current) return edges[i].to;
    return 3;
}
int main() {
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)tempController[i]=&controllers[i];
    UIDisplay ui;
    unsigned count=0;
    for(unsigned heater=0;heater<NUM_TEMPERATURE_LOOPS;++heater) {
        ui.menuPos[3]=heater;
        struct PowerEdit { uint8_t before; int8_t delta; uint8_t after; };
        for (auto edit : {PowerEdit{0,-1,0}, {0,0,0}, {0,1,40},
                          {40,-1,40}, {40,0,40}, {40,1,41}, {41,-1,40},
                          {42,-7,40}, {200,100,255}, {255,1,255}}) {
            for (auto& c:controllers) c.pidMax=90;
            controllers[heater].pidMax=edit.before;
            events.clear();
            ui.changeHeaterSetting(UI_ACTION_CHOOSE_PIDMAX, edit.delta);
            assert(controllers[heater].pidMax==edit.after);
            if (edit.before==edit.after) assert(events.empty());
            else {
                assert(events==std::vector<Event>({Invalidate,Refresh,Store}));
                assert(storedHeater==heater && storedPower==edit.after);
            }
            for (unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)
                if(i!=heater)assert(controllers[i].pidMax==90);
            ++count;
        }
        for(unsigned current=0;current<256;++current) {
            for(int increment=-128;increment<=127;++increment) {
                for(auto& c:controllers)c.sensorType=200;
                controllers[heater].sensorType=current;
                events.clear();
                ui.changeHeaterSetting(UI_ACTION_CHOOSE_SENSOR,int8_t(increment));
                const auto next=expected(current,heater==NUM_EXTRUDER,increment);
                assert(controllers[heater].sensorType==next);
                if(next==current)assert(events.empty());
                else {
                    assert(events==std::vector<Event>({Invalidate,Store}));
                    assert(storedHeater==heater && storedType==next);
                }
                for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)
                    if(i!=heater)assert(controllers[i].sensorType==200);
                ++count;
            }
        }
    }
    for(bool tune:{false,true})for(unsigned level=0;level<6;++level)
        for(unsigned heater=0;heater<=NUM_TEMPERATURE_LOOPS;++heater) {
            if(!tune && level==4 && heater<NUM_TEMPERATURE_LOOPS)continue;
            tuning=tune;ui.menuLevel=level;ui.menuPos[3]=heater;
            for(auto& c:controllers)c.sensorType=3;
            events.clear();ui.changeHeaterSetting(UI_ACTION_CHOOSE_SENSOR,1);
            assert(events.empty());
            ui.changeHeaterSetting(UI_ACTION_CHOOSE_PIDMAX,-1);
            assert(events.empty());
            for(auto& c:controllers)assert(c.sensorType==3);
            ++count;
        }
    std::cout << "UI sensor cycle: " << NUM_EXTRUDER << " tools, " << count
              << " cases PASS\n";
}
'''
with TemporaryDirectory(prefix="rfx-ui-sensor-") as temporary:
    path = Path(temporary)
    (path / "defs.inc").write_text(defs + "\n" + increment)
    (path / "body.inc").write_text(body)
    (path / "power.inc").write_text(power)
    (path / "test.cpp").write_text(harness)
    for tools in (1, 2):
        exe = path / "test"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O1",
                        "-Wall", "-Wextra", "-Werror", "-fno-pie", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        f"-DNUM_EXTRUDER={tools}", "-I", str(fw), str(path / "test.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=20,
                       env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
