// Task0043 diagnostic, included by the actual M3912 motion replay.
// Not a shipping observer. The harness has ideal compare scheduling, warm
// motors, T1, 280 E steps/mm, zero ECMP and no simulated DMS/thermal plant.
uint32_t task0043LeadChanges = 0;
int64_t task0043AddedSteps = 0, task0043DiscardedSteps = 0;
uint32_t task0043BaseForward = 0, task0043BaseReverse = 0;
uint32_t task0043OwnerRevocations = 0;
SenseOffsetResearch::DemandObservation task0043Demand;

#include "task0043-staged-trace.inc"

namespace {
// Test-only exact oracle. The candidate itself never samples the E compare.
struct DemandAudit {
    bool active = false, uninterrupted = true;
    uint32_t baseForward = 0, baseReverse = 0, revocations = 0, slots = 0;
    int32_t minimumQ = 0, maximumQ = 0;
    uint16_t minimumRate = UINT16_MAX, maximumRate = 0;
    uint16_t minimumTarget = UINT16_MAX, maximumTarget = 0;
    uint32_t minimumPeriod = UINT32_MAX, maximumPeriod = 0;
    uint8_t cruiseReasons = 0;
} demandAudit;

// Overlapping reasons for rejecting the old exact-cruise predicate.
// These are diagnostics, not the next selected acceptance tolerances.
enum CruiseReason : uint8_t {
    ZeroRate = 1, ArmedRateDiffers = 2, EnergyNotSquare = 4,
    TargetDiffers = 8, PeriodDiffers = 16, RateChanged = 32
};
}

void task0043ObserveQ(int16_t pending, int16_t lead) {
    task0043TraceQ(pending,lead);
    if (!demandAudit.active) return;
    const int32_t q = int32_t(pending) - lead;
    demandAudit.minimumQ = std::min(demandAudit.minimumQ,q);
    demandAudit.maximumQ = std::max(demandAudit.maximumQ,q);
}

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
void startPrimeObservation() { sessionStart = captureOutput(); task0043TraceOpen(); }

struct ContextBefore {
    uint64_t at;
    OutputSnapshot output;
    uint32_t leadWrites;
    int32_t x, y, motorX, motorY, z, nominalZ;
    unsigned rises[2];
    uint16_t rate, armedRate, targetRate;
    uint8_t axis, queueIndex;
    bool active, motion, steady, clean, energyExact, periodExact;
    Task0043Stage stage;
    uint32_t revocations;
    int32_t snapshotE, snapshotPrimary;
    uint32_t snapshotPeriod, baseForward, baseReverse;
    bool snapshotEligible;
};

struct ContextTotals {
    unsigned windows = 0, mean = 0, continuous = 0, cruise = 0, lead = 0, sameSlot = 0;
    unsigned meanWithoutMotion = 0, meanAfterInterruption = 0, overlong = 0;
    unsigned netBand = 0, reverseWindows = 0, netWithReverse = 0;
    unsigned netMotion = 0, netCruise = 0, netFixedLead = 0, netSameSlot = 0;
    unsigned netWithoutMotion = 0, netAfterInterruption = 0, maxReverse = 0;
    uint64_t observedForward = 0, observedReverse = 0;
    unsigned intervalCount = 0, noPrimaryPulse = 0, changingLead = 0;
    unsigned demandChecked = 0, demandRejected = 0, demandNet = 0;
    unsigned demandNetMaxSpan = 0, demandBaseBand = 0, demandBothBands = 0;
    unsigned cruiseReasonWindows[6] = {};
    unsigned netMaximumRateSpan = 0, netMaximumPeriodSpan = 0;
} totals;
ContextWindow window;

bool fixedToolContext() {
    return Extruder::current == extruder+1 && extruder[1].id == 1
        && Printer::extrusionOutput.advanceEnabled()==(task0043StageMode!=3)
        && extruder[1].advanceL==(task0043StageMode==3?0.0f:100.0f);
}

#include "task0043-staged-window.inc"

void beginDemandWindow(const ContextBefore& before) {
    if (!before.active || !nextTimer1 || demandAudit.active) return;
    auto& output = Printer::extrusionOutput;
    demandAudit = DemandAudit{};
    demandAudit.active = true;
    demandAudit.uninterrupted = fixedToolContext();
    demandAudit.baseForward = task0043BaseForward;
    demandAudit.baseReverse = task0043BaseReverse;
    demandAudit.revocations = task0043OwnerRevocations;
    demandAudit.minimumQ = demandAudit.maximumQ =
        int32_t(output.pendingSteps()) - output.leadSteps_;
    // Test the independent scoped begin/finish contract; a numerical
    // begin failure is not silently removed from expected eligible cases.
    task0043Demand.begin(output.pendingSteps(),output.leadSteps_);
}

void closeDemandWindow() {
    assert(demandAudit.active);
    auto& output = Printer::extrusionOutput;
    const uint32_t f = task0043BaseForward - demandAudit.baseForward;
    const uint32_t r = task0043BaseReverse - demandAudit.baseReverse;
    // The test observes each real ideal Timer1 dispatch. For a qualified
    // window these are individual queued slots, at most two base/ECMP
    // additions per slot. This is NOT a linked AVR timing bound.
    const bool bounded = demandAudit.slots <= 8192;
    const uint16_t bound = bounded ? uint16_t(2U*demandAudit.slots) : uint16_t(16385);
    const bool scoped = window.continuous && window.cleanSession
        && window.ticks <= maximumWindowTicks && bounded && !r
        && demandAudit.uninterrupted && fixedToolContext()
        && demandAudit.revocations == task0043OwnerRevocations;
    SenseOffsetResearch::DemandInterval evidence{};
    const bool accepted = task0043Demand.finish(output.pendingSteps(),output.leadSteps_,
                                                  bound,scoped,evidence);
    assert(accepted == scoped);
    if (window.netMotion()) {
        // For independently continuous/clean windows, these reasons
        // exactly partition the conjunction used by the old predicate.
        assert((demandAudit.cruiseReasons == 0) == window.cruise);
        for (unsigned i=0;i<6;++i)
            totals.cruiseReasonWindows[i] += bool(demandAudit.cruiseReasons & (1U<<i));
        const unsigned rateSpan = unsigned(demandAudit.maximumRate)-demandAudit.minimumRate;
        const unsigned periodSpan = demandAudit.maximumPeriod-demandAudit.minimumPeriod;
        totals.netMaximumRateSpan = std::max(totals.netMaximumRateSpan,rateSpan);
        totals.netMaximumPeriodSpan = std::max(totals.netMaximumPeriodSpan,periodSpan);
        std::printf("Task0043 actual cadence window: index=%u rateMin=%u rateMax=%u "
                    "targetMin=%u targetMax=%u periodMin=%lu periodMax=%lu reasons=%u PASS\n",
                    totals.windows,unsigned(demandAudit.minimumRate),unsigned(demandAudit.maximumRate),
                    unsigned(demandAudit.minimumTarget),unsigned(demandAudit.maximumTarget),
                    static_cast<unsigned long>(demandAudit.minimumPeriod),
                    static_cast<unsigned long>(demandAudit.maximumPeriod),
                    unsigned(demandAudit.cruiseReasons));
    }
    if (accepted) {
        ++totals.demandChecked;
        assert(f <= bound && evidence.baseSteps == f);
        assert(evidence.signedPulses == int64_t(window.forward)-window.reverse);
        assert(evidence.maximumQ == demandAudit.maximumQ
            && evidence.minimumQ <= demandAudit.minimumQ
            && demandAudit.minimumQ-evidence.minimumQ <= 1);
        const uint64_t baseNumerator = uint64_t(evidence.baseSteps)*F_CPU*1000;
        const uint64_t denominator = window.ticks*280;
        const bool baseBand = evidence.baseSteps && baseNumerator >= denominator*1350
            && baseNumerator <= denominator*1650;
        totals.demandBaseBand += baseBand;
        totals.demandBothBands += baseBand && window.netMotion();
        if (window.netMotion()) {
            ++totals.demandNet;
            const unsigned span = unsigned(int32_t(evidence.maximumQ)-evidence.minimumQ);
            totals.demandNetMaxSpan = std::max(totals.demandNetMaxSpan,span);
            std::printf("Task0043 actual demand window: index=%u ticks=%llu base=%u f=%u r=%u "
                        "qMin=%d qMax=%d oracleMin=%ld oracleMax=%ld PASS\n",
                        totals.windows,static_cast<unsigned long long>(window.ticks),
                        unsigned(evidence.baseSteps),unsigned(window.forward),unsigned(window.reverse),
                        int(evidence.minimumQ),int(evidence.maximumQ),
                        long(demandAudit.minimumQ),long(demandAudit.maximumQ));
        }
    } else ++totals.demandRejected;
    task0043CloseStageWindow(accepted,evidence);
    demandAudit.active = false;
}

bool sessionClean() {
    // Fixture-only oracle of accepted pause/park/resume and Skip.
    // The production candidate must instead witness the real owner changes.
    return !panelEventInProgress && !returnedFromPause && !Printer::startLine.skipRequested();
}

bool motionContext() {
    return Printer::startLine.active() && !Printer::startLine.skipRequested()
        && Printer::pause.allowsQueueAdvance() && !PrintLine::directMoveActive()
        && !Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked()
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
    const bool energyExact = clock.ticks == uint32_t(rate)*rate;
    const bool periodExact = nextTimer1 == StepExecutor::stepIntervalTicks;
    const bool steady = motion && rate && rate == clock.peak
        && energyExact && rate == StepExecutor::queuedCadencePeriod && periodExact;
    return {elapsedCpu, captureOutput(), task0043LeadChanges,
            Printer::xyMotion.nominalSteps(X_AXIS), Printer::xyMotion.nominalSteps(Y_AXIS),
            Printer::xyMotion.motorSteps(X_AXIS), Printer::xyMotion.motorSteps(Y_AXIS),
            Printer::zMotion.motorSteps(), Printer::zMotion.nominalSteps(),
            {xyPulseRise[X_AXIS], xyPulseRise[Y_AXIS]}, rate, clock.peak,
            StepExecutor::queuedCadencePeriod, axis, PrintLine::queue.readIndex(),
            Printer::startLine.active(), motion, steady, sessionClean(),energyExact,periodExact,
            task0043ExecutedStage(move,motion),task0043OwnerRevocations,
            move?move->delta[E_AXIS]:0,
            move&&axis<=Y_AXIS?move->delta[axis]:0,
            StepExecutor::stepIntervalTicks,task0043BaseForward,task0043BaseReverse,
            motion&&sessionClean()&&fixedToolContext()};
}

void observePrimeInterval(const ContextBefore& before) {
    if (!before.active) { task0043TraceBoundary(0); return; }
    const auto after = captureOutput();
    checkOutputBalance(before.output, after);
    const uint64_t duration = elapsedCpu - before.at;
    const uint32_t fwd = after.forward - before.output.forward;
    const uint32_t rev = after.reverse - before.output.reverse;
    totals.observedForward += fwd;
    totals.observedReverse += rev;
    if (!duration) {
        task0043TraceBoundary(0);
        assert(!fwd && !rev);
        if (demandAudit.active) demandAudit.uninterrupted = false;
        return;
    }
    assert(duration <= UINT32_MAX && demandAudit.active);
    ++demandAudit.slots;
    demandAudit.uninterrupted = demandAudit.uninterrupted && fixedToolContext();
    task0043ObserveQ(after.pending,Printer::extrusionOutput.leadSteps_);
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
    task0043StageInterval(before,motion,clean,uint32_t(duration));
    if (task0043RateTrace) {
        // Candidate fields were captured before this slot; the actual
        // stage and base counts below are independent after-effect oracles.
        assert(Printer::extrusionCompensation.ratio()==0);
        assert(task0043BaseForward>=before.baseForward&&task0043BaseReverse>=before.baseReverse);
        assert(std::fprintf(task0043RateTrace,"R %llu %lu %u %u %ld %ld %lu %lu %lu\n",
            static_cast<unsigned long long>(before.at),static_cast<unsigned long>(duration),
            unsigned(before.snapshotEligible),unsigned(task0043ContinuousStage),
            static_cast<long>(before.snapshotE),static_cast<long>(before.snapshotPrimary),
            static_cast<unsigned long>(before.snapshotPeriod),
            static_cast<unsigned long>(task0043BaseForward-before.baseForward),
            static_cast<unsigned long>(task0043BaseReverse-before.baseReverse))>0);
    }
    window.add(uint32_t(duration), fwd, rev, motion, before.steady,
               before.rate, lead, segment, clean);
    demandAudit.minimumRate = std::min(demandAudit.minimumRate,std::min(before.rate,before.armedRate));
    demandAudit.maximumRate = std::max(demandAudit.maximumRate,std::max(before.rate,before.armedRate));
    demandAudit.minimumTarget = std::min(demandAudit.minimumTarget,before.targetRate);
    demandAudit.maximumTarget = std::max(demandAudit.maximumTarget,before.targetRate);
    demandAudit.minimumPeriod = std::min(demandAudit.minimumPeriod,uint32_t(duration));
    demandAudit.maximumPeriod = std::max(demandAudit.maximumPeriod,uint32_t(duration));
    if (!before.rate) demandAudit.cruiseReasons |= ZeroRate;
    if (before.rate != before.armedRate) demandAudit.cruiseReasons |= ArmedRateDiffers;
    if (!before.energyExact) demandAudit.cruiseReasons |= EnergyNotSquare;
    if (before.rate != before.targetRate) demandAudit.cruiseReasons |= TargetDiffers;
    if (!before.periodExact) demandAudit.cruiseReasons |= PeriodDiffers;
    if (before.rate != window.firstRate) demandAudit.cruiseReasons |= RateChanged;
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
    closeDemandWindow();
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
    task0043TraceClose();
    task0043ReportStageWindows(skip,pauseMode);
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
    assert(totals.demandChecked + totals.demandRejected == totals.windows
        && totals.demandNet <= totals.netMotion && totals.demandNet <= totals.demandChecked
        && totals.demandBothBands <= totals.demandNet
        && totals.demandBothBands <= totals.demandBaseBand
        && totals.demandBaseBand <= totals.demandChecked);
    std::printf("Task0043 actual cadence yield: zeroRate=%u armedDiff=%u energy=%u targetDiff=%u "
                "periodDiff=%u changedRate=%u maxRateSpan=%u maxPeriodSpan=%u "
                "baseBand=%u bothBands=%u PASS\n",
        totals.cruiseReasonWindows[0],totals.cruiseReasonWindows[1],
        totals.cruiseReasonWindows[2],totals.cruiseReasonWindows[3],
        totals.cruiseReasonWindows[4],totals.cruiseReasonWindows[5],
        totals.netMaximumRateSpan,totals.netMaximumPeriodSpan,
        totals.demandBaseBand,totals.demandBothBands);
    // Partial last interval is not a full research aperture. A subsequent
    // model G1 cannot continue its prime observation.
    task0043Demand.invalidate();
    demandAudit.active = false;
    std::printf("Task0043 actual demand yield: checked=%u rejected=%u net=%u maxNetQSpan=%u PASS\n",
        totals.demandChecked,totals.demandRejected,totals.demandNet,totals.demandNetMaxSpan);
    const auto end = captureOutput();
    checkOutputBalance(sessionStart, end);
    if (task0043StageMode==3) {
        assert(!skip && !pauseMode && !Printer::extrusionOutput.advanceEnabled());
        assert(task0043LeadChanges==0 && !Printer::extrusionOutput.leadSteps_);
        assert(end.reverse==sessionStart.reverse && !totals.reverseWindows
            && !totals.observedReverse && !totals.changingLead);
        std::puts("Task0043 A0 independent prime: zero lead changes and reverse edges PASS");
    }
    if (task0043StageMode==4) {
        // Never change persistent/live gain or physical writer policy.
        assert(extruder[1].advanceL==100.0f && Printer::extrusionOutput.advanceEnabled());
        assert(!Printer::extrusionOutput.leadSteps_);
        // The pause fixture intentionally retracts and returns material.
        // Do not mistake its independent direct movement for prime lead.
        if (!pauseMode) {
            assert(task0043LeadChanges==0 && end.reverse==sessionStart.reverse
                && !totals.reverseWindows && !totals.observedReverse && !totals.changingLead);
        }
        std::puts("Task0043 prime-local zero prepared gain: configured writer unchanged PASS");
    }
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


namespace {
OutputSnapshot entryBefore{};
int entryExpectedE=0,entryExpectedDrain=0;
bool entryVerified=false;

// Deliberately seed the actual physical output owner, NOT a new planner
// implementation. The preceding real G1 already proves the fractional
// carry. The separate old nominal steps belong to the incoming E epoch.
int task0043SeedEntryDebt() {
    const char* seed=std::getenv("TASK0043_ENTRY_DEBT");
    if (!seed) return extruder[1].deliveredSteps;
    assert(task0043StageMode==4 && !primeSkip && !pauseQueueMode);
    assert(seed[0]>='1' && seed[0]<='3' && !seed[1]);
    task0043EntryDebt=unsigned(seed[0]-'0');
    auto& output=Printer::extrusionOutput;
    assert(!output.pendingSteps() && !output.leadSteps_ && !PrintLine::queue.count());
    const int origin=extruder[1].deliveredSteps;
    const auto fwd=extruder[1].forwardPulses;
    const auto rev=extruder[1].reversePulses;
    {
        InterruptProtectedBlock lock;
        output.setLeadSteps(6);
    }
    // Real Timer0 compare service, no Timer1 callback or hidden drain.
    serviceEUntil(F_CPU/100);
    assert(!output.pendingSteps() && output.leadSteps_==6);
    assert(extruder[1].forwardPulses-fwd==6 && extruder[1].reversePulses==rev);
    const int nominal=task0043EntryDebt==1?5:task0043EntryDebt==2?7:-5;
    {
        InterruptProtectedBlock lock;
        for(int i=0;i<std::abs(nominal);++i) {
            assert(output.canAcceptBaseSteps(nominal>0,1));
            output.addSteps(nominal>0?1:-1);
        }
    }
    assert(output.pendingSteps()==nominal && output.leadSteps_==6);
    assert(extruder[1].deliveredSteps==origin+6);
    entryBefore=captureOutput();
    entryExpectedE=origin+nominal;
    entryExpectedDrain=nominal-6;
    return entryExpectedE;
}
} // namespace

// Called at the actual M3912 admission boundary, AFTER the mode-4
// AllOutputs wait and all the original admission rechecks, BEFORE prime.
void task0043EntryDrained() {
    assert(task0043EntryDebt && !entryVerified && !Printer::startLine.active());
    const auto& output=Printer::extrusionOutput;
    const auto after=captureOutput();
    checkOutputBalance(entryBefore,after);
    assert(!output.pendingSteps() && !output.leadSteps_ && !output.draining_);
    assert(!PrintLine::queue.count() && !PrintLine::directMoveActive());
    assert(after.discarded==entryBefore.discarded);
    assert(extruder[1].deliveredSteps==entryExpectedE);
    assert(after.forward-entryBefore.forward==unsigned(std::max(0,entryExpectedDrain)));
    assert(after.reverse-entryBefore.reverse==unsigned(std::max(0,-entryExpectedDrain)));
    assert(Printer::moveTarget.machineMM(E_AXIS)==10.0f);
    assert(Printer::extrusionPlanner.stepRemainder()==0.375f);
    assert(fixedToolContext());
    entryVerified=true;
    std::printf("Task0043 zero-gain old-debt entry: case=%u pending=%d lead=6 releasedNet=%d delivered=%d PASS\n",
        task0043EntryDebt,int(entryBefore.pending),entryExpectedDrain,entryExpectedE);
    // New observer starts at the proven entry boundary, not before old
    // debt release. Reset only the test oracle's per-prime lead count.
    task0043LeadChanges=0;
    peakLead=0;
    startPrimeObservation();
}
