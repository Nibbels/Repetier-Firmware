"""Task0043 explicit job selection boundaries, not a shipping host job ID."""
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
    admission = replace(admission, "        if (zMotion.compensationEnabled() && senseOffsetControl.autoStart())\n            enableSenseOffsetnow();", "        // Idle gaps do not establish a job boundary.")
    home = read("Homing.cpp")[read("Homing.cpp").index("void Printer::homeAxesAndEnableCompensation("):]
    home = replace(home, "    if (homeAxis(xaxis, yaxis, zaxis))\n        enableCMPnow();", "    if (homeAxis(xaxis, yaxis, zaxis)) {\n        if (homeBoundary && xaxis && yaxis && zaxis) senseOffsetControl.resetSelection();\n        enableCMPnow();\n    }")
    completion = section(job, "void PrintJob::runCompletion(", "\nnamespace {")
    completion = replace(completion, "    if (beginPresentation()) {", "    if (beginPresentation()) {\n        Printer::senseOffsetControl.resetSelection();")
    stop = section(printer, "void Printer::stopPrint()", "\n    // Queue discard prevents any further nominal path steps.")
    stop = replace(stop, "    if (!printJob.beginStop())\n        return;", "    if (!printJob.beginStop())\n        return;\n    senseOffsetControl.resetSelection();")
    # Stop prefix retains actual braking, E debt, phase/inhibit publication
    # and discard; later planner resynchronization is outside this test.
    standby = section(read("RF.cpp"), "    if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;\n\n    if (!Printer::pause.isPaused()", "\n    const auto active = []")
    return {"admission.inc": admission, "home.inc": home,
            "g28.inc": section(read("GCodeMotion.cpp"), "void homeAxes(GCode* com)", "\nvoid selectAbsolutePositioning()"),
            "job.inc": section(job, "void PrintJob::service(", "// Physical presentation:") + completion,
            "stop.inc": stop + "\n}\n", "standby.inc": standby,
            "idle.inc": read("IdleStatus.cpp").replace('#include "HAL.h"\n', ""),
            "prime-entry.inc": section(read("StartLine.cpp"), "void StartLine::run(", "// Only the admitted print phase")}


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    standard = runpy.run_path(str(tests / "task0043-standard-selection.py"))
    epoch = runpy.run_path(str(tests / "task0043-selection-epoch.py"))
    candidate = epoch["once_per_epoch"](standard["single_threshold_header"]((fw / "SenseOffsetControl.h").read_text(), shared), shared["replace"])
    files = owner_fragments(fw, shared["replace"], shared["section"])
    files["SenseOffsetControl.h"] = candidate
    with TemporaryDirectory(prefix="rfx-task0043-job-boundary-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content)
        exe = build / "job-boundary"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-job-boundary.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
