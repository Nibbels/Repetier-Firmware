#!/usr/bin/env python3
"""Exercise the actual local panel dispatch exclusion, no AVR hardware."""
from pathlib import Path
import re
import subprocess
import tempfile

SRC = Path(__file__).resolve().parents[1] / "Repetier"
header = (SRC / "Ui.h").read_text()
ui = (SRC / "Ui.cpp").read_text()
system = (SRC / "GCodeSystem.cpp").read_text()

def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]

scope = section(header, "    class ScopedActionExclusion {", "    void slowAction();")
slow = section(ui, "void UIDisplay::slowAction() {", "} // slowAction") + "}\n"
fast = section(ui, "bool UIDisplay::needsFastKeyService(", "int UIDisplay::activeButton()") + section(ui, "void UIDisplay::fastAction()", "} // fastAction") + "}\n"
config = (SRC / "Configuration.h").read_text()
key_timing = "\n".join(re.findall(r"^#define UI_KEY_\w+\s+\d+", config, re.M))
assert "accessPanel" not in system
assert "executeRemoteAction" not in header

source = r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
using millis_t = uint32_t;
constexpr uint8_t UI_FLAG_SLOW_ACTION_RUNNING = 4;
constexpr uint8_t OTHER_TEST_FLAG = 8;
''' + key_timing + r'''
constexpr unsigned UI_PAGES_DURATION = 5000;
constexpr int UI_COLS=20;
static bool irq = true;
struct InterruptProtectedBlock {
    bool saved = irq;
    InterruptProtectedBlock() { protect(); }
    void protect() { irq=false; }
    void unprotect() { irq=saved; }
    ~InterruptProtectedBlock() { irq=saved; }
};
namespace HAL { millis_t now=100; millis_t timeInMilliseconds() { return now; } }
namespace PrintLine {
    bool hasStoppableDirectMove() { return false; }
    void stopDirectMove() { assert(false); }
}
namespace Printer {
    struct { bool locked=false; bool emergencyLocked() { return locked; } } printJob;
    void allowMovement() {}
}
static int ui_menu_message;
struct UIDisplay {
    volatile uint8_t flags=0x80;
    int lastButtonAction=1001,lastAction=0,repeatDuration=0,activeAction=0;
    millis_t lastButtonStart=0,nextRepeat=0,autoReturnTime_=0,lastSwitch=0,lastRefresh=0;
    millis_t acceptedButtonStart_=0;
    int16_t physicalKey=0, jogButtonAction=0;
    void ui_check_keys(int16_t& action) { action=physicalKey; }
    void fastAction();
    bool needsFastKeyService(millis_t now) const;
    uint8_t menuLevel=0;
    void* menu[6]{};
    bool autoReturnMessage_=false;
    unsigned calls=0, refreshes=0;
    int lastDispatched=0;
    bool expectedIrq=true;
    void exitmenu() { menuLevel=0; }
    void refreshPage() { ++refreshes; }
    void refreshEmergencyPage() { ++refreshes; }
    void slowAction();
    void executeAction(int action) {
        assert(flags & UI_FLAG_SLOW_ACTION_RUNNING);
        assert(irq==expectedIrq);
        const auto count=++calls;
        lastDispatched=action;
        slowAction();
        assert(flags & UI_FLAG_SLOW_ACTION_RUNNING);
        assert(calls==count);
        flags |= OTHER_TEST_FLAG;
        assert(irq==expectedIrq);
    }
''' + scope + r'''
};
''' + slow + fast + r'''
static void repeatKeys(millis_t start) {
    UIDisplay u;
    u.lastButtonAction=0;
    u.menuLevel=1; u.autoReturnTime_=start+30000;
    auto edge=[&](uint32_t t, int16_t action) {
        HAL::now=start+t; u.physicalKey=action; u.fastAction();
    };
    auto poll=[&](uint32_t t) { HAL::now=start+t; u.slowAction(); };
    edge(0,1); poll(1); poll(10); assert(!u.calls);
    poll(11); assert(u.calls==1 && u.lastDispatched==1);
    // Release and press the same key between foreground polls.
    edge(25,0); edge(60,1); poll(66); assert(u.calls==1);
    poll(71); assert(u.calls==2 && u.lastDispatched==1);
    // Change direction while held. Its first repeat gets the full initial delay.
    edge(74,2); poll(85); assert(u.calls==3 && u.lastDispatched==2);
    poll(584); assert(u.calls==3);
    uint32_t due=585;
    for (unsigned n=1; due<21000; ++n) {
        poll(due); assert(u.calls==3+n && u.lastDispatched==2);
        unsigned delay=n>=9 ? 50 : 500-50*n;
        poll(due+delay-1); assert(u.calls==3+n);
        assert(u.needsFastKeyService(HAL::now));
        due+=delay;
    }
    const auto heldCalls=u.calls;
    edge(22000,0); poll(22001); poll(23000);
    assert(u.calls==heldCalls && !u.lastAction && u.menuLevel==1);
    poll(30001); assert(!u.menuLevel);
    assert(!u.needsFastKeyService(start+42001));
}

int main() {
    for (bool enabled : {false,true}) {
        irq=enabled;
        UIDisplay local;
        local.expectedIrq=enabled;
        local.slowAction();
        assert(local.calls==1 && local.lastDispatched==1001);
        assert(local.flags==(0x80|OTHER_TEST_FLAG));
        assert(local.lastAction==1001 && irq==enabled);
        // A host/scan homing scope excludes local
        // dispatch and restores only the bit that it acquired.
        for (unsigned f=0; f<256; ++f) {
            UIDisplay u;
            u.flags=uint8_t(f);
            {
                UIDisplay::ScopedActionExclusion outer(u);
                assert(u.flags==(f|UI_FLAG_SLOW_ACTION_RUNNING));
                u.slowAction();
                assert(u.calls==0 && irq==enabled);
                {
                    UIDisplay::ScopedActionExclusion inner(u);
                    u.flags^=OTHER_TEST_FLAG;
                }
                assert(u.flags==((f^OTHER_TEST_FLAG)|UI_FLAG_SLOW_ACTION_RUNNING));
            }
            assert(u.flags==(f^OTHER_TEST_FLAG) && irq==enabled);
        }
        UIDisplay busy;
        busy.flags|=UI_FLAG_SLOW_ACTION_RUNNING;
        busy.slowAction();
        assert(busy.calls==0 && busy.flags==(0x80|UI_FLAG_SLOW_ACTION_RUNNING));
        assert(irq==enabled);
        Printer::printJob.locked=true;
        busy.slowAction();
        assert(busy.refreshes==1 && busy.calls==0);
        assert(busy.flags==(0x80|UI_FLAG_SLOW_ACTION_RUNNING));
        Printer::printJob.locked=false;
    }
    irq=true;
    repeatKeys(100);
    repeatKeys(UINT32_MAX-400);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    cpp=Path(tmp)/"test.cpp"
    exe=Path(tmp)/"test"
    cpp.write_text(source)
    for defs in ([],):
        subprocess.run(["g++", "-std=c++11", "-Wall", "-Wextra", "-Werror", *defs,
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
print("Task0034 local panel dispatch exclusion: PASS (IRQ exclusion, terminal admission, re-press, direction, 21s held key and rollover)")

