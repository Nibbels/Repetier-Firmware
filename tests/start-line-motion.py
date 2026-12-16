#!/usr/bin/env python3
"""Real planner/step-owner host replay of the two M3912 -> first G1 boundaries.

Reuse the lifecycle replay's firmware extraction and hardware bindings without
changing its existing cases. The temporary overlay replaces only the fake
motion/Play bindings in this separate executable. No production source edits.
The canonical host test discovery runs this script automatically.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def between(source, first, last):
    begin = source.index(first)
    return source[begin:source.index(last, begin + len(first))]


def main():
    tests = Path(__file__).resolve().parent
    root = tests.parent
    fw = root / "Repetier"
    source = lambda name: (fw / name).read_text(encoding="utf-8")
    cpp = (tests / "pause-sense-offset.cpp").read_text(encoding="utf-8")
    py = (tests / "pause-sense-offset.py").read_text(encoding="utf-8")
    executor = source("StepExecutor.cpp")
    printer = source("Printer.cpp")
    printer_h = source("Printer.h")
    motion = source("Motion.h")
    # The independent test observes the existing E lead; no test mutation
    # of lead, pending E, or fractions at the M3912 boundary is permitted.
    cpp = replace(cpp, '#include "ExtrusionOutput.h"',
                  '#define private public\n#include "ExtrusionOutput.h"\n#undef private')
    cpp = replace(cpp, 'void poll();', '''void poll();
bool primeMotionFixture = false;
bool primeSkip = false;
void primeTimerTick();
bool primeWaitForSpace();
int primeQueueCount();
void primeMotionCase(bool skip, unsigned pauseMode);
void primePanelEvent();
''')
    cpp = replace(cpp, 'enum { Z_MIN_PIN, Z_MAX_PIN, Z_DIR_PIN, Z_STEP_PIN };',
        'enum { Z_MIN_PIN, Z_MAX_PIN, Z_DIR_PIN, Z_STEP_PIN, X_DIR_PIN, X_STEP_PIN, Y_DIR_PIN, Y_STEP_PIN };\n'
        'bool gpioLevels[8] = {};\nint32_t xyPulseBalance[2] = {};\n'
        'unsigned xyPulseRise[2] = {}, xyPulseFall[2] = {};')
    cpp = replace(cpp, '    const int32_t motor = Printer::zMotion.motorSteps();',
        '    if (pin >= Z_DIR_PIN && pin != Z_MAX_PIN) return gpioLevels[pin];\n'
        '    const int32_t motor = Printer::zMotion.motorSteps();')
    cpp = replace(cpp, 'DirectDisplacement directPosition(uint8_t axis) { return {directCurrentSteps[axis]}; }',
        '''DirectDisplacement directPosition(uint8_t axis) {
    if (!primeMotionFixture) return {directCurrentSteps[axis]};
    return {axis < Z_AXIS ? xyMotion.directPosition(axis).steps() :
            axis == Z_AXIS ? zMotion.directPosition().steps() : extruderDirect.steps()};
}''')
    cpp = replace(cpp, 'int32_t directSteps(uint8_t axis) { return directCurrentSteps[axis]; }',
        '''int32_t directSteps(uint8_t axis) {
    if (!primeMotionFixture) return directCurrentSteps[axis];
    return axis < Z_AXIS ? xyMotion.directPosition(axis).steps() :
           axis == Z_AXIS ? zMotion.directPosition().steps() : extruderDirect.steps();
}''')
    cpp = replace(cpp, 'return directCurrentSteps[axis] * axisMMPerSteps_[axis];',
                  'return directSteps(axis) * axisMMPerSteps_[axis];')
    cpp = replace(cpp, 'void stopDirectAxis(uint8_t axis) { stoppedDirectAxis = axis; }',
        '''void stopDirectAxis(uint8_t axis) {
    if (!primeMotionFixture) { stoppedDirectAxis = axis; return; }
    if (axis < Z_AXIS) xyMotion.stopDirect(axis);
    else if (axis == Z_AXIS) zMotion.stopDirectMove();
    else extruderDirect.stop();
}''')
    cpp = replace(cpp, 'bool needsCMPwait() { return false; }', 'bool needsCMPwait();')
    cpp = replace(cpp, 'void unmarkAllSteppersDisabled() {}',
        '''void unmarkAllSteppersDisabled() {}
void assertXStepper() { assert(false); }
void assertYStepper() { assert(false); }
void assertZStepper() { assert(false); }
''' + between(printer_h, '    static INLINE void setXDirection(', '    static INLINE uint8_t isAxisHomed('))
    cpp = replace(cpp, '    int deliveredSteps = 0;',
                  '    int deliveredSteps = 0;\n    unsigned forwardPulses = 0, reversePulses = 0;')
    cpp = replace(cpp, '        current->deliveredSteps += current->stepperDirection;',
        '''        current->deliveredSteps += current->stepperDirection;
        assert(current->stepperDirection == 1 || current->stepperDirection == -1);
        if (current->stepperDirection > 0) ++current->forwardPulses;
        else ++current->reversePulses;''')
    cpp = replace(cpp, '    static void applyCurrentSettings() {}',
        '    static void applyCurrentSettings() {}\n    static void assertEnable() { assert(false); }')
    cpp = replace(cpp, '    void setWaitForXLinesFilled(uint8_t depth) { warmupDepth = depth; }',
        '''    void setWaitForXLinesFilled(uint8_t depth) { warmupDepth = depth; }
    uint8_t getWaitForXLinesFilled() const { return warmupDepth; }
    bool isXPositiveMove() const { return isPositiveMoveOfAxis(X_AXIS); }
    bool isYPositiveMove() const { return isPositiveMoveOfAxis(Y_AXIS); }
    bool isZPositiveMove() const { return isPositiveMoveOfAxis(Z_AXIS); }
''' + between(motion, '    static bool mechanicalRetreatActive()', '    static bool hasStoppableDirectMove()'))
    cpp = replace(cpp, 'static bool hasLines() { return linesCount; }',
                  'static bool hasLines() { return primeMotionFixture ? primeQueueCount() : linesCount; }\n'
                  '    static bool hasActiveQueuedMove();')
    cpp = replace(cpp, 'static int queuedMoveCount() { return linesCount; }',
                  'static int queuedMoveCount() { return primeMotionFixture ? primeQueueCount() : linesCount; }')
    cpp = replace(cpp, 'static bool waitForFreeLine() {',
                  'static bool waitForFreeLine() {\n        if (primeMotionFixture) return primeWaitForSpace();')
    old = between(cpp, 'bool hasQueuedOvertravel() { return false; }', 'struct UIDisplay {')
    cpp = replace(cpp, old,
        '''#define private public
#include "StepExecutor.h"
#undef private
bool fixtureQueueMoving = false;
constexpr uint8_t stepperEnableDelayMs = 25;
namespace Calibration { ScanSession scanSession; }
namespace HAL { bool heaterLeaseFault(); }
''')
    cpp = cpp.replace('StepExecutor::queueMoving', 'fixtureQueueMoving')
    # The physical keypad is the fixture. The debounced, nonrepeatable
    # foreground action selection and Pause/Play handlers are actual source.
    # No menu maintenance session is opened in these scenarios.
    ui = source("Ui.cpp")
    ui_actions = source("UiActions.cpp")
    ui_header = source("Ui.h")
    cpp = replace(cpp, '    void unprotect() { interruptsEnabled = previousState; }',
                  '    void unprotect() { interruptsEnabled = previousState; }\n'
                  '    void protect() { interruptsEnabled = false; }')
    cpp = replace(cpp, 'void unmarkAllSteppersDisabled() {}',
                  'void unmarkAllSteppersDisabled() {}\nvoid allowMovement() {}')
    panel_fields = '''struct UIDisplay {
    int lastAction=0, repeatDuration=0, activeAction=0;
    millis_t acceptedButtonStart_=0, nextRepeat=0, autoReturnTime_=0, lastSwitch=0, lastRefresh=0;
    bool autoReturnMessage_=false;
    void* menu[2]={};
    void slowAction();
    void executeAction(int action);
    void refreshEmergencyPage() { assert(false); }
'''
    if 'int lastButtonAction = 0' not in cpp:
        panel_fields += '    int lastButtonAction=0;\n    millis_t lastButtonStart=0;\n'
    if 'serviceMaintenanceKeys(buttonAction, buttonStart)' in ui:
        panel_fields += '''    bool serviceMaintenanceKeys(int, millis_t) { return false; }
    bool maintenanceOpen() const { return false; }
'''
    cpp = replace(cpp, 'struct UIDisplay {', 'static int ui_menu_message;\n' + panel_fields)
    cpp = replace(cpp, 'void Commands::checkForPeriodicalActions(FirmwareState state) {',
        '''void Commands::checkForPeriodicalActions(FirmwareState state) {
    if (primeMotionFixture) {
        primePanelEvent();
        primeTimerTick();
        Printer::pause.serviceMotion();
        return;
    }''')
    direct_fixture = between(cpp,
        'void Printer::offsetRelativeStepsCoordinates(long x, long y, long z, long e, DirectMoveMode', ') {') + ') {'
    cpp = replace(cpp, direct_fixture,
        '''void Printer::offsetRelativeStepsCoordinates(long x, long y, long z, long e, DirectMoveMode task) {
    if (primeMotionFixture) {
        offsetRelativeStepsCoordinatesActual(x,y,z,e,task);
        return;
    }''')
    cpp = replace(cpp, 'int main(int argc, char** argv) {',
        '''#include "start-line-motion-case.inc"

int main(int argc, char** argv) {
    assert(argc == 2);
    if (!std::strcmp(argv[1],"prime-motion-complete") || !std::strcmp(argv[1],"prime-motion-play")) {
        primeMotionCase(!std::strcmp(argv[1],"prime-motion-play"),0);
        return 0;
    }
    if (!std::strcmp(argv[1],"prime-motion-pause-full") || !std::strcmp(argv[1],"prime-motion-pause-low")) {
        primeMotionCase(true,!std::strcmp(argv[1],"prime-motion-pause-full") ? 1 : 2);
        return 0;
    }''')
    # The common replay extracts just individual executor functions for its
    # lifecycle unit tests. Use the complete live executor in this binary.
    # Keep the independent lifecycle fixture's E-slot entry; the two
    # distance-kernel fragments must not duplicate the full executor.
    py = replace(py,
        '        section(executor, "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d);", "\\nstatic bool queuedBrakeRequested()"),',
        '        Path(tests / "prime-executor.inc").read_text(encoding="utf-8"),')
    py = replace(py,
        '        section(executor, "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {", "\\nuint32_t StepExecutor::armQueuedEnergy("),', '')
    py = replace(py,
        '        section(executor, "inline void StepExecutor::updateAdvanceSteps(", "\\nvoid StepExecutor::stepSlowedZCompensation("),', '')
    py = replace(py,
        '        section(executor, "template <int8_t limitDirection>", "\\n/**\\n  Processes the one-and-only direct move"),', '')
    # The complete ZMotion.cpp below already provides configureTravel.
    # Retain the common fixture's real travel setup, but only one definition.
    py = replace(py,
        '        section(z_motion, "void ZMotion::configureTravel(", "\\nbool ZMotion::correctionLimited("),', '')
    py = replace(py,
        '        section(z_motion, "bool ZMotion::correctionLimited(", "\\nbool ZMotion::correctionCanMove("),', '')
    py = replace(py,
        '        section(z_motion, "int32_t ZMotion::stepCorrection()", "\\nbool ZMotion::balanceOpposingCorrection("),', '')
    # The physical motion case owns GPIO edges. Keep the shared READ adapter
    # and declaration, but provide only the case's single WRITE definition.
    cpp = replace(cpp, between(cpp, 'void WRITE(int pin, bool high) {',
                               '\n#include "RMathBounds.h"'), '')
    # Avoid a duplicate free-standing E-slot helper referring to stale fake
    # ownership variables in the old cases. They are never called here;
    # the fixture still compiles their original extracted body.
    full_executor = executor[executor.index('#include "ExactQueuedPeriod.h"'):]
    full_executor = ('\n'.join(between(ui_header, 'constexpr int ' + action, '\n')
                     for action in ('UI_ACTION_RF_PAUSE', 'UI_ACTION_RF_CONTINUE')) + '\n'
                     + between(ui_header, 'constexpr int UI_FLAG_SLOW_ACTION_RUNNING', '\n') + '\n'
                     + full_executor)
    full_executor += '\nbool PrintLine::hasActiveQueuedMove() { return queue.active() != nullptr; }\n'
    full_executor += '\n' + between(ui, '// Panel input and status-page timing.', 'bool UIMenuEntry::showEntry()')
    full_executor += '\nstatic_assert(keyDebounceMs == 10, "unchanged debounce");\n'
    full_executor += '\n' + between(ui, 'void UIDisplay::slowAction() {', '} // slowAction') + '}\n'
    full_executor += ('\nvoid UIDisplay::executeAction(int action) {\n'
                      '    assert(!Printer::printJob.machineFaulted());\n'
                      '    switch (action) {\n'
                      + between(ui_actions, '    case UI_ACTION_RF_PAUSE:', '\n\n    /*')
                      + '\n    default: assert(false);\n    }\n}\n')
    timer_dispatch = between(source("HAL.cpp"), '        const bool directActive = PrintLine::directMoveActive();',
                             '\n    }\n    // One final compare commit')
    # Two exact idle IRQ windows. The host checks motion order only.
    # task0032-long-wait checks its owner and the AVR CFG checks entry/exit.
    timer_dispatch = replace(timer_dispatch, r'asm volatile("sei\n\tnop\n\tnop\n\tcli" ::: "memory");', '(void)0;')
    timer_dispatch = replace(timer_dispatch, r'asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");', '(void)0;')
    assert 'asm volatile' not in timer_dispatch
    full_executor = replace(full_executor, 'MotorWake motorWake;\n', '')
    # Compile the real Z owner and actual queue admission / panel predicate.
    full_executor += '\n' + source("ZMotion.cpp").split('\n', 1)[1]
    full_executor += '\n' + between(printer, 'bool Printer::needsCMPwait(', '\nvoid Printer::beginSenseOffsetSelection()')
    # Executor must follow the generated queue class, which it does at the
    # unified distance-kernel extraction position. Play uses RF action IDs
    # emitted earlier by the common runner.
    start = py.index('        subprocess.run([*compile_replay, "-o", str(executable)], check=True)')
    end = py.index('\n\n\nif __name__', start)
    py = py[:start] + '''        subprocess.run([*compile_replay, "-DNUM_EXTRUDER=2", "-o", str(executable)], check=True)
        for scenario in ("prime-motion-complete", "prime-motion-play",
                         "prime-motion-pause-full", "prime-motion-pause-low"):
            subprocess.run([str(executable), scenario], check=True, timeout=30)
''' + py[end:]
    with TemporaryDirectory(prefix="rfx-m3912-motion-") as directory:
        temp = Path(directory)
        for dirname in ("Repetier", "research"):
            (temp / dirname).symlink_to(root / dirname, target_is_directory=True)
        overlay = temp / "tests"
        overlay.mkdir()
        # Reuse task-private fixture fragments included by the current
        # shared lifecycle source (e.g. the panel-jog handoff).
        for fixture in tests.glob("*.inc"):
            if fixture.name != "start-line-motion-case.inc":
                (overlay / fixture.name).symlink_to(fixture)
        (overlay / "pause-sense-offset.cpp").write_text(cpp, encoding="utf-8")
        (overlay / "prime-executor.inc").write_text(full_executor, encoding="utf-8")
        (overlay / "prime-timer-dispatch.inc").write_text(timer_dispatch, encoding="utf-8")
        (overlay / "start-line-motion-case.inc").write_text(
            (tests / "start-line-motion-case.inc").read_text(encoding="utf-8"), encoding="utf-8")
        (overlay / "run.py").write_text(py, encoding="utf-8")
        (overlay / "scan_settings_variant.py").symlink_to(tests / "scan_settings_variant.py")
        subprocess.run([sys.executable, overlay / "run.py"], check=True)


if __name__ == "__main__":
    main()
