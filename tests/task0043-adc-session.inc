// Task0043 private session boundary witness. Classify ownership by the
// observed Started event, not by comparing millisecond timestamps. A
// successful delivery here is NOT a valid force/rate aperture yet.
namespace SessionDelivery {
enum class Phase : uint8_t { Idle, Waiting, Open, Revoked };
static Phase phase=Phase::Idle;
static uint32_t openedAt=0,enteredAt=0;
static unsigned accepted=0,old=0,revoked=0,combined=0,equalTimeOld=0;
// Independent oracle: count real driver trigger submissions before the
// session starts. The candidate itself does not use this serial number.
static unsigned entrySerial=0;
static bool oracleRevoked=false,sequenceWrapSeen=false,timeWrapSeen=false;
static unsigned sessionAccepts=0;

void begin(){
    assert(!active&&phase==Phase::Idle);
    active=true;phase=Phase::Waiting;entrySerial=oracleStarts;enteredAt=clockMs;
    oracleRevoked=false;sessionAccepts=0;
}
void end(){
    assert(active);active=false;phase=Phase::Idle;
}
void observe(uint32_t now,uint8_t events){
    assert(active&&phase!=Phase::Idle);
    assert(oracleVisits==beforeVisits+1);
    const uint8_t want=(oracleStarts!=beforeStarts?StrainGauge::Started:0)
        |(oraclePublications!=beforePublications?StrainGauge::Published:0)
        |(oracleRetries!=beforeRetries?StrainGauge::Failed:0)
        |(oracleConfirmations!=beforeConfirmations?StrainGauge::Confirmed:0);
    assert(events==want);
    if(want&StrainGauge::Failed)oracleRevoked=true;
    if(events&StrainGauge::Failed)phase=Phase::Revoked;
    if(events&StrainGauge::Published){
        StrainGauge::Sample sample{};
        assert(Printer::strainGauge.latest(now,sample)==StrainGauge::Availability::Ready);
        assert(sample.sequence==uint16_t(uint32_t(UINT16_MAX)-1+oraclePublications));
        sequenceWrapSeen|=sample.sequence==0;
        const bool admitted=phase==Phase::Open;
        // A combined call publishes the previous trigger, not the new
        // trigger submitted in the same service. Counter comes from the
        // instrumented driver, independently of the observer's latch.
        const bool expected=!oracleRevoked&&beforeStarts>entrySerial;
        assert(admitted==expected);
        if(admitted){
            assert(sample.startedAtMs==openedAt&&sample.readAtMs==now);
            ++accepted;++sessionAccepts;phase=Phase::Waiting;
        }else if(oracleRevoked){
            ++revoked;
        }else{
            ++old;
            if(sample.startedAtMs==enteredAt)++equalTimeOld;
        }
        if(events&StrainGauge::Started)++combined;
    }
    if((events&StrainGauge::Started)&&phase!=Phase::Revoked){
        assert(phase==Phase::Waiting);phase=Phase::Open;openedAt=now;
    }
}

static void pump(){
    // CMP wait already advances the fixture clock once after servicing.
    // For ordinary/EEPROM calls the caller advances it before the visit.
    const auto previous=clockMs;
    if(route!=2)++clockMs;
    takeBefore();visit();assert(oracleVisits==beforeVisits+1);
    timeWrapSeen|=clockMs<previous;
}
static void nextStart(){
    const auto initial=oracleStarts;
    for(unsigned n=0;oracleStarts==initial;++n){assert(n<4000);pump();}
}
static void nextPublication(){
    const auto initial=oraclePublications;
    for(unsigned n=0;oraclePublications==initial;++n){assert(n<4000);pump();}
}
static void firstTwo(){
    for(unsigned n=0;sessionAccepts<2;++n){assert(n<4000);pump();}
}
int run(bool diagnostic=false){
    entryMode=true;recognitionRequested=true;active=false;
    auto& gauge=Printer::strainGauge;adc.readyAt=clockMs+39;gauge.begin(clockMs);
    unsigned cases=0,restarters=0,faults=0;
    for(route=diagnostic?3:0;route<(diagnostic?4:3);++route)for(auto trigger:{Mode::Free,Mode::Ready,Mode::Hold}){
        mode=trigger;
        for(unsigned offset=0;offset<=132;++offset){
            // Sweep entry after every one of 133 consecutive visits
            // following an actual trigger; includes same-tick entry on
            // routes without the explicit 1-ms CMP delay.
            nextStart();for(unsigned i=0;i<offset;++i)pump();
            begin();firstTwo();end();++cases;
        }
        // End and restart while a conversion is still open, without a
        // service or time advance between the boundary notifications.
        begin();nextStart();assert(phase==Phase::Open);
        end();begin();const auto discarded=old;
        nextPublication();assert(old==discarded+1&&!sessionAccepts);
        firstTwo();end();++restarters;
        // A driver retry invalidates this recognition session. Recovery
        // must not silently re-arm it or replace a selection from this run.
        begin();nextStart();assert(phase==Phase::Open);adc.continuous=true;
        const auto retries=oracleRetries;
        for(unsigned n=0;oracleRetries==retries;++n){assert(n<4000);pump();}
        assert(phase==Phase::Revoked&&oracleRevoked);
        const auto prior=sessionAccepts,ignored=revoked;
        nextPublication();nextPublication();
        assert(sessionAccepts==prior&&revoked==ignored+2&&phase==Phase::Revoked);
        end();++faults;
    }
    const unsigned routes=diagnostic?1:3;
    assert(cases==399*routes&&restarters==3*routes&&faults==3*routes&&sequenceWrapSeen&&timeWrapSeen);
    assert(accepted==2*(cases+restarters)&&old&&equalTimeOld&&combined&&revoked==2*faults);
    std::printf("Task0043 %sADC session entry: %u sweep, %u immediate restart, %u fault/recovery cases; accepted=%u pre-session=%u equal-time-old=%u revoked=%u combined=%u PASS\n",
        diagnostic?"diagnostic ":"",cases,restarters,faults,accepted,old,equalTimeOld,revoked,combined);
    return 0;
}
} // namespace SessionDelivery
