#pragma once

// Host-only classification endpoint. A supported contact does not produce a mesh height.
static bool reachStop(int contact, int release) {
    using namespace Calibration;
    observation = StopObservation{};
    if (run([&]{ return scanProbe.preparePoint(contact, release, 250); }) != P::Done)
        return false;
    return run([]{
        const P progress = scanProbe.measurePoint();
        return observation.settled ? P::Done : progress;
    }) == P::Done;
}

static bool thirdReading(bool envelope) {
    using namespace Calibration;
    const auto now = HAL::now;
    const auto stoppedZ = Printer::zMotion.position;
    if (disturbance == "confirmation-bus-fault") failNextTransfer = true;
    short digits = 0;
    const auto result = run([&]{
        const auto state = scanPressure.afterStep(digits, 0, true);
        if (state == PressureResult::Pending) return P::Pending;
        if (state != PressureResult::Stable) return P::Failed;
        if (contactOverload(digits, observation.idle)) {
            scanSession.requestAbort(ScanAbort::DmsOverload);
            return P::Failed;
        }
        return P::Done;
    });
    assert(Printer::zMotion.position == stoppedZ);
    if (result != P::Done) return false;
    assert(int32_t(acceptedAt - now) > 0);
    return (envelope ? observation.strongest : observation.previous).supports(digits);
}

static bool returnToStart(long origin) {
    const auto distance = origin - Printer::zMotion.position;
    assert(distance >= 0);
    return !Calibration::scanSession.aborting() &&
           (!distance || Calibration::moveZ(distance)) && Printer::zMotion.position == origin;
}

static bool checkClearance(long origin, short& digits) {
    using namespace Calibration;
    if (!returnToStart(origin)) return false;
    scanPressure.reset();
    return run([&]{
        const auto result = scanPressure.average(digits, 250);
        if (result == PressureResult::Pending) return P::Pending;
        if (result == PressureResult::Unstable && scanSession.consumeRetry()) return P::Pending;
        return result == PressureResult::Stable ? P::Done : P::Failed;
    }) == P::Done;
}

static int investigateStop(int contact, int release) {
    using namespace Calibration;
    const char* action = std::getenv("RFX_STOP_ACTION");
    const std::string policy = action ? action : "hold";
    const auto origin = Printer::zMotion.position;
    const bool reached = reachStop(contact, release);
    const long initialStop = Printer::zMotion.position;
    const auto start = HAL::now;
    const unsigned before = conversions;
    const int initialVotes = observation.votes;
    const bool envelope = policy.find("envelope") == 0;
    const int availableVotes = envelope ? observation.envelopeVotes : initialVotes;
    bool supported = reached && availableVotes == 2;
    if (reached && !supported && (policy == "hold" || policy == "hold-retry" ||
                                   (policy == "envelope-hold" && availableVotes == 1)))
        supported = thirdReading(envelope) && availableVotes >= 1;

    bool retried = false;
    if (reached && !supported && (policy == "retry" || policy == "hold-retry" || policy == "capped" ||
                                  policy == "fine" || policy == "envelope-fine") &&
        scanSession.consumeRetry() && returnToStart(origin)) {
        // The second attempt starts at the same known free Z as the first.
        // TWI sequence, noise, drift, elapsed time and retry budget continue.
        retried = true;
        scanProbe.reset();
        scanProbe.forgetPreviousPoint();
        limitRetry = policy == "capped";
        priorStop = retryFloor = initialStop;
        if (policy == "fine" || policy == "envelope-fine") {
            limitRetry = true;
            retryFloor += settings.slowApproachSteps;
        }
        supported = reachStop(contact, release) && !observation.floorWithoutTrigger &&
                    (envelope ? observation.envelopeVotes : observation.votes) == 2;
    }
    const auto last = Printer::zMotion.position;
    const auto decisionMs = HAL::now - start;
    const auto decisionReads = conversions - before;
    bool cleared = false;
    long height = 0;
    if (supported && std::getenv("RFX_STOP_FINISH") && std::string(std::getenv("RFX_STOP_FINISH")) == "1") {
        // Resume the branch firmware's existing coarse/fine release and
        // retreat from a fresh conversion. No mid-contact baseline reset.
        finishPoint = true;
        limitRetry = false;
        // A false contact can leave the fine approach traversing the entire
        // remaining legal Z range: 5 steps per settled conversion. The
        // generic 60 s host watchdog can expire before the real travel
        // limit (observed in the free-force-pulse challenge). Keep a finite
        // diagnostic deadline, without changing production travel/ADC guards.
        if (run([]{ return scanProbe.measurePoint(); }, 180000) == P::Done) {
            height = scanProbe.measuredZ();
            cleared = run([]{ return scanProbe.retreat(); }) == P::Done && !scanSession.aborting();
        }
    } else if (reached && !scanSession.aborting()) {
        short unloaded = 0;
        cleared = checkClearance(origin, unloaded);
        if (policy == "reversible")
            supported = cleared && observation.reversible(unloaded, HAL::now);
    }
    std::printf("%d,%ld,%d,%d,%ld,%u,%u,%u,%u,%d,%d,%d,%d,%ld,%ld,%ld\n",
                reached, initialStop, initialVotes, supported, last, decisionMs,
                decisionReads, HAL::now - driftStartedAt, conversions, int(scanSession.aborting()),
                cleared, retried, observation.floorWithoutTrigger,
                retried ? 2 * (origin - last) : 0L, peakPlantLoad, height);
    return 0;
}
