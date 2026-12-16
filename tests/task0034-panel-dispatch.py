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
fast = section(ui, "bool UIDisplay::needsFastKeyService(", "} // fastAction") + "}\n"
panel_timing = section(ui, "// Panel input and status-page timing.", "bool UIMenuEntry::showEntry()")
assert "accessPanel" not in system
assert "executeRemoteAction" not in header

source = r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include "PanelJogKeys.h"
using millis_t = uint32_t;
constexpr uint8_t UI_FLAG_SLOW_ACTION_RUNNING = 4;
constexpr uint8_t UI_FLAG_HOMING = 8;
constexpr uint8_t OTHER_TEST_FLAG = 16;
''' + panel_timing + r'''
static_assert(statusPageRedrawMs == 4000 && keyDebounceMs == 10 &&
              keyFirstRepeatMs == 500 && keyRepeatReductionMs == 50 && keyMinRepeatMs == 50,
              "unchanged panel timing policy");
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
    struct { bool locked=false; bool emergencyLocked() { return locked; } bool externalChangesBlocked() const { return locked; } } printJob;
    void allowMovement() {}
}
static int ui_menu_message;
struct UIDisplay {
    volatile uint8_t flags=0x80;
    int lastButtonAction=1001,lastAction=0,repeatDuration=0,activeAction=0;
    millis_t lastButtonStart=0,nextRepeat=0,autoReturnTime_=0,lastSwitch=0,lastRefresh=0;
    millis_t acceptedButtonStart_=0;
    int16_t physicalKey=0;
    PanelJogKeys jogKeys_;
    bool serviceMaintenanceKeys(int,uint32_t){return false;}
    bool maintenanceOpen()const{return false;}
    int16_t ui_check_keys()const { return physicalKey; }
    void recordButtonEdge(int16_t, int16_t);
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

static void statusPageTiming() {
    UIDisplay u;
    u.lastButtonAction=0;
    u.lastSwitch=1000;
    u.lastRefresh=5000;
    HAL::now=5000; u.slowAction(); assert(!u.refreshes);
    HAL::now=5001; u.slowAction(); assert(u.refreshes==1 && u.lastSwitch==5001);
    HAL::now=6000; u.slowAction(); assert(u.refreshes==1);
    HAL::now=6001; u.slowAction(); assert(u.refreshes==2);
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
            // Homing is a separate, idempotent scope-owned flag. Inner
            // scopes preserve inherited ownership and unrelated updates.
            for (bool exclude : {false,true}) {
                u.flags=uint8_t(f);
                {
                    UIDisplay::ScopedActionExclusion outer(u,exclude);
                    const unsigned actionFlags=f|(exclude?UI_FLAG_SLOW_ACTION_RUNNING:0);
                    assert(u.flags==actionFlags);
                    {
                        UIDisplay::ScopedActionExclusion homing(u);
                        homing.markHoming(); homing.markHoming();
                        assert(u.flags==(actionFlags|UI_FLAG_SLOW_ACTION_RUNNING|UI_FLAG_HOMING));
                        u.slowAction(); assert(u.calls==0 && irq==enabled);
                        {
                            UIDisplay::ScopedActionExclusion nested(u,false);
                            nested.markHoming();
                            u.flags^=OTHER_TEST_FLAG;
                        }
                        assert(u.flags==((actionFlags^OTHER_TEST_FLAG)|UI_FLAG_SLOW_ACTION_RUNNING|UI_FLAG_HOMING));
                    }
                    assert(u.flags==(actionFlags^OTHER_TEST_FLAG));
                }
                assert(u.flags==(f^OTHER_TEST_FLAG) && irq==enabled);
            }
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
    statusPageTiming();
}
'''
with tempfile.TemporaryDirectory() as tmp:
    cpp=Path(tmp)/"test.cpp"
    exe=Path(tmp)/"test"
    cpp.write_text(source)
    for defs in ([],):
        subprocess.run(["g++", "-std=c++11", "-Wall", "-Wextra", "-Werror", *defs,
                        "-I", str(SRC), str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
print("Task0034 local panel dispatch exclusion: PASS (IRQ exclusion, terminal admission, re-press, direction, 21s held key and rollover)")


# Integrate the actual GPIO scanner, timestamped gestures, foreground key
# dispatcher and maintenance page lifecycle against a one-slot motion model.
def end_function(first, end):
    return section(ui, first, end) + "}\n"

jog_bodies = (
    end_function("int16_t UIDisplay::ui_check_keys(", "} // ui_check_keys")
    + section(ui, "void UIDisplay::captureJogOrigin()", "uint8_t UIDisplay::pidMenuHeater() const")
    + section(ui, "void UIDisplay::pushMenu(", "// The durable acknowledgment")
    + end_function("void UIDisplay::exitmenu()", "} // unlock")
    + section(ui, "static bool isPanelExtrusionKey(", "// Actions are events")
    + end_function("void UIDisplay::executeAction(", "} // executeAction")
    + section(ui, "static int8_t maintenanceDirection(", "void UIDisplay::slowAction()")
    + slow + end_function("__attribute__((noinline)) void UIDisplay::recordButtonEdge(", "} // fastAction")
)
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / "panel-jog-production.inc").write_text(jog_bodies)
    (work / "menu-delay.inc").write_text(section(header, "    static constexpr millis_t menuAutoReturnDelayMs", "    millis_t autoReturnTime_"))
    defs = header
    labels = re.findall(r"^constexpr int (?:UI_ACTION_\w+|UI_FLAG_SLOW_ACTION_RUNNING) = \d+;", defs, re.M)
    (work / "panel-jog-defs.inc").write_text('#include "UiInfoPages.h"\n' + panel_timing + "\n".join(labels) + "\n")
    exe = work / "jog"
    subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(SRC), "-I", str(work), str(Path(__file__).with_name("panel-jog-keys.cpp")),
                    "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print("Maintenance GPIO/gesture/page handoff: PASS")
