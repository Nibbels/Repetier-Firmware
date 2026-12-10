#!/usr/bin/env python3
"""CU-011: actual-source host/typed-motion boundary; no production edits.

The real UART/decoder/resend/emergency and real linked planner remain covered
by serial-protocol.py, pause-sense-offset.py and start-line-motion.py. This
separate replay observes the interface to the planner, not its physical output.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import re
import resource
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def source(name):
    return (FW / name).read_text(encoding="utf-8")


def extract(text, signature, trailing=""):
    start = text.index(signature)
    begin = text.index("{", start)
    depth = 1
    end = begin + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    if trailing:
        assert text[end:end+len(trailing)] == trailing
        end += len(trailing)
    return text[start:end]


def grep(*args):
    result = subprocess.run(["git", "grep", "-n", "-I", "-w", *args],
                            cwd=ROOT, text=True, capture_output=True)
    assert result.returncode in (0, 1), result.stderr
    return result.stdout.splitlines()


def inventory():
    hits = grep("internalCommand", "--", "Repetier")
    print("CU011 production field inventory:", *hits, sep="\n", flush=True)
    if hits:
        expected = {
            ("Repetier/GCode.h", "bool internalCommand;"),
            ("Repetier/GCodeInput.cpp", "command.internalCommand = false;"),
            ("Repetier/GCodeMotion.cpp", "selectAbsolutePositioningWithSource(com->internalCommand);"),
            ("Repetier/GCodeMotion.cpp", "if (com->internalCommand)"),
            ("Repetier/Printer.cpp", "const auto result = publishGCodeMove(draft,xyz,e,com->internalCommand,proposedFeedrate);"),
        }
        seen = [(row.split(":", 2)[0], row.split(":", 2)[2].strip()) for row in hits]
        assert set(seen) == expected and len(seen) == 6, seen
        assert seen.count(("Repetier/GCodeInput.cpp", "command.internalCommand = false;")) == 2
    else:
        print("Decoded origin field absent")
    helpers = grep("selectAbsolutePositioningWithSource", "--", "Repetier")
    print("CU011 former absolute-mode helper inventory:", *helpers, sep="\n")
    assert not grep("queueInternalAxisMove", "--", "Repetier")
    print("CU011 live GCode type inventory:", *grep("GCode", "--", "Repetier"), sep="\n")
    all_hits = grep("-e", "internalCommand", "-e", "selectAbsolutePositioningWithSource",
                    "-e", "queueInternalAxisMove")
    live = [r for r in all_hits if r.startswith(("Repetier/", "tests/", "tools/", ".github/", "CMakeLists.txt:"))]
    print("CU011 maintained references:", *live, sep="\n")
    print("Other tracked reference lines (historical/docs/research; not treated as consumers):",
          len(all_hits) - len(live), flush=True)
    # This historical primary wire bit is NOT the decoded field.
    assert "internalFlag = 1u << 14" in source("GCodeFields.h")
    assert "reservedPrimaryFields = futureExtension | internalFlag" in source("GCodeFields.h")
    assert "GCodeFields::highByteMask(GCodeFields::reservedPrimaryFields)" in source("GCodeInput.cpp")
    return bool(hits)


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)


def avr_layout(build, queue, capacity, baseline):
    # ABI-only probe of the real declarations, NOT a linked firmware saving.
    pinned = sorted((Path.home() / ".arduino15/packages/arduino/tools/avr-gcc").glob(
        "7.3.0-atmel3.6.1-arduino7/bin/avr-g++"))
    compiler = pinned[0] if pinned else shutil.which("avr-g++")
    if not compiler:
        print("CU011 AVR ABI probe unavailable in this host environment; linked measurement still required")
        return
    compiler = str(compiler)
    header = source("GCode.h")
    for label, h, expected in [("current", header, 46 if baseline else 45)] + (
        [("field-only projection", replace_once(header, "    bool internalCommand;\n", ""), 45)] if baseline else []
    ):
        (build / "cu011-layout.h").write_text(h)
        probe = ('#include <stdint.h>\n#include "cu011-layout.h"\n'
                 f'#define GCODE_BUFFER_SIZE {capacity}\n' + queue + '\n'
                 f'static_assert(sizeof(GCode)=={expected}, "AVR GCode size");\n'
                 f'static_assert(sizeof(CommandQueue)=={capacity * expected + 3}, "AVR FIFO size");\n')
        p = build / "layout.cpp"
        p.write_text(probe)
        subprocess.run([compiler, "-mmcu=atmega2560", "-std=gnu++11", "-I", str(FW),
                        "-c", str(p), "-o", str(build / "layout.o")], check=True)
        print(f"CU011 AVR ABI {label}: GCode={expected}, CommandQueue={capacity * expected + 3} B", flush=True)


def main():
    baseline = inventory()
    printer, motion, dispatch, receiver, prime = map(source, (
        "Printer.cpp", "GCodeMotion.cpp", "GCodeCommands.cpp", "GCodeInput.cpp", "StartLine.cpp"))
    capacity = int(re.search(r"^#define GCODE_BUFFER_SIZE\s+(\d+)", source("Configuration.h"), re.M)[1])
    queue = extract(receiver, "class CommandQueue {", ";")
    sections = [queue]
    for sig in ("inline bool isExtrusionAllowed(", "static bool gcodeExtrusionCalibrated(",
                "static __attribute__((noinline)) bool stageModalCoordinate(",
                "static QueueMoveResult publishGCodeMove(",
                "bool Printer::queueGCodeCoordinates(", "bool Printer::queueRelativeMMCoordinates(",
                "void Printer::admitPrintMotion("):
        if sig == "static QueueMoveResult publishGCodeMove(" and sig not in printer:
            continue
        sections.append(extract(printer, sig))
    sections.append("namespace GCodeCommands {")
    for sig in ("void queueLinearMove(", "void selectAbsolutePositioningWithSource(",
                "void selectAbsolutePositioning(", "void selectRelativePositioning("):
        if sig == "void selectAbsolutePositioningWithSource(" and sig not in motion:
            continue
        sections.append(extract(motion, sig))
    sections += [extract(dispatch, "void dispatchMotion("), "}",
                 extract(prime, "enum PrimeAxes :", ";"),
                 extract(prime, "void queuePrimeCoordinates(")]
    actual = "\n\n".join(sections)
    # The mock planner signature mirrors the real default; never quietly
    # turn a newly changed default into a successful test.
    assert re.search(r"bool ordinaryHost\s*=\s*false", source("Motion.h"))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with TemporaryDirectory(prefix="cu011-") as directory:
        build = Path(directory)
        avr_layout(build, queue, capacity, baseline)
        inc = build / "cu011-actual.inc"
        exe = build / "replay"
        compiler = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(FW), "-I", str(build),
                    f"-DGCODE_BUFFER_SIZE={capacity}", str(ROOT / "tests/cu011-command-origin.cpp"),
                    "-o", str(exe)]

        def run(body, mutant=None):
            inc.write_text(body, encoding="utf-8")
            subprocess.run(compiler, check=True, timeout=60)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10)
            if mutant is None:
                print(result.stdout, end="")
                assert result.returncode == 0, result.stderr
            else:
                assert result.returncode != 0 and "Assertion" in result.stderr, (mutant, result)
                print("CU011 negative control detected:", mutant, flush=True)

        run(actual)
        # A feed-only, no-motion or rejected queue proposal is not activity.
        admission_gate = 'if (isMovingAllowed(PSTR("G0/1")) && Printer::queueGCodeCoordinates(com))'
        run(replace_once(actual, admission_gate,
                         'if (isMovingAllowed(PSTR("G0/1")) && (Printer::queueGCodeCoordinates(com), true))'),
            "non-published host motion refreshes inactivity")
        # Exact preimages, independent fixed expectations in the C++ fixture.
        host_flag = ",0,!internal)" if baseline else ",0,true)"
        run(replace_once(actual, host_flag, ",0,false)"), "host loses nominal-domain classification")
        admission = "        Printer::admitPrintMotion();"
        run(replace_once(actual, admission, "        (void)0;"), "host loses job admission")
        typed = "feedrate,false,0,false,xyAccelerationLimit)"
        run(replace_once(actual, typed, "feedrate,false,0,true,xyAccelerationLimit)"),
            "typed relative move becomes ordinary host")
        run(replace_once(actual, "Printer::gcodeModes.setRelativeXYZ(true);",
                         'Printer::gcodeModes.setRelativeXYZ(true); Com::printInfoFLN(PSTR("Relative positioning"));'),
            "host G91 emits internal diagnostic")


if __name__ == "__main__":
    main()
