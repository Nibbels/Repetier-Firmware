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
namespace Printer {
StrainGauge strainGauge;
bool blockAll=false;
struct Prime {bool active()const{return ::active;}} startLine;
struct Job {bool completionActive()const{return false;}bool emergencyLocked()const{return terminal;}} printJob;
bool panelJogActive(){return false;}
void servicePanelJog(){assert(false);}
bool heatingInhibited(){return heaterInhibit||terminal;}
void disableCMPnow(){} // physical CMP context is outside this delivery replay
bool needsCMPwait(){if(!waitSlots)return false;--waitSlots;return true;}
void disableCMPnow(bool wait);
}
namespace Calibration {
struct ScanPressure {Mode conversionMode(uint32_t now){assert(now==clockMs);return mode;}} scanPressure;
}
namespace HAL {
uint32_t timeInMilliseconds(){return clockMs;}
bool takeScanTick(){return false;}
bool takeCompensationTick(){return false;}
bool temperatureTickPending(){return false;}
bool takeFeatureTick(){return featureDue;}
void delayMilliseconds(unsigned ms){assert(ms==1);clockMs+=ms;}
}
namespace GCodeInput {
void serviceEmergencyInput(){}
void readFromSerial(){}
void keepAlive(FirmwareState){}
}
struct Display {
    bool needsFastKeyService(uint32_t){return false;}
    void slowAction(){}
    void serviceDisplay(){}
    void refreshEmergencyPage(){}
} uid;
static void recalculateZCompensation(){}
static void handleScanWorkTasks(bool){}
static void loopFeatures(){}
static bool serviceTransportFailure(){return terminal;}
static void serviceThermalEmergency(){}
namespace Commands {
void serviceStrainGauge();void checkForPeriodicalActions(FirmwareState);
bool serviceTemperatureTick(){return false;}
void printTemperatures(){}
}
namespace EepromZones {struct AvrDevice {void service();};}

static unsigned beforeVisits=0,beforeStarts=0,beforePublications=0,beforeRetries=0;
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
        |(oracleRetries!=beforeRetries?StrainGauge::Failed:0);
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
#include "periodic.inc"
namespace EepromZones {
#include "eeprom.inc"
}
#include "cmp.inc"

static void takeBefore(){
    beforeVisits=oracleVisits;beforeStarts=oracleStarts;beforePublications=oraclePublications;beforeRetries=oracleRetries;
}
static void visit(){
    if(route==0)Commands::checkForPeriodicalActions(Processing);
    else if(route==1)EepromZones::AvrDevice{}.service();
    else {waitSlots=1;Printer::disableCMPnow(true);assert(!waitSlots);}
}
#include "task0043-adc-session.inc"
int main(int argc,char** argv){
    assert(argc==2);
    if(!std::strcmp(argv[1],"entry"))return SessionDelivery::run();
    const int profile=std::atoi(argv[1]);assert(profile>=0&&profile<=2);
    recognitionRequested=profile!=0;active=profile!=2;
    auto& gauge=Printer::strainGauge;adc.readyAt=clockMs+39;gauge.begin(clockMs);
    unsigned counts[3][8]{},missedOutsideFeature[3]{},denied=0;
    unsigned faultWhileFault=0,recovered=0;bool oldFault=false;
    bool stuckInjected=false,wrongInjected=false;
    // Long single-route slices plus interleaved calls; all three real entry
    // paths must deliver independently. No claim these are all legal prime
    // motion contexts. Every pulse/force admission remains separate.
    for(unsigned i=0;i<72000;++i,++clockMs){
        route=i<60000?i/20000:i%3;
        featureDue=i%17==0;
        runtimeServicesReady=i%733!=0;
        heaterInhibit=i%571==0;
        terminal=i%997==0;Printer::blockAll=i%601==0;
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
        const bool admitted=route==0?!terminal:route==1?runtimeServicesReady&&!heaterInhibit&&!terminal&&!Printer::blockAll:!terminal&&!Printer::blockAll;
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
    for(unsigned r=0;r<3;++r){
        assert(counts[r][0]&&counts[r][3]&&counts[r][4]&&missedOutsideFeature[r]);
    }
    assert(stuckInjected&&wrongInjected&&faultWhileFault&&recovered);
    std::printf("Task0043 ADC routes: visits=%u denied=%u starts=%u published=%u failed=%u combined=%u,%u,%u events outside feature tick=%u,%u,%u repeatedFaults=%u recoveries=%u PASS\n",
        oracleVisits,denied,oracleStarts,oraclePublications,oracleRetries,counts[0][3],counts[1][3],counts[2][3],
        missedOutsideFeature[0],missedOutsideFeature[1],missedOutsideFeature[2],faultWhileFault,recovered);
}
