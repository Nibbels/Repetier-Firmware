"""Build the H2 host fixture using c48c392c firmware sources, never research firmware."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

FILES = """Configuration.h GCodeInput.cpp Commands.cpp Printer.cpp Motion.h Motion.cpp
MoveQueue.h MoveQueue.cpp MotionPlanner.h MotionPlanner.cpp MotionNumericDomain.h
ManualMotion.h QueueTask.h PreparedDirectProfile.h StopTailEnergy.h StepExecutor.cpp""".split()
DIGEST = "fb08be5fffb756cc4b095304778f8eb5dcdb64d1dd41a0565ab8359a060be7a2"


def fixture(folder):
    raw = {name: (folder / name).read_bytes() for name in FILES}
    if sha256(b"".join(raw.values())).hexdigest() != DIGEST:
        raise ValueError("Expected unmodified c48c392c inputs")
    src = {name: data.decode() for name, data in raw.items()}

    def part(name, start, end=None):
        data = src[name]
        lo = data.index(start)
        return data[lo:data.index(end, lo) if end else None]

    # Bind the actual caller order separately. The C++ replay starts at the
    # accepted-frame boundary and injects preflighted slots, not a second parser.
    def order(name, *markers):
        cursor = 0
        for marker in markers:
            cursor = src[name].index(marker, cursor) + len(marker)

    order("GCodeInput.cpp", "if(admitted)commandQueue.publish();",
          "stageAck(serialReceive.currentLineNumber);")
    order("Commands.cpp", "GCode* code = GCodeInput::peekCurrentCommand();",
          "Commands::executeGCode(code);", "GCodeInput::popCurrentCommand();")
    waits = part("Commands.cpp", "void Commands::checkForPeriodicalActions(",
                 "} // checkForPeriodicalActions")
    assert waits.count("GCodeInput::readFromSerial();") == 2
    order("Commands.cpp", "void Commands::checkForPeriodicalActions(",
          "if (Printer::startLine.active() || Printer::printJob.completionActive())",
          "GCodeInput::readFromSerial();", "if (state == NotBusy &&", "GCodeInput::readFromSerial();")
    order("Printer.cpp", "bool Printer::queueGCodeCoordinates", "PrintLine::waitForFreeLine()",
          "MoveTarget draft=moveTarget;", "publishGCodeMove(draft,xyz,e,proposedFeedrate)")
    order("Motion.cpp", "MotionPlanner::prepareCheckedMove(", "MotionPlanner::updateLookahead(queue);",
          "queue.storeRepeat()", "queue.publish(true)", "queue.extendLookahead();")
    order("StepExecutor.cpp", "uint32_t StepExecutor::initializeQueuedEnergy",
          "queuedExitEnergy=reserveQueuedExit(move);", "armQueuedEnergy(move);")
    return "\n".join((
        part("Configuration.h", "#define GCODE_BUFFER_SIZE", "\n"),
        part("GCodeInput.cpp", "class CommandQueue {", "struct ReceiveFrame"),
        part("GCodeInput.cpp", "static bool receiveReady()", "static void discardUnadmittedFrame"),
        part("MoveQueue.h", "class MoveQueue {", "inline const MoveQueue&"),
        part("MoveQueue.cpp", "MoveQueue PrintLine::queue;"),
        part("Motion.cpp", "bool PrintLine::waitForFreeLine()"),
        part("MotionPlanner.cpp", "static __attribute__((noinline)) float limitJump("),
        part("StepExecutor.cpp", "PrintLine* StepExecutor::readyQueuedSuccessor()",
             "uint32_t StepExecutor::startQueuedEnergy("),
    ))


def run(root):
    folder = root.resolve() / "Repetier"
    with tempfile.TemporaryDirectory() as output:
        build = Path(output)
        (build / "planner.inc").write_text(fixture(folder))
        exe = build / "planner"
        subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                        "-I", str(build), "-I", str(folder), str(Path(__file__).with_suffix(".cpp")),
                        "-o", str(exe)], check=True)
        subprocess.run([exe], check=True, cwd=build)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply c48c392c repository root")
    run(Path(sys.argv[1]))
