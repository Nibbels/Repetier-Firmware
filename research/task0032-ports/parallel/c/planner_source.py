"""Build the H2 host fixture using c48c392c firmware sources, never research firmware."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

FILES = """Configuration.h GCodeInput.cpp Commands.cpp Printer.cpp Motion.h Motion.cpp
MoveQueue.h MoveQueue.cpp MotionPlanner.h MotionPlanner.cpp MotionNumericDomain.h
ManualMotion.h QueueTask.h PreparedDirectProfile.h StopTailEnergy.h StepExecutor.cpp
StepExecutor.h ExtrusionOutput.h HAL.cpp UsbSerial.cpp ExtrusionPlanner.h""".split()
DIGEST = "f6e14d90937ab15cfe27be150c1d1236b97e7425af724c00b926d3c2c04037f5"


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
    order("Printer.cpp", "PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,isXYZMove,0,true)")
    order("Motion.cpp", "const bool warmup = !queue.count() && Printer::extrusionOutput.relaxDelayElapsed() && pathOptimize;",
          "MotionPlanner::prepareCheckedMove(", "if (warmup) PrintLine::publishWarmup();",
          "MotionPlanner::updateLookahead(queue);", "if (pathOptimize)", "Printer::extrusionOutput.postponeRelaxation();",
          "queue.storeRepeat()", "queue.publish(true)", "queue.extendLookahead();")
    order("StepExecutor.cpp", "uint32_t StepExecutor::initializeQueuedEnergy",
          "queuedExitEnergy=reserveQueuedExit(move);", "armQueuedEnergy(move);")
    order("HAL.cpp", "ISR(TIMER1_COMPA_vect)", "cbi(TIMSK1, OCIE1A);",
          "delay = StepExecutor::performQueueMove();", "sbi(TIMSK1, OCIE1A);")
    order("HAL.cpp", "if (PrintLine::hasLines() && !Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance())",
          "delay = StepExecutor::performQueueMove();", "else {", "Printer::extrusionOutput.onIdleTick();")
    order("Motion.h", "bool hasLines() { return queuedMoveCount() != 0; }")
    order("StepExecutor.cpp", "long StepExecutor::performQueueMove()", "return startQueuedEnergy(*move);",
          "uint32_t StepExecutor::startQueuedEnergy", "return initializeQueuedEnergy(move,0);",
          "uint32_t StepExecutor::finishQueuedSegment(", "if (queuedExitEnergy && queuedRate &&",
          "return initializeQueuedEnergy(*next,entry)+anchor;", "queuedRate=0;", "queuedExitEnergy=0;",
          "updateAdvanceSteps(move,0);", "finishMove(move,true);", "return 1000;")
    order("UsbSerial.cpp", "inline void UsbSerial::receiveInterrupt()",
          "rx_.bytes[head] = byte;", "rx_.head = next;")
    order("StepExecutor.cpp", "long StepExecutor::performMove(",
          "errors.value[E_AXIS] < move->delta[E_AXIS]", "errors.advanceQueued(E_AXIS",
          "move->stepsRemaining--;", "if (pendingNominalExtrusion()) return 1000;",
          "return finishQueuedSegment(*move,directAnchor);")
    return "\n".join((
        part("StepExecutor.h", "struct StepErrors {", "enum class DirectionOwner"),
        "struct Debt {bool advanceEnabled_; int16_t pendingSteps_;",
        part("ExtrusionOutput.h", "bool nominalDebtLocked()", "bool blocked()"),
        "};",
        "struct Relax {uint8_t relaxTicks_; int16_t leadSteps_; void setLeadSteps(int16_t){assert(false);}",
        part("ExtrusionOutput.h", "bool relaxDelayElapsed()", "// Cold publication"),
        "};",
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
