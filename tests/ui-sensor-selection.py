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
import sys
sys.dont_write_bytecode = True  # Preserve the exact CI checkout.
from fixtures.pid_menu_context import fixture_records, resolver_source, section, autotune_style_fragments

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
                 for name in ("CHOOSE_DMIN", "CHOOSE_DMAX", "CHOOSE_PIDMAX", "CHOOSE_SENSOR",
                               "CHOOSE_PID_ROBUST", "CHOOSE_PID_DYNAMIC"))

harness = r'''
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
#define PROGMEM
#define pgm_read_byte(p) (*(p))
#define pgm_read_word(p) (*(p))
#include "defs.inc"
#include "PidPower.h"
#include "TemperatureSensorCatalog.h"
#include "RMathBounds.h"
#include "UiSettingIncrement.h"
#include "UiInfoPages.h"
constexpr uint8_t NUM_TEMPERATURE_LOOPS = NUM_EXTRUDER + 1;
enum Event { Invalidate, Refresh, Store, Tune };
#include "pid-menu-records.inc"
std::vector<Event> events;
bool tuning;
unsigned storedHeater;
uint8_t storedType, storedPower, storedDrive;
bool storedMax;
float tuneTarget;
int tuneCycles, tuneMethod;
unsigned tuneHeater;
struct TemperatureController {
    uint8_t pwmIndex=0;
    #include "autotune-types.inc"
    uint8_t sensorType=0,pidDriveMin=0,pidDriveMax=0,pidMax=0;
    static bool autotuneActive() { return tuning; }
    void invalidatePidCalibration() { events.push_back(Invalidate); }
    void configureSensor(uint8_t type) { invalidatePidCalibration(); sensorType=type; }
    void updateTempControlVars() { events.push_back(Refresh); }
    bool adjustPidPowerLimit(int8_t increment);
    void autotunePID(AutotuneStyle);
    void autotunePID(float target,int cycles,bool write,AutotuneProfile profile);
};
#include "power.inc"
TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
void TemperatureController::autotunePID(float target,int cycles,bool write,AutotuneProfile profile) {
    assert(write && pwmIndex<NUM_TEMPERATURE_LOOPS && this==tempController[pwmIndex]);
    tuneTarget=target; tuneHeater=pwmIndex; tuneCycles=cycles; tuneMethod=int(profile);
    events.push_back(Tune);
}
#include "autotune-style.inc"
namespace EEPROM {
void storeDriveLimit(uint8_t heater,bool maximum,uint8_t value) {
    events.push_back(Store); storedHeater=heater; storedMax=maximum; storedDrive=value;
    assert(value==(maximum?controllers[heater].pidDriveMax:controllers[heater].pidDriveMin));
}
bool storePidCalibration(uint8_t heater) {
    events.push_back(Store); storedHeater=heater;
    storedType=controllers[heater].sensorType;
    storedPower=controllers[heater].pidMax;
    return true;
}
}
struct UIDisplay {
    uint8_t menuLevel=0,menuPos[6]={},confirmation_=0;
    UIMenu* menu[6]={};
    uint8_t pidMenuHeater() const;
    void changeHeaterSetting(int,int8_t);
    void finishAction(int);
    void exitmenu() { menuLevel=0; }
};
#include "pid-menu-context.inc"
#include "body.inc"
#include "pid-finish.inc"
void context(UIDisplay& ui, unsigned level, unsigned heater) {
    ui.menuLevel=level;
    for (auto& item:ui.menu) item=&fixtureUnrelatedMenu;
    for (auto& pos:ui.menuPos) pos=255; // Positions must not select a heater.
    if (level) ui.menu[level]=fixturePidMenu(heater);
    if (level<5) ui.menu[level+1]=fixturePidMenu(0); // stale popped page
}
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
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i) {
        controllers[i].pwmIndex=i; tempController[i]=&controllers[i];
    }
    UIDisplay ui;
    unsigned count=0;
    for(unsigned heater=0;heater<NUM_TEMPERATURE_LOOPS;++heater) {
        context(ui,1+heater,heater);
        for (bool maximum:{false,true}) {
            for (auto& c:controllers) { c.pidDriveMin=10; c.pidDriveMax=100; }
            events.clear();
            ui.changeHeaterSetting(maximum?UI_ACTION_CHOOSE_DMAX:UI_ACTION_CHOOSE_DMIN,1);
            assert(events==std::vector<Event>({Refresh,Store}));
            assert(storedHeater==heater && storedMax==maximum && storedDrive==(maximum?101:11));
            for (unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i) {
                assert(controllers[i].pidDriveMin==(10+(!maximum && i==heater)));
                assert(controllers[i].pidDriveMax==(100+(maximum && i==heater)));
            }
            ++count;
        }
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
            if(!tune && level && heater<NUM_TEMPERATURE_LOOPS)continue;
            tuning=tune;context(ui,level,heater);
            for(auto& c:controllers) { c.sensorType=3; c.pidDriveMin=10; c.pidDriveMax=100; c.pidMax=90; }
            events.clear();
            for(int action:{UI_ACTION_CHOOSE_SENSOR,UI_ACTION_CHOOSE_PIDMAX,UI_ACTION_CHOOSE_DMIN,UI_ACTION_CHOOSE_DMAX})
                ui.changeHeaterSetting(action,-1);
            assert(events.empty());
            for(auto& c:controllers)
                assert(c.sensorType==3 && c.pidDriveMin==10 && c.pidDriveMax==100 && c.pidMax==90);
            ++count;
        }
    tuning=false;
    // Confirm every heater/method at multiple depths. Invalid/missing context
    // and cancellation must never start tuning, even with a stale stack entry.
    for(unsigned level=0;level<6;++level)for(unsigned heater=0;heater<=NUM_TEMPERATURE_LOOPS;++heater)
        for(bool robust:{false,true})for(bool confirm:{false,true}) {
            context(ui,level,NUM_TEMPERATURE_LOOPS);
            if(level)ui.menu[level]=&fixturePidActionMenu;
            if(level>1)ui.menu[level-1]=fixturePidMenu(heater);
            ui.confirmation_=confirm;
            events.clear();
            ui.finishAction(robust?UI_ACTION_CHOOSE_PID_ROBUST:UI_ACTION_CHOOSE_PID_DYNAMIC);
            if(confirm && level>1 && heater<NUM_TEMPERATURE_LOOPS) {
                const bool bed=heater==NUM_EXTRUDER;
                assert(events==std::vector<Event>({Tune}) && tuneHeater==heater);
                assert(tuneTarget==(bed?60:210) && tuneCycles==(bed?16:10));
                assert(tuneMethod==(bed?2:0)+(robust?1:0));
                assert(ui.menuLevel==0 && ui.menuPos[0]==3);
            } else {
                assert(events.empty() && ui.menuLevel==level);
            }
            ++count;
        }
    std::cout << "UI sensor cycle: " << NUM_EXTRUDER << " tools, " << count
              << " cases PASS\n";
}
'''
with TemporaryDirectory(prefix="rfx-ui-sensor-") as temporary:
    path = Path(temporary)
    (path / "defs.inc").write_text(defs + "\n")
    (path / "body.inc").write_text(body)
    (path / "pid-menu-records.inc").write_text(fixture_records(fw))
    (path / "pid-menu-context.inc").write_text(resolver_source(fw))
    types, style = autotune_style_fragments(fw)
    (path / "autotune-types.inc").write_text(types)
    (path / "autotune-style.inc").write_text(style)
    (path / "pid-finish.inc").write_text(
        "void UIDisplay::finishAction(int action){switch(action){\n"
        + section(source, "    case UI_ACTION_CHOOSE_PID_ROBUST:", "\n    }\n} // finishAction")
        + "\n default:assert(false);}}\n")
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
