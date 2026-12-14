#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

// Real driver effect sites, independently instrumented by the prior replay.
static unsigned oracleVisits=0,oracleStarts=0,oraclePublications=0,oracleRetries=0;
#include "strain-gauge-device.h"
using millis_t=uint32_t;
using Mode=StrainGauge::TriggerMode;
enum FirmwareState { NotBusy, Processing, WaitHeater };
static uint32_t clockMs=UINT32_MAX-900;
static bool recognitionRequested=false,active=true,terminal=false,heaterInhibit=false;
static bool runtimeServicesReady=true,featureDue=true;
static unsigned waitSlots=0,route=0,deliveredVisits=0;
static Mode mode=Mode::Free;
// The historical route comparison supplies transient admission denials.
// Permanent terminal settlement is exercised separately, never recovered.
static bool terminalPump=false,faultAtMode=false;
static unsigned modeCalls=0,diagnosticContinues=0,terminalPops=0,featureVisits=0,scanVisits=0;
namespace Printer {
StrainGauge strainGauge;
bool injectedFault=false;
struct Prime {bool active()const{return ::active;}} startLine;
struct Job {bool completionActive()const{return false;}bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked()const{return terminal;}} printJob;
bool panelJogActive(){return false;}
void servicePanelJog(){assert(false);}
bool heatingInhibited(){return heaterInhibit||terminal;}
void disableCMPnow(){} // physical CMP context is outside this delivery replay
bool needsCMPwait(){if(!waitSlots)return false;--waitSlots;return true;}
void disableCMPnow(bool wait);
}
namespace Calibration {
struct ScanPressure {Mode conversionMode(uint32_t now){assert(now==clockMs);++modeCalls;if(faultAtMode){faultAtMode=false;terminal=true;}return mode;}} scanPressure;
}
namespace HAL {
uint32_t timeInMilliseconds(){return clockMs;}
bool takeScanTick(){return false;}
bool takeCompensationTick(){return false;}
bool serialByteAvailable(){return false;}
bool temperatureTickPending(){return false;}
bool takeFeatureTick(){return featureDue;}
void delayMilliseconds(unsigned ms){assert(ms==1);clockMs+=ms;}
}
namespace GCodeInput {
void serviceEmergencyInput(){}
void readFromSerial(){}
void keepAlive(FirmwareState){}
void popCurrentCommand(){++terminalPops;}
}
struct Display {
    bool needsFastKeyService(uint32_t){return false;}
    void slowAction(){}
    void serviceDisplay(){}
    void refreshEmergencyPage(){}
} uid;
static void recalculateZCompensation(){}
static void handleScanWorkTasks(bool){++scanVisits;}
static void loopFeatures(){++featureVisits;}
static bool serviceTransportFailure(){return terminal;}
static void serviceThermalEmergency();
namespace Commands {
void serviceStrainGauge();void checkForPeriodicalActions(FirmwareState);
bool serviceTemperatureTick(){return false;}
void printTemperatures(){}
}
namespace EepromZones {struct AvrDevice {void service();};}

static unsigned beforeVisits=0,beforeStarts=0,beforePublications=0,beforeRetries=0;
static unsigned beforeConfirmations=0;
static bool opened=false,seen=false,sawFault=false;
static uint32_t openedAt=0;
static uint16_t lastSequence=0;
static unsigned deliveredStarts=0,deliveredPublications=0,deliveredFaults=0;
static bool entryMode=false;
namespace SessionDelivery {void observe(uint32_t,uint8_t);}
static void deliver(uint32_t now,uint8_t events){
    if(entryMode){SessionDelivery::observe(now,events);return;}
    assert(recognitionRequested&&active&&now==clockMs);
    assert(oracleVisits==beforeVisits+1);++deliveredVisits;
    const uint8_t want=(oracleStarts!=beforeStarts?StrainGauge::Started:0)
        |(oraclePublications!=beforePublications?StrainGauge::Published:0)
        |(oracleRetries!=beforeRetries?StrainGauge::Failed:0)
        |(oracleConfirmations!=beforeConfirmations?StrainGauge::Confirmed:0);
    assert(events==want);
    if(events&StrainGauge::Failed){opened=false;sawFault=true;++deliveredFaults;}
    if(events&StrainGauge::Published){
        // Close the OLD conversion before opening a new trigger from the
        // same driver call. This checks identity, not admissible motion.
        StrainGauge::Sample s{};
        assert(opened&&Printer::strainGauge.latest(now,s)==StrainGauge::Availability::Ready);
        assert(s.startedAtMs==openedAt&&s.readAtMs==now);
        assert(seen?uint16_t(s.sequence-lastSequence)==1:s.sequence==UINT16_MAX);
        lastSequence=s.sequence;seen=true;sawFault=false;opened=false;++deliveredPublications;
    }
    if(events&StrainGauge::Started){assert(!opened);openedAt=now;opened=true;++deliveredStarts;}
}
#include "delivery.inc"
namespace Lighting {void serviceAlarm(uint32_t){}}
#include "terminal.inc"
static void serviceThermalEmergency(){if(terminalPump){assert(terminal);runTerminalService();}}
namespace DiagnosticHistory {
void continueActive(){
    ++diagnosticContinues;
    if(terminal&&terminalPump){
        StrainGauge::Sample s{};
        assert(Printer::strainGauge.latest(clockMs,s)==StrainGauge::Availability::Fault);
    }
}
}
#include "diagnostic.inc"
#include "periodic.inc"
namespace EepromZones {
#include "eeprom.inc"
}
#include "cmp.inc"

static void takeBefore(){
    beforeVisits=oracleVisits;beforeStarts=oracleStarts;beforePublications=oraclePublications;beforeRetries=oracleRetries;
    beforeConfirmations=oracleConfirmations;
}
static void visit(){
    if(route==0)Commands::checkForPeriodicalActions(Processing);
    else if(route==1)EepromZones::AvrDevice{}.service();
    else if(route==2){waitSlots=1;Printer::disableCMPnow(true);assert(!waitSlots);}
    else {assert(route==3);serviceDiagnosticUnit(terminal);}
}
#include "task0043-adc-session.inc"

// Keep the event-delivery witness distinct from the existing CU062 actual
// PrintJob/TWI/foreign-owner replay. Here the terminal event is supplied
// at a caller boundary, then it remains irreversible for this process.
static int terminalControl(unsigned selectedRoute,unsigned cut){
    assert(selectedRoute<4&&cut<4);
    const bool prior=cut&2,atMode=cut&1;
    terminalPump=recognitionRequested=active=true;route=selectedRoute;
    auto& gauge=Printer::strainGauge;adc.readyAt=clockMs+39;gauge.begin(clockMs);
    for(unsigned n=0;prior?!oraclePublications:!oracleStarts;++n,++clockMs){
        assert(n<4000);takeBefore();visit();assert(oracleVisits==beforeVisits+1);
    }
    assert(opened&&oraclePublications==unsigned(prior));
    StrainGauge::Sample old{};assert(gauge.history(0,old)==prior);
    const auto visits=oracleVisits,starts=oracleStarts,pubs=oraclePublications,requests=adc.requests,deliveries=deliveredVisits;
    const auto calls=modeCalls;
    if(atMode)faultAtMode=true;else terminal=true;
    takeBefore();visit();
    assert(terminal&&!faultAtMode&&modeCalls==calls+unsigned(atMode));
    assert(oracleVisits==visits&&deliveredVisits==deliveries);
    // Settings/CMP waits do not own terminal settlement. The next actual
    // outer diagnostic/periodic terminal pump retires the DMS transfer.
    route=3;takeBefore();visit();
    for(unsigned n=0;n<16;++n){
        route=n%4;clockMs+=257;takeBefore();visit();
        StrainGauge::Sample s{};int16_t digits=123;
        assert(gauge.latest(clockMs,s)==StrainGauge::Availability::Fault);
        assert(gauge.latestForScan(clockMs,s)==StrainGauge::Availability::Fault);
        assert(!gauge.readDigits(clockMs,digits)&&digits==123);
        assert(gauge.history(0,s)==prior);
        if(prior)assert(s.sequence==old.sequence&&s.rawDigits==old.rawDigits&&s.readAtMs==old.readAtMs&&s.startedAtMs==old.startedAtMs);
        assert(oracleVisits==visits&&oracleStarts==starts&&oraclePublications==pubs&&adc.requests==requests&&deliveredVisits==deliveries);
    }
    assert(modeCalls==calls+unsigned(atMode)&&terminalPops>=5);
    std::printf("Task0043 terminal ADC delivery: route=%u modeCut=%u prior=%u no new visits/events/requests; retained history, latest Fault PASS\n",selectedRoute,unsigned(atMode),unsigned(prior));
    return 0;
}
int main(int argc,char** argv){
    if(argc==4&&!std::strcmp(argv[1],"terminal"))return terminalControl(unsigned(std::atoi(argv[2])),unsigned(std::atoi(argv[3])));
    assert(argc==2);
    if(!std::strcmp(argv[1],"entry"))return SessionDelivery::run();
    if(!std::strcmp(argv[1],"diagnostic-entry"))return SessionDelivery::run(true);
    const int selection=std::atoi(argv[1]);assert(selection>=0&&selection<=5);
    const bool diagnostic=selection>=3;
    const int profile=selection%3;
    recognitionRequested=profile!=0;active=profile!=2;
    auto& gauge=Printer::strainGauge;adc.readyAt=clockMs+39;gauge.begin(clockMs);
    unsigned counts[4][8]{},missedOutsideFeature[4]{},denied=0;
    unsigned faultWhileFault=0,recovered=0;bool oldFault=false;
    bool stuckInjected=false,wrongInjected=false;
    // Long single-route slices plus interleaved calls; all three real entry
    // paths must deliver independently. No claim these are all legal prime
    // motion contexts. Every pulse/force admission remains separate.
    for(unsigned i=0;i<72000;++i,++clockMs){
        route=diagnostic?3:(i<60000?i/20000:i%3);
        featureDue=i%17==0;
        runtimeServicesReady=i%733!=0;
        heaterInhibit=i%571==0;
        terminal=!diagnostic&&i%997==0;Printer::injectedFault=i%601==0;
        if(i==5000)gauge.setSampleRateHz(1);
        if(i==8000)adc.disconnected=true;
        if(i==8500)adc.disconnected=false;
        if(i==9500)gauge.setSampleRateHz(8);
        if(i==15000)adc.conversionMs=180;
        if(i==20000)adc.conversionMs=125;
        if(i==25000)adc.disconnected=true;
        if(i==26200)adc.disconnected=false;
        if(i==32000)adc.stuckBusy=false;
        if(i==45000)adc.disconnected=true;
        if(i==46200)adc.disconnected=false;
        mode=(i%14000<9000)?Mode::Free:(i%14000<11000?Mode::Hold:Mode::Ready);
        const bool admitted=route==0?!terminal:route==1?runtimeServicesReady&&!heaterInhibit&&!terminal&&!Printer::injectedFault:route==2?!terminal&&!Printer::injectedFault:!terminal&&!heaterInhibit&&!Printer::injectedFault;
        const auto visits=deliveredVisits;
        takeBefore();visit();
        assert(oracleVisits-beforeVisits==unsigned(admitted));
        assert(deliveredVisits-visits==unsigned(admitted&&recognitionRequested&&active));
        if(!admitted)++denied;
        const unsigned event=(oracleStarts!=beforeStarts?1:0)|(oraclePublications!=beforePublications?2:0)|(oracleRetries!=beforeRetries?4:0);
        if(admitted)++counts[route][event];else assert(!event);
        if(event&&(route!=0||!featureDue))++missedOutsideFeature[route];
        if((event&1)&&i>=31000&&i<32000&&!stuckInjected){adc.stuckBusy=true;stuckInjected=true;}
        if((event&1)&&i>=42000&&!wrongInjected){adc.continuous=true;wrongInjected=true;}
        if(event&4){faultWhileFault+=oldFault;oldFault=true;}
        if(event&2){recovered+=oldFault;oldFault=false;}
        StrainGauge::Sample s{};const auto status=gauge.latest(clockMs,s);
        // Exact per-route trace compared for recognition OFF and ON.
        std::printf("%u,%u,%u,%u,%lu,%u,%lu,%lu,%u,%d,%u,%u,%u\n",i,route,unsigned(admitted),event,
            static_cast<unsigned long>(clockMs),unsigned(status),static_cast<unsigned long>(s.startedAtMs),
            static_cast<unsigned long>(s.readAtMs),unsigned(s.sequence),int(s.rawDigits),adc.requests,adc.configurations,unsigned(adc.triggers.size()));
    }
    if(recognitionRequested&&active){
        assert(deliveredVisits==oracleVisits&&deliveredStarts==oracleStarts&&deliveredPublications==oraclePublications&&deliveredFaults==oracleRetries);
        assert(seen&&!sawFault);
    }else assert(!deliveredVisits);
    for(unsigned r=diagnostic?3:0;r<(diagnostic?4:3);++r){
        assert(counts[r][0]&&counts[r][3]&&counts[r][4]&&missedOutsideFeature[r]);
    }
    assert(stuckInjected&&wrongInjected&&faultWhileFault&&recovered);
    if(diagnostic){
        assert(diagnosticContinues==72000&&!featureVisits&&!scanVisits&&!terminalPops);
        std::printf("Task0043 diagnostic ADC route: visits=%u denied=%u starts=%u published=%u failed=%u combined=%u outsideFeature=%u repeatedFaults=%u recoveries=%u continued=%u PASS\n",
                    oracleVisits,denied,oracleStarts,oraclePublications,oracleRetries,counts[3][3],missedOutsideFeature[3],faultWhileFault,recovered,diagnosticContinues);
        return 0;
    }
    std::printf("Task0043 ADC routes: visits=%u denied=%u starts=%u published=%u failed=%u combined=%u,%u,%u events outside feature tick=%u,%u,%u repeatedFaults=%u recoveries=%u PASS\n",
        oracleVisits,denied,oracleStarts,oraclePublications,oracleRetries,counts[0][3],counts[1][3],counts[2][3],
        missedOutsideFeature[0],missedOutsideFeature[1],missedOutsideFeature[2],faultWhileFault,recovered);
}
