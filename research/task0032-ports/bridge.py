"""Combine the actual tools, settings, output wait and Timer0 E writer on the host."""

from pathlib import Path
import os
import runpy
import shlex
import subprocess
import sys
import tempfile


def fixture(root, out):
    tests, fw = root / "tests", root / "Repetier"
    tool = runpy.run_path(str(tests / "task0032-tool-motion.py"))
    tool["extract"](root, out)
    # Replace adapters in the host fixture. Reuse its in-memory EEPROM,
    # heater and XYZ model.
    src = (
        (tests / "task0032-tool-motion.cpp")
        .read_text()
        .split("// End-to-end actual-source microstep")[0]
    )

    def once(old, new):
        nonlocal src
        assert src.count(old) == 1, old
        src = src.replace(old, new)

    # Supply actual nonzero XY displacement and clipped returns to the
    # production offset checker. Motion and homing remain fixture endpoints.
    once(
        "bool homed=false;",
        """bool homed=false;
extern unsigned exclusionDepth;
int32_t moved[2];
uint8_t clipped, requiredHome;
unsigned displayedErrors;""",
    )
    once(
        "void showError(const char*,const char*){assert(false);}",
        """void showError(const char* label,const char* text){
             assert(clipped && requiredHome==clipped && label==ui_text_set_origin && text==ui_text_home_unknown);
             ++displayedErrors;
         }""",
    )
    once(
        "static int32_t directSteps(unsigned){assert(false);return 0;}",
        "static int32_t directSteps(unsigned axis){return moved[axis];}",
    )
    once(
        "static bool toolHomingRequired(){return false;}",
        "static bool toolHomingRequired(){return requiredHome!=0;}",
    )
    once(
        "static void requireToolHoming(uint8_t){assert(false);}",
        "static void requireToolHoming(uint8_t axes){requiredHome|=axes;}",
    )
    once(
        "assert(!x&&!y&&!z&&!e);++toolOffsetMoves;",
        """
        assert(x && y && !z && !e && exclusionDepth && !extrusionOutput.pendingSteps());
        moved[0]+=x-((clipped&1)?(x>0?1:-1):0);
        moved[1]+=y-((clipped&2)?(y>0?1:-1):0);
        ++toolOffsetMoves;""",
    )
    once(
        "void assertMicroStorageContext(){",
        """void assertMicroStorageContext(){
    if(microOperation || device.resultPending){
        assert(!Printer::extrusionOutput.pendingSteps());
        assert(!Printer::extrusionOutput.nominalBalanceLocked());
        if(microOperation)completedDrain=true;
    }""",
    )
    hal = (fw / "HAL.cpp").read_text()
    begin = hal.index("namespace {\nconstexpr uint8_t advanceCompareGuard = 2;")
    end = hal.index("// Inline the direction path", begin)
    commands = (fw / "Commands.cpp").read_text()
    # Stop at the E inhibit. The stationary queue and axis counters are
    # fixture inputs. Do not model XYZ resynchronization or host reporting.
    finish = tool["function"]((fw / "Printer.cpp").read_text(), "void Printer::finishPrintStop()")
    finish = finish[: finish.index("    PrintLine::discardQueuedMoves();")] + "}\n"
    assert "extrusionOutput.inhibit(ExtrusionOutput::Inhibit::PrintStop)" in finish
    wait = "\n".join(
        tool["function"](commands, tag)
        for tag in (
            "void MachineInactivity::WaitOwner::admit()",
            "MachineInactivity::WaitOwner::~WaitOwner()",
            "bool Commands::waitForMotion(",
        )
    )
    once(
        "struct Extruder {",
        """#ifndef INLINE
#define INLINE inline
#endif
#define _BV(n) (1u<<(n))
#define EXTRUDER_OCIE 1
#define OCF0A 1
#include "e-clock-timer.h"
#include "ExtrusionOutput.h"
#include "PrintJob.h"
bool heaterLeaseFailed=false, cmpDue=false;
struct Extruder {
    static void setDirection(bool);
    static void timedStep(volatile int16_t&,int16_t);""",
    )
    a = src.index("    struct Output {")
    b = src.index("    static Job printJob;", a)
    src = (
        src[:a]
        + """    using Output=ExtrusionOutput;
    static bool needsCMPwait(){return cmpDue;}
    static MachineInactivity inactivity;
"""
        + src[b:]
    )
    once("using ExtrusionOutput=Printer::Output;", "MachineInactivity Printer::inactivity;")
    a = src.index("    struct Job {")
    b = src.index("    struct Pause {", a)
    src = src[:a] + "    using Job=PrintJob;\n    static void finishPrintStop();\n" + src[b:]
    once("Printer::printJob.terminal=true;", "Printer::printJob.beginThermalEmergency();")
    src = src.replace("Printer::printJob.terminal", "Printer::printJob.machineFaulted()")
    once(
        "bool blocksCalibration()const",
        "bool isPaused()const{return blocked;} bool blocksCalibration()const",
    )
    once(
        "Printer::extrusionOutput.inhibited=true;",
        "Printer::extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Emergency);",
    )
    once(
        ";extrusionOutput.inhibited=true;",
        ";extrusionOutput.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled);",
    )
    a = src.index("struct Commands {")
    b = src.index("struct {uint8_t mask=", a)
    src = (
        src[:a]
        + """namespace HAL { uint32_t timeInMilliseconds(){return TestTimer::now/16000;} }
namespace StepExecutor { bool queuedMotionMoving(){ return PrintLine::queued; } }
enum State {Processing,Paused};
struct Commands {
    enum class MotionWait {QueueAndZ,AllOutputs};
    enum class PauseWait {Resume,Cancel};
    static bool waitForMotion(MotionWait,PauseWait);
    static void checkForPeriodicalActions(State);
};
"""
        + finish
        + wait
        + "\n"
        + hal[begin:end]
        + "\n"
        + src[b:]
    )
    # Use the actual EEPROM UI call. The original fixture's wrapper also
    # observes the bool return. Only accepted edits may change the live field.
    return src + '\n#include "bridge.inc"\n'


def run(root):
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    assert sha in ("ce532c78757fd675aa8905cb166600bee2ee52e3",
                   "357988099d0d52480b8ea785bb44b8549069eb46")
    print("BRIDGE_INPUT", sha, flush=True)
    assert not subprocess.check_output(
        ["git", "status", "--porcelain", "--", "tests", "Repetier"], cwd=root
    )
    with tempfile.TemporaryDirectory() as work:
        out = Path(work)
        source = out / "bridge.cpp"
        source.write_text(fixture(root, out))
        for board in ("RF1000", "RF2000-X44", "RF2000", "RF2000v2"):
            flags = ["-DMOTHERBOARD=DEVICE_TYPE_" + board.split("-")[0]]
            if board.endswith("-X44"):
                flags.append("-DNUM_EXTRUDER=1")
            exe = out / board
            subprocess.run(
                [
                    *shlex.split(os.environ.get("CXX", "c++")),
                    "-std=c++11",
                    "-O2",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-fsanitize=undefined,float-cast-overflow",
                    "-fno-sanitize-recover=all",
                    *flags,
                    "-I",
                    str(root / "Repetier"),
                    "-I",
                    str(root / "tests"),
                    "-I",
                    str(Path(__file__).resolve().parent),
                    str(source),
                    "-o",
                    str(exe),
                ],
                check=True,
            )
            print(board, flush=True)
            subprocess.run([str(exe)], check=True, timeout=120)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply the clean ce532c78 or 35798809 checkout with assertions enabled")
    run(Path(sys.argv[1]).resolve())
