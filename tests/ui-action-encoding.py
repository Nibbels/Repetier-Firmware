#!/usr/bin/env python3
"""CU-026: panel sentinel, snapshot/IRQ race and direct menu admission."""
from pathlib import Path
import os
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def replay():
    header, ui = ((FW / name).read_text() for name in ("Ui.h", "Ui.cpp"))
    ids = "\n".join(re.findall(r"^constexpr int (?:UI_ACTION_\w+|UI_FLAG_SLOW_ACTION_RUNNING) = \d+;", header, re.M))
    delay = re.search(r"static constexpr millis_t menuAutoReturnDelayMs = \d+;", header)[0]
    bodies = (section(ui, "// Panel input and status-page timing.", "bool UIMenuEntry::showEntry()")
              + section(ui, "void UIDisplay::closeMaintenance()", "uint8_t UIDisplay::pidMenuHeater() const")
              + section(ui, "static bool isPanelExtrusionKey(", "bool UIDisplay::needsFastKeyService(")
              + section(ui, "__attribute__((noinline)) void UIDisplay::recordButtonEdge(", "void UIDisplay::dismissRecoveryDialog()")
              + section(ui, "void UIDisplay::exitmenu()", "} // unlock") + "}\n")
    source = r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include "PanelJogKeys.h"
#include "UiInfoPages.h"
using millis_t = uint32_t;
#define PSTR(s) (s)
''' + ids + "\n" + r'''
static bool irq = true;
static void (*afterUnlock)() = nullptr;
struct InterruptProtectedBlock {
    bool saved = irq;
    InterruptProtectedBlock() { protect(); }
    void protect() { irq = false; }
    void unprotect() {
        const bool fire = !irq && saved && afterUnlock;
        irq = saved;
        if (fire) { const auto callback = afterUnlock; afterUnlock = nullptr; callback(); }
    }
    ~InterruptProtectedBlock() { unprotect(); }
};
namespace HAL { millis_t now; millis_t timeInMilliseconds() { return now; } }
namespace Com { void printFLN(const char*) {} }
namespace Commands { unsigned resets; void emergencyStop() { ++resets; } }
namespace PrintLine { bool hasStoppableDirectMove() { return false; } void stopDirectMove() { assert(false); } }
namespace Printer {
    bool injectedFault = false, moving = false;
    unsigned unlocks, brakes, moves;
    struct { bool locked = false, completion = false; bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked() { return locked; }
             bool commandsBlocked() { return locked; } bool isIdle() { return !completion; }
             bool externalChangesBlocked() const { return locked || completion; } } printJob;
    struct { bool isSettled() { return true; } bool manualExtrusionActive() { return false; } } pause;
    bool panelJogActive() { return moving; }
    void releasePanelJog() { ++brakes; }
    void startPanelJog(int,int,int,bool) { ++moves; }
    void allowMovement() { ++unlocks; }
}
static int ui_menu_message;
struct UIDisplay {
    PanelJogKeys jogKeys_;
    int lastButtonAction=0,lastAction=0,pendingMaintenanceAction_=0,repeatDuration=0,activeAction=0;
    int nextRaw=0;
    uint8_t menuPos[2]={}, menuLevel=1, confirmationRows_=4, flags=0;
    void* menu[2]={nullptr,&ui_menu_message};
    millis_t lastButtonStart=0,acceptedButtonStart_=0,nextRepeat=0,autoReturnTime_=0,lastSwitch=0,lastRefresh=0;
    bool autoReturnMessage_=false,maintenanceFromPause_=false;
    unsigned actions=0,commands=0,refreshes=0;
    int lastDispatched=0;
''' + delay + r'''
    bool maintenanceOpen() const { return jogKeys_.active(); }
    void closeMaintenance();
    void leaveMaintenanceForHost();
    void menuEsc() { closeMaintenance(); menuLevel=0; }
    void invalidatePage() { ++refreshes; }
    void refreshPage() { ++refreshes; }
    void refreshEmergencyPage() { leaveMaintenanceForHost(); }
    void mainSwitchCase(int action) { ++actions; lastDispatched=action; }
    void executeCommandAction(int action) { ++commands; lastDispatched=action; }
    void waitWithEmergencyInput(int) {}
    int16_t ui_check_keys() const { return nextRaw; }
    bool serviceMaintenanceKeys(int,millis_t);
    void executeAction(int);
    void executeMenuCommand(int);
    void slowAction();
    void recordButtonEdge(int16_t, int16_t);
    void fastAction();
    void exitmenu();
};
''' + bodies + r'''
static UIDisplay* interruptTarget;
static void releaseChord() {
    assert(irq && interruptTarget->jogKeys_.leaving());
    interruptTarget->nextRaw=0;
    interruptTarget->fastAction();
    assert(!interruptTarget->jogKeys_.leaving() && interruptTarget->lastButtonAction==0);
}
static void race(millis_t now) {
    UIDisplay u;
    HAL::now=now;
    // A message has replaced maintenance while two keys are still down.
    // The old sampled DUMMY survives until the next fast ISR. Reproduce
    // neutral release precisely after slowAction copies that stale snapshot.
    u.jogKeys_.enter(0);
    u.lastButtonAction=UI_ACTION_DUMMY;
    u.lastButtonStart=now-20;
    u.leaveMaintenanceForHost();
    assert(u.jogKeys_.leaving() && u.menuLevel==0);
    // Equivalent to showMessage presenting its new confirmation page.
    u.menuLevel=1;u.confirmationRows_=4;u.autoReturnTime_=0;
    const auto unlocks=Printer::unlocks;
    interruptTarget=&u;
    afterUnlock=releaseChord;
    u.slowAction();
    assert(!afterUnlock && irq);
    assert(u.menuLevel==1 && u.confirmationRows_==4 && u.autoReturnTime_==0);
    assert(u.lastAction==0 && !u.actions && Printer::unlocks==unlocks);
    // A genuinely new key still enters normal dispatch.
    u.nextRaw=UI_ACTION_BACK;u.fastAction();HAL::now+=20;u.slowAction();
    assert(u.actions==1 && u.lastDispatched==UI_ACTION_BACK);
}
int main() {
    race(100);race(5); // second sample's button-start timestamp wraps
    UIDisplay u;
    HAL::now=1000;u.jogKeys_.enter(0);
    u.nextRaw=UI_ACTION_DUMMY;u.fastAction();HAL::now+=20;u.slowAction();
    assert(u.maintenanceOpen() && !u.actions && !Printer::moves);
    u.nextRaw=0;u.fastAction();u.slowAction();
    assert(u.maintenanceOpen() && !u.actions && !Printer::moves);
    u.executeAction(UI_ACTION_DUMMY);
    assert(u.maintenanceOpen() && !u.actions);
    u.closeMaintenance();u.executeAction(UI_ACTION_DUMMY);
    assert(u.menuLevel==1 && !u.actions && u.confirmationRows_==4);
    u.executeMenuCommand(UI_ACTION_HOME_X);
    assert(u.commands==1 && u.lastDispatched==UI_ACTION_HOME_X);
    // Direct commands and movement unlocking remain forbidden in completion,
    // but normal navigation must still be admitted by the key dispatcher.
    Printer::printJob.completion=true;
    u.activeAction=99;
    u.executeAction(UI_ACTION_HOME_X);u.executeMenuCommand(UI_ACTION_HOME_X);
    assert(u.commands==1 && !u.actions && !u.activeAction);
    const auto unlocks=Printer::unlocks;
    u.nextRaw=UI_ACTION_OK;u.fastAction();HAL::now+=20;u.slowAction();
    assert(u.actions==1 && u.lastDispatched==UI_ACTION_OK && Printer::unlocks==unlocks);
    u.actions=0;
    Printer::printJob.completion=false;
    Printer::injectedFault=true;
    u.executeAction(UI_ACTION_DUMMY);u.executeMenuCommand(UI_ACTION_HOME_X);
    assert(!Commands::resets && u.commands==1 && !u.actions);
    u.executeAction(UI_ACTION_OK);assert(Commands::resets==1);
    u.executeAction(UI_ACTION_RF_CONTINUE);assert(Commands::resets==2);
    Printer::printJob.locked=true;
    u.executeAction(UI_ACTION_OK);u.executeMenuCommand(UI_ACTION_HOME_X);
    assert(Commands::resets==2 && u.commands==1);
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"test.cpp", Path(tmp)/"test"
        cpp.write_text(source)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(FW), str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print("CU-026 sentinel/IRQ snapshot and terminal dispatch: PASS")


def inventory():
    scopes = ["Repetier", "tests", "tools", ".github", ":(exclude)tests/ui-action-encoding.py"]
    result = subprocess.run(["git", "grep", "-nIw", "UI_ACTION_TOPMENU", "--", *scopes], cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 1:
        raise AssertionError(result.stdout + result.stderr)
    # The actual direct-entry macro must admit each shipped numeric action and
    # reject navigation, restart, noncommands and the former special-bit range.
    header = (FW / "Ui.h").read_text()
    menu = (FW / "UiMenu.h").read_text()
    ids = {n: int(v) for n,v in re.findall(r"^constexpr int (UI_ACTION_\w+) = (\d+);", header, re.M)}
    expression = re.search(r'#define UI_MENU_ACTIONCOMMAND_FILTER[^\n]*\\\n\s*static_assert\((.*), "Direct menu entry[^\n]*', menu)[1]
    entries = re.findall(r'^UI_MENU_ACTIONCOMMAND(?:_FILTER)?\([^\n]*?\b(UI_ACTION_\w+)\b', menu, re.M)
    assert entries and all(name in ids for name in entries)
    def cpp_expression(value):
        return re.sub(r"\baction\b", str(value), expression)
    declarations = "\n".join(f"constexpr int {name} = {value};" for name,value in ids.items())
    denied = [0,-1,ids["UI_ACTION_OK"],ids["UI_ACTION_BACK"],ids["UI_ACTION_NEXT"],ids["UI_ACTION_PREVIOUS"],ids["UI_ACTION_RIGHT"],ids["UI_ACTION_RF_CONTINUE"],ids["UI_ACTION_DUMMY"],8192,8192+ids["UI_ACTION_HOME_X"],16383]
    checks = "\n".join(f'static_assert({cpp_expression(ids[name])}, "live {name}");' for name in entries)
    checks += "\n" + "\n".join(f'static_assert(!({cpp_expression(value)}), "invalid {value}");' for value in denied)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-x", "c++", "-fsyntax-only", "-"], input=declarations+"\n"+checks, text=True, check=True)
    print(f"CU-026 direct-entry guard: {len(entries)} shipped definitions, {len(denied)} rejected inputs")
    for pattern in ("UI_ACTION_DUMMY", "executeAction\\(", "UI_ACTION.*##|##.*UI_ACTION"):
        found = subprocess.run(["git", "grep", "-nI", "-E", pattern, "--", *scopes], cwd=ROOT, capture_output=True, text=True)
        if found.returncode not in (0,1):
            raise RuntimeError(found.stderr)
        print(found.stdout)


if __name__ == "__main__":
    replay()
    inventory()
