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


def selected_fragments(files, fw, replace):
    # Owner 2026-12-10: G28 never resets P or rearms recognition. Preserve
    # the historical two-policy comparison above as an independent oracle.
    files = dict(files)
    files["home.inc"] = replace(files["home.inc"],
        "        if (homeBoundary && xaxis && yaxis && zaxis) senseOffsetControl.resetSelection();\n", "")
    # The actual idle panel admission and explicit completion entry already
    # have distinct callers. Carry only that stack-local distinction through
    # their existing common tail wait; do not infer a job from Ready/Idle or
    # introduce persistent job state. Accepted Stop remains its own boundary.
    files["PrintJob.h"] = replace((fw / "PrintJob.h").read_text(),
        "    void runCompletion(bool showerrors);",
        "    void runCompletion(bool showerrors, bool selectionBoundary);")
    job = replace(files["job.inc"], "if (requested) runCompletion(true);",
                  "if (requested) runCompletion(true, false);")
    job = replace(job, "    runCompletion(true);", "    runCompletion(true, true);")
    job = replace(job, "void PrintJob::runCompletion(bool showerrors) {",
                  "void PrintJob::runCompletion(bool showerrors, bool selectionBoundary) {")
    files["job.inc"] = replace(job, "        Printer::senseOffsetControl.resetSelection();",
                              "        if (selectionBoundary) Printer::senseOffsetControl.resetSelection();")
    return files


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
        for selected in (False, True):
            inputs = selected_fragments(files, fw, shared["replace"]) if selected else files
            for name, content in inputs.items():
                (build / name).write_text(content)
            exe = build / ("selected" if selected else "job-boundary")
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                            *(["-DTASK0043_SELECTED_JOB_BOUNDARY"] if selected else []),
                            str(tests / "task0043-job-boundary.cpp"), "-o", str(exe)], check=True)
            output = subprocess.check_output([str(exe)], timeout=30)
            if not selected:
                previous = output
                print(output.decode("ascii"), end="")
            else:
                rows, old = output.splitlines(keepends=True), previous.splitlines(keepends=True)
                assert len(rows) == len(old) == 4
                assert rows[1:3] == old[1:3], "selected G28 policy changed completion/Stop outcomes"
                assert rows[0] == b"Task0043 selected job/home callers: 384 G28/idle cases, wrapper preserves selection and one-shot PASS\n"
                assert rows[3] == b"Task0043 selected idle panel: 8 owner/queue/wait cases, P and consumed recognition preserved PASS\n"
                print("Task0043 selected completion/Stop epoch: 496 caller-lifecycle cases; G28 wrapper and idle-panel output preserve P/one-shot, completion/accepted Stop rearms; inner homing supplied PASS")


if __name__ == "__main__":
    main()

