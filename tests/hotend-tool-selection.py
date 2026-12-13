#!/usr/bin/env python3
"""Actual-source M104/M109 tool admission and wait/off ordering (1/2 hotends)."""
import os
from pathlib import Path
import resource
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"


def section(source, start, end):
    a = source.index(start)
    return source[a:source.index(end, a)]


HARNESS = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#define PSTR(x) x
struct GCode {
    int32_t S;
    uint8_t T;
    bool s, t, p;
    bool hasS() const { return s; }
    bool hasT() const { return t; }
    bool hasP() const { return p; }
};
static GCode* liveCommand = nullptr;
static unsigned mutation;
static unsigned mutatedWaits;
static std::string events;
static bool motionOK, sensorFault, inhibited, switchOnWait;
static unsigned postSet;
static unsigned waitOutcome, waitCalls[3];
static unsigned heatWaitAborts;
static bool injectedFault, completion, postInhibit;
static int selected = -1, waited = -1, rejected = -1;
struct TemperatureController {
    enum class WaitMode : uint8_t { GCode, PauseResume };
    enum class WaitResult : uint8_t { Reached, Cancelled, Unmet };
    int id;
    float targetTemperatureC;
    unsigned duty;
    static constexpr bool isHeatingTarget(float target) { return target >= 33.0f; }
    bool heatingRequested() const { return isHeatingTarget(targetTemperatureC); }
    void setTargetTemperature(float target) {
        events += 'S'; selected = id; targetTemperatureC = target;
        if (target == 0) duty = 0;
        // Observe an owner transition before the outer setter returns. This
        // fixture deliberately does not implement terminal output revocation;
        // the activity publication must independently recheck admission.
        injectedFault = postSet == 1;
        completion = postSet == 2;
        postInhibit = postSet == 3;
    }
    WaitResult waitForTargetTemperature(WaitMode mode) {
        assert(mode == WaitMode::GCode && waitOutcome < 3);
        events += 'W'; waited = id; ++waitCalls[waitOutcome];
        return static_cast<WaitResult>(waitOutcome);
    }
};
struct Extruder {
    TemperatureController tempControl;
    uint8_t id;
    static Extruder* current;
    static void setTemperatureForExtruder(float, uint8_t);
};
static Extruder extruder[NUM_EXTRUDER];
Extruder* Extruder::current = &extruder[0];
void Extruder::setTemperatureForExtruder(float target, uint8_t tool) {
    if (tool >= NUM_EXTRUDER) {
        if (target > 0) { events += 'I'; rejected = tool; }
        return;
    }
    extruder[tool].tempControl.setTargetTemperature(inhibited ? 0 : target);
}
struct HAL { static uint32_t timeInMilliseconds() { return 7; } };
namespace Printer {
    bool isAnyTempsensorDefect() { return sensorFault; }
    bool heatingInhibited() { return inhibited || postInhibit; }
    struct Job { bool machineFaulted() const { return injectedFault; } bool externalChangesBlocked() const { return completion; } } printJob;
    struct { void recordActivity(uint32_t now) { assert(now==7); events += 'A'; } } inactivity;
    struct { void cancel() { events += 'C'; } void schedule(uint32_t) { events += 'R'; } } idleStatus;
    using ::injectedFault;
    // Observe the actual handler's handoff. The real monotonic terminal
    // owner and physical output cut have separate actual-source witnesses.
    void stopForHeatWaitFault() { events += 'X'; ++heatWaitAborts; }
}
struct Commands {
    enum class MotionWait { QueueAndZ };
    enum class PauseWait { Resume };
    static bool waitForMotion(MotionWait, PauseWait) {
        events += 'M';
        if (switchOnWait) Extruder::current = &extruder[NUM_EXTRUDER-1];
        // Model reentrant service overwriting command storage. Values and
        // presence bits are mutated separately so either kind of reread fails.
        assert(liveCommand);
        if (mutation & 1) {
            liveCommand->S = liveCommand->S == 0 ? 200 : 0;
            liveCommand->T = liveCommand->T == 0 ? 255 : 0;
        }
        if (mutation & 2) {
            liveCommand->s = !liveCommand->s;
            liveCommand->t = !liveCommand->t;
            liveCommand->p = !liveCommand->p;
        }
        if (mutation) ++mutatedWaits;
        return motionOK;
    }
};
void reportTempsensorAndHeaterErrors() { events += 'F'; }
namespace Com {
    void printFLN(const char* msg, int tool) {
        assert(!std::strcmp(msg, "Invalid temperature tool T"));
        events += 'I'; rejected = tool;
    }
}
#include "handlers.inc"
int main(int argc, char** argv) {
    if (argc == 2) {
        // A short, independent adapter oracle for the actual-source mutants.
        assert(!std::strcmp(argv[1], "unmet-result") || !std::strcmp(argv[1], "cancelled-result"));
        waitOutcome = !std::strcmp(argv[1], "unmet-result") ? 2 : 1;
        for (unsigned i=0; i<NUM_EXTRUDER; ++i)
            extruder[i] = {{int(i), 80, 20}, uint8_t(i)};
        motionOK = true;
        GCode code{200, 0, true, true, false};
        liveCommand = &code;
        GCodeCommands::waitForHotend(&code);
        assert(heatWaitAborts == 1 && "non-Reached M109 must hand off to the terminal owner");
        assert(events == "CMSAWX" && waited == 0);
        return 0;
    }
    assert(argc == 1);
    unsigned cases = 0, failures = 0;
    bool reported[3] = {};
    for (unsigned cmd = 0; cmd < 3; ++cmd)
    for (unsigned tool = 0; tool < 256; ++tool)
    for (bool explicitTool : {false,true})
    for (int target : {-1,0,32,33,200}) // -1 represents absent S
    for (bool settled : {false,true})
    for (bool fault : {false,true})
    for (bool deny : {false,true})
    for (bool switchTool : {false,true})
    for (unsigned overwrite=0; overwrite<4; ++overwrite)
    for (unsigned transition=0; transition<4; ++transition)
    // Preserve the full selection/snapshot matrix while distinguishing all
    // three actual handler outcomes. Only Reached may schedule normal idle.
    for (waitOutcome=0; waitOutcome<(cmd==2 ? 3u : 1u); ++waitOutcome) {
        for (unsigned i=0; i<NUM_EXTRUDER; ++i)
            extruder[i] = {{int(i), float(80+i), unsigned(20+i)}, uint8_t(i)};
        Extruder::current = &extruder[0];
        events.clear(); selected=waited=rejected=-1;
        heatWaitAborts = 0;
        motionOK=settled; sensorFault=fault; inhibited=deny; switchOnWait=switchTool;
        postSet=transition; injectedFault=completion=postInhibit=false;
        GCode code{target, uint8_t(tool), target>=0, explicitTool, cmd==1};
        liveCommand = &code; mutation = overwrite; mutatedWaits = 0;
        if (cmd==2) GCodeCommands::waitForHotend(&code);
        else GCodeCommands::setHotendTemperature(&code);
        liveCommand = nullptr;
        std::string expected;
        int expectedSelected=-1, expectedWaited=-1, expectedRejected=-1;
        unsigned expectedAborts = 0;
        bool invalid=explicitTool && tool>=NUM_EXTRUDER;
        if (invalid) { expected="I"; expectedRejected=tool; }
        else if (fault) expected="F";
        else {
            if (cmd==2) expected+='C';
            bool motion=cmd!=0 || target==0;
            if (motion) expected+='M';
            if (!motion || settled || (cmd!=2 && target==0)) {
                int resolved=explicitTool ? int(tool) : (motion && switchTool ? NUM_EXTRUDER-1 : 0);
                if (target>=0) {
                    expected+='S'; expectedSelected=resolved;
                    if (target>=33 && !deny && transition==0) expected+='A';
                }
                if (cmd==2) {
                    if (target>0 && deny) {
                        expected+='X'; ++expectedAborts;
                    } else {
                        expected+='W'; expectedWaited=resolved;
                        if (waitOutcome == 0) expected+='R';
                        else { expected+='X'; ++expectedAborts; }
                    }
                }
            }
        }
        bool pass=events==expected && selected==expectedSelected && waited==expectedWaited && rejected==expectedRejected;
        pass &= heatWaitAborts == expectedAborts;
        for (unsigned i=0; i<NUM_EXTRUDER; ++i) {
            float value=int(i)==expectedSelected ? (deny ? 0 : target) : float(80+i);
            pass &= extruder[i].tempControl.targetTemperatureC==value;
            pass &= extruder[i].tempControl.duty==(value==0 ? 0 : 20+i);
        }
        const auto expectedCurrent = (!invalid && !fault && (cmd!=0 || target==0) && switchTool) ? NUM_EXTRUDER-1 : 0;
        pass &= Extruder::current==&extruder[expectedCurrent];
        pass &= mutatedWaits == unsigned(overwrite != 0 && !invalid && !fault && (cmd!=0 || target==0));
        if (!pass) {
            ++failures;
            if (!reported[cmd] && (target==200 && settled && !fault && !deny && !switchTool)) {
                reported[cmd]=true;
                std::fprintf(stderr,"first mismatch M%d T%s%u S%d settled=%d fault=%d denied=%d switch=%d: events '%s' expected '%s'; selected=%d waited=%d rejected=%d\n",
                         cmd==2?109:104, explicitTool?"":"(absent)",tool,target,settled,fault,deny,switchTool,
                         events.c_str(),expected.c_str(),selected,waited,rejected);
            }
        }
        ++cases;
    }
    std::printf("%d hotend(s): %u/%u M104/M109 selection and snapshot cases PASS\n", NUM_EXTRUDER,cases-failures,cases);
    assert(waitCalls[0] && waitCalls[0]==waitCalls[1] && waitCalls[1]==waitCalls[2]);
    std::printf("M109 modeled WaitResult Reached/Cancelled/Unmet calls: %u/%u/%u; only Reached schedules idle, failures hand off to terminal owner\n",waitCalls[0],waitCalls[1],waitCalls[2]);
    return failures!=0;
}
'''


def main():
    source = (FW / "GCodeThermal.cpp").read_text()
    handlers = (section(source, "namespace GCodeCommands {", "void reportTemperature(")
                + section(source, "void waitForHotend(", "void waitForTemperatures(")
                + "}\n")
    with TemporaryDirectory(prefix="rfx-hotend-tool-") as temp:
        work = Path(temp)
        (work / "handlers.inc").write_text(handlers)
        cpp = work / "replay.cpp"
        cpp.write_text(HARNESS)
        failed = False
        for tools in (1, 2):
            exe = work / "replay"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", f"-DNUM_EXTRUDER={tools}",
                            str(cpp), "-o", str(exe)], check=True)
            failed |= subprocess.run([str(exe)]).returncode != 0
        if failed:
            raise SystemExit(1)
        # A compiler failure, timeout or unrelated assertion cannot stand in
        # for the failed-result contract. Run each faulty adapter narrowly.
        for outcome in ("unmet", "cancelled"):
            subprocess.run([str(exe), outcome + "-result"], check=True, timeout=10)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        anchor = "if (result == TemperatureController::WaitResult::Reached)"
        assert handlers.count(anchor) == 1
        for outcome, excluded in (("unmet", "Cancelled"), ("cancelled", "Unmet")):
            (work / "handlers.inc").write_text(handlers.replace(
                anchor, f"if (result != TemperatureController::WaitResult::{excluded})"))
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-DNUM_EXTRUDER=1", str(cpp), "-o", str(exe)], check=True)
            result = subprocess.run([str(exe), outcome + "-result"], capture_output=True, text=True, timeout=10)
            assert result.returncode and "non-Reached M109 must hand off to the terminal owner" in result.stderr, result
        print("M109 Unmet/Cancelled success-path mutants rejected at the terminal handoff")


if __name__ == "__main__":
    main()
