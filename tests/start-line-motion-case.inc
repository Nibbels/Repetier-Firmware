// Task-private functional host replay. All slots and E compares run the
// production owners; the test supplies a deterministic ideal compare clock,
// calibrated warm motors, safe temperature, and zero bed/pressure correction.
// It is not AVR wall-time, nested-IRQ, thermal or mechanical qualification.

void WRITE(int pin, bool high) {
    assert(pin >= Z_DIR_PIN && pin <= Y_STEP_PIN);
    if (pin == Z_DIR_PIN) fixtureZDirection = high;
    if (pin == Z_STEP_PIN) fixtureZStep = high;
    if (high != gpioLevels[pin]) {
        if (pin == X_STEP_PIN || pin == Y_STEP_PIN) {
            const uint8_t axis = pin == X_STEP_PIN ? X_AXIS : Y_AXIS;
            if (high) {
                ++xyPulseRise[axis];
                const bool positive = axis == X_AXIS
                    ? Printer::getXDirectionIsPos() : Printer::getYDirectionIsPos();
                xyPulseBalance[axis] += positive ? 1 : -1;
            } else ++xyPulseFall[axis];
        }
        gpioLevels[pin] = high;
    }
}

int primeQueueCount() { return PrintLine::queue.count(); }

static unsigned pauseQueueMode=0; // 0 ordinary, 1 full, 2 deliberately low
static bool primeAdmissionWait=false, panelEventInProgress=false;
static bool returnedFromPause=false, verifiedHeldResume=false, skipInAdmission=false;
static unsigned resumedAtMoves=0, skipPublishedMoves=0;

bool primeWaitForSpace() {
    while (!Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked()) {
        if (PrintLine::queue.count() < MoveQueue::capacity) return true;
        // The real admission wait pumps the foreground. Test a new Play
        // inside that wait, not only between two generation iterations.
        assert(!primeAdmissionWait);
        primeAdmissionWait=true;
        Commands::checkForPeriodicalActions(Processing);
        primeAdmissionWait=false;
    }
    return false;
}

// Supply the stable/debounced PWM key snapshot; dispatch is actual slowAction.
// A release followed by another press is distinct from the same held key.
static void key(int action) {
    uid.lastButtonAction=action;
    uid.lastButtonStart=clockMs-10-1; // One ms beyond the fixed 10 ms debounce.
    uid.slowAction();
}

struct PositionAtPause {
    int32_t x,y,z;
};
static PositionAtPause motorPosition() {
    return {Printer::xyMotion.motorSteps(X_AXIS), Printer::xyMotion.motorSteps(Y_AXIS),
            Printer::zMotion.motorSteps()};
}
static void expectMotor(PositionAtPause p) {
    const auto now=motorPosition();
    assert(now.x==p.x && now.y==p.y && now.z==p.z);
}

static void pauseParkResume() {
    auto& q=PrintLine::queue;
    auto& pause=Printer::pause;
    auto& output=Printer::extrusionOutput;
    const auto requested=motorPosition();
    const auto requestCount=q.count();
    assert(StepExecutor::queuedMotionMoving() && !pause.isPaused());
    assert(requestCount==(pauseQueueMode==1?MoveQueue::capacity:1));
    panelEventInProgress=true;
    key(UI_ACTION_RF_PAUSE); // real controlled brake/retract in place
    assert(pause.isWarmPause() && !StepExecutor::queuedMotionMoving());
    assert(!PrintLine::directMoveActive() && !output.pendingSteps() && !output.leadSteps_);
    const auto stopped=motorPosition();
    assert(stopped.x!=requested.x || stopped.y!=requested.y);
    const auto nominal=Printer::xyMotion.nominalSnapshot();
    assert(stopped.x==nominal.x+Printer::directSteps(X_AXIS));
    assert(stopped.y==nominal.y+Printer::directSteps(Y_AXIS));
    const auto stoppedCount=q.count();
    const auto read=q.readIndex();
    const auto remaining=q.active()?q.active()->stepsRemaining:0;
    const int retractedE=extruder[1].deliveredSteps;
    const auto xPulses=xyPulseRise[X_AXIS], yPulses=xyPulseRise[Y_AXIS];

    key(0);
    key(UI_ACTION_RF_PAUSE); // second press parks the stopped print
    assert(pause.isWarmPause() && !PrintLine::directMoveActive());
    expectMotor({stopped.x+1120,stopped.y+1280,stopped.z+640});
    assert(extruder[1].deliveredSteps==retractedE && !output.pendingSteps());
    assert(q.count()==stoppedCount && q.readIndex()==read);
    key(0);
    key(UI_ACTION_RF_CONTINUE); // returns, while the key remains held
    assert(pause.allowsQueueAdvance() && !PrintLine::directMoveActive());
    expectMotor(stopped);
    assert(xyPulseRise[X_AXIS]-xPulses==2240 && xyPulseRise[Y_AXIS]-yPulses==2560);
    assert(Printer::xyMotion.nominalSteps(X_AXIS)==nominal.x &&
           Printer::xyMotion.nominalSteps(Y_AXIS)==nominal.y);
    assert(q.count()==stoppedCount && q.readIndex()==read);
    assert((q.active()?q.active()->stepsRemaining:0)==remaining);
    assert(extruder[1].deliveredSteps==retractedE+56 && !output.pendingSteps() && !output.leadSteps_);
    assert(Printer::startLine.active() && !Printer::startLine.skipRequested());
    assert(uid.lastButtonAction==UI_ACTION_RF_CONTINUE);
    resumedAtMoves=primeMoves;
    returnedFromPause=true;
    panelEventInProgress=false;
    std::printf("M3912 pause %s requestQueue=%u stoppedQueue=%u request motor=%ld,%ld,%ld stopped/returned=%ld,%ld,%ld park=+1120,+1280,+640 E-return=56 remaining=%ld PASS\n",
        pauseQueueMode==1?"FULL":"LOW",unsigned(requestCount),unsigned(stoppedCount),
        long(requested.x),long(requested.y),long(requested.z),
        long(stopped.x),long(stopped.y),long(stopped.z),long(remaining));
}

void primePanelEvent() {
    if (!Printer::startLine.active() || Printer::startLine.skipRequested()) return;
    if (panelEventInProgress) {
        // Nested physical waits still run the real panel exclusion.
        uid.slowAction();
        return;
    }
    if (pauseQueueMode && !returnedFromPause && primeMoves>=41) {
        if (pauseQueueMode==1) {
            if (!primeAdmissionWait || PrintLine::queue.count()!=MoveQueue::capacity ||
                !StepExecutor::queuedMotionMoving()) return;
        } else {
            // Deliberate producer delay: one active slot at the pause.
            // Every retired slot was executed, not removed by the fixture.
            while (PrintLine::queue.count()>1 ||
                   (PrintLine::queue.count()==1 && !StepExecutor::queuedMotionMoving()))
                primeTimerTick();
            assert(PrintLine::queue.count()==1 && StepExecutor::queuedMotionMoving());
        }
        pauseParkResume();
    }
    if (pauseQueueMode && returnedFromPause && !verifiedHeldResume) {
        // Keep the same physical Play snapshot while generation continues.
        uid.slowAction();
        assert(!Printer::startLine.skipRequested() && Printer::pause.allowsQueueAdvance());
        assert(uid.lastButtonAction==UI_ACTION_RF_CONTINUE);
        if (primeMoves>=resumedAtMoves+8) {
            verifiedHeldResume=true;
            key(0);
            std::printf("held Resume generated %u further prime segments without Skip PASS\n",
                        primeMoves-resumedAtMoves);
        }
        return;
    }
    if (primeSkip && primeMoves>=81 && (!pauseQueueMode || verifiedHeldResume)) {
        if (pauseQueueMode==1 && !primeAdmissionWait) return;
        if (pauseQueueMode==2) {
            if (primeAdmissionWait) return;
            while (PrintLine::queue.count()>1) primeTimerTick();
            assert(PrintLine::queue.count()==1);
        }
        skipPublishedMoves=primeMoves;
        skipInAdmission=primeAdmissionWait;
        key(UI_ACTION_RF_CONTINUE);
        assert(Printer::startLine.skipRequested());
        std::printf("new Play: submitted=%u queue=%d insideAdmission=%d PASS\n",
                    primeMoves,primeQueueCount(),skipInAdmission);
    }
}

static uint32_t nextTimer1 = 0, timer0Phase = 0;
static uint64_t elapsedCpu = 0;
static unsigned timer1Calls = 0, timer0Calls = 0;
static int peakLead = 0;

static void serviceEUntil(uint32_t cpuTicks) {
    elapsedCpu += cpuTicks;
    clockMs = 27 + elapsedCpu / (F_CPU / 1000);
    const uint64_t clocks = uint64_t(timer0Phase) + cpuTicks;
    uint32_t ticks = clocks / 64;
    timer0Phase = clocks % 64;
    while (ticks) {
        if (!advanceTimerArmed()) {
            TCNT0 = uint8_t(TCNT0 + ticks);
            return;
        }
        unsigned distance = uint8_t(EXTRUDER_OCR - TCNT0);
        if (!distance) distance = 256;
        if (ticks < distance) {
            TCNT0 = uint8_t(TCNT0 + ticks);
            return;
        }
        ticks -= distance;
        assert(fireAdvanceCompare());
        ++timer0Calls;
    }
}

void primeTimerTick() {
    assert(++timer1Calls < 500000);
    // Preserve the actual boundary after a Timer1 service: E is allowed to
    // catch up only in the following elapsed interval, not instantaneously.
    serviceEUntil(nextTimer1);
    HAL::forbidInterrupts();
    uint32_t delay=3000U;
#include "prime-timer-dispatch.inc"
    HAL::allowInterrupts();
    assert(delay > 0 && !Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked());
    nextTimer1 = uint32_t(delay);
    peakLead = std::max(peakLead, int(Printer::extrusionOutput.leadSteps_));
}

static void drainAll() {
    assert(Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume));
    // Include the physical cooldown after the final pulse.
    unsigned n = 0;
    while (advanceTimerArmed()) {
        assert(++n < 1000);
        primeTimerTick();
    }
    assert(!Printer::extrusionOutput.pendingSteps() && !Printer::extrusionOutput.leadSteps_);
}

static void expectPosition(int32_t x, int32_t y, int32_t offsetX, int32_t offsetY) {
    assert(Printer::xyMotion.nominalSteps(X_AXIS) == x);
    assert(Printer::xyMotion.nominalSteps(Y_AXIS) == y);
    assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS) == x);
    assert(Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS) == y);
    assert(Printer::xyMotion.motorSteps(X_AXIS) == x + offsetX);
    assert(Printer::xyMotion.motorSteps(Y_AXIS) == y + offsetY);
    assert(Printer::directSteps(X_AXIS) == offsetX && Printer::directSteps(Y_AXIS) == offsetY);
    assert(!Printer::xyMotion.hasQueuedOvertravel());
}

void primeMotionCase(bool skip, unsigned pauseMode) {
    primeMotionFixture = true;
    primeSkip = skip;
    pauseQueueMode = pauseMode;
    Printer::zMotion.configureTravel(zStepsPerMm, 200);
    if (pauseMode) {
        // Independent physical wishes for the original 1120/1280/640/56-step case.
        float offsets[4] = {7.0f, 8.0f, 0.5f, 0.2f};
        assert(Printer::pause.configureParking(offsets, 0x0F));
    }
    PrintLine::linesCount = 0;
    PrintLine::replayQueuePublication = true;
    Printer::zMotion.setHomed(true);
    Printer::zMotion.enableCompensation();
    // Declare completed T0 homing prehistory. X home is backed off by the
    // largest calibrated tool origin (34 mm); Y's largest origin is zero.
    // Both tools use the declared 280 E steps/mm and the warm 25 mm/s cap.
    constexpr int32_t initialX = 6400, initialY = 12800, clearanceX = 5440;
    Printer::setXAxisSteps(initialX,40.0f);
    Printer::setYAxisSteps(initialY,80.0f);
    Printer::setZAxisSteps(448,0.35f);
    Printer::xyMotion.requestDirect(X_AXIS,clearanceX);
    for (int32_t i=0; i<clearanceX; ++i) Printer::xyMotion.advanceDirect(X_AXIS,1);
    Printer::xyMotion.setMotorSteps(X_AXIS, initialX+clearanceX);
    Printer::xyMotion.setMotorSteps(Y_AXIS, initialY);
    Printer::zMotion.setMotorReference(448);
    extruder[1].id = 1;
    extruder[1].offsetMM.restoreAxis(X_AXIS,34.0f);
    extruder[1].offsetMM.restoreAxis(Y_AXIS,-1.0f);
    extruder[1].advanceL = 100.0f;
    Printer::extrusionOutput.setStepInterval(PhysicalEClock::prepareInterval(25.0f,280.0f));
    motorWake.afterAsserted(0x1f,0);
    motorWake.service(27);
    clockMs = 27;
    assert(Extruder::selectExtruderById(1));
    assert(Extruder::current == extruder+1 && Printer::extrusionOutput.advanceEnabled());
    assert(xyPulseBalance[X_AXIS] == -5440 && xyPulseBalance[Y_AXIS] == 160);
    expectPosition(initialX,initialY,0,160);
    // Generate the incoming nonzero fractional E carry via a real G1,
    // not by injecting a saved remainder. G92's logical rebase preserves it.
    GCode pre;
    pre.E = 0.015625f; pre.F = 120;
    assert(Printer::queueGCodeCoordinates(&pre));
    drainAll();
    assert(extruder[1].deliveredSteps == 4);
    assert(Printer::extrusionPlanner.stepRemainder() == 0.375f);
    Printer::setEPositionMM(10.0f);
    assert(Printer::extrusionCompensation.ratio() == 0);
    const int beforePrimeE = extruder[1].deliveredSteps;

    peakLead = 0;
    GCode prime;
    prime.M = 3912; prime.I = 1; prime.E = 20; prime.F = 15;
    Printer::startLine.run(prime);
    assert(!Printer::startLine.active() && !PrintLine::queue.count());
    if (pauseMode) {
        assert(returnedFromPause && verifiedHeldResume && skipPublishedMoves==primeMoves);
        assert(skipInAdmission==(pauseMode==1));
    } else assert(primeMoves == (skip ? 81U : 402U));
    assert(Printer::moveTarget.machineMM(E_AXIS) == 10.0f);
    assert(Printer::extrusionPlanner.stepRemainder() == 0.375f);
    assert(!Printer::extrusionOutput.leadSteps_);
    assert(peakLead > 0);

    // Independent geometry: nominal start is (15,24); length=170-30-34
    // =106; Y rises 5. Full adds 2.5 mm spacing, Play after 20% does not.
    // Binary32 progress stays sufficiently far from all rounding boundaries.
    // For the full-queue admission event the exact accepted segment count
    // is observed independently of the endpoint. Compare to the geometric
    // rational oracle, not the planner's retained target.
    const unsigned segments=skip?primeMoves-1:400;
    assert(!skip || (segments>=80 && segments<400));
    const int32_t primeX = std::lround(2400.0 + 16960.0*segments/400.0);
    const int32_t primeY = std::lround(3840.0 + 800.0*segments/400.0) + (skip?0:400);
    expectPosition(primeX,primeY,0,160);
    const int32_t primeExpectedE = std::lround(2968.0*segments/400.0+0.375);
    const int primeDelivered = extruder[1].deliveredSteps - beforePrimeE;
    const int primeDebt = Printer::extrusionOutput.pendingSteps();
    assert(primeDelivered + primeDebt == primeExpectedE);
    const int primePeakLead = peakLead;

    // First model G1, identical on both completion paths. No intervening
    // drain or state reinitialization: pending prime E remains with Timer0.
    const int32_t motorX = Printer::xyMotion.motorSteps(X_AXIS);
    const int32_t motorY = Printer::xyMotion.motorSteps(Y_AXIS);
    const int32_t pulseX = xyPulseBalance[X_AXIS], pulseY = xyPulseBalance[Y_AXIS];
    const unsigned riseX = xyPulseRise[X_AXIS], riseY = xyPulseRise[Y_AXIS];
    const int modelStartE = extruder[1].deliveredSteps;
    const unsigned fwd = extruder[1].forwardPulses, rev = extruder[1].reversePulses;
    // Absolute E delta 1+1/128 mm at 280/mm gives 282.1875 base
    // steps; with genuine incoming .375 carry -> 282.5625 -> 283.
    constexpr int expectedE = 283;
    const int expectedX = 12800 - primeX, expectedY = 9600 - primeY;
    GCode model;
    model.X=80; model.Y=60; model.E=11.0078125f; model.F=1200;
    peakLead = 0;
    assert(Printer::queueGCodeCoordinates(&model));
    uint8_t tail = PrintLine::queue.writeIndex();
    MoveQueue::previousIndex(tail);
    const auto& segment = PrintLine::queue.slot(tail);
    assert(segment.delta[X_AXIS] == std::abs(expectedX) &&
           segment.delta[Y_AXIS] == std::abs(expectedY) &&
           segment.delta[E_AXIS] == expectedE &&
           segment.isXPositiveMove() == (expectedX > 0) && segment.isYPositiveMove() &&
           segment.isEPositiveMove() && segment.stepProfile.advanceL > 0);
    const unsigned gain = segment.stepProfile.advanceL;
    assert(Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume));
    const int modelEndBeforeDrain = extruder[1].deliveredSteps-modelStartE;
    const int debtBeforeDrain = Printer::extrusionOutput.pendingSteps();
    assert(!Printer::extrusionOutput.leadSteps_);
    assert(modelEndBeforeDrain + debtBeforeDrain - primeDebt == expectedE);
    drainAll();
    expectPosition(12800,9600,0,160);
    const int actualX = xyPulseBalance[X_AXIS]-pulseX, actualY = xyPulseBalance[Y_AXIS]-pulseY;
    assert(actualX == expectedX && actualY == expectedY);
    assert(xyPulseRise[X_AXIS]-riseX == unsigned(std::abs(expectedX)));
    assert(xyPulseRise[Y_AXIS]-riseY == unsigned(std::abs(expectedY)));
    assert(Printer::xyMotion.motorSteps(X_AXIS)-motorX == actualX &&
           Printer::xyMotion.motorSteps(Y_AXIS)-motorY == actualY);
    assert(xyPulseRise[X_AXIS] == xyPulseFall[X_AXIS] && xyPulseRise[Y_AXIS] == xyPulseFall[Y_AXIS]);
    const int modelDelivered = extruder[1].deliveredSteps-modelStartE;
    assert(modelDelivered-primeDebt == expectedE);
    assert(extruder[1].deliveredSteps-beforePrimeE == primeExpectedE+expectedE);
    assert(extruder[0].deliveredSteps == 0 && !extruder[0].forwardPulses && !extruder[0].reversePulses);
    assert(Extruder::stepPulses == Extruder::trailingEdges && peakLead > 0);
    assert(Printer::extrusionPlanner.stepRemainder() == -0.4375f);
    std::printf("M3912 %s: prime moves=%u start motor XY=%ld,%ld prime E expected=%ld delivered=%d debt=%d peakLead=%d\n",
        skip?"PLAY":"COMPLETE",primeMoves,long(motorX),long(motorY),long(primeExpectedE),primeDelivered,primeDebt,primePeakLead);
    std::printf("first G1 XY expected=%d,%d actual=%d,%d final motor XY=12800,9760; E base expected=%d actual=%d forward=%u reverse=%u primeDebt=%d beforeDrain=%d debtBeforeDrain=%d netAfterDrain=%d peakLead=%d gain=%u T0=0 timer1=%u timer0=%u PASS\n",
        expectedX,expectedY,actualX,actualY,expectedE,modelDelivered-primeDebt,
        extruder[1].forwardPulses-fwd,extruder[1].reversePulses-rev,primeDebt,
        modelEndBeforeDrain,debtBeforeDrain,modelDelivered,peakLead,gain,timer1Calls,timer0Calls);
}
