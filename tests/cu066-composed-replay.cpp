// Composed actual Stage B service, media and foreground bodies.
// EEPROM MMIO and unrelated machine services/owner seams are explicit mocks.
#include "EventLogMedia.h"
#include "EventLogService.h"
#include "ThermalEmergencyReport.h"
#include <algorithm>
#include <string>
#include <util/twi.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <new>
#include <array>
#include <vector>
#include <initializer_list>
#include "DiagnosticHistory.h"
#include "PressureFeatures.h"
// Explicit unrelated-service boundary: this media/dispatch fixture does not
// supply depositing motion. Actual ADC/controller coupling is replayed by
// task0043-fresh-runtime; its terminal admission by cu062-joint-caller.
SenseOffsetService beginSenseOffsetService(uint32_t){return {0,false};}
void finishSenseOffsetService(const SenseOffsetService& before,uint32_t,uint8_t events){
    assert(!before.eligible&&!before.positiveSteps&&!events);
}
uint8_t TWCR=0,TWDR=0,TWSR=0,TWBR=0;
uint32_t millis(){assert(false&&"blocking TWI wait forbidden");return 0;}
#define SREG_I 7
static uint8_t SREG=0x80;
using millis_t=uint32_t;
using namespace EventLogPage;
struct Observation {
    unsigned rx=0,preview=0,tx=0,temperature=0,dms=0,cmp=0,display=0,slow=0,feature=0,scan=0,
             host=0,pop=0,output=0,storageStop=0,transportStop=0,motionCleanup=0,settle=0,
             actualSettlements=0,logical=0,logCommit=0,alarm=0,refresh=0;
};
static Observation obs;
static unsigned long activeVisits=0;
struct Inputs {
    uint32_t now=0;
    bool settings=false,printing=false,paused=false,pauseOwner=false,lines=false,direct=false,cmpWait=false,
         scan=false,autotune=false,hostScan=false,defer=false,panel=false,maintenance=false,output=false,
         inhibit=false,blocked=false,terminal=false,motionPending=false,transportFault=false,ledger=false,
         tempTick=true,cmpTick=true,featureTick=true,scanTick=true,hostQueued=false,triggerDms=false;
    // Event injection at actual call boundaries: 1 RX, 2 emergency preview,
    // 3 thermal service, 4 DMS service, 5 at entry before the visit.
    unsigned terminalCut=0;
};
static Inputs in;
static void inject(unsigned cut){if(in.terminalCut==cut){in.terminal=true;in.terminalCut=0;}}
static void noDispatch(){assert(!DiagnosticHistory::activeUnit());}
namespace HAL {
uint32_t timeInMilliseconds(){return in.now;}
bool takeTemperatureTick(){bool r=in.tempTick;in.tempTick=false;return r;}
bool serialByteAvailable(){return false;}
bool temperatureTickPending(){return in.tempTick;}
bool takeCompensationTick(){bool r=in.cmpTick;in.cmpTick=false;return r;}
bool takeFeatureTick(){bool r=in.featureTick;in.featureTick=false;return r;}
bool takeScanTick(){bool r=in.scanTick;in.scanTick=false;return r;}
}
namespace ThermalEmergency {
static Ledger<NUM_TEMPERATURE_LOOPS> ledger;
const Ledger<NUM_TEMPERATURE_LOOPS>& faultLedger(){return ledger;}
}
static std::string tx;
static bool txBlocked=false;
static unsigned outputLines=0;
bool UsbSerial::tryWriteSpan(const char* bytes,uint8_t count){
    assert(count<=UsbSerial::transmitCapacity&&count<=63);
    if(txBlocked)return false;
    tx.append(bytes,count);++outputLines;return true;
}
namespace EepromZones {struct AvrDevice {static bool& settingsBusy(){return in.settings;}};}
struct MockPrintJob {
 bool machineFaulted() const { return emergencyLocked(); } bool emergencyLocked()const{return in.terminal;}
 bool motionEmergencyPending()const{return in.motionPending;}
 bool commandsBlocked()const{return in.terminal||in.blocked;}
 bool externalChangesBlocked()const{return commandsBlocked();}
 bool isBusy()const{return in.printing&&!in.terminal;}
 bool outputRequested()const{return in.output&&!in.terminal;}
 bool completionActive()const{return false;}
 void servicePendingOutput(uint32_t){noDispatch();assert(!in.terminal);++obs.output;in.output=false;}
};
struct MockPause {bool blocksCalibration()const{return in.pauseOwner;}bool isPaused()const{return in.paused;}bool isSettled()const{return in.paused;}};
struct MockStartLine {bool active()const{return false;}};
struct MockGauge {
    TwiTransfer frame;
    uint8_t service(uint32_t now,int){assert(!in.terminal);++obs.dms;inject(4);if(in.triggerDms&&!frame.busy()&&!in.terminal){frame.read(0x49,3,now);in.triggerDms=false;}return 0;}
    void settleTerminalTransfer(){assert(in.terminal);++obs.settle;if(frame.busy()){frame.cancel();++obs.actualSettlements;}}
};
struct Printer {
    static MockPrintJob printJob;static MockPause pause;static MockStartLine startLine;static MockGauge strainGauge;
    static bool heatingInhibited(){return in.terminal||in.inhibit;}
    static bool needsCMPwait(){return in.cmpWait;}
    static bool panelJogActive(){return in.panel;}
    static void servicePanelJog(){noDispatch();++obs.slow;}
    static void finishMotionFault(){in.motionPending=false;in.terminal=true;++obs.motionCleanup;}
    static void stopForTransportFault(){assert(!in.terminal);in.terminal=true;++obs.transportStop;}
    // Explicitly mocked owner seam, NOT the production CU062 implementation.
    static void stopForDiagnosticStorageFault(){assert(!in.terminal&&!DiagnosticHistory::activeUnit());in.terminal=true;++obs.storageStop;DiagnosticHistory::recordScan(ScanAbort::DmsUnavailable,DiagnosticHistory::ScanKind::HeatBed);}
};
MockPrintJob Printer::printJob;MockPause Printer::pause;MockStartLine Printer::startLine;MockGauge Printer::strainGauge;
struct PrintLine{static bool hasLines(){return in.lines;}static bool directMoveActive(){return in.direct;}};
struct TemperatureController{static bool autotuneActive(){return in.autotune;}};
bool isAnyScanRunning(){return in.scan;}
void recalculateZCompensation(){assert(!in.terminal);++obs.cmp;}
namespace Calibration {bool zOffsetHostCommandPending(){return in.hostScan;}struct Pressure{int conversionMode(uint32_t){return 0;}} scanPressure;}
void handleScanWorkTasks(bool){noDispatch();++obs.scan;}
void loopFeatures(){noDispatch();++obs.feature;}
struct Extruder {static void manageTemperatures(){++obs.temperature;inject(3);}};
namespace Lighting {void serviceAlarm(uint32_t){assert(in.terminal);++obs.alarm;}}
struct UIDisplay {bool maintenanceOpen(){return in.maintenance;}void leaveMaintenanceForHost(){noDispatch();in.maintenance=false;}bool needsFastKeyService(uint32_t){return true;}void slowAction(){noDispatch();++obs.slow;}void refreshEmergencyPage(){assert(in.terminal);++obs.refresh;}void serviceDisplay(){++obs.display;}} uid;
struct GCode{uint16_t M=0;bool hasG(){return true;}bool hasM(){return false;}} gcode;
enum FirmwareState{NotBusy,Calibrating,Processing,Paused,WaitHeater};
namespace GCodeInput {
void readFromSerial(){++obs.rx;inject(1);}
void serviceEmergencyInput(){++obs.preview;inject(2);}
void serviceTransportTx(){++obs.tx;}
bool transportFailed(){return in.transportFault;}
bool dispatchDeferred(){return in.defer;}
GCode* peekCurrentCommand(){return in.hostQueued?&gcode:nullptr;}
void popCurrentCommand(){++obs.pop;in.hostQueued=false;}
void keepAlive(FirmwareState){}
}
struct Commands {
 static bool panelJogEntryAllowed();static void commandLoop();static bool serviceTemperatureTick();static void serviceStrainGauge();static void checkForPeriodicalActions(FirmwareState);
 static void executeGCode(GCode*){noDispatch();assert(!in.terminal);++obs.host;}
 static void printTemperatures(){}
};
// Actual generated function bodies, no hand-transcribed scheduler logic.
#include "binding.inc"
#include "commands.inc"
using DiagnosticHistory::media;
using DiagnosticHistory::history;
#include "cu066-wire-oracle.h"
static std::array<uint8_t,32768> eeprom;
static uint16_t pointer=0;
static uint32_t busyUntil=0;
static bool programmed=false;
static unsigned sub=0,frames=0,programs=0,reads=0,nacks=0,visits=0;
static void reset(bool erase=true){
    if(media.pending())media.cancel();
    Printer::strainGauge.frame.cancel();
    media.~DiagnosticMedia();history.~Service();
    new(&history) DiagnosticHistory::History(DiagnosticHistory::sink);
    new(&media) EventLog::DiagnosticMedia(history.media());
    DiagnosticHistory::failureReported=false;
    in=Inputs{};obs=Observation{};SREG=0x80;
    ThermalEmergency::ledger=ThermalEmergency::Ledger<NUM_TEMPERATURE_LOOPS>{};
    TWCR=TWDR=TWSR=TWBR=0;TwiTransfer::beginBus();assert(TWBR==72);
    sub=0;pointer=0;busyUntil=0;programmed=false;tx.clear();txBlocked=false;outputLines=0;
    frames=programs=reads=nacks=0;
    if(erase){eeprom.fill(0xff);std::fill(eeprom.begin()+0x4000,eeprom.end(),0x5a);}
}
static void visit(){
    if(++sub==10){sub=0;++in.now;in.tempTick=true;}
    inject(5);bool active=DiagnosticHistory::activeUnit();Observation before=obs;unsigned lines=outputLines;
    Commands::commandLoop();TWCR&=uint8_t(~_BV(TWINT));++visits;
    assert(outputLines-lines<=1);
    if(active){
        ++activeVisits;
        assert(obs.rx==before.rx+1);
        assert(obs.host==before.host&&obs.output==before.output&&obs.slow==before.slow&&obs.feature==before.feature&&obs.scan==before.scan);
        assert(obs.storageStop==before.storageStop);
    }
}
static void event(uint8_t status,uint8_t data=0,bool rx=false){TWSR=status;if(rx)TWDR=data;TWCR|=_BV(TWINT);visit();}
static void stop(){assert(media.ownsFrame()&&(TWCR&_BV(TWSTO)));TWCR&=uint8_t(~_BV(TWSTO));visit();}
static bool ready(){return !programmed||int32_t(in.now-busyUntil)>=0;}
// Wire bytes from unchanged V3, not desired page values. EEPROM programs
// after successful STOP and remains unavailable for a simulated 5 ms.
static void frame(bool failRead=false){
    assert(media.ownsFrame()&&media.excludesDispatch()&&(TWCR&_BV(TWSTA)));++frames;
    event(TW_START);uint8_t addr=TWDR;assert(addr==0xa0||addr==0xa1);
    if(!(addr&1)){
        if(!ready()){event(TW_MT_SLA_NACK);assert(TWCR&_BV(TWSTO));stop();++nacks;return;}
        event(TW_MT_SLA_ACK);std::vector<uint8_t> data;
        while(!(TWCR&_BV(TWSTO))){assert(data.size()<58);data.push_back(TWDR);event(TW_MT_DATA_ACK);}
        if(!data.empty()){
            assert(data.size()>=2);pointer=uint16_t(data[0])*256+data[1];assert(pointer<0x4000);
            if(data.size()>2){assert((pointer%64)+data.size()-2<=56);for(size_t i=2;i<data.size();i++)eeprom[pointer+i-2]=data[i];++programs;busyUntil=in.now+5;programmed=true;}
        }
        stop();
        if(data.size()>2)assert(history.media().outstanding()&&media.pending()&&media.excludesDispatch()&&!media.ownsFrame());
    }else{
        TwiTransfer other;uint8_t a[2]={0x40,0};assert(!other.write(0x50,a,2,in.now));
        event(failRead?TW_MR_SLA_NACK:TW_MR_SLA_ACK);unsigned n=0;
        while(!(TWCR&_BV(TWSTO))){assert(n<56&&pointer<0x4000);bool ack=TWCR&_BV(TWEA);event(ack?TW_MR_DATA_ACK:TW_MR_DATA_NACK,eeprom[pointer++],true);++n;}
        stop();++reads;
    }
}
static void tick(){if(media.ownsFrame())frame();else visit();}
static bool drained(){return !media.pending()&&!history.media().outstanding()&&!history.historyPending()&&(history.logFailed()|| (history.writer().idle()&&!history.writer().pending(ThermalEmergency::ledger)));}
static void drain(){for(unsigned i=0;i<100000&&!drained();++i)tick();assert(drained());}
static void pump(unsigned n){while(n--)tick();}
static uint32_t head(){EventLogPage::Record r;return history.writer().latest(r)?r.seq:0;}
static void untilPrograms(unsigned n){for(unsigned i=0;i<100000&&programs<n;++i)tick();assert(programs==n);}
static void unchangedUpper(){assert(std::all_of(eeprom.begin()+0x4000,eeprom.end(),[](uint8_t b){return b==0x5a;}));for(unsigned i=0;i<256;++i)assert(std::all_of(eeprom.begin()+64*i+56,eeprom.begin()+64*i+64,[](uint8_t b){return b==0xff;}));}
static void contains(const char* s){if(tx.find(s)==std::string::npos){fprintf(stderr,"missing %s in %s\n",s,tx.c_str());assert(false);}}
static void checkScan(unsigned seq,uint32_t now,uint8_t code,uint8_t kind,uint32_t count){uint8_t p[26]{};for(unsigned i=0;i<4;i++)p[i]=uint8_t(now>>(8*i));p[18]=kind;p[24]=1;p[25]=uint8_t(192+code);checkRecord(eeprom.data()+64*((seq-1)&255),seq,p,count);}
static void thermal(){
    using namespace ThermalEmergency;using namespace DiagnosticHistory;
    reset();pump(10);assert(frames==0&&programs==0);
    recordScan(ScanAbort::Canceled,ScanKind::HeatBed);pump(10);assert(frames==0&&programs==0);
    // Initial gate contract: independently exercise each existing blocker.
    in.now=123456;uint32_t firstTime=in.now;
    recordScan(ScanAbort::DmsOverload,ScanKind::HeatBed);
    recordScan(ScanAbort::DmsOverload,ScanKind::HeatBed);
    recordScan(ScanAbort::MissingMesh,ScanKind::ZOffset); // distinct loss
    assert(history.writer().pendingScanCount()==2&&history.writer().lostCount()==1);
    for(bool* p:{&in.printing,&in.paused,&in.lines,&in.direct,&in.cmpWait,&in.scan,&in.autotune,&in.settings}){
        *p=true;pump(3);assert(!frames&&!programs);*p=false;
    }
    SREG=0;pump(3);assert(!frames&&!programs);SREG=0x80;
    untilPrograms(1);assert(!head());assert(media.excludesDispatch());
    Evidence first{};first.targetC=217.5f;first.valid=Evidence::Target;
    assert(ledger.record(0,Cause::SensorInvalid,first));
    Evidence fire{};fire.measuredC=288.5f;fire.valid=Evidence::Measured;
    assert(ledger.record(NUM_TEMPERATURE_LOOPS-1,Cause::OverTemperature,fire));
    in.terminal=true;in.printing=true;in.paused=true;in.lines=true;in.direct=true;in.cmpWait=true;in.scan=true;in.autotune=true;
    drain();assert(head()==3&&!history.logFailed());checkScan(1,firstTime,27,1,2);
    uint8_t p[26]{};p[10]=0x7f;p[11]=0x08;p[23]=2;p[25]=1;
    checkRecord(eeprom.data()+64,2,p,1);
    std::fill(p,p+26,0);p[8]=0x45;p[9]=0x0b;p[23]=1;p[25]=134;checkRecord(eeprom.data()+128,3,p,1);
    uint32_t driftTime=in.now;recordScan(ScanAbort::Drift,ScanKind::ZOffset);drain();assert(head()==4);checkScan(4,driftTime,31,2,1);
    unsigned w=programs;request();txBlocked=true;pump(30);assert(tx.empty()&&programs==w);
    txBlocked=false;drain();contains("LOG DROPPED (THIS BOOT): 1");contains("Relax or wait DMS keeps moving");contains("measured_C:288.5");contains("target_C:217.5");contains("LOG END\r\n");
    assert(tx.find("LOG #4 ZOS CODE:31")<tx.find("LOG #3 BED OVER TEMP"));assert(tx.find("LOG #3 BED OVER TEMP")<tx.find("LOG #2 E0 SENSOR INVALID"));assert(tx.find("LOG #2 E0 SENSOR INVALID")<tx.find("LOG #1 HBS CODE:27"));contains("count:2\r\n");assert(programs==w&&ledger.active());
    unchangedUpper();reset(false);request();drain();assert(head()==4&&programs==0&&!ledger.active());contains("LOG #3 BED OVER TEMP");contains("LOG #4 ZOS CODE:31");contains("Relax or wait DMS keeps moving");contains("LOG END");
    Evidence mixed{};mixed.valid=Evidence::Uptime;mixed.uptimeMs=1420;mixed.valid|=uint16_t(5)<<12;ledger.recordSharedFault(mixed);in.terminal=true;drain();assert(head()==5);std::fill(p,p+26,0);p[0]=0x8c;p[1]=0x05;p[24]=0x51;p[25]=224;checkRecord(eeprom.data()+256,5,p,1);
    reset(false);request();drain();contains("LOG #5 SYSTEM SHARED FAULT COUNT E0+BED");contains("uptime_ms:1420");assert(programs==0);unchangedUpper();
}
static void countAndQuery(){
    using namespace DiagnosticHistory;
    reset();in.now=77;recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);drain();assert(head()==1&&programs==3);checkScan(1,77,26,1,1);
    request();for(unsigned i=0;i<1000&&tx.find("LOG #1 HBS CODE:26")==std::string::npos;++i)tick();contains("LOG #1 HBS CODE:26");txBlocked=true;unsigned w=programs;unsigned r=reads;
    pump(20);assert(reads==r&&programs==w);recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);pump(50);txBlocked=false;drain();contains("LOG CHANGED; RETRY");assert(head()==1&&programs==w+1);checkScan(1,77,26,1,3);
    tx.clear();request();drain();contains("count:3\r\n");contains("uptime_ms:77\r\n");contains("LOG END");
    // Same event after a reboot updates that page; same reason/different operation starts a new record.
    reset(false);in.now=99;recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);drain();checkScan(1,77,26,1,4);assert(head()==1&&programs==1);
    uint32_t t=in.now;recordScan(ScanAbort::DmsUnavailable,ScanKind::ZOffset);drain();assert(head()==2);checkScan(2,t,26,2,1);unchangedUpper();
}
static void readFault(){
    using namespace DiagnosticHistory;
    for(bool terminal:{false,true}){
        reset();pump(3);request();for(unsigned i=0;i<20&&!media.ownsFrame();++i)tick();assert(media.ownsFrame());frame(); // address setup admits read in same visit
        assert(media.ownsFrame());if(terminal)in.terminal=true;frame(true);assert(history.logFailed()&&!media.pending()&&!history.media().outstanding());
        in.hostQueued=true;visit();assert(in.terminal&&obs.storageStop==!terminal&&obs.host==0);unsigned n=frames;drain();contains("LOG OUTPUT ERROR");pump(10);assert(frames==n&&programs==0&&obs.storageStop==!terminal);unchangedUpper();
    }
}
static void fullRing(){
    using namespace DiagnosticHistory;
    reset();
    for(unsigned seq=1;seq<=260;++seq){
        uint32_t t=in.now;
        auto kind=seq&1?ScanKind::HeatBed:ScanKind::ZOffset;
        recordScan(ScanAbort::DmsUnavailable,kind);drain();assert(head()==seq);checkScan(seq,t,26,seq&1?1:2,1);
    }
    assert(programs==780);unchangedUpper();
    reset(false);request();drain();assert(head()==260&&programs==0);
    unsigned n=0;size_t pos=0;
    for(unsigned seq=260;seq>4;--seq){
        std::string h="LOG #"+std::to_string(seq)+(seq&1?" HBS":" ZOS")+" CODE:26\r\n";
        auto next=tx.find(h,pos);assert(next!=std::string::npos);pos=next+h.size();
        ++n;
    }
    assert(n==256&&tx.find("LOG #4 ZOS CODE:26\r\n")==std::string::npos);
    unsigned actual=0;for(size_t at=0;(at=tx.find("LOG #",at))!=std::string::npos;at+=5)++actual;
    assert(actual==256);contains("LOG END\r\n");unchangedUpper();
}
static void dispatchAndDeferral(){
    using namespace DiagnosticHistory;
    reset();assert(Printer::strainGauge.frame.read(0x49,3,in.now));request();visit();
    assert(media.pending()&&!media.excludesDispatch()&&Printer::strainGauge.frame.busy());
    in.hostQueued=true;visit();assert(obs.host==1&&Printer::strainGauge.frame.busy());
    Printer::strainGauge.frame.cancel();visit();assert(media.excludesDispatch());
    unsigned dispatched=obs.host;in.hostQueued=true;
    while(media.excludesDispatch())tick();
    assert(obs.host==dispatched&&in.hostQueued);visit();assert(obs.host==dispatched+1);
    drain();assert(tx=="LOG BEGIN\r\nLOG END\r\n");assert(!history.logFailed()&&!programs);unchangedUpper();
}
// Cross the deferred physical admission with a new writer event. A
// reader already owns the page workspace even before it owns the TWI bus.
static void readerDeferralWithWriter(){
    using namespace DiagnosticHistory;
    reset();in.now=77;
    recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);
    drain();assert(head()==1&&programs==3);
    checkScan(1,77,26,1,1);
    request();visit();
    assert(tx=="LOG BEGIN\r\n"&&!media.pending());
    assert(Printer::strainGauge.frame.read(0x49,3,in.now));
    visit();
    assert(media.pending()&&!media.excludesDispatch()&&!media.ownsFrame());
    assert(history.media().outstanding()&&history.media().status()==EventLogPage::Status::Active);
    const unsigned f=frames,p=programs,r=reads,host=obs.host;
    const uint32_t t=in.now;
    recordScan(ScanAbort::DmsUnavailable,ScanKind::ZOffset);
    assert(history.writer().pendingScanCount()==1);
    in.hostQueued=true;visit();pump(3);
    assert(obs.host==host+1&&Printer::strainGauge.frame.busy());
    assert(media.pending()&&!media.excludesDispatch()&&!media.ownsFrame());
    assert(history.media().outstanding()&&history.media().status()==EventLogPage::Status::Active);
    assert(history.writer().pendingScanCount()==1&&head()==1);
    assert(frames==f&&programs==p&&reads==r&&tx=="LOG BEGIN\r\n");
    Printer::strainGauge.frame.cancel();visit();
    assert(media.excludesDispatch()&&media.ownsFrame());
    in.hostQueued=true;
    while(media.excludesDispatch())tick();
    assert(obs.host==host+1&&in.hostQueued&&reads==r+1);
    assert(programs==p&&head()==1&&!history.media().outstanding());
    drain();
    assert(obs.host==host+2&&!in.hostQueued&&!history.logFailed());
    assert(head()==2&&programs==p+3);
    checkScan(1,77,26,1,1);checkScan(2,t,26,2,1);
    assert(tx=="LOG BEGIN\r\nLOG CHANGED; RETRY\r\n");
    unchangedUpper();
}
static void knownGap(){
    using namespace DiagnosticHistory;
    reset();in.now=100;recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);
    recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);
    recordScan(ScanAbort::MissingMesh,ScanKind::ZOffset); // refused distinct event
    recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed); // refused after known gap
    assert(history.writer().pendingScanCount()==2&&history.writer().lostCount()==2);
    drain();checkScan(1,100,26,1,2);
    uint32_t t=in.now;recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);drain();
    assert(head()==2);checkScan(2,t,26,1,1);
    request();drain();contains("LOG DROPPED (THIS BOOT): 2");contains("LOG END");unchangedUpper();
}
static void readerFault(){
    using namespace DiagnosticHistory;
    reset();recordScan(ScanAbort::DmsUnavailable,ScanKind::HeatBed);drain();assert(head()==1&&programs==3);
    request();for(unsigned i=0;i<20&&!media.ownsFrame();++i)tick();assert(media.ownsFrame());frame();assert(media.ownsFrame());frame(true);
    assert(history.logFailed()&&!media.pending()&&!history.media().outstanding());
    visit();assert(in.terminal&&obs.storageStop==1);assert(!DiagnosticHistory::takeStorageFault());unsigned n=frames;drain();contains("LOG OUTPUT ERROR");pump(10);assert(frames==n&&programs==3&&obs.storageStop==1);unchangedUpper();
}
// Absolute media deadlines belong to the outer lease, not merely the
// per-event TWI timeout. Drive exact modular timestamps through the real
// Commands and DiagnosticHistory bindings, with queued host work and ticks.
static void mediaDeadlineBoundaries(){
    using namespace DiagnosticHistory;
    using Fault=EventLog::DiagnosticMedia::Fault;
    const auto at=[](uint32_t t){in.now=t;sub=0;in.tempTick=true;};
    const auto failed=[](Fault reason,bool wasTerminal){
        assert(media.fault()==reason&&!media.pending()&&!media.ownsFrame());
        assert(history.logFailed()&&!history.media().outstanding()&&!programs);
        assert(obs.storageStop==0&&obs.host==0);
        const unsigned f=frames;
        visit();assert(in.terminal&&!in.hostQueued&&obs.host==0&&obs.storageStop==unsigned(!wasTerminal));
        pump(10);assert(frames==f&&!media.pending()&&obs.storageStop==unsigned(!wasTerminal));
        unchangedUpper();
    };
    for(bool terminal:{false,true}){
        // No hardware event for 3 ms: the lower TWI timeout settles the
        // physical owner, then the outer owner observes exactly one fault.
        reset();at(UINT32_MAX-1u);request();visit();
        const uint32_t start=in.now;
        assert(media.ownsFrame()&&media.excludesDispatch());
        in.hostQueued=true;in.terminal=terminal;
        at(start+2u);visit();assert(media.ownsFrame()&&media.excludesDispatch()&&!history.logFailed());
        at(start+3u);visit();failed(Fault::Transport,terminal);

        // Hardware progress every <3 ms does NOT extend the 12 ms frame
        // deadline. The actual read still has more bytes due at the cutoff.
        reset();at(UINT32_MAX-5u);request();visit();frame();
        const uint32_t readStart=in.now;
        assert(media.ownsFrame()&&media.excludesDispatch());
        in.hostQueued=true;in.terminal=terminal;
        at(readStart+1u);event(TW_START);assert(TWDR==0xa1);
        at(readStart+2u);event(TW_MR_SLA_ACK);
        for(unsigned t:{4u,6u,8u,10u,11u}){
            at(readStart+t);event(TW_MR_DATA_ACK,0xff,true);
            assert(media.ownsFrame()&&media.excludesDispatch()&&!history.logFailed());
        }
        at(readStart+12u);event(TW_MR_DATA_ACK,0xff,true);
        failed(Fault::FrameDeadline,terminal);

        // A physically completed NACK at the retry deadline is distinguished
        // from expiry while waiting for permission to start another frame.
        reset();at(UINT32_MAX-5u);request();visit();
        const uint32_t setupStart=in.now;
        in.hostQueued=true;in.terminal=terminal;
        at(setupStart+8u);event(TW_START);assert(TWDR==0xa0);
        at(setupStart+9u);event(TW_MT_SLA_NACK);
        assert(media.ownsFrame()&&(TWCR&_BV(TWSTO)));
        at(setupStart+10u);stop();
        failed(Fault::AddressNack,terminal);
    }

    // A denied retry keeps the original window; expiry must never reset
    // the foreign DMS transfer. Only the subsequent terminal pump owns that
    // DMS settlement. Check both sides of the exact 10 ms retry boundary.
    reset();at(UINT32_MAX-5u);request();visit();
    const uint32_t start=in.now;
    at(start+1u);event(TW_START);event(TW_MT_SLA_NACK);stop();
    assert(media.excludesDispatch()&&!media.ownsFrame());
    assert(Printer::strainGauge.frame.read(0x49,3,in.now));
    in.hostQueued=true;
    at(start+9u);visit();assert(media.excludesDispatch()&&!media.ownsFrame());
    assert(Printer::strainGauge.frame.busy()&&obs.actualSettlements==0);
    const uint8_t control=TWCR;
    at(start+10u);visit();
    assert(Printer::strainGauge.frame.busy()&&TWCR==control&&obs.actualSettlements==0);
    assert(media.fault()==Fault::RetryWindowExpired);
    failed(Fault::RetryWindowExpired,false);
    assert(!Printer::strainGauge.frame.busy()&&obs.actualSettlements==1);
    puts("PASS: actual outer media deadlines (7 cases, uint32 wrap, terminal priority, foreign DMS owner)");
}
int main(){mediaDeadlineBoundaries();thermal();countAndQuery();readFault();fullRing();dispatchAndDeferral();readerDeferralWithWriter();knownGap();readerFault();reset();printf("heaters=%d active_visits=%lu outer_visits=%u full_ring_entries=256 wrap_appends=260\nPASS: actual Service/Writer/Reader/ReportLine + DiagnosticHistory/Commands + exact V3 TWI; mocked physical device and owner seams\n",NUM_TEMPERATURE_LOOPS,activeVisits,visits);}
