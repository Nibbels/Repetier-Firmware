// Task0043 private lifecycle fixture. No shipping observer or job owner.
struct PrimeOutcome {
    bool settled, skipped, printing, blocked;
};
static PrimeOutcome task0043Outcome{};
static unsigned task0043OutcomeCalls=0;
static bool task0043LateTerminal=false;

static void task0043AfterPrimeWait(bool settled) {
    if(!task0043LateTerminal)return;
    assert(settled && Printer::startLine.active() && !Printer::startLine.skipRequested());
    assert(Printer::printJob.isPrinting() && !Printer::printJob.machineFaulted());
    // Directed interleaving: publish actual terminal admission after the
    // wait returned but before final StartLine lock. NOT a replay of
    // the separate physical heater/motion emergency cleanup.
    InterruptProtectedBlock lock;
    assert(Printer::printJob.beginMotionEmergency());
    Printer::printJob.beginMechanicalStop();
}

static void task0043PrimeExit(bool settled,bool skipped) {
    assert(!interruptsEnabled && Printer::startLine.active());
    ++task0043OutcomeCalls;
    task0043Outcome={settled,skipped,Printer::printJob.isPrinting(),
                    Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked()};
}

static void task0043CheckPrimeOutcome(unsigned skipAt,unsigned abortAt) {
    assert(task0043OutcomeCalls==1 && !Printer::startLine.active());
    const auto& o=task0043Outcome;
    // Independent scenario expectation, not derived from the hook.
    const bool interrupted=abortAt || task0043LateTerminal;
    assert(o.settled==!abortAt && o.skipped==bool(skipAt));
    assert(o.printing==!interrupted && o.blocked==interrupted);
    assert(Printer::printJob.isPrinting()==!interrupted);
    if(task0043LateTerminal) {
        assert(Printer::printJob.motionEmergencyPending());
        assert(Printer::printJob.machineFaulted() && o.settled);
    }
    // Necessary exit premise only: independently sealed curve, unchanged
    // session, successful producer and physical aperture remain required.
    const bool candidate=o.settled && !o.skipped && o.printing && !o.blocked;
    const bool expected=!skipAt && !abortAt && !task0043LateTerminal;
    assert(candidate==expected);
    std::printf("Task0043 prime outcome: settled=%u skip=%u printing=%u blocked=%u lateTerminal=%u exitPremise=%u PASS\n",
        unsigned(o.settled),unsigned(o.skipped),unsigned(o.printing),unsigned(o.blocked),
        unsigned(task0043LateTerminal),unsigned(candidate));
}
