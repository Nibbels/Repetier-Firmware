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

static bool thirdReading() {
    using namespace Calibration;
    const auto now = HAL::now;
    const auto stoppedZ = Printer::zMotion.position;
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
    return observation.support(digits);
}

static int investigateStop(int contact, int release) {
    using namespace Calibration;
    const bool reached = reachStop(contact, release);
    const long initialStop = Printer::zMotion.position;
    const auto start = HAL::now;
    const unsigned before = conversions;
    const int initialVotes = observation.votes;
    bool supported = reached && initialVotes == 2;
    if (reached && !supported)
        supported = thirdReading() && initialVotes >= 1;
    std::printf("%d,%ld,%d,%d,%ld,%u,%u,%u,%u,%d\n", reached, initialStop, initialVotes,
                supported, Printer::zMotion.position, HAL::now - start, conversions - before,
                HAL::now - driftStartedAt, conversions, int(scanSession.aborting()));
    return 0;
}
