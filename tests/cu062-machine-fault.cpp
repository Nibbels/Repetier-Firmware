// Actual-source regressions for CU062. Each process owns one fresh controller.
// IRQ scheduling, selected I/O, sensors and unrelated planner/UI work are test inputs.
// No timing is inferred from host instruction counts or from the number of visits.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <initializer_list>
#ifdef NDEBUG
#error assertions required
#endif
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "CaseFan.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"
#include "BedTemperatureLimit.h"
#include "MotorWake.h"
#include "ThermalEmergencyReport.h"
#include "ResendPolicy.h"
#include "ExactQueuedPeriod.h"
#include "PressureProtection.h"
#include "MotionSafety.h"
#include "ManualMotion.h"
#include "PhysicalEClock.h"

#define INLINE inline
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#ifndef Z_MAX_PIN
#define Z_MAX_PIN -1
#endif
#define PSTR(x) x
#define FSTRINGPARAM(x) const char* x
#define UI_STATUS(x) ((void)0)
#define UI_STATUS_UPD(x) ((void)0)
#define _BV(x) (1U<<(x))
#define cbi(reg,bit) ((reg)&=~_BV(bit))
#define HIGH true
#define LOW false
using millis_t = uint32_t;
using fast8_t = uint8_t;
using speed_t = uint16_t;
namespace RMath { using std::min; }
#include "RMathBounds.h"

static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool saved=interruptsEnabled;
    InterruptProtectedBlock(){protect();}
    void protect(){interruptsEnabled=false;}
    void unprotect(){interruptsEnabled=saved;}
    ~InterruptProtectedBlock(){unprotect();}
};
#include "SenseOffsetControl.h"
#include "XYMotion.h"
#include "PrintJob.h"
#include "PrintPause.h"
MotorWake motorWake;
static millis_t now=0;
static unsigned pulses=0,falls=0,visits=0,resets=0,scans=0,presentations=0,disables=0;
static bool high=false,dir=false;
static constexpr int32_t travel=int32_t(ZAXIS_STEPS_PER_MM*Z_MAX_LENGTH);
static constexpr unsigned retreat=unsigned(ZAXIS_STEPS_PER_MM*5);
static int32_t physical=100;
static uint8_t enabled=0,heaterPins=0;
static constexpr uint8_t fitted=(1u<<(NUM_EXTRUDER+3))-1;
static bool forced=false;
static void observeRise();
static void beforeFlash(const char*);
static void onWait();
static void ordinaryWait();
static void injectSettings();
static void hotFault();
static bool thermalDue=false,rxPending=false,meshRxDue=false;
static void edgeSignal();
static void checkOff();
static void fanBoundary();
static void publishBoundary();
namespace Gpio {
template<int N> struct Pin {
    static bool read(){
        if(N==Z_DIR_PIN)return dir;
        if(N==Z_MIN_PIN)return physical>0;
        assert(N==Z_MAX_PIN);return physical<travel;
    }
    static void write(bool value){
        if(N==Z_DIR_PIN){assert(!::high);dir=value;return;}
        if(N==Z_STEP_PIN){
            if(value){
                assert(!::high && !interruptsEnabled && (enabled&4) && motorWake.readyFor(4));
                assert(dir!=INVERT_Z_DIR);
                observeRise();::high=true;++physical;++pulses;edgeSignal();
            }else if(::high){::high=false;++falls;}
            return;
        }
        assert(!interruptsEnabled);
        if(N==X4_PIN){assert(!value);heaterPins&=~1;return;}
#if NUM_EXTRUDER>1
        if(N==X8_PIN){assert(!value);heaterPins&=~2;return;}
#endif
        if(N==X10_PIN){assert(!value);heaterPins&=~(1u<<NUM_EXTRUDER);return;}
        const unsigned bit=N==X_ENABLE_PIN?1:N==Y_ENABLE_PIN?2:N==Z_ENABLE_PIN?4:0;
        assert(bit && !(motorWake.awakeMask()&bit));
        assert(value!=(bit==1?X_ENABLE_ON:bit==2?Y_ENABLE_ON:Z_ENABLE_ON));
        enabled&=~bit;++disables;
    }
    static void high(){write(true);}
    static void low(){write(false);}
};
}
namespace ExtruderEnablePins {
void write(uint8_t i,bool on){
    assert(!on&&!interruptsEnabled&&!(motorWake.awakeMask()&(8u<<i)));
    enabled &= ~(8u<<i);
}
}

enum { UDRIE0=5, FE0=4, DOR0=3, UPE0=2, OCIE3A=1, OCIE3B=2, OCIE3C=3, OCIE1A=1 };
static uint8_t UCSR0A=0,UCSR0B=0,UDR0=0,TIMSK3=0,TIFR3=0,TIMSK1=2,EXTRUDER_TIMSK=0;
#define EXTRUDER_OCIE 1
#define SREG (interruptsEnabled ? 0x80 : 0)
#include "serial.inc"
static std::string tx;
static void drainTx(){
    while(UsbSerial::transmitFree()!=UsbSerial::transmitCapacity){
        assert(UCSR0B&_BV(UDRIE0));
        InterruptProtectedBlock lock;
        UsbSerial::transmitInterrupt();tx.push_back(char(UDR0));
    }
    UsbSerial::transmitInterrupt();
}
static unsigned rxFlagAt=0;
static void rxError(){
    assert(!high);
    rxFlagAt=pulses;
    InterruptProtectedBlock lock;
    UCSR0A=_BV(FE0);UDR0=0;UsbSerial::receiveInterrupt();UCSR0A=0;
    assert(UsbSerial::lossFlags()==_BV(FE0));
}
struct HeaterSample{bool consumed=false;bool consume(uint8_t){consumed=true;return true;}};
static uint8_t requestedDuty[NUM_TEMPERATURE_LOOPS],heaterSampleState[NUM_TEMPERATURE_LOOPS],heaterGrantProgress;
static uint16_t TCNT3=0;
static volatile long stepperWait;
constexpr unsigned SampleMatch=1,SampleFresh=2,SampleReserved=4,ReservationPrevious=8;
static bool watchdogActive=true;
static uint32_t heaterResetCookie;
constexpr uint32_t heaterLiveCookie=1;
constexpr int heaterLeaseDuration=1;
bool watchdogProgressLive(){return true;}
bool checkHeaterLeases(){assert(!interruptsEnabled);return true;}
bool leaseLive(uint8_t,uint16_t){return true;}
void writeLeaseDeadline(uint8_t,uint16_t){}
void failHeaterLease(){assert(false);}
namespace HAL {
void allowInterrupts(){
    assert(!high);interruptsEnabled=true;
    if(rxPending){rxPending=false;rxError();}
}
void forbidInterrupts(){interruptsEnabled=false;}
bool heaterLeaseFault(){return false;}
uint32_t timeInMilliseconds(){return now;}
uint32_t CPUDivU2(uint16_t v){assert(v&&interruptsEnabled);publishBoundary();return 16000000UL/v;}
uint16_t ComputeV(uint32_t,uint32_t){assert(false);return 0;}
uint16_t integerSqrt(int32_t x){return uint16_t(std::sqrt(double(x)));}
void delayMicroseconds(int){assert(false);}
void setBoardFan(bool){}
uint8_t partFanSpeed(){fanBoundary();return 0;}
void setPartFanSpeed(uint8_t){assert(false);}
void resetHardwareLocked(){assert(!interruptsEnabled);++resets;}
bool takeScanTick(){return false;}
bool takeCompensationTick(){return false;}
bool takeFeatureTick(){return false;}
bool serialByteAvailable(){return false;}
bool temperatureTickPending(){return thermalDue;}
bool takeTemperatureTick(){
    if(!thermalDue)return false;
    thermalDue=false;return true;
}
void discardMotionWaitLocked();
uint8_t outputDuty(uint8_t);
void revokeAllHeaters();
void setHeaterDuty(uint8_t,uint8_t,HeaterSample* = nullptr);
char readFlashByte(const char* x){beforeFlash(x);return *x;}
#include "hal-serial.inc"
}
namespace Com {
#include "labels.inc"
constexpr auto tError="Error:", tTargetExtr="TargetExtr", tTargetBedColon="TargetBed:", tColon=":", tFanspeed="Fanspeed:";
void printF(const char*);
void printFLN(const char*);
void printErrorFLN(const char*);
}
#include "com.inc"
namespace Com {
void printFLN(const char* s,int n){printF(s);printFLN(std::to_string(n).c_str());}
void printF(const char*,int){assert(false);}
void print(int){assert(false);}
void printFloat(float,int){assert(false);}
void printF(const char* s,float n,uint8_t digits){
    assert(!digits&&n==int(n));printF(s);printF(std::to_string(int(n)).c_str());
}
void printFLN(const char* s,float n,uint8_t digits){printF(s,n,digits);println();}
}
#include "ZMotion.h"
#include "ExtrusionOutput.h"
namespace Calibration {ScanSession scanSession;}
namespace Printer {
extern PrintJob printJob;
SenseOffsetControl senseOffsetControl{180};
struct {void cancel(){}void schedule(uint32_t){}} idleStatus;
}
#define private public
#include "Motion.h"
#include "StepExecutor.h"
#undef private
#include "SenseOffsetMinimum.h"
namespace Printer {FirstModelLayer senseOffsetMinimum;}
#include "queue.inc"
MoveQueue PrintLine::queue;
static uint8_t TCNT0=0,EXTRUDER_OCR=0,TIFR0=0;
constexpr uint8_t OCF0A=1;
static bool heaterLeaseFailed=false;
enum FirmwareState { NotBusy, Processing, Calibrating, WaitHeater };
namespace Commands {
void checkForPeriodicalActions(FirmwareState);
void emergencyStop();
void printCurrentPosition(){}
void printTemperatures(){}
void setFanSpeed(uint8_t);
void serviceStrainGauge(){
    if(meshRxDue){meshRxDue=false;rxError();}
}
bool serviceTemperatureTick();
}
namespace GCodeInput {
using ReplayPhase=ResendPolicy::Phase;
ResendPolicy recovery;
bool transportFailed();
void serviceTransportTx();
void serviceEmergencyInput(){}
void readFromSerial(){}
void keepAlive(FirmwareState s){if(s==Calibrating)onWait();else if(s==Processing)ordinaryWait();}
}
namespace Lighting {void serviceAlarm(uint32_t){}}
namespace Drv8711 {void setExtruderStandby(bool){}}
static unsigned dismissals=0;
static void reenterSettings();
struct UI {
    void dismissRecoveryDialog(){++dismissals;reenterSettings();}
    void refreshEmergencyPage(){}
    void serviceDisplay(){}
    void slowAction(){}
    bool needsFastKeyService(uint32_t){return false;}
} uid;
namespace EepromZones {bool machineSettingsReady();}
namespace HotendCoolers {bool forcedFull=false;void forceFull(){forcedFull=true;}void refresh(uint8_t){}}
struct TemperatureController {
    enum class TargetRequest:uint8_t{Ordinary,Pause,Adjusted,ForcedOff};
    uint8_t pwmIndex=0,sensorType=1,pidMax=255;
    float currentTemperatureC=20,targetTemperatureC=0,tempIState=0;
    bool pidHistoryValid=false;
    static BedTemperatureLimit bedLimit_;
    bool setTargetTemperature(float,TargetRequest=TargetRequest::Ordinary);
    bool setBedEmergencyCutoff(uint8_t);
    void clearTargetTemperatureState();
    void clearTargetTemperature();
    static bool autotuneActive(){return false;}
    void stopDecouple(){}
    bool displayReadingFresh()const{return false;}
    bool isSensorDefect()const{return false;}
    bool isSensorDecoupled()const{return false;}
    void updateTempControlVars(){}
    bool pidCalibrationValid()const{return true;}
    static bool isHeatingTarget(float t){return t>=MAX_ROOM_TEMPERATURE;}
    bool heatingRequested()const{return isHeatingTarget(targetTemperatureC);}
    float maximumTargetC()const{return pwmIndex==NUM_EXTRUDER?float(bedLimit_.commissioned()):250.0f;}
    float effectiveCutoffC()const{return 260;}
};
static TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
static auto& heatedBedController=controllers[NUM_EXTRUDER];
static uint8_t autotuneIndex=255;
static bool autotuneAbortRequested;
static int autotuneTargetC=0,autotuneMethod=0;
namespace CaseFan { void updateFromHotendTargets(){} }
struct Extruder {
    static Extruder* current;
    int stepperDirection=0;
    TemperatureController& tempControl=controllers[0];
    static void step(){assert(false);}
    static void unstep(){}
    static void manageTemperatures();
    static void disableAllExtruders();
    static void setHeatedBedTemperature(float);
    static bool setTemperatureForExtruder(float,uint8_t,
        TemperatureController::TargetRequest=TemperatureController::TargetRequest::Ordinary);
    static void setTemperatureForAllExtruders(float);
    static void timedStep(volatile int16_t&,int16_t){assert(false);}
    static void setDirection(bool){assert(false);}
} extruder;
Extruder* Extruder::current=&extruder;
bool isAnyScanRunning(){return false;}
void cleanupEPositions(){}
void discardScans(){assert(!PrintLine::directMoveActive());++scans;}
void recalculateZCompensation(){}
void loopFeatures();
void handleStartStandby(millis_t){}
void PrintPause::serviceMotion(){}
void PrintPause::serviceStandby(uint32_t){}
void handleScanWorkTasks(bool){}
void updateDigitCompensation(int16_t){}
namespace Printer {
PrintJob printJob;
PrintPause pause;
XYMotion xyMotion;
ZMotion zMotion{ZAXIS_STEPS_PER_MM};
DirectPosition extruderDirect;
ExtrusionOutput extrusionOutput;
PressureProtection pressureProtection;
struct {bool readDigits(millis_t,int16_t& p){p=-13000;return true;}void settleTerminalTransfer(){}} strainGauge;
struct {bool active(){return false;}} startLine;
struct {void clearConfirmedLayers(int32_t){}} layers;
struct {void clearAxis(uint8_t){}} wobbleCorrection;
struct {void setAxisSteps(uint8_t,int32_t){}} cartesianPlanner;
struct {void setMachineMM(uint8_t,float){}} moveTarget;
struct {int32_t effectiveSteps(){return 0;}int manualMicrometers(){assert(false);return 0;}} zOffset;
float axisMMPerSteps_[3]{};
struct {bool addBaseStep(bool){assert(false);return false;}void consumeExtraStep(bool){assert(false);}} extrusionCompensation;
struct {uint16_t intervalScale(){return 0;}} digitCompensation;
bool movementUnlocked_=false;
uint8_t flag0=0,flag1=0;
constexpr int steppersDisabledMask=1,legacySimulationRejectedMask=2,tempSensorDefectMask=4,allSwitchedOffMask=8;
enum class ForegroundFault:uint8_t{Transport,DiagnosticStorage,HeatWait};
void latchMotionFault();
void finishMotionFault();
void stopForTransportFault();
void stopForHeatWaitFault();
void stopForDiagnosticStorageFault();
void stopForForegroundFault(ForegroundFault);
void stopForThermalFault();
void stopTerminalMotionLocked();
void stopForSettingsFault();
void discardTerminalMotionLocked();
void latchOutputInhibit(bool);
void revokeHeaterOutputsLocked();
void clearHeaterTargets();
void switchEverythingOff();
void stopPrint();
void finishPrintStop();
void beginSenseOffsetSelection();
void offsetRelativeStepsCoordinates(int32_t,int32_t,int32_t,int32_t,DirectMoveMode);
bool toolHomingRequired(){return false;}
bool panelJogActive(){return false;}
void servicePanelJog(){}
void invalidatePanelJog(){}
bool needsCMPwait(){return false;}
bool isAxisHomed(uint8_t){return zMotion.isHomed();}
bool areAxisHomed(){return zMotion.isHomed();}
void setHomed(int,int,int z){if(z!=-1)zMotion.setHomed(z);}
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return ZAXIS_STEPS_PER_MM;}
float axisMaxFeedrate(uint8_t axis){assert(axis==Z_AXIS);return MAX_FEEDRATE_Z;}
void setXAxisSteps(int32_t,float){}
void setYAxisSteps(int32_t,float){}
void setZAxisSteps(int32_t,float){}
void setEPositionMM(float){}
bool isMinEndstopHit(uint8_t){return false;}
bool isXYMaxEndstopHitLocked(uint8_t){return false;}
bool getXDirectionIsPos(){return true;}
bool getYDirectionIsPos(){return true;}
void startXStep(int8_t){assert(false);}
void startYStep(int8_t){assert(false);}
void endXYZSteps(){assert(!interruptsEnabled);ZMotion::finishPulse();}
#include "gates.inc"
#include "shutdown.inc"
}
#include "power.inc"
#include "target.inc"
namespace ThermalEmergency {
#include "thermal.inc"
// Interpose on the final permission read at each whole-line boundary.
// The actual bounded UART wait, ring publication, status and cursor are unchanged.
struct StopProbe {
    struct JobRead {
        unsigned position=0;
        bool emergencyLocked(){
            static const char* names[]={"RequestStop:","// action:cancel","USB print stopped."};
            assert(position<3);
            beforeFlash(names[position++]);
            return Printer::printJob.emergencyLocked();
        }
    };
    static JobRead printJob;
};
StopProbe::JobRead StopProbe::printJob;
namespace ThermalEmergency {
#define Printer StopProbe
#include "stop-report.inc"
#undef Printer
}
void PrintPause::request(Destination){assert(false);}
#include "pause.inc"
bool StepExecutor::enableSteppers(PrintLine&){assert(false);return false;}
void StepExecutor::adjustDirections(PrintLine&){assert(false);}
void StepExecutor::updateAdvanceSteps(const PrintLine&,uint16_t){}
void StepExecutor::stepSlowedZCompensation(){assert(false);}
#include "motion.inc"
// Real Session, ReadyByteIO timeout, AvrDevice service, readBlockChecked and failSettings.
// Simulated device remains busy. No physical EEPROM read or write is performed.
using namespace EepromZones;
static unsigned attempts=0,elapsedBusy=0;
static bool busy=false,runtimeServicesReady=true;
struct AvrDevice {
    static bool& settingsBusy(){return busy;}
    bool foreground(){return interruptsEnabled;}
    bool ready(){if(attempts){++::now;++elapsedBusy;}++attempts;return false;}
    uint32_t now(){return ::now;}
    void service();
    void updateReady(uint16_t,uint8_t){assert(false);}
    uint8_t readReady(uint16_t){assert(false);return 0;}
} device;
#include "eeprom-service.inc"
void reportRecovery(){assert(false);}
#include "settings.inc"
#define PROGMEM
using PGM_P=const char*;
#define pgm_read_word(p) (*(p))
#define pgm_read_byte(p) (*(p))
bool bedCalibrationReady(){assert(false);return false;}
void progress(){assert(false);}
#include "report-settings.inc"
static void reenterSettings(){
    assert(settingsFaultLatched&&Printer::printJob.machineFaulted()&&!outputsAdmitted&&!loaded&&!busy);
    auto n=attempts;
    uint8_t data[MaxPayload];uint32_t alerts=0;
    assert(!readBlockChecked(Geometry,data,alerts));
    failSettings(Result::Busy);
    assert(attempts==n && dismissals==1);
}
static void injectSettings(){
    assert(interruptsEnabled&&!high&&!settingsFaultLatched&&loaded);
    const auto t=now;
    reportEeprom();
    assert(now-t==20 && attempts==21 && dismissals==1);
    drainTx();
    assert(tx.find("EEPROM result: "+std::to_string(int(Result::TransportFault))+"\r\n")!=std::string::npos);
    reenterSettings();
}
void PrintLine::prepareDirectMove(const int32_t*,bool,float,GuardedStop,bool){assert(false);}
void PrintJob::runCompletion(bool){assert(false);}
void PrintJob::presentObject(bool errors){assert(!errors&&presenting());++presentations;leaveCompletion();}
#include "job.inc"
static const char ui_text_emergency_stop[]="Emergency",ui_text_emergency_pause[]="Pause";
void showWarning(const char*){assert(false);}
void showError(const char*){checkOff();}
void showError(const char*,const char*){assert(false);}
static uint32_t lastDigitSampleAt;
#include "scheduler.inc"
static void timerVisit(){
    InterruptProtectedBlock lock;
    if(!(TIMSK1&_BV(OCIE1A)))return;
    static uint16_t OCR1A;
    (void)OCR1A;
struct TimerObservation{static void observeTopWrite(){}};
#define ZMotion TimerObservation
#include "timer-gates.inc"
#undef ZMotion
    if(PrintLine::directMoveActive()){
        uint32_t delay;
#include "direct-dispatch.inc"
        (void)delay;
    }else{
        // A non-retreat timer visit must have returned at a real guard above.
        assert(false);
    }
}
static void hotFault(){
    auto& t=controllers[0];
    ThermalEmergency::SensorObservation sample;
    sample.observe(true,500);t.currentTemperatureC=270;
    assert(ThermalEmergency::checkAbsoluteCutoff(0,t,true,sample));
    assert(Printer::printJob.thermalEmergency()&&ThermalEmergency::faultLedger().active());
    assert(HotendCoolers::forcedFull);
}
void Extruder::manageTemperatures(){
    hotFault();ThermalEmergency::serviceReport();
}
static void checkOff(){
    assert(!heaterPins&&!TIMSK3&&!heaterGrantProgress);
    for(auto duty:requestedDuty)assert(!duty);
}
// Input scheduling is deliberately outside firmware. RX sets a hardware flag only.
// An inline foreground callback during a blocking print is a FORCED interleaving.
static std::string frames(const std::string&);
static std::string mode;
static unsigned cut,atFault=0,afterFault=0;
static bool fired=false,freeze=false;
static std::string prefix;
static const std::string request="RequestStop:\r\n",cancel="// action:cancel\r\n";
static const std::string pairText=request+cancel;
static bool startsWith(const std::string& p){return mode.compare(0,p.size(),p)==0;}
static void edgeSignal(){
    if(mode=="retreat-edge" && pulses==cut){
        assert(high && !interruptsEnabled && !fired);
        // Only a pending UART event can occur here. Never run a foreground
        // settings read or a nested RX handler inside this closed pulse.
        fired=rxPending=true;atFault=pulses;
    }
}
static void observeRise(){
    assert(!Printer::printJob.emergencyLocked());
    assert(PrintLine::mechanicalRetreatActive()&&Printer::printJob.machineFaulted());
    if(settingsFaultLatched)++afterFault;
}
static void faultNow(){
    assert(!fired && !high && interruptsEnabled);
    fired=true;atFault=pulses;
    if(startsWith("settings-")){
        forced=true;injectSettings();
        if(mode=="settings-then-hot")thermalDue=true;
        assert(!Printer::movementUnlocked()&&!EEPROM::settingsReady());
        assert(Printer::heatingInhibited() && !Printer::printJob.emergencyLocked());
        assert(!ThermalEmergency::ledger.active());
    }else if(mode=="retreat-rx" || mode=="retreat-gap"){
        rxError();
        if(mode=="retreat-gap"){
            assert(!Printer::printJob.emergencyLocked());
            timerVisit(); // one eligible compare after sticky loss, before foreground takeover
            assert(pulses==cut+1&&!high);
        }
    }
    else if(mode=="retreat-tick")thermalDue=true;
    else if(mode=="retreat-motion"){forced=true;Printer::latchMotionFault();}
    else{forced=true;hotFault();}
}
static void publishBoundary(){
    // The real period calculation cannot call the EEPROM reporter. Exercise
    // both guards at the last unmasked seam before direct.task publication.
    if(mode=="settings-publish" && !fired){
        assert(Printer::printJob.machineFaulted() && !PrintLine::directMoveActive() && !pulses);
        faultNow();
    }
}
static void fanBoundary(){
    if(mode=="late-hot" || mode=="settings-late")faultNow();
}
static void beforeFlash(const char* x){
    // Retire via the real UDRE consumer. Artificially frozen TX is handled below.
    if(!freeze)drainTx();
    if(fired)return;
    if(!std::strcmp(x,"Emergency stop: motion locked") &&
       (mode=="settings-pre" || mode=="hot-pre")){faultNow();return;}
    const int boundary=!std::strcmp(x,"RequestStop:")?0:
        !std::strcmp(x,"// action:cancel")?1:!std::strcmp(x,"USB print stopped.")?2:-1;
    if(boundary<0)return;
    if(mode=="stall" && !boundary){
        // Finish a valid unrelated record. Leave exactly cut free bytes.
        fired=freeze=true;
        assert(frames(tx).empty());
        tx.clear(); // target reports have already drained, capture only cancellation
        prefix=std::string(UsbSerial::transmitCapacity-cut-2,'_')+"\r\n";
        assert(UsbSerial::tryWriteSpan(prefix.data(),prefix.size()));
        assert(UsbSerial::transmitFree()==cut);
    }else if(unsigned(boundary)==cut && (mode=="inline" || mode=="rx" || mode=="mech-inline" || mode=="mech-rx")){
        const std::string prior=pairText.substr(0,cut==0?0:cut==1?request.size():pairText.size());
        assert(tx.size()>=prior.size() && tx.compare(tx.size()-prior.size(),prior.size(),prior)==0);
        fired=true;
        if(mode=="rx" || mode=="mech-rx"){
            rxError();
            assert(!Printer::printJob.emergencyLocked()); // ISR has not taken over
        }else{
            forced=true;hotFault(); // not a temperature callback available inside Com
        }
    }
}
static unsigned stalled=0;
static void ordinaryWait(){
    assert(mode=="blocked-direct" && ++stalled==1);
    injectSettings();
    timerVisit();
    assert(!PrintLine::directMoveActive() && !pulses && Printer::printJob.settingsFault());
}
static void onWait(){
    assert(++visits<=retreat+8 && Printer::zMotion.scanInProgress());
    const bool schedule=mode=="settings-slot" || mode=="settings-then-hot" ||
        mode=="retreat-tick" || mode=="retreat-rx" || mode=="retreat-gap" || mode=="retreat-motion";
    if(schedule && !fired && pulses==cut){
        assert(PrintLine::mechanicalRetreatActive());
        if(!cut)assert(PrintLine::direct.task==DIRECT_PREPARED);
        if(mode=="settings-slot" && cut==9){
            // A reentrant attempt may neither consume nor close the active grant.
            const auto prior=PrintLine::direct.stepsRemaining;
            assert(!Calibration::moveZ(1,true));
            assert(Printer::printJob.retreatActive() && PrintLine::mechanicalRetreatActive());
            assert(PrintLine::direct.stepsRemaining==prior && pulses==cut);
        }
        faultNow();
        return; // scheduler will process pending service this visit
    }
    const auto p=pulses;
    timerVisit();
    assert(!high && pulses==falls && pulses-p<=1);
    if(rxPending){rxPending=false;rxError();}
    // Last completed slot is distinct from an in-flight pulse or a new Timer1 ISR.
    if(!fired && schedule && pulses==retreat && cut==retreat)faultNow();
}
static unsigned occurrences(const std::string& s,const std::string& text){
    unsigned n=0;
    for(size_t p=0;(p=s.find(text,p))!=std::string::npos;p+=text.size())++n;
    return n;
}
static std::string frames(const std::string& s){
    std::string out;
    for(size_t p=0;p<s.size();){
        const auto n=s.find("\r\n",p);assert(n!=std::string::npos);
        auto line=s.substr(p,n+2-p);p=n+2;
        if(line==request)out+='R';
        else if(line==cancel)out+='C';
        else if(line.find("RequestStop:")!=std::string::npos ||
                line.find("// action:cancel")!=std::string::npos)out+='!';
    }
    return out;
}
static void setup(bool ready=true,bool limit=false){
    loaded=outputsAdmitted=true;pending=0;
    assert(EEPROM::settingsReady() && !Printer::legacySimulationRejected());
    Printer::allowMovement();assert(Printer::movementUnlocked()&&!Printer::heatingInhibited());
    physical=limit?travel-1:100;
    auto& z=Printer::zMotion;
    z.configureTravel(ZAXIS_STEPS_PER_MM,Z_MAX_LENGTH);
    z.setHomed(true);z.setMotorReference(physical);z.setNominalSteps(physical);
    z.resetDirectPosition();z.clearScanAndCorrection();
    enabled=ready?fitted:fitted&~4;
    if((mode=="settings-slot" || mode=="settings-then-hot") && cut==9)
        enabled=5; // X/Z enabled, Y and all E drivers already off
    motorWake.afterAsserted(enabled,0);now=100;motorWake.service(now);
    assert(motorWake.readyMask()==enabled);
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
        auto& c=controllers[i];tempController[i]=&c;c.pwmIndex=i;
        assert(c.setTargetTemperature(i==NUM_EXTRUDER?60:180));
        HeaterSample s;
        HAL::setHeaterDuty(i,128,&s);
        assert(s.consumed && HAL::outputDuty(i)==128 && (TIMSK3&leaseMask(i)));
        heaterPins|=1u<<i; // active warm-state input, not a PWM waveform
    }
}
static void checkBlocked(){
    assert(!high&&pulses==falls&&interruptsEnabled);
    checkOff();
    assert(Printer::printJob.machineFaulted()&&Printer::heatingInhibited());
    assert(!EEPROM::settingsReady());
    Printer::allowMovement();assert(!Printer::movementUnlocked());
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
        HeaterSample s;
        assert(!controllers[i].setTargetTemperature(70));
        assert(controllers[i].targetTemperatureC==0);
        HAL::setHeaterDuty(i,127,&s);assert(!s.consumed);
    }
    checkOff();assert(!EEPROM::acknowledgeRecovery());
    Printer::stopForHeatWaitFault(); // stale wait cannot claim this state
    if(settingsFaultLatched){
        assert(TemperatureController::bedLimit_.commissioned()==0);
        reenterSettings();assert(attempts==21 && elapsedBusy==20 && dismissals==1);
    }
    const bool terminal=Printer::printJob.emergencyLocked();
    assert((ThermalEmergency::ledger.active())==Printer::printJob.thermalEmergency());
    Commands::emergencyStop(); // HAL endpoint counts admission only, no reboot
    assert(resets==unsigned(!terminal));
}
static void armZ(bool queued){
    auto& m=queued?PrintLine::queue.writeSlot():PrintLine::direct;
    m.flags=0;m.dir=0;m.setAxisSteps(Z_AXIS,50);
    m.primaryAxis=Z_AXIS;m.stepsRemaining=50;
    if(queued){
        PrintLine::queue.publish(true);
        assert(PrintLine::queue.activateFront()==&m);
        StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
        StepExecutor::queuedRate=100;
    }else m.task=DIRECT_PREPARED;
    assert(PrintLine::activeMove().usesAxis(Z_AXIS));
}
static void pressure(bool printing){
    if(printing)Printer::printJob.admitPrintMotion();
    armZ(printing);
    stepperWait=30000;
    auto& e=Printer::extrusionOutput;
    {
        InterruptProtectedBlock lock;
        e.setStepInterval(100);e.setLeadSteps(7);assert(EXTRUDER_TIMSK);
    }
    for(int i=0;i<3;i++){
        now+=101;
        loopFeatures();
        if(i<2)assert(!Printer::printJob.machineFaulted());
    }
    assert(Printer::printJob.machineFaulted()&&!PrintLine::hasLines()&&!PrintLine::directMoveActive());
    assert(Printer::extrusionOutput.blocked() && !Printer::zMotion.scanInProgress());
    assert(!stepperWait&&!EXTRUDER_TIMSK&&!e.pendingSteps());
}
static void service(unsigned n){
    for(unsigned i=0;i<n;++i){ThermalEmergency::serviceReport();drainTx();}
}
static void verifyTerminal(){
    auto& job=Printer::printJob;
    assert(job.emergencyLocked()&&job.commandsBlocked()&&job.hostCommandsBlocked());
    assert(scans==(mode=="independent"?2u:1u)); // one terminal cleanup plus any previous completed Stop
    assert(!PrintLine::hasLines()&&!PrintLine::directMoveActive());
    assert(Printer::extrusionOutput.blocked()&&!Printer::pause.isPaused());
    const auto old=enabled;
    timerVisit();assert(!(TIMSK1&_BV(OCIE1A)) && !high);
    service(256);
    const auto pairs=frames(tx);
    const auto sentCount=occurrences(tx,request);
    const auto cancelCount=occurrences(tx,cancel);
    if(job.thermalEmergency()){
        assert(tx.find("Error: FIRE WARNING\r\n")!=std::string::npos);
        const auto bytes=tx.size();
        ThermalEmergency::requestDiagnosticReplay();
        service(256);assert(tx.size()>bytes); // M115 target, without the parser
        const auto prior=scans;
        hotFault();
        Printer::stopForTransportFault();Printer::stopForDiagnosticStorageFault();
        service(256);assert(scans==prior&&job.thermalEmergency());
    }
    assert(pairs==frames(tx)&&enabled==old);
    assert(sentCount==occurrences(tx,request)&&cancelCount==occurrences(tx,cancel));
}
static void finishHealthy(){
    auto& job=Printer::printJob;
    if(mode=="healthy" || mode=="independent"){
        job.service(now+2000);assert(!scans);
    }
    job.service(now+2001);
    job.servicePendingOutput(now+3001);assert(!presentations);
    job.servicePendingOutput(now+3002);drainTx();
}
static void mechanical(){
    const auto held=enabled;
    bool printing=mode!="idle" && mode!="settings-after";
    if(mode=="no-wake"){
        // Forced unavailable motor at the mechanical entry itself.
        forced=true;doEmergencyStop();
    }else pressure(printing);
    drainTx();
    if(mode=="settings-after"){
        // Idle mechanical return has no PrintJob terminal. The M205 settings
        // filter admits a new request here, after the outer dispatch resumes.
        assert(!Printer::printJob.hostCommandsBlocked() && Printer::printJob.isIdle());
        assert(loaded && !enabled && !PrintLine::directMoveActive());
        fired=true;atFault=pulses;
        injectSettings();drainTx();
    }
    const bool settings=startsWith("settings-");
    if(settings)assert(fired&&settingsFaultLatched);
    auto& j=Printer::printJob;
    const bool terminal=j.emergencyLocked();
    if(mode=="mech-inline" || mode=="mech-rx" || startsWith("retreat-") ||
       mode=="settings-then-hot" || mode=="late-hot" || mode=="hot-pre")assert(fired&&terminal);
    if(mode=="mech-rx" || mode=="retreat-rx" || mode=="retreat-gap" || mode=="retreat-edge")assert(j.transportEmergency());
    else if(mode=="retreat-motion")assert(j.nonThermalEmergency()&&!j.motionEmergencyPending());
    else if(terminal)assert(j.thermalEmergency());
    const unsigned expected=mode=="limit"?1:
        mode=="no-wake" || mode=="hot-pre" || mode=="mech-inline" || mode=="mech-rx" ||
        mode=="settings-publish" || mode=="settings-pre"?0:
        mode=="retreat-gap"?cut+1:
        startsWith("retreat-") || mode=="settings-then-hot" || mode=="settings-slot"?cut:retreat;
    assert(pulses==expected&&pulses==falls&&!rxPending);
    if(mode=="retreat-gap")assert(rxFlagAt==cut&&pulses-rxFlagAt==1);
    if(mode=="retreat-rx" || mode=="retreat-edge")assert(rxFlagAt==cut&&pulses==rxFlagAt);
    assert(!afterFault);
    if(settings)assert(atFault==pulses);
    if(terminal || (settings && mode!="settings-after"))assert(enabled==held&&!disables);
    else assert(enabled==0&&disables==3);
    if((mode=="settings-slot" || mode=="settings-then-hot") && cut==9){
        // Forced stale shutdown frames. Test each last protected GPIO gate,
        // including the Z reference and unfinished scan coordinate.
        const auto z=Printer::zMotion.scanSteps();
        assert(z==9 && Printer::zMotion.isHomed());
        Printer::disableXStepper();Printer::disableYStepper();
        Printer::disableZStepper();Extruder::disableAllExtruders();
        assert(enabled==held && !disables);
        assert(Printer::zMotion.isHomed() && Printer::zMotion.scanSteps()==z);
    }
    assert(enabled==motorWake.awakeMask());
    if(terminal)verifyTerminal();
    else{
        assert(scans==unsigned(settings));
        finishHealthy();assert(!presentations);
        if(settings)assert(scans==1);
    }
    assert(frames(tx)==(mode=="idle" || mode=="settings-after" || mode=="no-wake"?"":"RC"));
    assert(occurrences(tx,"EEPROM settings fault\r\n")==unsigned(settings));
    assert(!j.retreatActive() && !j.retreatReady());
    assert(!j.beginMechanicalStop()&&!j.beginRetreat());
    const unsigned prior=pulses;
    assert(!Calibration::moveZ(1,true) && pulses==prior && !PrintLine::directMoveActive());
    checkBlocked();
}
static void host(){
    auto& j=Printer::printJob;
    const bool idle=mode=="idle-heat" || mode=="idle-hot";
    if(!idle)j.admitPrintMotion();
    if(mode=="braking")armZ(true);
    if(mode=="idle-heat")Printer::stopForHeatWaitFault();
    else if(mode=="idle-hot")hotFault();
    else Printer::stopPrint();
    if(mode=="healthy" || mode=="independent"){
        drainTx();assert(frames(tx)=="RC" && Printer::extrusionOutput.blocked());
        assert(tx.find(pairText+"USB print stopped.\r\n")!=std::string::npos);
        finishHealthy();assert(presentations==1&&j.isIdle()&&!Printer::extrusionOutput.blocked());
        if(mode=="healthy"){assert(!Printer::printJob.machineFaulted());return;}
        hotFault(); // new event after the first has completed
    }else if(mode=="braking"){
        drainTx();assert(j.stopBraking()&&frames(tx).empty());hotFault();Printer::finishPrintStop();
    }else if(mode=="stall"){
        const unsigned accepted=cut<request.size()?0:cut<pairText.size()?request.size():pairText.size();
        assert(fired&&UsbSerial::blockingTxFailed()&&UsbSerial::transmitFree()==cut-accepted);
        assert(!j.emergencyLocked());
        Commands::checkForPeriodicalActions(NotBusy);assert(j.transportEmergency());
        for(int i=0;i<4;i++)ThermalEmergency::serviceReport();
        drainTx();
        assert(tx==prefix+pairText.substr(0,accepted));
        tx.erase(0,prefix.size());
        freeze=false;
    }else if(mode=="rx"){
        assert(fired&&!j.emergencyLocked()&&UsbSerial::transportFailed());
        drainTx();assert(frames(tx)==(cut==0?"":cut==1?"R":"RC"));
        Commands::checkForPeriodicalActions(NotBusy);assert(j.transportEmergency());
    }else if(mode=="inline")assert(fired&&j.thermalEmergency());
    else if(mode=="post")hotFault();
    drainTx();
    verifyTerminal();
    if(mode=="stall"){
        assert(tx.find(pairText+"fatal: COMMUNICATION LOST\r\n")==0);
    }
    assert(frames(tx)==(mode=="independent"?"RCRC":"RC"));
    assert(enabled==fitted);
    checkBlocked();
}
static void settingsWithJob(){
    auto& j=Printer::printJob;
    if(mode=="settings-tick"){
        // The real restricted EEPROM pump consumes this tick before timeout.
        thermalDue=true;
        injectSettings();
        assert(!thermalDue && j.thermalEmergency() && scans==1);
        verifyTerminal();assert(frames(tx)=="RC");
    }else{
        j.admitPrintMotion();armZ(true);
        assert(j.isPrinting()&&!j.commandsBlocked());
        injectSettings();
        assert(Printer::printJob.machineFaulted() && !j.emergencyLocked() && j.isPrinting());
        assert(!PrintLine::hasLines() && !PrintLine::activeMove().usesAxis(Z_AXIS));
        // The real queued Z owner is gone. DMS must not readmit it.
        for(int i=0;i<3;i++){now+=101;loopFeatures();timerVisit();}
        drainTx();
        assert(!PrintLine::hasLines() && frames(tx).empty());
        assert(!pulses && !visits && enabled==fitted && !disables);
        rxError();Commands::checkForPeriodicalActions(NotBusy);
        assert(j.transportEmergency() && !PrintLine::hasLines());
        verifyTerminal();assert(frames(tx)=="RC");
    }
    assert(occurrences(tx,"EEPROM settings fault\r\n")==1);
    assert(enabled==fitted && !disables && !pulses);
    checkBlocked();
}
static void diagnostic(){
    // Caller injection only. No external storage backend is modelled here.
    forced=true;Printer::stopForDiagnosticStorageFault();
    assert(Printer::printJob.diagnosticStorageEmergency() && !settingsFaultLatched);
    verifyTerminal();assert(frames(tx)=="RC");
    assert(tx.find("fatal: DIAGNOSTIC STORAGE FAULT\r\n")!=std::string::npos);
    assert(tx.find("EEPROM settings fault")==std::string::npos && !attempts);
    checkBlocked();
}
static void settingsFirst(){
    const bool direct=mode=="blocked-direct";
    if(direct){forced=true;armZ(false);}
    if(direct){
        Printer::offsetRelativeStepsCoordinates(0,0,1,0,DirectMoveMode::Homing);
        assert(stalled==1&&!PrintLine::directMoveActive()&&Printer::printJob.settingsFault());
        assert(enabled==fitted && !pulses && !disables);
        drainTx();assert(frames(tx).empty() && scans==1);
        assert(occurrences(tx,"EEPROM settings fault\r\n")==1);
        checkBlocked();return;
    }
    auto& e=Printer::extrusionOutput;
    {
        InterruptProtectedBlock lock;
        e.setStepInterval(100);e.setLeadSteps(7);
        assert(e.pendingSteps()==7 && EXTRUDER_TIMSK);
    }
    injectSettings();drainTx();
    assert(!Printer::printJob.emergencyLocked()&&enabled==fitted);
    assert(!e.pendingSteps() && !EXTRUDER_TIMSK);
    {
        InterruptProtectedBlock lock;
        e.serviceTimerCompare();
        assert(!EXTRUDER_TIMSK && !e.pendingSteps());
        e.addSteps(1);assert(!EXTRUDER_TIMSK);
    }
    assert(Printer::extrusionOutput.blocked());
    doEmergencyStop(); // explicit second attempt, normal activeMove already masked
    assert(!PrintLine::activeMove().usesAxis(Z_AXIS));
    assert(!pulses&&!visits&&!disables&&frames(tx).empty());
    assert(occurrences(tx,"EEPROM settings fault\r\n")==1);
    EEPROM::meshTransferFault();reenterSettings();
    checkBlocked();
}
static void progressCase(){
    Printer::stopForHeatWaitFault();
    assert(Printer::printJob.heatWaitEmergency());
    for(unsigned i=0;i<cut;++i)service(1);
    assert(frames(tx)==(cut==0?"":cut==1?"R":"RC"));
    const auto free=mode=="near-full"?(cut?cancel:request).size()-1:0;
    const std::string full=std::string(UsbSerial::transmitCapacity-free-2,'x')+"\r\n";
    assert(UsbSerial::tryWriteSpan(full.data(),full.size()));
    const auto old=tx;
    service(1);assert(tx==old+full);
    hotFault();verifyTerminal();assert(frames(tx)=="RC");checkBlocked();
}
// Resume at the real final Direct publication after the foreground computed
// the profile. A stale frame must not re-publish it, even after disposal.
static void resumeDirect(){
    auto& direct=PrintLine::direct;
    const bool stoppable=false;
    const auto directMovePreparing=PrintLine::directMovePreparing;
    const auto abortDirectMoveForEmergency=PrintLine::abortDirectMoveForEmergency;
#include "direct-store.inc"
    assert(false);
}
static void repeatCandidate(PrintLine& m){
    m.flags=0;m.dir=0;m.setAxisSteps(X_AXIS,13);m.stepsRemaining=13;
    m.joinFlags=FLAG_JOIN_HOST;
    m.stepProfile.vEnd=m.stepProfile.vStart=m.stepProfile.vMax=300;
}
static void pendingCases(){
    forced=true;
    auto& q=PrintLine::queue;
    auto& j=Printer::printJob;
    j.admitPrintMotion();
    if(mode=="settings-motion"){
        injectSettings();assert(scans==1 && j.settingsFault());
        Printer::latchMotionFault();
        Printer::finishMotionFault();
        assert(j.emergencyLocked() && scans==1);
        verifyTerminal();assert(frames(tx)=="RC");return;
    }
    const bool preparing=cut>=4;
    if(preparing){
        armZ(false);
        PrintLine::direct.task=cut==4?DIRECT_PREPARING:DIRECT_PREPARING_STOPPED;
    }else if(cut==0){
        PrintLine::publishWarmup();
        assert(q.count()==MoveQueue::warmupLines && q.activateFront()->flags==FLAG_WARMUP);
    }else{
        // Make a real pair at the tail. Place it at the front for either half.
        for(int i=0;i<3;i++){repeatCandidate(q.writeSlot());assert(q.publish(true));}
        repeatCandidate(q.writeSlot());
        if(cut!=3){
            assert(q.storeRepeat());
            for(int i=0;i<2;++i){
                InterruptProtectedBlock lock;
                q.activateFront();q.retireFront();
            }
            if(cut==2)q.activateFront()->flags|=FLAG_REPEAT_DONE;
            repeatCandidate(q.writeSlot());assert(q.publish(true));
        }
        q.activateFront();assert(q.following());
    }
    auto* front=q.active();auto* reserved=q.following();
    const auto count=q.count(),write=q.writeIndex();
    const auto flags=front?front->flags:0;
    const auto successorFlags=reserved?reserved->flags:0;
    if(!preparing)repeatCandidate(q.writeSlot()); // suspended prepared store
    stepperWait=30000;
    {
        InterruptProtectedBlock irq;
        Printer::latchMotionFault();assert(!interruptsEnabled);
    }
    assert(j.motionEmergencyPending() && scans==0 && stepperWait==30000);
    checkOff();
    assert(!Printer::movementUnlocked() && Printer::extrusionOutput.blocked());
    if(preparing)resumeDirect();
    if(cut==3)assert(!q.storeRepeat() && q.slot(2).flags==0 && q.slot(2).stepProfile.vEnd==300);
    assert(!q.publish(true));PrintLine::publishWarmup();
    timerVisit();
    assert(!(TIMSK1&_BV(OCIE1A)) && !pulses && !scans);
    assert(q.count()==count && q.writeIndex()==write && q.active()==front && q.following()==reserved);
    if(front)assert(front->flags==flags);
    if(reserved)assert(reserved->flags==successorFlags);
    if(mode=="pending-hot")hotFault();
    else Commands::checkForPeriodicalActions(NotBusy);
    assert(!j.motionEmergencyPending() && !stepperWait && !q.count() && !q.active() && !q.following());
    assert(!PrintLine::directMoveActive() && !PrintLine::direct.stepsRemaining && scans==1);
    if(mode=="disposed-hot")hotFault();
    if(preparing)resumeDirect();
    assert(!q.publish(true) && q.writeIndex()==write);
    Printer::finishMotionFault();Commands::checkForPeriodicalActions(NotBusy);
    verifyTerminal();assert(frames(tx)=="RC" && !pulses && !disables && enabled==fitted);
    assert(j.thermalEmergency()==(mode!="pending"));
}
// Restricted service entry is forced. The UART loss, settings readiness,
// terminal owner, heater revoke, cleanup and reporting are actual source.
static void meshLoss(){
    forced=true;
    auto& j=Printer::printJob;
    j.admitPrintMotion();
    armZ(true);
    assert(EEPROM::serviceMeshIO() && EEPROM::serviceMeshIO(true));
    if(cut==2)hotFault();
    if(cut==3)Printer::latchMotionFault();
    if(cut==4)injectSettings();
    if(cut==5)thermalDue=true; // Wins in device.service() before the transport poll.
    if(cut==7)meshRxDue=true; // FE arrives during device.service().
    else rxError();
    if(cut==1){
        // A UART fault alone must not tear down the EEPROM transfer.
        assert(EEPROM::serviceMeshIO(true));
        assert(!j.machineFaulted() && PrintLine::hasLines() && heaterPins);
    }
    if(cut==6){
        outputsAdmitted=false;
        assert(EEPROM::serviceMeshIO() && !j.machineFaulted());
        outputsAdmitted=true;
    }
    assert(!EEPROM::serviceMeshIO() && !meshRxDue);
    if(cut==3){
        assert(j.motionEmergencyPending());
        Printer::finishMotionFault();
    }
    if(cut==4)assert(j.settingsFault());
    else if(cut==2 || cut==5)assert(j.thermalEmergency());
    else if(cut!=3)assert(j.transportEmergency());
    assert(!PrintLine::hasLines() && !heaterPins && enabled==fitted && scans==1);
    assert(!EEPROM::serviceMeshIO() && !EEPROM::serviceMeshIO(true));
    EEPROM::meshTransferFault();
    assert(settingsFaultLatched==(cut==4) && scans==1);
    if(cut!=4){
        verifyTerminal();
        assert(frames(tx)=="RC");
    }
    checkBlocked();
}

int main(int argc,char** argv){
    assert(argc==3);
    mode=argv[1];cut=unsigned(std::stoul(argv[2]));
    setup(mode!="no-wake",mode=="limit");
    if(mode=="mesh-loss")meshLoss();
    else if(startsWith("pending") || mode=="disposed-hot" || mode=="settings-motion")pendingCases();
    else if(mode=="progress" || mode=="near-full")progressCase();
    else if(mode=="settings-first" || mode=="blocked-direct")settingsFirst();
    else if(mode=="settings-active" || mode=="settings-tick")settingsWithJob();
    else if(mode=="diagnostic")diagnostic();
    else if(mode=="rx" || mode=="inline" || mode=="stall" || mode=="healthy" ||
            mode=="post" || mode=="braking" || mode=="independent" || startsWith("idle-"))host();
    else mechanical();
    assert(!high && falls==pulses && interruptsEnabled);
    assert(!thermalDue && !rxPending && !busy);
    const auto actual=frames(tx);
    const auto& job=Printer::printJob;
    const char* owner=job.thermalEmergency()?"thermal":job.transportEmergency()?"transport":
        job.diagnosticStorageEmergency()?"diagnostic":job.heatWaitEmergency()?"wait":job.emergencyLocked()?"motion":
        settingsFaultLatched?"settings":Printer::printJob.machineFaulted()?"mechanical":"clear";
    std::printf("%s %u %s channels=%d owner=%s TX=%s Z=%u/%u postSettings=%u enables=%02x visits=%u stalled=%u\n",
        mode.c_str(),cut,mode=="stall"?"FORCED_TX":forced?"FORCED":"PATH",NUM_TEMPERATURE_LOOPS,owner,
        actual.empty()?"-":actual.c_str(),pulses,falls,afterFault,enabled,visits,stalled);
}
