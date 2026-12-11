"""Replay print lifecycle transitions with the current firmware routines."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import sys

# CI verifies that the source checkout is unchanged after host replay.
sys.dont_write_bytecode = True
from scan_settings_variant import variant_headers


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first + len(start))]


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    rf = (firmware / "RF.cpp").read_text(encoding="utf-8")
    probe = (firmware / "ScanProbe.cpp").read_text(encoding="utf-8")
    pressure = (firmware / "PressureFeatures.cpp").read_text(encoding="utf-8")
    mesh = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
    motion_safety = (firmware / "MotionSafety.h").read_text(encoding="utf-8")
    ui_header = (firmware / "Ui.h").read_text(encoding="utf-8")
    ui_actions = (firmware / "UiActions.cpp").read_text(encoding="utf-8")
    motion = (firmware / "Motion.h").read_text(encoding="utf-8")
    move_queue = (firmware / "MoveQueue.h").read_text(encoding="utf-8")
    move_reserve = (firmware / "MoveQueue.cpp").read_text(encoding="utf-8")
    move_planner = (firmware / "Motion.cpp").read_text(encoding="utf-8")
    planner = (firmware / "MotionPlanner.cpp").read_text(encoding="utf-8")
    executor = (firmware / "StepExecutor.cpp").read_text(encoding="utf-8")
    executor_header = (firmware / "StepExecutor.h").read_text(encoding="utf-8")
    printer = (firmware / "Printer.cpp").read_text(encoding="utf-8")
    homing = (firmware / "Homing.cpp").read_text(encoding="utf-8")
    printer_header = (firmware / "Printer.h").read_text(encoding="utf-8")
    eeprom_source = (firmware / "EepromZoneRuntime.cpp").read_text(encoding="utf-8")
    pause = (firmware / "PrintPause.cpp").read_text(encoding="utf-8")
    idle = (firmware / "IdleStatus.cpp").read_text(encoding="utf-8")
    stop = (firmware / "PrintJob.cpp").read_text(encoding="utf-8")
    z_motion = (firmware / "ZMotion.cpp").read_text(encoding="utf-8")
    dms = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    # Observe the actual fresh-controller consumption and final commit seam.
    # Supplied ADC events remain a hardware fixture; no learning algorithm is
    # duplicated here. task0043-fresh-runtime.py replays the installed TWI/ADC.
    pressure = pressure.replace("            const auto decision = controller.observe(",
                                "            ++acceptedSenseConversions;\n            const auto decision = controller.observe(", 1)
    pressure = pressure.replace("            if (decision.completed) {",
                                "            if (decision.completed) {\n                ++completedSenseDecisions;", 1)
    # Keep the original callback after increment preparation and before the
    # foreground-owned thermal/ADC freshness snapshots.
    commit_snapshot = "                const uint32_t checkedAt = HAL::timeInMilliseconds();"
    assert pressure.count(commit_snapshot) == 1
    pressure = pressure.replace(commit_snapshot,
                                "                if (duringSenseCommit) duringSenseCommit();\n" + commit_snapshot, 1)
    start_line = (firmware / "StartLine.cpp").read_text(encoding="utf-8")
    # Keep lifecycle-only recording separate from the real motion replay.
    # The actual local helper is compiled unmodified; only the three producer
    # call sites route through a fixture observer. The staging case calls the
    # actual helper directly, and the full motion case uses the real planner.
    producer = section(start_line, "void queueLines(", "\nstruct ExtrusionState")
    assert producer.count("queuePrimeCoordinates(") == 3
    observer = """
void observePrimeCoordinates(uint8_t axes, float x, float y, float z, float e, float speed) {
    assert(Printer::startLine.active() && !Printer::printJob.commandsBlocked());
    if (PrintLine::replayQueuePublication) {
        queuePrimeCoordinates(axes,x,y,z,e,speed);
        if (!Printer::startLine.skipRequested()) ++primeMoves;
        return;
    }
    recordPrimeCoordinates(axes,x,y,z,e,speed);
}

"""
    start_line = start_line.replace(producer, observer + producer.replace(
        "queuePrimeCoordinates(", "observePrimeCoordinates("), 1)
    hal = (firmware / "HAL.cpp").read_text(encoding="utf-8")
    commands = (firmware / "Commands.cpp").read_text(encoding="utf-8")
    motion_commands = (firmware / "GCodeMotion.cpp").read_text(encoding="utf-8")
    extruder = (firmware / "Extruder.cpp").read_text(encoding="utf-8")
    thermal = (firmware / "TemperatureControl.cpp").read_text(encoding="utf-8")
    extruder_header = (firmware / "Extruder.h").read_text(encoding="utf-8")
    # Compile the actual production upper geometry owner and the frozen
    # research implementation for exact bit-equivalence. Ordinary host
    # tests use the production geometry; only the comparison builds the
    # former sqrt geometry as a separate fixture method.
    def host_root(path, table):
        text = path.read_text(encoding="utf-8")
        text = text.replace("#pragma once", "").replace("#include <avr/pgmspace.h>", "")
        text = text.replace("[] PROGMEM", "[]")
        text = text.replace(f"pgm_read_word({table}+i+1)", f"{table}[i+1]")
        return text.replace(f"pgm_read_word({table}+i)", f"{table}[i]")
    root = host_root(firmware / "FastRoot98.h", "roots1024Upper")
    reference_root = host_root(tests.parent / "research/task0039/FastRoot98.h", "roots1024")
    assert "ordinaryHost && occupancy >= MOVE_CACHE_LOW" in move_planner
    assert "conservativeUpper ? fastGeometryUpperRoot(distanceSquared)" in move_planner
    # Observe the actual planner's local nominal time, without retaining
    # a duration field or a signed total-time limit in the firmware slot.
    # This is diagnostic only: the production step profile is untouched.
    planner_body = planner.split('#include "MotionPlanner.h"\n', 1)[1]
    marker = "    stepProfile.vMax = F_CPU / limitInterval;"
    assert planner_body.count(marker) == 1
    planner_body = planner_body.replace(marker,
        "    move.timeInTicks = limitInterval != requestedInterval || floorHost"
        " ? double(limitInterval)*primarySteps : std::trunc(double(timeForMove));\n" + marker)
    fragments = [root, reference_root,
        "namespace Printer {\n" + section(printer_header, "static inline void disableCMPnow() {",
            "\n    static void disableCMPnow(bool wait);").replace("static inline", "inline", 1) + "\n}",
        section(ui_header, "constexpr int UI_ACTION_RF_HEAT_BED_UP", "constexpr int UI_ACTION_RF_PAUSE"),
        section(motion, "    static bool hasStoppableDirectMove()", "\n\n")
        .replace("    static bool hasStoppableDirectMove()", "bool PrintLine::hasStoppableDirectMove()", 1),
        # Fresh lifecycle events populate the actual cached metadata. Compile
        # both production age/identity checks, including their real age limit;
        # only ADC events and frames remain supplied fixture input.
        "namespace {\n" + section(dms, "constexpr uint32_t conversionTimeoutMs =", "\n") + "\n}\n"
        + section(dms, "uint16_t StrainGauge::sampleFreshFor(", "StrainGauge::Availability StrainGauge::latest(")
        + section(dms, "uint16_t StrainGauge::currentFreshFor(", "StrainGauge::Availability StrainGauge::latestForScan("),
        dms[dms.index("int16_t StrainGauge::correctedDigits("):],
        section(pressure, "void updateDigitCompensation(", "namespace {"),
        'const ScanSettings& probeSettings() { return scanSettings; }',
        '#include "ScanApproachBudget.h"\n'
        'using Calibration::scanOverloadDigits;\n'
        'using Calibration::contactOverload;',
        section(probe, "static PressureMeasurement::Settings pressureMeasurementSettings() {", "PressureResult ScanPressure::average"),
        probe[probe.index("short readAveragePressure("):].replace("    using namespace Calibration;\n", ""),
        section(mesh, "long getZMeshDepth_CurrentXY(", "void WorkingBedMesh::clearWorking()"),
        section(commands, "bool Commands::panelJogEntryAllowed()", "\nstatic bool deferHostForPanel("),
        section((firmware / "PanelMotion.cpp").read_text(), "bool Printer::canStartPanelJog()", "\nbool Printer::startPanelJog("),
        section(rf, "void handleStartStandby(", "\nstatic __attribute__((noinline)) void servicePrintFeatures("),
        section(z_motion, "void ZMotion::configureTravel(", "\nbool ZMotion::correctionLimited("),
        section(z_motion, "bool ZMotion::correctionLimited(", "\nbool ZMotion::correctionCanMove("),
        section(z_motion, "int32_t ZMotion::stepCorrection()", "\nbool ZMotion::balanceOpposingCorrection("),
        section(thermal, "TemperatureController::WaitResult TemperatureController::waitForTargetTemperature(", "\n// Fixed duty levels"),
        pause.removeprefix('#include "Repetier.h"\n#include "StepExecutor.h"\n').replace("MoveQueue::capacity", "fixtureQueueCapacity"),
        idle[idle.index("void IdleStatus::schedule("):],
        stop.removeprefix('#include "Repetier.h"\n#include "GCodeInput.h"\n'),
        "namespace Printer {\n"
        + section(printer_header, "    static INLINE void setXAxisSteps(", "\n    static INLINE void stopDirectAxis(")
        .replace("static INLINE void ", "void ")
        .replace("float remainder = 0.0f", "float remainder")
        + "\n}",
        section(printer, "inline bool isExtrusionAllowed(", "\n/**\n* Set the printers feedrate"),
        section(printer, "void Printer::updateWobbleFixOffsets(", "\ninline bool isExtrusionAllowed("),
        section(printer, "void Printer::setFeedrate(", "\n/** \\brief Move printer the given number of steps."),
        section(printer, "bool Printer::queueRelativeMMCoordinates(", "} // queueRelativeMMCoordinates")
          .replace("Printer::queueRelativeMMCoordinates(", "Printer::queueRelativeMMCoordinatesActual(", 1) + "}",
        section(printer, "void Printer::offsetRelativeStepsCoordinates(", "void Printer::setOrigin(")
          .replace("Printer::offsetRelativeStepsCoordinates(", "Printer::offsetRelativeStepsCoordinatesActual(", 1),
        section(printer, "void Printer::stopPrint()", "\n#define START_EXTRUDER_CONFIG"),
        section(homing, "static __attribute__((noinline,noclone)) bool moveHomeAxis(", "\nstatic bool moveHomeXY("),
        section(homing, "void Printer::homeZAxis()", "\n__attribute__((noinline)) bool Printer::homeAxis("),
        section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait("),
        section(printer, "void Printer::beginSenseOffsetSelection()", "void Printer::disableCMPnow(bool wait)"),
        section(eeprom_source, "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storeMicrostepConfiguration("),
        section(rf, "bool isAnyScanRunning()", "\nvoid discardScans(").replace("Calibration::", ""),
        '#include "UiInfoPages.h"\n',
        section(ui_actions, "void UIDisplay::pressPlay()", "\nvoid UIDisplay::mainSwitchCase("),
        section(ui_actions, "void UIDisplay::senseOffsetUpAction()", "\nvoid UIDisplay::zOffsetPlusAction()"),
        "void extrudeFromPanel(int action = UI_ACTION_RF_EXTRUDER_OUTPUT) { switch (action) {\n"
        + section(ui_actions, "case UI_ACTION_RF_EXTRUDER_OUTPUT:", "case UI_ACTION_RF_PAUSE:")
        + "} }",
        "void trackPlannedLayer(PrintLine* p) {\n"
        + section(move_planner, "    if (!Printer::startLine.active())", "\n    MotionPlanner::updateLookahead")
        + "}",
        "int32_t planExtrusionMove() {\nExtrusionPlanner::Prepared extrusion;\n"
        + section(move_planner, "            const float targetE =", "\n            steps = extrusion.steps;")
          .replace("draft.", "Printer::moveTarget.")
          .replace("return QueueMoveResult::Rejected;", "assert(false);")
        + "\nPrinter::extrusionPlanner.commitPrepared(extrusion);return extrusion.steps;\n}",
        "int32_t planCartesianAxis(uint8_t axis) {\nint32_t targetSteps[3];int32_t steps;\n"
        + section(move_planner, "            if (!Printer::prepareDestinationSteps(axis,draft,correction,targetSteps[axis])", "\n        }")
          .replace("axis,draft,correction,", "axis,Printer::moveTarget,Printer::wobbleCorrection,")
          .replace("return QueueMoveResult::Rejected;", "assert(false);")
        + "\nPrinter::cartesianPlanner.setAxisSteps(axis,targetSteps[axis]);return steps;\n}",
        section(move_planner, "void PrintLine::setAxisSteps(", "\n/** \\brief Put a move"),
        section(move_queue, "class MoveQueue {", "\ninline const MoveQueue& PrintLine::queuedMoves"),
        "MoveQueue PrintLine::queue;",
        section(move_planner, "QueueMoveResult PrintLine::prepareQueueMove(", "} // prepareQueueMove")
          .replace("PrintLine::prepareQueueMove(", "PrintLine::prepareQueueMoveActual(") + "}",
        move_reserve[move_reserve.index("MoveQueue::RemainingMotion"):],
        section(move_planner, "PrintLine::ActiveMove PrintLine::activeMove()", "\nvoid PrintLine::setAxisSteps("),
        section(executor, "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d);", "\nstatic bool queuedBrakeRequested()"),
        section(executor, "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {", "\nuint32_t StepExecutor::armQueuedEnergy("),
        move_planner[move_planner.index("void PrintLine::prepareDirectMove("):move_planner.index("/** \\brief Check if move is new.")]
        .replace("void PrintLine::stopDirectMove() {", "void PrintLine::applyDirectStop() {", 1),
        planner_body,
        section(move_planner, "uint8_t PrintLine::insertWaitMovesIfNeeded(", "\nbool PrintLine::waitForXFreeLines("),
        # Compile the actual cold heater-expiry branch used by Advance,
        # with the fixture's register and heater GPIO bindings.
        section(hal, "inline __attribute__((always_inline)) void cutExpiredHeaterLease()", "\n// Share the identical failure body.")
          .replace("Gpio::Pin<", "LeaseReplayGpio::Pin<")
        + section(hal, "inline __attribute__((always_inline)) bool pendingHeaterExpiry()", "\ninline __attribute__((always_inline)) void expirePendingHeaterLease()"),
        section(hal, "namespace {\nconstexpr uint8_t advanceCompareGuard", "\n#if !defined X19_PIN"),
        section(executor, "inline void StepExecutor::updateAdvanceSteps(", "\nvoid StepExecutor::stepSlowedZCompensation("),
        section(commands, "void MachineInactivity::WaitOwner::admit()", "\nvoid Commands::printCurrentPosition()"),
        "#if NUM_EXTRUDER > 1\n" + section(extruder, "__attribute__((noinline)) int32_t ToolOffsets::steps(", "void ToolOffsets::adjustSecondary(") + "#endif\n",
        section(extruder, "bool Extruder::selectExtruderById(", "\nvoid Extruder::applyCurrentSettings("),
        section(printer, "void Printer::applyAdvanceSettings(", "\nvoid Printer::updateWobbleFixOffsets("),
        section(motion_commands, "static bool scanOwnsCoordinates()", "void selectAbsoluteExtrusion("),
        section(motion_commands, "void configureStepperShutdown(", "\n}\n") + "\n}",
        section(printer, "void Printer::setOrigin(", "\nvoid Printer::setup() {"),
        section(motion_commands, "void setManualZOffset(", "void testHomingRepeatability("),
        section(motion_commands, "void configureAdvance(", "void finishMotion("),
        # Synthetic test input only; no public G-code can inject raw E steps.
        "void injectAdvanceTestSteps(GCode* com) {"
        " if (com->hasS() && Printer::extrusionOutput.advanceEnabled() && !Printer::pause.isPaused()"
        " && !Printer::extrusionOutput.blocked()) { InterruptProtectedBlock lock; Printer::extrusionOutput.addSteps(com->S); } }",
        "void runAdvanceCommand(int command, GCode* com) {"
        " if (command == 233) configureAdvance(com); }",
        "void rescalePlannedAxis(uint8_t axis) {\nusing namespace Printer;\n"
        + section(printer, "        const float mmPerStep = 1.0f / axisStepsPerMM_[axis];", "\n\n        /** Acceleration")
        + "\n}",
        "void executeExtrusionStep(PrintLine* move, bool forQueue) {\n"
        # The extracted slot closes IRQs in production and its enclosing
        # Timer1 owner restores them. Supply that caller boundary in the host.
        + "    InterruptProtectedBlock simulatedISR;\n"
        + "    auto& errors = StepExecutor::stepErrors[forQueue];\n"
        + section(executor, "        if (move->isEMove()) {", "\n        if (move->isXMove()) {")
        + "\n}",
        section(executor, "void StepExecutor::initializeQueuedPath(PrintLine& move) {", "    adjustDirections(move);")
          .replace("StepExecutor::initializeQueuedPath", "activateLearningMinimum", 1) + "}\n",
        section(executor, "template <int8_t limitDirection>", "\n/**\n  Processes the one-and-only direct move"),
        start_line.removeprefix('#include "Repetier.h"\n'),
        section(motion_commands, "void setEmergencyPauseDigits(", "\nvoid setDigitFlowParameters("),
        "void configurePressure(int code, GCode* command) {"
        " assert(code == 3075); setEmergencyPauseDigits(command); }",
        pressure[pressure.index("namespace {"):],
        section(commands, "void Commands::serviceStrainGauge()", "static void serviceThermalEmergency()"),
    ]
    with TemporaryDirectory(prefix="rfx-pause-replay-") as directory:
        build = Path(directory)
        (build / "tool-offsets.inc").write_text(
            section(extruder_header, "class ToolOffsets {", "class Extruder;"), encoding="utf-8")
        (build / "thermal-wait-contract.inc").write_text(
            section(extruder_header, "    enum class TargetRequest", "    bool setTargetTemperature(")
            + section(extruder_header, "    static constexpr float minimumHeatingTargetC", "    void autotunePID("),
            encoding="utf-8")
        (build / "pause-sense-offset-firmware.inc").write_text("\n".join(fragments), encoding="utf-8")
        (build / "step-clock-firmware.inc").write_text(
            section(executor_header, "    static constexpr uint16_t minimumStepIntervalTicks", "\n\n")
            + "\n" + section(executor_header, "    struct StepClock {", "    enum class DirectionOwner"), encoding="utf-8",
        )
        (build / "step-profile-firmware.inc").write_text(
            section(motion, "    struct LookaheadData {", "    // Queued moves retain lookahead."), encoding="utf-8",
        )
        (build / "lookahead-flags-firmware.inc").write_text(
            section(motion, "    inline bool isStepProfileReady()", "    static bool directStopping(")
            + section(motion, "    inline void setStartSpeedFixed(", "    inline uint8_t getWaitForXLinesFilled()")
            + section(motion, "    inline void block()", "\n    // If we reach endstops")
            + section(motion, "    inline bool isNominalMove()", "    inline bool isXPositiveMove()"), encoding="utf-8",
        )
        (build / "direct-phase-firmware.inc").write_text(
            section(motion, "constexpr int FLAG_WARMUP", "class MoveTarget;"), encoding="utf-8",
        )
        (build / "stop-reason-firmware.inc").write_text(
            section(motion_safety, "enum class StopReason", "void doEmergencyStop("), encoding="utf-8",
        )
        (build / "direct-control-firmware.inc").write_text(
            section(motion, "    QueueTask queueTaskId() const", "\n\npublic:") + "\n"
            + section(motion, "    static bool directStopping(", "    static bool directRunningStoppable(") + "\n"
            + section(motion, "    static bool directRunningStoppable(", "\n\n") + "\n"
            + section(motion, "    static bool directMovePreparing(", "\n\n")
            + section(motion, "    static void reserveDirectMove(", "    static void stopDirectMove()"),
            encoding="utf-8",
        )
        (build / "active-move-firmware.inc").write_text(
            section(motion, "    struct ActiveMove {", "    static void discardQueuedMoves();"),
            encoding="utf-8",
        )
        executable = build / "pause-replay"
        compile_replay = [
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(firmware), "-I", str(build), str(tests / "pause-sense-offset.cpp"),
        ]
        subprocess.run([*compile_replay, "-o", str(executable)], check=True)
        for scenario in (
            "park", "panel-e-ownership", "pause-manual-e", "pause-manual-e-advance", "short-pause", "interrupt", "panel", "return",
            "cu056-pause-maximum", "cu056-pause-adjusted", "cu056-pause-mixed", "cu056-pause-mixed-adjusted",
            "cu057-pause-target-lost", "cu057-pause-after-ready-lost",
            "jog", "cancel", "queue", "home", "layer-fade",
            "layer-scale", "compensation-bounds", "pre-layer-fade",
            "digit-flow", "prime-complete", "prime-skip", "prime-abort", "prime-parameters", "prime-coordinate-staging",
            "sense-window", "sense-settings", "sense-limit-interrupt",
            "pressure-pause", "pressure-stop", "pressure-frozen-z", "digit-zero", "pressure-measurement",
            "extrusion-planning",
            "gcode-target", "queued-transaction", "queued-panel-jog", "scan-extrusion-admission", "automatic-compensation", "output-safety-lock", "wobble-target", "cartesian-planning", "segment-geometry", "move-queue", "move-reserve",
            "idle-status", "print-job", "ecmp-stepping",
            "advance-heater-expiry", "advance-timer", "advance-mode", "advance-cancel", "controlled-stop", "direct-stop-positive", "direct-stop-negative", "direct-stop-terminal", "stop-drain-wait", "stop-drain-pause", "motion-wait", "pressure-advance-pause", "advance-output", "advance-profile", "substep-extrusion",
            "step-clock", "lookahead", "fast-root-composition", "acceleration-limits", "host-step-domain", "short-move-pacing", "direct-ramp", "xy-limits",
        ):
            subprocess.run([str(executable), scenario], check=True, timeout=10, cwd=build)
        # The old alternate digit-zero policy remains an isolated host stress
        # build; the complete normal suite above uses the real production values.
        alternate = variant_headers(firmware, build / "digit-zero-variant",
                                    pressureReadCount=4, pressureReadDelayMs=3,
                                    pressureTolerance=10)
        variant_compile = [str(alternate) if arg == str(firmware) else arg
                           for arg in compile_replay]
        subprocess.run([*variant_compile, "-o", str(executable)], check=True)
        subprocess.run([str(executable), "digit-zero"], check=True, timeout=10, cwd=build)
        subprocess.run([*compile_replay, "-DNUM_EXTRUDER=2", "-o", str(executable)], check=True)
        for scenario in ("cu056-pause-maximum", "cu056-pause-adjusted", "cu056-pause-mixed", "cu056-pause-mixed-adjusted", "cu057-pause-target-lost", "cu057-pause-after-ready-lost", "cu057-pause-simultaneous", "prime-coordinate-staging", "dual-pause-off-hot", "dual-pause-both-hot", "dual-pause-heat-abort", "queued-transaction", "queued-panel-jog", "advance-tool", "advance-heater-expiry", "pressure-stop", "pressure-frozen-z", "controlled-stop", "direct-stop-positive", "direct-stop-negative", "direct-stop-terminal", "stop-drain-wait", "stop-drain-pause"):
            subprocess.run([str(executable), scenario], check=True, timeout=10, cwd=build)


if __name__ == "__main__":
    main()

