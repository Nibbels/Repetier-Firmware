"""Installed minimum caller replay; prepared slots and device outcomes supplied.

Compile the actual publication, segment-initialization and lifecycle bodies.
Keep the original first-model queue/home assertions for the shared fixture
migration; minimum-reset separately owns the real Z/ADC/S reset composition.
No linked ISR cost or physical deposition claim is made by this fixture.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def replace(source, old, new):
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    read = lambda name: (firmware / name).read_text()
    motion, header = read("Motion.cpp"), read("Motion.h")
    printer, printer_header = read("Printer.cpp"), read("Printer.h")
    policy = read("SenseOffsetMinimum.h")
    publication = section(motion, "    const bool prime = Printer::startLine.active();", "    Printer::unmarkAllSteppersDisabled();")
    prepare = section(motion, "__attribute__((noinline)) QueueMoveResult PrintLine::prepareQueueMove(", "} // prepareQueueMove")
    # All preflight rejections precede commit. After commit only a
    # machine fault at the warmup or final publication can still reject.
    commit = prepare.index("Printer::moveTarget = draft;")
    assert commit < prepare.index("if (noMotion) return QueueMoveResult::NoMotion;")
    late = prepare[commit:]
    assert late.count("return QueueMoveResult::Rejected;") == 2
    assert "if (Printer::printJob.machineFaulted()) return QueueMoveResult::Rejected;" in late
    assert "if ((!ordinaryHost || !queue.storeRepeat()) && !queue.publish(true))\n        return QueueMoveResult::Rejected;" in late
    assert prepare.index("if (noMotion) return QueueMoveResult::NoMotion;") < prepare.index(publication)
    assert prepare.index(publication) < prepare.index("if (warmup) PrintLine::publishWarmup();")
    assert "friend class FirstModelLayer;" in header
    assert read("Repetier.h").index('#include "Motion.h"') < read("Repetier.h").index('#include "SenseOffsetMinimum.h"')
    # These are actual accepted lifecycle sites; the helper itself is compiled.
    stop = section(printer, "void Printer::stopPrint()", "void Printer::finishPrintStop()")
    assert stop.index("if (!printJob.beginStop())") < stop.index("beginSenseOffsetSelection();")
    assert "if (selectionBoundary) Printer::beginSenseOffsetSelection();" in read("PrintJob.cpp")
    load = section(read("EepromZoneRuntime.cpp"), "bool loadFull(", "bool readBlockChecked(")
    assert load.index("if(Printer::printJob.machineFaulted())return false;") < load.index("Printer::beginSenseOffsetSelection();") < load.index("loaded=true;")
    home = section(read("Homing.cpp"), "__attribute__((noinline)) bool Printer::homeAxis(", "void Printer::homeAxesAndEnableCompensation(")
    assert home.index("disableCMPnow();") < home.index("homeZAxis();")
    activation = section(read("StepExecutor.cpp"), "void StepExecutor::initializeQueuedPath(", "uint32_t StepExecutor::finishQueuedSegment(")
    lifecycle = section(printer, "void Printer::beginSenseOffsetSelection()", "void Printer::disableCMPnow(bool wait)")
    lifecycle += "namespace Printer {\n" + section(printer_header, "    static inline void disableCMPnow()", "    static void disableCMPnow(bool wait);").replace("static inline", "inline", 1) + "\n}\n"
    methods = section(header, "    inline bool isXPositiveMove()", "    inline bool isNoMove()")
    methods += section(header, "    inline bool isWarmUp() const", "    inline uint8_t getWaitForXLinesFilled()")
    methods += section(header, "    inline void fixStartAndEndSpeed()", "    inline bool isEndSpeedFixed()")
    variants = [
        ("selected", policy, activation, None),
        ("short-skipped", policy, replace(activation,
            "if (Printer::senseOffsetMinimum.activate(", "if (move.delta[move.primaryAxis] > 1 && Printer::senseOffsetMinimum.activate("),
         "actual activation missed the executed minimum, including a one-step slot"),
        ("missing-revoke", policy, replace(replace(activation,
            "                == FirstModelLayer::Change::Lower)\n            Printer::senseOffsetControl.revokeObservationLocked();",
            "                == FirstModelLayer::Change::Lower)\n            (void)0;"),
            "if (!Printer::senseOffsetMinimum.continuesAtMinimum(",
            "if (!Printer::senseOffsetMinimum.resetPending() && !Printer::senseOffsetMinimum.continuesAtMinimum("),
         "actual lower activation failed to revoke a prepared observation"),
        ("reference-loses-pending", replace(policy,
            "void loseReference(){minimum_=INT32_MIN;}", "void loseReference(){minimum_=INT32_MIN;resetPending_=false;}"), activation,
         "reference loss erased an unconsumed minimum reset"),
        ("selection-loses-pending", replace(policy,
            "void beginSelection(){minimum_=INT32_MIN;unused_=true;}", "void beginSelection(){minimum_=INT32_MIN;unused_=true;resetPending_=false;}"), activation,
         "selection boundary erased an unconsumed minimum reset"),
        ("publication-minimum", replace(policy,
            "        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;", "        minimum_=z;\n        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;"), activation,
         "publication changed the executed minimum"),
        ("pending-admitted", replace(policy,
            "return !resetPending_&&minimum_>0", "return minimum_>0"), activation,
         "pending reset authorized equal-height learning before foreground take"),
    ]
    with TemporaryDirectory(prefix="rfx-task0043-minimum-runtime-") as directory:
        build = Path(directory)
        (build / "minimum-slot-flags.inc").write_text(section(header, "constexpr int FLAG_WARMUP", "enum DirectMovePhase"))
        (build / "minimum-slot-methods.inc").write_text(methods)
        (build / "minimum-publication.inc").write_text(publication)
        (build / "minimum-lifecycle.inc").write_text(lifecycle)
        for name, selected, executed, expected in variants:
            (build / "SenseOffsetMinimum.h").write_text(selected)
            (build / "minimum-activation.inc").write_text(executed)
            executable = build / "minimum"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                            str(tests / "task0043-minimum-runtime.cpp"), "-o", str(executable)], check=True)
            result = subprocess.run([str(executable)], cwd=build, capture_output=True, text=True, timeout=30)
            if expected:
                assert result.returncode == -6 and expected in result.stderr, (name, result.returncode, result.stderr)
            else:
                assert result.returncode == 0, result.stderr
                print(result.stdout, end="")
    print("Task0043 minimum runtime: six compiled early-publication/short-activation/revocation/lifecycle-pending/eligibility controls rejected PASS")


if __name__ == "__main__":
    main()
