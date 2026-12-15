// CU062 independent strict foreground admission/settlement oracle; no arbitrary ISR-race guarantee.
// Actual joint Commands/diagnostic outer binding, actual terminal/DMS/TWI owners.
// Hardware, time, media unit/ledger, other foreground services instrumented.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <string>
#include <initializer_list>
#include "PrintJob.h"
#include "ThermalEmergency.h"
#define private public
#include "StrainGauge.h"
#undef private
#include "RMathBounds.h"
constexpr uint8_t TWINT=7,TWEA=6,TWSTA=5,TWSTO=4,TWEN=2;
constexpr uint8_t TW_START=0x08,TW_REP_START=0x10,TW_MT_SLA_ACK=0x18,TW_MT_SLA_NACK=0x20;
constexpr uint8_t TW_MT_DATA_ACK=0x28,TW_MT_ARB_LOST=0x38,TW_MR_SLA_ACK=0x40;
constexpr uint8_t TW_MR_DATA_NACK=0x58;
#define _BV(b) (1<<(b))
#define TW_STATUS (TWSR&0xf8)
constexpr uint32_t F_CPU=16000000;
constexpr int TWI_SDA_PIN=20,TWI_SCL_PIN=21,I2C_ADDRESS_STRAIN_GAUGE=0x49;
namespace Gpio {template<int> struct Pin{static void setInput(){} static void high(){}};}
uint8_t TWSR=0,TWBR=0,TWDR=0;
struct Register {uint8_t value=0;unsigned writes=0,starts=0,resets=0;
    operator uint8_t() const{return value;}
    void operator=(uint8_t v){++writes;starts+=bool(v&_BV(TWSTA));resets+=!v;value=v&~_BV(TWINT);}
} TWCR;
using millis_t=uint32_t;
static uint32_t now;
uint32_t millis(){return now;}
static bool irq,heater,held,movement,queued,direct,paused;
struct InterruptProtectedBlock {bool old=irq;InterruptProtectedBlock(){irq=false;}~InterruptProtectedBlock(){irq=old;}void unprotect(){irq=old;}};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
#include "PressureFeatures.h"
// No depositing motion is supplied in this terminal/media fixture. The
// actual controller and fresh-runtime replay cover learning admission.
SenseOffsetService beginSenseOffsetService(uint32_t){return {0,false};}
void finishSenseOffsetService(const SenseOffsetService& before,uint32_t,uint8_t events){
    assert(!before.eligible&&!before.positiveSteps&&!(events&~uint8_t(15)));
}
#include "twi.inc"
#include "gauge.inc"
using P=StrainGauge::Phase;using A=StrainGauge::Availability;
static void event(TwiTransfer& t,uint8_t status,uint8_t byte=0){TWSR=status;TWDR=byte;TWCR.value|=_BV(TWINT);t.service(now);}
static void complete(TwiTransfer& t){TWCR.value&=~_BV(TWSTO);t.service(now);assert(t.succeeded()&&!t.busy());}
static void writeFrame(TwiTransfer& t){event(t,0x08);event(t,0x18);event(t,0x28);complete(t);}
static void readFrame(TwiTransfer& t,bool finish=true){event(t,0x08);event(t,0x40);event(t,0x50,0x12);event(t,0x50,0x34);event(t,0x58,0x1c);if(finish)complete(t);}
namespace EepromZones{bool machineSettingsReady(){return true;}}
static unsigned revokes,scans,discards,clears,disp,thermalTicks,normalExec,pops,mediaStarts,mediaContinues,gaugeVisits,normalFeatures;
static bool tempTick,cmpTick,featureTick,scanTick,serialFault;
static TwiTransfer mediaTransfer;
static unsigned injectAt,startsAtCut,sequenceAtCut,afterCutStarts,afterCutPublications;
static bool cutOccurred,heatWaitCut;
enum Point{NoCut,Before,Rx,EmergencyRx,Temperature,Compensation,DmsAdmission,Display,Features,Scan,Output};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;StrainGauge strainGauge;int flag0=0;
constexpr int tempSensorDefectMask=4,legacySimulationRejectedMask=2;
#include "heating.inc"
enum class ForegroundFault:uint8_t{Transport,DiagnosticStorage,HeatWait};
void stopForTransportFault();void stopForDiagnosticStorageFault();void stopForHeatWaitFault();void stopForForegroundFault(ForegroundFault);
void stopTerminalMotionLocked();void discardTerminalMotionLocked();void latchMotionFault();void finishMotionFault();void stopForThermalFault();
void revokeHeaterOutputsLocked(){assert(!irq&&printJob.emergencyLocked());heater=false;++revokes;}
void lockMovement(){assert(!irq&&printJob.machineFaulted()&&!heater);movement=false;}
struct Idle{void cancel(){assert(!irq);}} idleStatus;
struct ExtrusionOutput{enum class Inhibit{Emergency};void inhibit(Inhibit){assert(!irq&&!heater);}} extrusionOutput;
struct Pause{void cancelLocked(){assert(!irq);paused=false;}bool isPaused(){return paused;}} pause;
void clearHeaterTargets(){assert(irq&&!heater&&!queued&&!direct);++clears;}
struct Start{bool active(){return false;}} startLine;
bool panelJogActive(){return false;}void servicePanelJog(){assert(false);}
bool needsCMPwait(){return false;}
}
using Printer::ExtrusionOutput;
namespace PrintLine{void abortDirectMoveForEmergency(){assert(!irq&&!heater);direct=false;}void discardQueuedMoves(){assert(!irq&&!direct);queued=false;++discards;}bool hasLines(){return false;}bool directMoveActive(){return false;}}
static void discardScans(){assert(irq&&!heater&&!queued&&!direct);++scans;}
#include "owner.inc"
static void inject(unsigned point){if(injectAt==point){injectAt=NoCut;cutOccurred=true;startsAtCut=TWCR.starts;sequenceAtCut=Printer::strainGauge.sequence_;if(heatWaitCut)Printer::stopForHeatWaitFault();else Printer::latchMotionFault();}}
static bool rxDuringTick, failAtRead, expectRegulation, releaseAfterPoll;
static unsigned earlyReads, previews, keys;
namespace HAL{millis_t timeInMilliseconds(){return now;}bool takeTemperatureTick(){
    const bool due=tempTick;
    tempTick=releaseAfterPoll;
    releaseAfterPoll=false;
    return due;
}bool serialByteAvailable(){return rxDuringTick;}
bool temperatureTickPending(){return tempTick;}bool takeCompensationTick(){bool b=cmpTick;cmpTick=false;return b;}bool takeFeatureTick(){bool b=featureTick;featureTick=false;return b;}bool takeScanTick(){bool b=scanTick;scanTick=false;return b;}}
namespace Extruder{void manageTemperatures(){++thermalTicks;inject(Temperature);}}
struct UID{void serviceDisplay(){++disp;inject(Display);}void refreshEmergencyPage(){}bool needsFastKeyService(millis_t){return false;}void slowAction(){++keys;}} uid;
namespace Lighting{void serviceAlarm(millis_t){}}
namespace Calibration{bool zOffsetHostCommandPending(){return false;}struct ScanPressure{StrainGauge::TriggerMode conversionMode(millis_t){++gaugeVisits;inject(DmsAdmission);return StrainGauge::TriggerMode::Free;}} scanPressure;}
void recalculateZCompensation(){inject(Compensation);}
void loopFeatures(){++normalFeatures;inject(Features);}
void handleScanWorkTasks(bool){inject(Scan);}
void PrintJob::servicePendingOutput(uint32_t){assert(!emergencyLocked());inject(Output);}
struct GCode{};static GCode code;static bool queueCommand;
enum FirmwareState{NotBusy,Calibrating,Processing,Paused,WaitHeater};
namespace GCodeInput{void serviceTransportTx(){}bool transportFailed(){return serialFault;}void readFromSerial(){
    if(rxDuringTick){
        assert(thermalTicks==unsigned(expectRegulation) && !keys && !gaugeVisits && !disp && !normalExec && irq);
        ++earlyReads;
        if(failAtRead)serialFault=true;
    }
    inject(Rx);
}
void serviceEmergencyInput(){++previews;inject(EmergencyRx);}void popCurrentCommand(){++pops;queueCommand=false;}bool dispatchDeferred(){return false;}GCode* peekCurrentCommand(){return queueCommand?&code:nullptr;}void keepAlive(FirmwareState){}}
static bool deferHostForPanel(GCode*){return false;}
namespace Commands{void commandLoop();void checkForPeriodicalActions(FirmwareState);bool serviceTemperatureTick();void serviceStrainGauge();void executeGCode(GCode*){assert(!Printer::printJob.emergencyLocked());++normalExec;}void printTemperatures(){}}
namespace ThermalEmergency{Ledger<3> ledger;const Ledger<3>& faultLedger(){return ledger;}}
namespace EventLogPage{enum class Status{Idle,Failed};}
namespace TemperatureController{bool autotuneActive(){return false;}}
static bool isAnyScanRunning(){return false;}
static void assertSettled(){auto& g=Printer::strainGauge;StrainGauge::Sample s{};assert(disp>0&&!g.transfer_.busy()&&!g.awaitingTransfer_&&!g.triggered_&&g.phase_==P::Off&&g.latest(now,s)==A::Fault);assert(!heater&&held&&!movement&&!queued&&!direct&&irq);}
namespace DiagnosticHistory{
    enum class WriterFault{None,Media,Other};enum class MediaFault{None,Transport,Canceled,Contract};
    struct History{bool failed=false;WriterFault reason=WriterFault::None;bool logFailed(){return failed;}struct Writer{WriterFault reason;WriterFault fault(){return reason;}};Writer writer(){return {reason};}struct Page{EventLogPage::Status status(){return EventLogPage::Status::Idle;}};Page media(){return {};}bool historyPending(){return true;}bool scanPending(){return false;}void service(const ThermalEmergency::Ledger<3>&) {}} history;
    struct Media{bool active=false,foreign=false;MediaFault reason=MediaFault::None;bool excludesDispatch(){return active;}bool pending(){return active;}MediaFault fault(){return reason;}void service(uint32_t,bool allowNew){if(Printer::printJob.emergencyLocked())assertSettled();if(foreign)assert(mediaTransfer.busy());if(allowNew){if(!history.failed)++mediaStarts;}else{++mediaContinues;assert(active);}}} media;
    bool failureReported=false;bool mayStart(){return irq;}
    bool activeUnit();void continueActive();bool takeStorageFault();void service(bool terminalSettled=false);
#include "binding.inc"
}
#include "commands.inc"
namespace EepromZones{static bool runtimeServicesReady=true;struct AvrDevice{void service();};
#include "settings-service.inc"
}
static void init(){auto& g=Printer::strainGauge;g.transfer_.cancel();mediaTransfer.cancel();g.~StrainGauge();new(&g)StrainGauge();Printer::printJob=PrintJob{};ThermalEmergency::ledger={};irq=heater=held=movement=true;queued=direct=paused=false;tempTick=cmpTick=featureTick=scanTick=true;serialFault=false;revokes=scans=discards=clears=disp=thermalTicks=normalExec=pops=mediaStarts=mediaContinues=gaugeVisits=normalFeatures=0;DiagnosticHistory::history={};DiagnosticHistory::media={};DiagnosticHistory::failureReported=false;injectAt=NoCut;cutOccurred=heatWaitCut=false;queueCommand=false;now=0;}
// Prime genuine gauge acquisition to the desired public service boundary.
// 0 Off, 1 active result STOP pending but physically completed, 2 fresh result unconsumed,
// 3 due next trigger with one retained sample. Media Ready (no physical frame) modeled separately.
static void prepare(unsigned kind){auto& g=Printer::strainGauge;if(!kind)return;g.begin(now);g.service(now);writeFrame(g.transfer_);g.service(now);readFrame(g.transfer_);g.service(now);writeFrame(g.transfer_);g.service(now);now=120;g.service(now);readFrame(g.transfer_);g.service(now);readFrame(g.transfer_,kind!=1);if(kind==1){TWCR.value&=~_BV(TWSTO);assert(g.transfer_.busy()&&g.awaitingTransfer_&&g.phase_==P::ReadResult);}else if(kind==2){assert(g.awaitingTransfer_&&!g.transfer_.busy()&&g.phase_==P::ReadResult);}else{g.service(now,StrainGauge::TriggerMode::Hold);now=200;StrainGauge::Sample s{};assert(g.history(0,s)&&s.sequence==1&&g.phase_==P::Trigger);}}
static void checkCleanup(){assert(Printer::printJob.emergencyLocked()&&!Printer::printJob.motionEmergencyPending()&&revokes==1&&clears==1&&discards==1&&scans==1);}
static void recordCutDelta(){assert(cutOccurred);afterCutStarts+=TWCR.starts-startsAtCut;afterCutPublications+=Printer::strainGauge.sequence_-sequenceAtCut;}
int main(int argc,char**argv){const std::string selection=argc==2?argv[1]:"all";assert(selection=="all"||selection=="compensation"||selection=="mode");
    unsigned activeCases=0,lateCases=0,storageCases=0,found=0;afterCutStarts=afterCutPublications=0;
    for(bool waitFailure:{false,true})for(unsigned kind:{0u,1u,2u,3u})for(bool foreign:{false,true})for(unsigned point:{Before,Rx,EmergencyRx,Temperature,Compensation,DmsAdmission}){
        if(selection=="compensation"&&point!=Compensation)continue;
        if(selection=="mode"&&point!=DmsAdmission)continue;
        if(kind==1&&foreign)continue; // one physical owner
        if(point==DmsAdmission&&kind==0)continue; // still a callable boundary, no live acquisition needed
        init();heatWaitCut=waitFailure;prepare(kind);DiagnosticHistory::media.active=true;DiagnosticHistory::media.foreign=foreign;if(foreign)assert(mediaTransfer.probe(0x50,now));queueCommand=true;injectAt=point;if(point==Before)inject(point);
        Commands::commandLoop();checkCleanup();assertSettled();assert(mediaContinues==1&&mediaStarts==0&&normalExec==0&&pops==1);assert(!foreign||mediaTransfer.busy());
        unsigned startDelta=TWCR.starts-startsAtCut,pubDelta=Printer::strainGauge.sequence_-sequenceAtCut;
        if(startDelta||pubDelta){++found;std::printf("BOUNDARY active media=%s, gauge=%u, point=%u: after latch START=%u publication=%u; settled before continue\n",foreign?"foreign-frame":"free-ready-gap",kind,point,startDelta,pubDelta);}
        if(point==Compensation)assert((startDelta==0&&pubDelta==0)&&"CU062 post-CMP admission");
        else if(point==DmsAdmission)assert((startDelta==0&&pubDelta==0)&&"CU062 conversionMode admission");
        else assert(startDelta==0&&pubDelta==0);
        recordCutDelta();auto writes=TWCR.writes;Commands::commandLoop();checkCleanup();assertSettled();assert(TWCR.writes==writes&&mediaContinues==2&&normalExec==0);
        assert(!ThermalEmergency::ledger.active()&&Printer::printJob.heatWaitEmergency()==waitFailure);++activeCases;
    }
    if(selection!="all")return 0;
    for(bool waitFailure:{false,true})for(unsigned kind:{0u,1u,2u,3u})for(unsigned point:{Rx,EmergencyRx,Temperature,Compensation,DmsAdmission,Display,Features,Scan,Output}){
        init();heatWaitCut=waitFailure;prepare(kind);injectAt=point;Commands::commandLoop();if(point==Output&&!waitFailure){assert(Printer::printJob.motionEmergencyPending()&&!heater&&revokes==1&&discards==0);}else{checkCleanup();}assert(mediaStarts==0&&mediaContinues==0&&normalExec==0); // late gate defers admission, output can latch after last retirement check
        if(point==Compensation||point==DmsAdmission){assert(cutOccurred&&TWCR.starts==startsAtCut&&Printer::strainGauge.sequence_==sequenceAtCut);}
        Commands::commandLoop();assertSettled();checkCleanup();assert(mediaStarts==1);
        assert(!ThermalEmergency::ledger.active()&&Printer::printJob.heatWaitEmergency()==waitFailure);++lateCases;
    }
    for(unsigned kind:{0u,1u,2u,3u})for(bool already:{false,true}){
        init();prepare(kind);DiagnosticHistory::history.failed=true;DiagnosticHistory::history.reason=DiagnosticHistory::WriterFault::Media;DiagnosticHistory::media.reason=DiagnosticHistory::MediaFault::Transport;
        if(already){Printer::stopForTransportFault();}Commands::commandLoop();checkCleanup();assertSettled();assert(DiagnosticHistory::failureReported&&mediaStarts==0&&mediaContinues==0);assert(already?Printer::printJob.transportEmergency():Printer::printJob.diagnosticStorageEmergency());Commands::commandLoop();checkCleanup();assertSettled();assert(mediaStarts==0);++storageCases;
    }
    unsigned settingsCases=0;
    for(bool waitFailure:{false,true})for(unsigned kind:{1u,2u,3u})for(bool foreign:{false,true})for(unsigned point:{Compensation,DmsAdmission}){
        if(kind!=2&&foreign)continue;
        init();heatWaitCut=waitFailure;prepare(kind);if(foreign)assert(mediaTransfer.probe(0x50,now));
        injectAt=point;EepromZones::AvrDevice device;device.service();
        assert(cutOccurred&&!heater&&!movement&&revokes==1);
        assert(waitFailure?(Printer::printJob.heatWaitEmergency()&&clears==1):(Printer::printJob.motionEmergencyPending()&&clears==0));
        assert(TWCR.starts==startsAtCut&&Printer::strainGauge.sequence_==sequenceAtCut);
        assert(!mediaStarts&&!mediaContinues&&!normalExec);Commands::commandLoop();checkCleanup();assertSettled();assert(!foreign||mediaTransfer.busy());++settingsCases;
    }
    unsigned heatWaitLifetimeCases=0;
    for(unsigned kind:{0u,1u,2u,3u})for(bool printing:{false,true}){
        init();prepare(kind);if(printing)Printer::printJob.admitPrintMotion();
        queued=direct=paused=true;queueCommand=true;Printer::stopForHeatWaitFault();checkCleanup();
        assert(Printer::printJob.heatWaitEmergency()&&!ThermalEmergency::ledger.active());
        for(unsigned n=0;n<16;++n){
            Printer::printJob.admitPrintMotion();Printer::printJob.finishPrintMotion();Printer::printJob.leaveCompletion();
            Printer::stopForHeatWaitFault();Printer::stopForTransportFault();Printer::stopForDiagnosticStorageFault();
            tempTick=cmpTick=featureTick=scanTick=true;Commands::commandLoop();
            checkCleanup();assertSettled();assert(!normalExec&&!normalFeatures&&Printer::printJob.heatWaitEmergency());
            assert(!ThermalEmergency::ledger.active());
        }
        assert(ThermalEmergency::ledger.record(0,ThermalEmergency::Cause::NoRise,ThermalEmergency::Evidence{}));
        Printer::stopForThermalFault();Commands::commandLoop();checkCleanup();assertSettled();
        assert(Printer::printJob.thermalEmergency()&&!Printer::printJob.heatWaitEmergency()&&!normalExec);++heatWaitLifetimeCases;
    }
    // A due thermal pass has priority. Even with both ticks at once,
    // the empty outer loop may drain only once before DMS and display.
    for(auto state:{NotBusy,Processing,Paused,Calibrating,WaitHeater})
        for(bool due:{false,true})for(bool scan:{false,true})for(bool rx:{false,true})for(bool fail:{false,true}){
            init();tempTick=due;scanTick=scan;rxDuringTick=rx;failAtRead=fail;
            expectRegulation=due;earlyReads=previews=keys=0;
            Commands::checkForPeriodicalActions(state);
            const bool early=state==NotBusy && (due || scan) && rx;
            assert(earlyReads==unsigned(early) && previews==1u+early && !normalExec);
            assert(thermalTicks==unsigned(due));
            if(early && fail){
                // With no thermal pass the existing terminal path owns
                // the one emergency display service and settles the bus.
                assert(!keys && !gaugeVisits && disp==unsigned(!due) && !normalFeatures);
                checkCleanup();assert(Printer::printJob.transportEmergency());
            }else assert(!Printer::printJob.emergencyLocked() && keys==unsigned(due) && gaugeVisits==1);
        }
    // A tick published just after the negative poll must postpone the
    // extra scan visit. Retain the tick for the ordinary thermal owner.
    init();tempTick=false;releaseAfterPoll=true;rxDuringTick=true;
    failAtRead=expectRegulation=false;earlyReads=previews=keys=0;
    Commands::checkForPeriodicalActions(NotBusy);
    assert(!earlyReads && previews==1 && tempTick && !thermalTicks && !keys);
    assert(gaugeVisits==1 && disp==1 && normalFeatures==1 && !normalExec);
    assert(Commands::serviceTemperatureTick() && !tempTick && thermalTicks==1);
    rxDuringTick=failAtRead=false;
    for(unsigned owner:{0u,1u,2u}){
        init();prepare(3);auto starts=TWCR.starts;
        if(owner==0){EepromZones::AvrDevice device;device.service();}
        else{DiagnosticHistory::media.active=owner==2;Commands::commandLoop();}
        assert(!Printer::printJob.emergencyLocked()&&gaugeVisits==1&&TWCR.starts==starts+1&&Printer::strainGauge.transfer_.busy());
        assert(mediaContinues==unsigned(owner==2));StrainGauge::Sample retained{};assert(Printer::strainGauge.latest(now,retained)==A::Ready&&retained.sequence==1);
    }
    std::printf("CU062: %u additional settings explicit-boundary cases and three healthy caller controls PASS\n",settingsCases);
    std::printf("HeatWait: %u Idle/Printing lifetime/promotion cases; real empty thermal ledger, queued work retired, no later feature/output admission PASS\n",heatWaitLifetimeCases);
    std::printf("Joint caller: %u active terminal visits, %u late-admission pairs, %u storage notification pairs PASS for settlement/priority/one-time cleanup; %u post-latch/pre-settlement boundary observations (%u START, %u publications)\n",activeCases,lateCases,storageCases,found,afterCutStarts,afterCutPublications);
}
