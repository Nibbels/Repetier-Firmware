// Task0043 diagnostic, included by the actual M3912 motion replay.
// Not a shipping observer. The harness has ideal compare scheduling, warm
// motors, T1, 280 E steps/mm, zero ECMP and no simulated DMS/thermal plant.
uint32_t task0043LeadChanges = 0;
int64_t task0043AddedSteps = 0, task0043DiscardedSteps = 0;

namespace {
constexpr uint64_t minimumWindowTicks = F_CPU / 8; // illustrative 125ms
constexpr uint64_t maximumWindowTicks = F_CPU / 5; // existing 200ms observation cap

struct ContextWindow {
    uint64_t ticks = 0;
    uint32_t forward = 0, reverse = 0;
    uint16_t firstRate = 0;
    bool continuous = true, cruise = true, stableLead = true;
    bool sameSegment = true, cleanSession = true;

    void add(uint32_t dt, uint32_t fwd, uint32_t rev, bool motion,
             bool steady, uint16_t rate, bool lead, bool segment, bool clean) {
        if (!ticks) firstRate = rate;
        ticks += dt;
        forward += fwd;
        reverse += rev;
        continuous = continuous && motion;
        cruise = cruise && steady && rate == firstRate;
        stableLead = stableLead && lead;
        sameSegment = sameSegment && segment;
        cleanSession = cleanSession && clean;
    }
    bool netInBand() const {
        // Diagnostic signed drive-coordinate displacement, not delivered
        // material or proof of constant pressure. Retain the strict
        // no-reverse predicate separately; do not authorize any ADC sample.
        if (ticks < minimumWindowTicks || ticks > maximumWindowTicks || forward <= reverse)
            return false;
        const uint64_t numerator = uint64_t(forward - reverse) * F_CPU * 1000;
        const uint64_t denominator = ticks * 280;
        return numerator >= denominator * 1350 && numerator <= denominator * 1650;
    }
    bool meanInBand() const { return !reverse && netInBand(); }
    bool netMotion() const { return netInBand() && continuous && cleanSession; }
    bool actualMotion() const { return meanInBand() && continuous && cleanSession; }
    bool exactCruise() const { return actualMotion() && cruise; }
    bool fixedLead() const { return exactCruise() && stableLead; }
};

struct OutputSnapshot {
    int64_t added, discarded;
    uint32_t forward, reverse;
    int16_t pending;
};

OutputSnapshot captureOutput() {
    return {task0043AddedSteps, task0043DiscardedSteps,
            extruder[1].forwardPulses, extruder[1].reversePulses,
            Printer::extrusionOutput.pendingSteps()};
}

void checkOutputBalance(const OutputSnapshot& before, const OutputSnapshot& after) {
    // Independent pin-pulse oracle vs actual E-owner admission and discard
    // effect sites. Lead changes also enter through addSteps. No assumption
    // about direction, requested feed, amount of material or queue occupancy.
    assert(after.forward >= before.forward && after.reverse >= before.reverse);
    const int64_t net = int64_t(after.forward - before.forward)
                      - int64_t(after.reverse - before.reverse);
    assert(net == after.added - before.added - (after.discarded - before.discarded)
                    - (int32_t(after.pending) - before.pending));
}

OutputSnapshot sessionStart{};
void startPrimeObservation() { sessionStart = captureOutput(); }

struct ContextBefore {
    uint64_t at;
    OutputSnapshot output;
    uint32_t leadWrites;
    int32_t x, y, motorX, motorY, z, nominalZ;
    unsigned rises[2];
    uint16_t rate;
    uint8_t axis, queueIndex;
    bool active, motion, steady, clean;
};

struct ContextTotals {
    unsigned windows = 0, mean = 0, continuous = 0, cruise = 0, lead = 0, sameSlot = 0;
    unsigned meanWithoutMotion = 0, meanAfterInterruption = 0, overlong = 0;
    unsigned netBand = 0, reverseWindows = 0, netWithReverse = 0;
    unsigned netMotion = 0, netCruise = 0, netFixedLead = 0, netSameSlot = 0;
    unsigned netWithoutMotion = 0, netAfterInterruption = 0, maxReverse = 0;
    uint64_t observedForward = 0, observedReverse = 0;
    unsigned intervalCount = 0, noPrimaryPulse = 0, changingLead = 0;
} totals;
ContextWindow window;

bool sessionClean() {
    // Fixture-only oracle of accepted pause/park/resume and Skip.
    // The production candidate must instead witness the real owner changes.
    return !panelEventInProgress && !returnedFromPause && !Printer::startLine.skipRequested();
}

bool motionContext() {
    return Printer::startLine.active() && !Printer::startLine.skipRequested()
        && Printer::pause.allowsQueueAdvance() && !PrintLine::directMoveActive()
        && !Printer::blockAll && !Printer::printJob.commandsBlocked()
        && !Printer::extrusionOutput.blocked() && Printer::areAxisHomed()
        && Printer::zMotion.compensationEnabled()
        && !Printer::xyMotion.hasQueuedOvertravel() && !Printer::zMotion.hasQueuedOvertravel();
}

ContextBefore capturePrimeContext() {
    auto* move = PrintLine::queue.active();
    const auto rate = StepExecutor::queuedRate;
    const auto& clock = StepExecutor::stepClocks[FOR_QUEUE];
    const uint8_t axis = move ? move->primaryAxis : uint8_t(E_AXIS);
    const bool motion = motionContext() && StepExecutor::queuedMotionMoving()
        && move && axis <= Y_AXIS && move->stepsRemaining > 0
        && move->queueTaskId() == QueueTask::None && !move->isWarmUp()
        && !move->isBlocked() && !move->isAbortAtEndstops() && !move->isNoMove()
        && move->isEMove() && move->isEPositiveMove() && !move->isZMove();
    // Read the already armed distance-domain energy, completed rate and
    // real cadence target. A nonzero nominal F or active slot alone is not
    // a witness. This deliberately strict cruise rule may lose coverage.
    const bool steady = motion && rate && rate == clock.peak
        && clock.ticks == uint32_t(rate) * rate
        && rate == StepExecutor::queuedCadencePeriod
        && nextTimer1 == StepExecutor::stepIntervalTicks;
    return {elapsedCpu, captureOutput(), task0043LeadChanges,
            Printer::xyMotion.nominalSteps(X_AXIS), Printer::xyMotion.nominalSteps(Y_AXIS),
            Printer::xyMotion.motorSteps(X_AXIS), Printer::xyMotion.motorSteps(Y_AXIS),
            Printer::zMotion.motorSteps(), Printer::zMotion.nominalSteps(),
            {xyPulseRise[X_AXIS], xyPulseRise[Y_AXIS]}, rate, axis, PrintLine::queue.readIndex(),
            Printer::startLine.active(), motion, steady, sessionClean()};
}

void observePrimeInterval(const ContextBefore& before) {
    if (!before.active) return;
    const auto after = captureOutput();
    checkOutputBalance(before.output, after);
    const uint64_t duration = elapsedCpu - before.at;
    const uint32_t fwd = after.forward - before.output.forward;
    const uint32_t rev = after.reverse - before.output.reverse;
    totals.observedForward += fwd;
    totals.observedReverse += rev;
    if (!duration) {
        assert(!fwd && !rev);
        return;
    }
    assert(duration <= UINT32_MAX);
    // At the end of the actual Timer1 dispatch, require the physical
    // primary edge, not just a planned step or equal endpoint metadata.
    // A re-arm, retry, queue gap, direct move or clipped step cannot hide
    // behind the average pulse count in this ideal host trace.
    const bool primary = before.axis <= Y_AXIS
        && xyPulseRise[before.axis] - before.rises[before.axis] == 1;
    const bool ledger = Printer::xyMotion.nominalSteps(X_AXIS) - before.x
            == Printer::xyMotion.motorSteps(X_AXIS) - before.motorX
        && Printer::xyMotion.nominalSteps(Y_AXIS) - before.y
            == Printer::xyMotion.motorSteps(Y_AXIS) - before.motorY
        && Printer::zMotion.motorSteps() == before.z
        && Printer::zMotion.nominalSteps() == before.nominalZ;
    const bool motion = before.motion && motionContext() && primary && ledger;
    const bool lead = task0043LeadChanges == before.leadWrites;
    const bool segment = PrintLine::queue.readIndex() == before.queueIndex;
    const bool clean = before.clean && sessionClean();
    ++totals.intervalCount;
    totals.noPrimaryPulse += !primary;
    totals.changingLead += !lead;
    window.add(uint32_t(duration), fwd, rev, motion, before.steady,
               before.rate, lead, segment, clean);
    if (window.ticks < minimumWindowTicks) return;
    ++totals.windows;
    totals.overlong += window.ticks > maximumWindowTicks;
    totals.mean += window.meanInBand();
    totals.continuous += window.actualMotion();
    totals.cruise += window.exactCruise();
    totals.lead += window.fixedLead();
    totals.sameSlot += window.actualMotion() && window.sameSegment;
    totals.meanWithoutMotion += window.meanInBand() && !window.continuous;
    totals.meanAfterInterruption += window.meanInBand() && !window.cleanSession;
    totals.netBand += window.netInBand();
    totals.reverseWindows += window.reverse != 0;
    totals.netWithReverse += window.netInBand() && window.reverse;
    totals.netMotion += window.netMotion();
    totals.netCruise += window.netMotion() && window.cruise;
    totals.netFixedLead += window.netMotion() && window.cruise && window.stableLead;
    totals.netSameSlot += window.netMotion() && window.sameSegment;
    totals.netWithoutMotion += window.netInBand() && !window.continuous;
    totals.netAfterInterruption += window.netInBand() && !window.cleanSession;
    totals.maxReverse = std::max(totals.maxReverse, unsigned(window.reverse));
    window = ContextWindow{};
}

void contextCounterexamples() {
    // Same exact E count and time in every case. Counts alone cannot
    // reject a stop/burst, an interrupted context, or a lead excursion
    // that restores its original value before the next ADC reading.
    const uint32_t dt = uint32_t(minimumWindowTicks / 2);
    ContextWindow ordinary, burst, lead, interruption, join, reversal, netBurst;
    ordinary.add(dt,26,0,true,true,2400,true,true,true);
    ordinary.add(dt,26,0,true,true,2400,true,true,true);
    burst.add(dt,0,0,false,false,0,true,true,true);
    burst.add(dt,52,0,true,true,2400,true,true,true);
    lead.add(dt,26,0,true,true,2400,false,true,true);
    lead.add(dt,26,0,true,true,2400,true,true,true);
    interruption.add(dt,26,0,true,true,2400,true,true,false);
    interruption.add(dt,26,0,true,true,2400,true,true,true);
    join.add(dt,26,0,true,true,2400,true,false,true);
    join.add(dt,26,0,true,true,2400,true,true,true);
    assert(ordinary.fixedLead() && ordinary.sameSegment);
    assert(burst.meanInBand() && !burst.actualMotion());
    assert(lead.exactCruise() && !lead.fixedLead());
    assert(interruption.meanInBand() && !interruption.actualMotion());
    assert(join.fixedLead() && !join.sameSegment);
    // Identical signed displacement can contain ordinary direction changes
    // or a stop/burst. Preserve the strict rejection and the continuity
    // rejection as independent controls. Net counts alone authorize nothing.
    reversal.add(dt,35,9,true,true,2400,false,true,true);
    reversal.add(dt,35,9,true,true,2400,false,true,true);
    assert(reversal.netInBand() && reversal.netMotion() && !reversal.meanInBand());
    netBurst.add(dt,0,0,false,false,0,true,true,true);
    netBurst.add(dt,70,18,true,true,2400,false,true,true);
    assert(netBurst.netInBand() && !netBurst.netMotion() && !netBurst.meanInBand());
    assert(!burst.netMotion() && !interruption.netMotion());
    assert(ordinary.netInBand() && ordinary.meanInBand());
}

void reportPrimeContext(bool skip, unsigned pauseMode) {
    assert(totals.windows && totals.intervalCount);
    assert(totals.lead <= totals.cruise && totals.cruise <= totals.continuous
        && totals.continuous <= totals.mean && totals.mean <= totals.windows
        && totals.sameSlot <= totals.continuous);
    assert(totals.netBand == totals.mean + totals.netWithReverse
        && totals.netBand <= totals.windows && totals.reverseWindows <= totals.windows
        && totals.netWithReverse <= totals.reverseWindows
        && totals.netFixedLead <= totals.netCruise && totals.netCruise <= totals.netMotion
        && totals.netMotion <= totals.netBand && totals.continuous <= totals.netMotion
        && totals.netSameSlot <= totals.netMotion);
    const auto end = captureOutput();
    checkOutputBalance(sessionStart, end);
    // #2531 disproved the old positive strict-window assumption. Require
    // actual nonzero pin activity and exact independent E conservation
    // instead. Report strict and net coverage even when either is zero.
    // The full unmodified prime/G1 geometry/step/debt/pause oracles still
    // execute after this report; synthetic ordinary/reversal controls above
    // independently ensure both positive and negative predicate cases.
    assert(totals.observedForward > 0);
    if (!skip && !pauseMode) {
        assert(totals.observedForward == end.forward - sessionStart.forward
            && totals.observedReverse == end.reverse - sessionStart.reverse);
    }
    std::printf("Task0043 signed E window yield: skip=%u pause=%u netBand=%u "
                "reverseWindows=%u netWithReverse=%u netMotion=%u netCruise=%u "
                "netFixedLead=%u netSameSlot=%u netWithoutMotion=%u "
                "netAfterInterruption=%u maxReverse=%u observedForward=%llu "
                "observedReverse=%llu sessionForward=%u sessionReverse=%u PASS\n",
        unsigned(skip), pauseMode, totals.netBand, totals.reverseWindows,
        totals.netWithReverse, totals.netMotion, totals.netCruise,
        totals.netFixedLead, totals.netSameSlot, totals.netWithoutMotion,
        totals.netAfterInterruption, totals.maxReverse,
        static_cast<unsigned long long>(totals.observedForward),
        static_cast<unsigned long long>(totals.observedReverse),
        unsigned(end.forward - sessionStart.forward),
        unsigned(end.reverse - sessionStart.reverse));
    std::printf("Task0043 real prime ideal-window yield: skip=%u pause=%u windows=%u "
                "mean=%u continuous=%u exactCruise=%u fixedLead=%u sameSlot=%u "
                "meanWithoutMotion=%u meanAfterInterruption=%u overlong=%u "
                "intervals=%u noPrimaryPulse=%u changingLead=%u partialTicks=%llu PASS\n",
        unsigned(skip), pauseMode, totals.windows, totals.mean, totals.continuous,
        totals.cruise, totals.lead, totals.sameSlot, totals.meanWithoutMotion,
        totals.meanAfterInterruption, totals.overlong, totals.intervalCount,
        totals.noPrimaryPulse, totals.changingLead,
        static_cast<unsigned long long>(window.ticks));
}
} // namespace
