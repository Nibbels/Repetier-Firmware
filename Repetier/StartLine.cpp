#include "Repetier.h"

StartLine Printer::startLine;

namespace {
struct Settings {
    DigitCompensation::FlowProfile flow;
    uint8_t extrusion;
    uint8_t speed;
    uint8_t lines;
    float y;
};

Settings readSettings(GCode& command) {
    Settings settings{{1500, 4500, -70, -83}, 20, 15, 2, 23.0f + Extruder::current->id};
    if (command.hasS() && command.hasP()) {
        const int16_t s = RMath::absolute(int16_t(command.S));
        const int16_t p = RMath::absolute(int16_t(command.P));
        const int16_t low = s < p ? s : p;
        const int16_t high = s > p ? s : p;
        settings.flow.minDigits = low < 500 ? 500 : low;
        settings.flow.maxDigits = high < settings.flow.minDigits ? settings.flow.minDigits : high;
    }
    if (command.hasE())
        settings.extrusion = RMath::clamp(uint8_t(command.E), 10, 30);
    if (command.hasF())
        settings.speed = RMath::clamp(uint8_t(command.F), 5, 50);
    if (command.hasI())
        settings.lines = RMath::clamp(uint8_t(command.getI()), 1, 5);
    if (command.hasY()) {
        const float maxY = Printer::xyMaxSteps(Y_AXIS) * Printer::mmPerStep(Y_AXIS) * 0.5f;
        settings.y = command.Y;
        if (settings.y > maxY)
            settings.y = maxY;
        if (settings.y < 0.0f)
            settings.y = 0.0f;
    }
    return settings;
}

// Absolute machine millimetres, independent of the host's coordinate modes.
// Omitted axes retain their complete target state and existing XY correction.
enum PrimeAxes : uint8_t {
    PrimeX = 1u << X_AXIS,
    PrimeY = 1u << Y_AXIS,
    PrimeZ = 1u << Z_AXIS,
    PrimeE = 1u << E_AXIS
};
void queuePrimeCoordinates(uint8_t axes, float x, float y, float z, float e, float feedrate) {
    if (!PrintLine::waitForXFreeLines(1) || Printer::startLine.skipRequested()) return;
    MoveTarget draft=Printer::moveTarget;
    if (axes & PrimeX) draft.setMachineMM(X_AXIS,x);
    if (axes & PrimeY) draft.setMachineMM(Y_AXIS,y);
    if (axes & PrimeZ) draft.setMachineMM(Z_AXIS,z);
    if (axes & PrimeE) draft.setMachineMM(E_AXIS,e);
    if (PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY))
        != QueueMoveResult::Rejected)
        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
}

void queueLines(const Settings& settings) {
    if (Printer::printJob.commandsBlocked() || Printer::startLine.skipRequested())
        return;

    constexpr float xMargin = 15.0f;
    constexpr float startZ = 0.35f;
    constexpr float diagonalY = NUM_EXTRUDER > 1 ? 5.0f : 0.0f;
    const float toolOffsetX = NUM_EXTRUDER > 1 ? extruder[1].offsetMM[X_AXIS] : 0.0f;
    float x = xMargin;
    float y = settings.y;
    float e = 0.0f;
    queuePrimeCoordinates(PrimeX | PrimeY | PrimeZ, x, y, startZ, 0.0f,
                          RMath::min(Printer::axisHomingFeedrate(X_AXIS), Printer::axisHomingFeedrate(Y_AXIS)));

    for (uint8_t line = 0; line < settings.lines && !Printer::printJob.commandsBlocked() && !Printer::startLine.skipRequested(); ++line) {
        const float startX = x, startY = y, startE = e;
        const float length = Printer::axisLengthMm(X_AXIS) - 2 * xMargin - toolOffsetX;
        if (line & 1) {
            x -= length;
            y -= diagonalY;
        } else {
            x += length;
            y += diagonalY;
        }
        e += settings.extrusion * length / 200;

        for (float progress = 0.0025f; progress <= 1.0f; progress += 0.0025f) {
            Commands::checkForPeriodicalActions(Processing);
            if (Printer::printJob.commandsBlocked() || Printer::startLine.skipRequested())
                return;

            // Short segments let the DMS brake respond to nozzle load.
            queuePrimeCoordinates(PrimeX | PrimeY | PrimeE,
                                  startX + (x - startX) * progress,
                                  startY + (y - startY) * progress,
                                  0.0f, startE + (e - startE) * progress, settings.speed);
        }
        if (Printer::printJob.commandsBlocked() || Printer::startLine.skipRequested())
            return;

        y += 1.5f;
        y += float(NUM_EXTRUDER - 1);
        queuePrimeCoordinates(PrimeY, 0.0f, y, 0.0f, 0.0f, Printer::axisHomingFeedrate(Y_AXIS));
    }
}

struct ExtrusionState {
    float position;
    float positionRemainder;
    float stepRemainder;
    ExtrusionCompensation::Units ecmpRemainder;
};
}

void StartLine::run(GCode& command) {
    // M3912 is a motion-producing command, like G0/G1. Calibration
    // owns the machine while a scan is active, including its wait phases.
    if (active() || isAnyScanRunning() ||
        (!Printer::printJob.isPrinting() && !Printer::printJob.isIdle())) {
        Com::printFLN(PSTR("M3912 requires print or idle job and no scan"));
        return;
    }
    if (!Extruder::allHeatersCalibrated()) {
        Com::printFLN(PSTR("Error: PID tune required before printing"));
        return;
    }
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;
    // The wait pumps the panel and may admit a scan or change the job.
    if (active() || isAnyScanRunning() ||
        (!Printer::printJob.isPrinting() && !Printer::printJob.isIdle()))
        return;
    if (!bedCalibrationReady()) {
        Com::printFLN(PSTR("M3912: select Off or scan bed"));
        return;
    }
    if (!Printer::areAxisHomed() || !Printer::zMotion.compensationEnabled()) {
        Com::printFLN(PSTR("M3912: home axes first"));
        return;
    }

    Printer::admitPrintMotion();
    runPrepared(command);
}

// Only the admitted print phase reaches the priming state/snapshot frame.
__attribute__((noinline)) void StartLine::runPrepared(GCode& command) {
    Com::printFLN(PSTR("Printing prime line"));
    const auto savedFlow = Printer::digitCompensation.flowProfile();
    const bool savedRelativeE = Printer::gcodeModes.relativeEOverride();
    ExtrusionState savedE;
    const int32_t calibratedOneMM = int32_t(Printer::stepsPerMm(Z_AXIS));
    {
        InterruptProtectedBlock lock;
        savedE = {Printer::moveTarget.machineMM(E_AXIS), Printer::moveTarget.remainderMM(E_AXIS),
                  Printer::extrusionPlanner.stepRemainder(), Printer::extrusionCompensation.remainderUnits()};
        Printer::layers.resetTracking(calibratedOneMM);
        Printer::senseOffsetControl.revokeObservationLocked();
        phase_ = Phase::Running;
    }

    const auto settings = readSettings(command);
    Printer::digitCompensation.setFlowProfile(settings.flow);
    Printer::gcodeModes.setRelativeEOverride(false);
    Printer::setEPositionMM(0);
    queueLines(settings);

    const bool settled = Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume);
    Printer::digitCompensation.setFlowProfile(savedFlow);
    Printer::digitCompensation.resetFlow();
    {
        InterruptProtectedBlock lock;
        if (settled) {
            Printer::setEPositionMM(savedE.position, savedE.positionRemainder);
            Printer::extrusionPlanner.restoreStepRemainder(savedE.stepRemainder);
            Printer::extrusionCompensation.restoreRemainderUnits(savedE.ecmpRemainder);
        }
        Printer::layers.resetTracking(calibratedOneMM);
        phase_ = Phase::Idle;
    }
    Printer::gcodeModes.setRelativeEOverride(savedRelativeE);
}
