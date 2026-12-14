"""Private composition of actual outer dispatch and nested service owners.

The caller supplies strictExecuteHost and strictPeriodic, plus bool strictCase.
Only transport/diagnostic/UI/periodic tick inputs are quiet fixture seams.
CommandQueue, peek/pop, commandLoop and the nested scheduler are live source.
No alternate FIFO or replacement lifecycle implementation is introduced.
"""


def replace(source, old, new):
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new, 1)


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first + len(start))]


def transform(cpp, fw, nested_release=False):
    """Return a transformed fixture and an extracted owner fragment.

    Write the second result as task0043-first-model-command.inc in the build
    include directory. Define strictCase before the fixture's GCodeInput and
    supply strictExecuteHost(GCode*) and strictPeriodic(FirmwareState) later.
    The fragment is included before main, after shared actual firmware bodies.
    nested_release deliberately inserts the rejected outer-service-in-wait
    mutant; the caller must expect its precise old-frame assertion to fail.
    """
    commands = (fw / "Commands.cpp").read_text(encoding="utf-8")
    receiver = (fw / "GCodeInput.cpp").read_text(encoding="utf-8")
    cpp = replace(cpp, "enum FirmwareState { Paused, Processing, WaitHeater };",
                  "enum FirmwareState { Paused, Processing, WaitHeater, NotBusy, Calibrating };\n"
                  "void strictPeriodic(FirmwareState);\n")
    cpp = replace(cpp, "void checkForPeriodicalActions(FirmwareState);",
                  "void checkForPeriodicalActions(FirmwareState);\n"
                  "void strictActualPeriodic(FirmwareState);\n"
                  "void commandLoop();\n")
    cpp = replace(cpp, "struct UIDisplay {", """struct UIDisplay {
    bool maintenanceOpen() const { return false; }
    void leaveMaintenanceForHost() { assert(false); }
    bool needsFastKeyService(uint32_t) const { return false; }
    void slowAction() { assert(false); }
    void refreshEmergencyPage() { assert(false); }
    void serviceDisplay() {}
""")
    cpp = replace(cpp, "struct GCode {", """struct GCode {
    bool hasG() const { return false; }
    bool hasM() const { return true; }
""")
    queue = section(receiver, "class CommandQueue {", "struct ReceiveFrame {")
    assert queue.count("CommandQueue commandQueue;") == 1
    actual_fifo = section(receiver, "GCode* GCodeInput::peekCurrentCommand()", "// Receive one complete command")
    old_receiver = section(cpp, "struct GCodeInput {", "\nvoid showIdle()")
    cpp = replace(cpp, old_receiver, "\nnamespace {\n" + queue + "}\n" + """
struct GCodeInput {
    static GCode* peekCurrentCommand();
    static void popCurrentCommand();
    static void readFromSerial() {
        if (!strictCase) assert(Printer::printJob.hostCommandsBlocked());
        ++incomingReads;
    }
    static bool dispatchDeferred() { return false; }
    static void serviceTransportTx() {}
    static bool transportFailed() { return false; }
    static void serviceEmergencyInput() {}
    static void keepAlive(FirmwareState) {}
};
""" + actual_fifo)
    cpp = replace(cpp, "void Commands::checkForPeriodicalActions(FirmwareState state) {",
                  """void Commands::checkForPeriodicalActions(FirmwareState state) {
    if (strictCase) {
        strictPeriodic(state);
        strictActualPeriodic(state);
        return;
    }
""")
    cpp = replace(cpp, "int main(int argc, char** argv) {",
                  '#include "task0043-first-model-command.inc"\n\n'
                  'int main(int argc, char** argv) {')

    outer = section(commands, "static bool deferHostForPanel(", "// Shared by the command loop")
    nested = section(commands, "void Commands::checkForPeriodicalActions(enum FirmwareState state)",
                     "void MachineInactivity::WaitOwner::admit()")
    nested = replace(nested, "void Commands::checkForPeriodicalActions(",
                     "void Commands::strictActualPeriodic(")
    if nested_release:
        nested = replace(nested, "        loopFeatures();",
                         "        loopFeatures();\n"
                         "        Printer::printJob.servicePendingOutput(HAL::timeInMilliseconds());")
    seams = """
// Diagnostic media and transport are inactive; no receiver/parser or thermal
// safety proof is claimed. Both actual command retirement and scheduler
// ownership remain exercised, and the feature tick uses real PrintJob::service.
namespace DiagnosticHistory {
bool activeUnit() { return false; }
bool takeStorageFault() { return false; }
void continueActive() { assert(false); }
void service(bool=false) {}
}
namespace Calibration { bool zOffsetHostCommandPending() { return false; } }
namespace Printer {
void finishMotionFault() { assert(false); }
void stopForTransportFault() { assert(false); }
void stopForDiagnosticStorageFault() { assert(false); }
void servicePanelJog() { assert(false); }
}
namespace HAL {
bool serialByteAvailable() { assert(false); return false; } // No completed thermal tick in this fixture.
bool takeCompensationTick() { return false; }
bool takeScanTick() { return false; }
bool temperatureTickPending() { return false; }
bool takeFeatureTick() { return true; }
}
void strictExecuteHost(GCode*);
namespace Commands {
void executeGCode(GCode* code) { strictExecuteHost(code); }
bool serviceTemperatureTick() { return false; }
// serviceStrainGauge is supplied by the shared actual-driver fixture.
void printTemperatures() { assert(false); }
}
static void serviceThermalEmergency() { assert(false); }
void loopFeatures() { Printer::printJob.service(HAL::timeInMilliseconds()); }
void handleScanWorkTasks(bool) {}
"""
    return cpp, seams + outer + nested
