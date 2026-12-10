// Test-only terminal exit control shared by both actual StartLine lifetimes.
// The CU062 outer pump owns settlement; here call the actual gauge owner
// at that supplied boundary. Neither ordinary Stop nor an Idle transition
// is a terminal fault. The enclosing test resets PrintJob only between cases.
static unsigned terminalRetirements=0;
template<class Pump>
static void verifyTerminalRetirement(Pump pump){
    assert(interruptsEnabled&&Printer::printJob.emergencyLocked());
    assert(!Printer::startLine.active()&&!active);
    auto& gauge=Printer::strainGauge;
    StrainGauge::Sample retained{};
    const bool hasHistory=gauge.history(0,retained);
    const auto visits=oracleVisits,starts=oracleStarts,pubs=oraclePublications,retries=oracleRetries;
    const auto requests=adc.requests,delivered=deliveries;
    // Central admission must already deny BEFORE foreground settlement.
    pump();
    assert(oracleVisits==visits&&oracleStarts==starts&&oraclePublications==pubs
        &&oracleRetries==retries&&adc.requests==requests&&deliveries==delivered);
    gauge.settleTerminalTransfer();
    for(unsigned n=0;n<3;++n){
        pump();
        StrainGauge::Sample sample{};
        int16_t digits=123;
        assert(Printer::printJob.emergencyLocked()&&interruptsEnabled);
        assert(gauge.latest(clockMs,sample)==StrainGauge::Availability::Fault);
        assert(gauge.latestForScan(clockMs,sample)==StrainGauge::Availability::Fault);
        assert(!gauge.readDigits(clockMs,digits)&&digits==123);
        assert(gauge.history(0,sample)==hasHistory);
        if(hasHistory)assert(sample.sequence==retained.sequence&&sample.rawDigits==retained.rawDigits
            &&sample.startedAtMs==retained.startedAtMs&&sample.readAtMs==retained.readAtMs);
        assert(oracleVisits==visits&&oracleStarts==starts&&oraclePublications==pubs
            &&oracleRetries==retries&&adc.requests==requests&&deliveries==delivered);
    }
    ++terminalRetirements;
}
