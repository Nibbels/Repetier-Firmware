"""Task0043 installed job/selection owners; no generated policy or host job ID."""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def owner_fragments(fw, replace, section):
    def read(name):
        return (fw / name).read_text()
    printer, job = read("Printer.cpp"), read("PrintJob.cpp")
    admission = section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait(")
    home = read("Homing.cpp")[read("Homing.cpp").index("void Printer::homeAxesAndEnableCompensation("):]
    completion = section(job, "void PrintJob::runCompletion(", "\nnamespace {")
    stop = section(printer, "void Printer::stopPrint()", "\n    // Queue discard prevents any further nominal path steps.")
    # Stop prefix retains actual braking, E debt, phase/inhibit publication
    # and discard; later planner resynchronization is outside this test.
    standby = section(read("RF.cpp"), "    if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;\n\n    if (!Printer::pause.isPaused()", "\n    const auto active = []")
    return {"admission.inc": admission, "home.inc": home,
            "selection.inc": section(printer, "void Printer::beginSenseOffsetSelection()", "void Printer::loseSenseOffsetReferenceLocked()"),
            "PrintJob.h": read("PrintJob.h"),
            "g28.inc": section(read("GCodeMotion.cpp"), "void homeAxes(GCode* com)", "\nvoid selectAbsolutePositioning()"),
            "job.inc": section(job, "void PrintJob::service(", "// Physical presentation:") + completion,
            "stop.inc": stop + "\n}\n", "standby.inc": standby,
            "idle.inc": read("IdleStatus.cpp").replace('#include "HAL.h"\n', ""),
            "prime-entry.inc": section(read("StartLine.cpp"), "void StartLine::run(", "// Only the admitted print phase")}


def selected_fragments(files, fw, replace):
    # The installed sources already contain the selected caller distinction.
    return dict(files)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    files = owner_fragments(fw, shared["replace"], shared["section"])
    with TemporaryDirectory(prefix="rfx-task0043-job-boundary-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content)
        exe = build / "job-boundary"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-job-boundary.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30, cwd=build)


if __name__ == "__main__":
    main()
