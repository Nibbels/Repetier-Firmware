#!/usr/bin/env python3
"""Check the actual pause/menu owners and filter at every phase/terminal combination."""
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"


def source(name):
    return (FW / name).read_text(encoding="utf-8")


def enum_names(text, name):
    body = re.search(r"enum class " + name + r"\s*:\s*uint8_t\s*\{([^}]+)\}", text).group(1)
    body = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", body)
    return [item.strip() for item in body.split(",") if item.strip()]


def inventory():
    # Entire shipped source tree, including mutually exclusive board branches.
    # An indirect reference, new writer, or new consumer needs a conscious
    # review of the foreground/Timer1 boundary, not a silently widened proof.
    expected = Counter({
        ("Printer.h", "activeMenuModes"): 2,
        ("Printer.h", "isMenuMode"): 1,
        ("Printer.h", "menuPauseActive"): 1,
        ("PrintPause.h", "menuPauseActive"): 1,
        ("Ui.cpp", "activeMenuModes"): 1,
        ("UiSettings.cpp", "isMenuMode"): 1,
    })
    found = Counter()
    for path in sorted(FW.rglob("*")):
        if path.suffix not in (".h", ".hpp", ".c", ".cpp", ".ino", ".inc", ".S"):
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/', "", text)
        for symbol in re.findall(r"\b(?:menuMode_|setMenuMode|activeMenuModes|isMenuMode|menuPauseActive)\b", text):
            found[(str(path.relative_to(FW)), symbol)] += 1
    assert found == expected, (found - expected, expected - found)
    print("Pause menu owner inventory: no independent stored bit or external writer", flush=True)


CPP = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define private public
#include "PrintPause.h"
#include "PrintJob.h"
#undef private
#include "DisplayModes.h"
#define INLINE inline

class Printer {
public:
    static PrintPause pause;
    static PrintJob printJob;
#include "menu-owner.inc"
};
PrintPause Printer::pause;
PrintJob Printer::printJob;

namespace HAL {
uint8_t readFlashByte(const char* p) { return static_cast<uint8_t>(*p); }
}
struct UIMenuEntry {
    uint8_t filter, nofilter;
    bool showEntry() const;
};
struct UIDisplay {
    uint8_t flags=0;
#include "homing-owner.inc"
} uid;
#include "menu-filter.inc"

int main() {
    // Independent named state oracle: the old writer in retract() sets the
    // bit, and cancelLocked() clears it. Request() alone did neither.
    using P = PrintPause::Phase;
    const P phases[] = {
        P::Running, P::RetractRequested, P::RetractAndParkRequested,
        P::SettlingExtrusion, P::ParkRequested, P::Parking, P::Paused,
        P::Standby, P::Reheating, P::ReturnRequested, P::Retracting,
        P::Returning, P::ManualExtrusion, P::StandbyManualExtrusion,
        P::FinishingManualExtrusion
    };
    using J = PrintJob::Phase;
    const J jobs[] = {
        J::Idle, J::Printing, J::FinishingPrint, J::FinishingIdle,
        J::OutputRequested, J::Presenting, J::PresentingStopped,
        J::Braking, J::BrakingOutput, J::Draining, J::DrainingOutput,
        J::CancellingStoppedOutput, J::WaitingToOutput, J::WaitingToIdle
    };
    using T = PrintJob::Terminal;
    const T terminals[] = {T::None, T::MotionPending, T::MotionDisposed, T::Transport,
                           T::Thermal, T::DiagnosticStorage, T::HeatWait,
                           T::Settings, T::MechanicalReady, T::MechanicalActive, T::MechanicalDone};
    static_assert(MENU_MODE_PAUSED == 4 && MENU_MODE_PRINTING == 16, "historical menu masks");
    static_assert(MENU_MODE_RUNNING == 32 && MENU_MODE_HOMING == 64 && MENU_MODE_BUSY == 84,
                  "derived panel masks do not replace lifecycle state");
    static_assert(MENU_MODE_PAUSE_TRANSITION == 128, "unsettled pause is a derived panel state");
    const uint8_t masks[] = {0, 4, 16, 20};
    const uint8_t panelMasks[] = {0, 4, 16, 20, 32, 64, 84, 128, 160};
    unsigned states = 0, filters = 0, modeChecks = 0;
    for (P p : phases)
        for (J j : jobs)
            for (T t : terminals) {
                Printer::pause.phase_ = p;
                Printer::printJob.phase_ = j;
                Printer::printJob.terminal_ = t;
                const bool oldPaused = p != P::Running && p != P::RetractRequested &&
                                       p != P::RetractAndParkRequested;
                const bool settled = p == P::Paused || p == P::Standby;
                // The completion owner occupies the machine from admission
                // through tail settlement, presentation or cancellation.
                // The existing post-drain delay itself is not a busy menu.
                // Use named phases, never the implementation's range test.
                const bool busyPhase = j == J::Printing || j == J::FinishingPrint ||
                    j == J::FinishingIdle || j == J::OutputRequested ||
                    j == J::Presenting || j == J::PresentingStopped ||
                    j == J::Braking || j == J::BrakingOutput ||
                    j == J::Draining || j == J::DrainingOutput ||
                    j == J::CancellingStoppedOutput;
                const bool local = t == T::None || t == T::Settings ||
                    t == T::MechanicalReady || t == T::MechanicalActive || t == T::MechanicalDone;
                const bool expectedBusy = local && busyPhase;
                assert(Printer::printJob.machineFaulted() == (t != T::None));
                assert(Printer::printJob.emergencyLocked() == !local);
                const uint8_t expected = (oldPaused ? 4 : 0) | (expectedBusy ? 16 : 0);
                assert(Printer::pause.menuPauseActive() == oldPaused);
                assert(Printer::pause.isPaused() == (p != P::Running));
                assert(Printer::pause.isSettled() == settled);
                assert(Printer::activeMenuModes() == expected);
                ++states;
                for (uint8_t f : masks) {
                    assert(Printer::isMenuMode(f) == ((expected & f) == f));
                    ++modeChecks;
                }
                for (bool homing : {false,true}) {
                    uid.flags=homing?UI_FLAG_HOMING:0;
                    // This independently named oracle includes simultaneous
                    // print/pause/homing; homing always suppresses live heat
                    // actions, even when the lifecycle still reports pause.
                    const uint8_t shown=expected|(homing?64:0)|
                        ((homing || (expectedBusy && !oldPaused))?32:0)|
                        ((oldPaused && !settled)?128:0);
                    assert(uid.menuHomingActive()==homing);
                    assert(Printer::activeMenuModes()==expected);
                    for (uint8_t f : panelMasks) for (uint8_t nf : panelMasks) {
                        UIMenuEntry entry{f, nf};
                        const bool visible = (f == 0 || (f & shown) != 0) &&
                                             (nf & shown) == 0;
                        assert(entry.showEntry() == visible);
                        ++filters;
                    }
                }
            }
    printf("%u pause/job/terminal states, %u mode checks, %u actual menu filters PASS\n",
           states, modeChecks, filters);
}
'''


def main():
    inventory()
    # Do not silently omit a newly introduced enum value. Keep the oracle
    # independent of ordinal numbering while requiring exhaustive coverage.
    for file, enum, prefix in (("PrintPause.h", "Phase", "P"),
                               ("PrintJob.h", "Phase", "J"),
                               ("PrintJob.h", "Terminal", "T")):
        actual = enum_names(source(file), enum)
        used = re.findall(r"\b" + prefix + r"::(\w+)", CPP)
        assert set(actual) == set(used), (file, enum, actual, used)
    printer = source("Printer.h")
    start = printer.index("    static INLINE uint8_t activeMenuModes()")
    end = printer.index("    } // isMenuMode", start) + len("    } // isMenuMode")
    ui = source("Ui.cpp")
    first = ui.index("bool UIMenuEntry::showEntry() const")
    last = ui.index("} // showEntry", first) + len("} // showEntry")
    header = source("Ui.h")
    homing_flag = re.search(r"^constexpr int UI_FLAG_HOMING = \d+;", header, re.M)[0]
    homing_owner = next(line for line in header.splitlines() if "bool menuHomingActive() const" in line)
    with TemporaryDirectory(prefix="rfx-pause-menu-") as directory:
        work = Path(directory)
        (work / "menu-owner.inc").write_text(printer[start:end], encoding="utf-8")
        (work / "homing-owner.inc").write_text(homing_owner, encoding="utf-8")
        (work / "menu-filter.inc").write_text(ui[first:last], encoding="utf-8")
        src = work / "replay.cpp"
        src.write_text(CPP.replace('#include "DisplayModes.h"', '#include "DisplayModes.h"\n' + homing_flag), encoding="utf-8")
        exe = work / "replay"
        # PrintPause owns exactly one restore byte per fitted hotend.
        # Exercise the unchanged named phase/menu oracle in both profiles.
        for tools in (1, 2):
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", f"-DNUM_EXTRUDER={tools}", "-I", str(FW),
                            "-I", str(work), str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
