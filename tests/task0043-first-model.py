"""Installed executed minimum on actual publication, activation and lifecycle owners.

Completed nominal slots, homing outcome, hardware and foreground time are
finite fixture inputs. This is not a Timer1 timing or physical deposition
claim. The selected strict closure of b776 is replaced by the owner-approved
minimum. Historical first-layer/epoch outputs remain independent and unchanged.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def replace(source, old, new):
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new, 1)


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def inputs(tests):
    root = tests.parent
    fw = root / "Repetier"
    read = lambda name: (fw / name).read_text(encoding="utf-8")
    cpp = (tests / "pause-sense-offset.cpp").read_text()
    py = (tests / "pause-sense-offset.py").read_text()
    motion, printer, job = read("Motion.cpp"), read("Printer.cpp"), read("PrintJob.cpp")
    # The first model transaction follows every rejecting preflight and
    # NoMotion, but precedes even warmup publication into the actual queue.
    motion = replace(motion, "    Printer::unmarkAllSteppersDisabled();\n",
        "    strictPublish(*p,Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS),ordinaryHost,Printer::startLine.active());\n"
        "    Printer::unmarkAllSteppersDisabled();\n")
    printer_header = read("Printer.h")
    printer = replace(printer, "    senseOffsetMinimum.beginSelection();\n",
        "    senseOffsetMinimum.beginSelection();\n    strictBeginSelection();\n")
    printer = replace(printer, "    senseOffsetMinimum.loseReference();\n    senseOffsetControl.revokeObservationLocked();\n",
        "    senseOffsetMinimum.loseReference();\n    senseOffsetControl.revokeObservationLocked();\n    strictReferenceLoss();\n")
    job_header = read("PrintJob.h")

    cpp = replace(cpp, "void poll();", """void poll();
struct PrintLine;
void strictPublish(PrintLine&,int32_t,bool,bool);
void strictActivate(PrintLine&,uint8_t);
void strictReferenceLoss();
void strictBeginSelection();
bool strictCase=false;
int strictQueueCount();
void strictDiscardQueue();
void strictRetireOne();
void strictMain();
""")
    cpp = replace(cpp, "static bool hasLines() { return linesCount; }",
        "static bool hasLines() { return strictCase?strictQueueCount()!=0:linesCount!=0; }")
    cpp = replace(cpp, "static int queuedMoveCount() { return linesCount; }",
        "static int queuedMoveCount() { return strictCase?strictQueueCount():linesCount; }")
    cpp = replace(cpp, "static void discardQueuedMoves() { linesCount = 0; queuedTask = QueueTask::None; }",
        "static void discardQueuedMoves() { if(strictCase){strictDiscardQueue();return;} linesCount = 0; queuedTask = QueueTask::None; }")
    cpp = replace(cpp, "    static bool queueMoving;", """    static bool queueMoving;
    enum class DirectionOwner { Queued, Direct };
    static DirectionOwner directionOwner;
    static int32_t queuedPrimarySteps;
    static float nominalFeedrate_;
    static void finishMove(PrintLine&,bool);
    static void initializeQueuedPath(PrintLine&);
    static void adjustDirections(PrintLine&);
""")
    command = runpy.run_path(str(root / "research/task0043/first-model-command.py"))
    cpp, command_owner = command["transform"](cpp, fw)
    # Reuse actual executor initialization/retirement with supplied completed
    # slots. No synthetic copy of the FIFO or whole step scheduler is needed.
    executor = read("StepExecutor.cpp")
    actual = section(executor, "static inline bool pendingNominalExtrusionLocked()", "\n/**")
    actual += section(executor, "inline void StepExecutor::finishMove(", "uint32_t StepExecutor::finishQueuedSegment(")
    actual = replace(actual,
        "        if (Printer::senseOffsetMinimum.activate(move, Printer::zMotion.nominalStepsLocked())\n"
        "                == FirstModelLayer::Change::Lower)",
        "        const auto change = Printer::senseOffsetMinimum.activate(move, Printer::zMotion.nominalStepsLocked());\n"
        "        strictActivate(move,static_cast<uint8_t>(change));\n"
        "        if (change == FirstModelLayer::Change::Lower)")
    queue = read("MoveQueue.h")
    discard = section(queue, "inline void PrintLine::discardQueuedMoves() {", "\ninline void PrintLine::queueTask(")
    discard = replace(discard, "inline void PrintLine::discardQueuedMoves() {", "void strictDiscardQueue() {")
    discard = replace(discard, "    queue.clear();", "    PrintLine::queue.clear();")
    cpp = replace(cpp, '#include "pause-sense-offset-firmware.inc"',
        '#include "pause-sense-offset-firmware.inc"\n'
        '#include "strict-executor.inc"\n#include "task0043-first-model.inc"')
    cpp = replace(cpp, "int main(int argc, char** argv) {",
        "int main(int argc, char** argv) {\n    if(argc==2&&!std::strcmp(argv[1],\"strict-first-model\")){strictMain();return 0;}")
    # The common runner resolves its own file, hence it must be a real copy.
    start = py.index('        subprocess.run([*compile_replay, "-o", str(executable)], check=True)')
    end = py.index('\n\n\nif __name__', start)
    py = py[:start] + '''        subprocess.run([*compile_replay, "-I", str(tests), "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-o", str(executable)], check=True)
        result = subprocess.run([str(executable), "strict-first-model"], capture_output=True, text=True, timeout=30)
        expected = os.environ.get("TASK0043_FIRST_MODEL_EXPECT")
        if expected:
            assert result.returncode == -6, (result.returncode, result.stderr)
            assert expected in result.stderr, result.stderr
        else:
            assert result.returncode == 0, result.stderr
            print(result.stdout, end="")
''' + py[end:]
    return cpp, py, {"Motion.cpp": motion, "Printer.cpp": printer, "Printer.h": printer_header, "PrintJob.cpp": job,
                     "PrintJob.h": job_header}, actual, discard, command_owner


def main():
    tests = Path(__file__).resolve().parent
    root = tests.parent
    cpp, py, changed, actual, discard, command_owner = inputs(tests)
    # Run the existing independent lifecycle and mutation assertions against
    # the production policy source, not a separately maintained implementation.
    policy = (root / "Repetier/SenseOffsetMinimum.h").read_text()
    variants = [("selected", policy, None, None, None, None)]
    variants.append(("reference-rearm", replace(policy,
        "void loseReference(){minimum_=INT32_MIN;}", "void loseReference(){minimum_=INT32_MIN;unused_=true;}"),
        None, None, None, "reference loss reopened a consumed first-model right"))
    variants.append(("prefix-consumes", replace(policy,
        "return ordinaryHost&&!prime&&move.isXOrYMove()&&(move.joinFlags&FLAG_JOIN_EXTRUDING);",
        "(void)move;return ordinaryHost&&!prime;"), None, None, None,
        "strict first model membership differs from fixed command oracle"))
    variants.append(("unsupported-delays", replace(policy, "        if(unused_){\n",
        "        if(unused_){\n            if(!supported)return false;\n"), None, None, None,
        "unsupported first model kept a delayed opening"))
    variants.append(("fresh-prefix-denied", replace(policy, "        if(unused_){\n",
        "        if(unused_){\n            if(PrintLine::hasLines())return false;\n"), None, None, None,
        "eligible first model rejected after fresh prefix"))
    commands = (root / "Repetier/Commands.cpp").read_text()
    variants.append(("pending-only-settlement", policy, replace(commands,
        "settled = advance.drain();", "settled = !advance.pendingSteps();"), None, None,
        "pending zero does not establish settled Advance"))
    variants.append(("nested-release", policy, None, replace(command_owner,
        "        loopFeatures();", "        loopFeatures();\n        Printer::printJob.servicePendingOutput(HAL::timeInMilliseconds());"),
        None, "nested service released an old command frame"))
    variants.append(("publication-minimum", replace(policy,
        "        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;", "        minimum_=z;\n        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;"),
        None, None, None, "publication changed the executed minimum"))
    variants.append(("higher-closes", replace(policy,
        "        if(executedZ<minimum_)",
        "        if(executedZ>minimum_){minimum_=INT32_MIN;return Change::None;}\n        if(executedZ<minimum_)"),
        None, None, None, "higher extrusion closed or raised the minimum"))
    variants.append(("short-activation-skipped", policy, None, None,
        replace(actual,
            "const auto change = Printer::senseOffsetMinimum.activate(move, Printer::zMotion.nominalStepsLocked());",
            "const auto change = move.delta[move.primaryAxis]>1 ? Printer::senseOffsetMinimum.activate(move, Printer::zMotion.nominalStepsLocked()) : FirstModelLayer::Change::None;"),
        "one-step lower segment lost its minimum or sticky reset"))
    variants.append(("known-prime-included", replace(policy,
        "return ordinaryHost&&!prime&&move.isXOrYMove()",
        "(void)prime;return ordinaryHost&&move.isXOrYMove()"),
        None, None, None, "known prime entered ordinary minimum classification"))
    with TemporaryDirectory(prefix="rfx-task0043-first-model-") as directory:
        temp = Path(directory)
        fw = temp / "Repetier"
        fw.mkdir()
        for source in (root / "Repetier").iterdir():
            if source.name not in changed and source.name not in ("Commands.cpp", "SenseOffsetMinimum.h"):
                (fw / source.name).symlink_to(source, target_is_directory=source.is_dir())
        for name, content in changed.items():
            (fw / name).write_text(content)
        (temp / "research").symlink_to(root / "research", target_is_directory=True)
        overlay = temp / "tests"
        overlay.mkdir()
        for source in tests.iterdir():
            if source.name not in ("pause-sense-offset.cpp", "pause-sense-offset.py", "task0043-first-model-policy.inc"):
                (overlay / source.name).symlink_to(source, target_is_directory=source.is_dir())
        (overlay / "pause-sense-offset.cpp").write_text(cpp)
        (overlay / "pause-sense-offset.py").write_text(py)
        (overlay / "strict-discard.inc").write_text(discard)
        for name, selected_policy, selected_commands, selected_command_owner, selected_actual, expected in variants:
            (fw / "SenseOffsetMinimum.h").write_text(selected_policy)
            (overlay / "strict-executor.inc").write_text(selected_actual or actual)
            (overlay / "task0043-first-model-command.inc").write_text(selected_command_owner or command_owner)
            (fw / "Commands.cpp").write_text(selected_commands or commands)
            env = dict(os.environ)
            env.pop("TASK0043_FIRST_MODEL_EXPECT", None)
            if expected:env["TASK0043_FIRST_MODEL_EXPECT"] = expected
            try:
                subprocess.run([sys.executable, overlay / "pause-sense-offset.py"], check=True, env=env)
            except subprocess.CalledProcessError as error:
                raise RuntimeError("first-model variant failed: " + name) from error
        print("Task0043 executed minimum negative controls: 10 compiled reference/prefix/context/settlement/outer-release/lookahead/higher-close/short-activation/prime regressions rejected PASS")


if __name__ == "__main__":
    main()
