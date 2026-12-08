// Historical CU-051 boundary witness, not a simulator of the physical planner.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "PrintJob.h"
#include "MoveTarget.h"
#include "GCodeModes.h"
using std::isfinite;
using std::fabs;
namespace MotionNumericDomain {
#include "bits.inc"
#include "scale.inc"
}
#define PSTR(s) (s)
#define UI_STATUS_UPD(s) ((void)0)
constexpr float EXTRUDE_MAXLENGTH = 100.0f;
constexpr int SCRIPT_RETRACT_MM = 1;
enum Axis : uint8_t { X_AXIS, Y_AXIS, Z_AXIS, E_AXIS };
enum FirmwareState { Processing, Paused };
enum class QueueMoveResult { Rejected, NoMotion, Published };
enum class QueueMoveMode { Ordinary };
struct InterruptProtectedBlock { InterruptProtectedBlock(){} ~InterruptProtectedBlock(){} };
struct ExtrusionOutput { enum class Inhibit { PrintStop }; };
struct Request { Axis axis; float mm; float speed; QueueMoveResult result; };
static std::vector<Request> requests;
static std::vector<std::string> messages;
static QueueMoveResult results[4];
static bool queued, direct, cmp, eReady, scan, homed, locked, inhibited, calibrated, paused;
static int periodicVisits, cancelAt, cancelType, errors, motorOff, eZeros, dwellCalls, partFan, hotend, bed, serialReads, allows, drains;
static uint32_t clockMs;
static float flow;
static const char ui_text_output_object[]="output",ui_text_operation_denied[]="denied",ui_text_home_unknown[]="home";
static void showError(void*,void*) { ++errors; }
static bool isAnyScanRunning(){return scan;}
static void discardScans(){scan=false;}
static bool isMovingAllowed(const char*){return !locked&&!scan;}
namespace HAL { uint32_t timeInMilliseconds(){return clockMs;} }
namespace Com { void printFLN(const char* s){messages.emplace_back(s);} void printInfoFLN(const char* s){messages.emplace_back(s);} }
namespace Printer {
extern PrintJob printJob;
MoveTarget moveTarget;
GCodeModes gcodeModes;
float feedrate;
int feedrateMultiply;
bool blockAll;
struct { float extrusionFactor(){return 1.f;} } digitCompensation;
struct { void recordActivity(uint32_t){} } inactivity;
struct { void cancel(){} void schedule(uint32_t){} } idleStatus;
struct { bool isPaused(){return paused;} } pause;
struct { bool drain(){++drains;return eReady;} void cancelDrain(){} void allow(ExtrusionOutput::Inhibit){++allows;} } extrusionOutput;
bool heatingInhibited(){return inhibited||printJob.emergencyLocked();}
bool needsCMPwait(){return cmp;}
bool areAxisHomed(){return homed;}
void disableAllSteppersNow(){++motorOff;homed=false;}
void setEPositionMM(float e){assert(e==0);++eZeros;moveTarget.setMachineMM(E_AXIS,e);}
float flowMultiplier(){return flow;}
void admitPrintMotion(){printJob.admitPrintMotion();}
void finishPrintStop(){} // Braking/physical drain are not simulated here.
bool queueInternalAxisMove(uint8_t,float,float);
}
struct Extruder {
    static bool allHeatersCalibrated(){return calibrated;}
    static void setHeatedBedTemperature(int t){bed=t;}
    static void setTemperatureForAllExtruders(int t){hotend=t;}
};
struct PrintLine {
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
    static bool waitForXFreeLines(int n){assert(n==1);return true;}
    static QueueMoveResult prepareQueueMove(MoveTarget& draft,QueueMoveMode,bool,float speed,bool xyz,int,bool host){
        assert(!host);
        // Test the owner's outcome handling, not the planner. Identify the
        // current request using the distinct fixture feedrates (Y80, Z9).
        Axis axis=!xyz?E_AXIS:speed>20.f?Y_AXIS:Z_AXIS;
        const auto result=results[axis];
        requests.push_back({axis,draft.machineMM(axis),speed,result});
        if(result!=QueueMoveResult::Rejected)Printer::moveTarget=draft;
        if(result==QueueMoveResult::Published)queued=true;
        return result;
    }
};
namespace Commands {
enum class MotionWait { AllOutputs, QueueAndZ };
enum class PauseWait { Cancel, Resume };
bool waitForMotion(MotionWait,PauseWait);
void printCurrentPosition(){}
void setFanSpeed(uint8_t speed){partFan=speed;}
void checkForPeriodicalActions(FirmwareState){
    ++periodicVisits;++clockMs;
    assert(periodicVisits<1000);
    queued=direct=cmp=false;eReady=true;
    if(periodicVisits==cancelAt){
        if(cancelType==0)assert(Printer::printJob.beginStop());
        if(cancelType==1)assert(Printer::printJob.beginThermalEmergency());
        if(cancelType==2)assert(Printer::printJob.beginTransportEmergency());
        if(cancelType==3)assert(Printer::printJob.beginMotionEmergency());
    }
}
}
namespace GCodeCommands {
void dwellMilliseconds(uint32_t ms){assert(ms==100);++dwellCalls;} // Old dwell timing has its own replay.
#include "positioning.inc"
}
struct GCodeInput {
    static bool flashScriptActive();
    static bool executeOutputProgram();
    static bool runOutputProgram();
    static void readFromSerial(){++serialReads;}
};
static bool flashScriptRunning;
#include "extrusion.inc"
#include "modal.inc"
#include "queue.inc"
#include "wait.inc"
#include "program.inc"
#include "rf.inc"
#include "job.inc"
static void reset(){
    Printer::printJob=PrintJob{};Printer::moveTarget=MoveTarget{};Printer::gcodeModes=GCodeModes{};
    Printer::moveTarget.setMachineMM(Z_AXIS,10);Printer::moveTarget.setMachineMM(Y_AXIS,10);
    Printer::moveTarget.setMachineMM(E_AXIS,42,0.125f);
    Printer::feedrate=5;Printer::feedrateMultiply=100;Printer::blockAll=false;
    queued=direct=cmp=scan=locked=inhibited=paused=false;
    eReady=homed=calibrated=true;flow=1;clockMs=0;
    periodicVisits=cancelAt=cancelType=errors=motorOff=eZeros=dwellCalls=serialReads=allows=drains=0;
    hotend=210;bed=60;partFan=150;requests.clear();messages.clear();flashScriptRunning=false;
    for(auto& r:results)r=QueueMoveResult::Published;
}
int main(){
    reset();Printer::printJob.admitPrintMotion();queued=true;direct=cmp=true;eReady=false;
    outputObject(true);
    assert(errors==1&&queued&&direct&&cmp&&!eReady&&periodicVisits==0&&drains==0);
    assert(requests.empty()&&motorOff==0&&hotend==210&&bed==60&&partFan==150);
    std::puts("WITNESS: M3079 with a queued tail refuses before the actual wait; targets/fan stay on");
    reset();direct=cmp=true;eReady=false;outputObject(true);
    assert(periodicVisits==9&&drains>=2&&requests.size()==3&&motorOff==1&&partFan==0);
    assert(hotend==210&&bed==60&&eZeros==2&&!homed);
    std::puts("WITNESS: accepted idle output drains nonqueue tail but leaves heater targets unchanged");
    unsigned outcomes=0;
    for(int e=0;e<3;++e)for(int z=0;z<3;++z)for(int y=0;y<3;++y){
        reset();results[E_AXIS]=QueueMoveResult(e);results[Z_AXIS]=QueueMoveResult(z);results[Y_AXIS]=QueueMoveResult(y);
        outputObject(true);
        assert(requests.size()==3&&requests[0].axis==E_AXIS&&requests[1].axis==Z_AXIS&&requests[2].axis==Y_AXIS);
        assert(motorOff==1&&!homed&&!GCodeInput::flashScriptActive()&&errors==0);
        ++outcomes;
    }
    std::printf("WITNESS: all %u combinations of injected Rejected/NoMotion/Published (E/Z/Y) proceed to motor-off\n",outcomes);
    reset();results[Z_AXIS]=QueueMoveResult::Rejected;assert(!Printer::queueInternalAxisMove(Z_AXIS,200,540));
    assert(Printer::moveTarget.machineMM(Z_AXIS)==10);
    reset();results[Z_AXIS]=QueueMoveResult::NoMotion;Printer::moveTarget.setMachineMM(Z_AXIS,200);
    assert(!Printer::queueInternalAxisMove(Z_AXIS,200,540));assert(Printer::moveTarget.machineMM(Z_AXIS)==200);
    std::puts("WITNESS: actual internal queue wrapper returns false for both Rejected and NoMotion");
    reset();Printer::gcodeModes.setRelativeXYZ(true);Printer::moveTarget.setWorkOffsetMM(Y_AXIS,15);
    Printer::moveTarget.setWorkOffsetMM(Z_AXIS,-5);Printer::feedrateMultiply=50;outputObject(true);
    assert(requests.size()==3&&requests[0].speed==5&&requests[1].mm==205&&requests[2].mm==230);
    assert(std::fabs(requests[1].speed-4.5f)<0.001f&&std::fabs(requests[2].speed-40.f)<0.001f);
    assert(!Printer::gcodeModes.relativeXYZ()&&Printer::moveTarget.machineMM(E_AXIS)==0&&eZeros==2);
    std::puts("WITNESS: real modal/scale code applies G92 offsets and speed override, resets E and G90");
    reset();calibrated=false;outputObject(true);assert(requests.size()==2&&requests[0].axis==Z_AXIS&&motorOff==1);
    reset();homed=false;outputObject(true);assert(errors==1&&requests.empty()&&motorOff==0&&hotend==210&&bed==60);
    reset();paused=true;outputObject(true);assert(errors==1&&requests.empty()&&motorOff==0);
    reset();scan=true;outputObject(true);assert(errors==1&&requests.empty()&&motorOff==0);
    std::puts("CONTROL: denied E is skipped, unhomed/paused/scan entry does not move");
    unsigned boundaries=0;
    for(int type=0;type<4;++type)for(int n=1;n<=8;++n){
        reset();Printer::printJob.admitPrintMotion();cancelAt=n;cancelType=type;
        outputObject(true);
        assert(Printer::printJob.commandsBlocked()&&periodicVisits==n&&motorOff==0&&!GCodeInput::flashScriptActive());
        ++boundaries;
    }
    std::printf("CONTROL: %u ordinary-stop/thermal/transport/motion cancellation injections at eight script boundaries prevent motor-off\n",boundaries);
    reset();Printer::printJob.admitPrintMotion();assert(Printer::printJob.beginStop());
    const uint32_t start=0xffffff00U;assert(Printer::printJob.finishStop(start));
    Printer::printJob.service(start+2000U);assert(hotend==210&&bed==60&&serialReads==1);
    Printer::printJob.service(start+2001U);assert(hotend==0&&bed==0&&serialReads==2&&requests.empty());
    Printer::printJob.servicePendingOutput(start+3001U);assert(requests.empty()&&allows==0);
    Printer::printJob.servicePendingOutput(start+3002U);assert(requests.size()==3&&allows==1&&motorOff==1);
    Printer::printJob.servicePendingOutput(start+4000U);assert(requests.size()==3&&allows==1&&motorOff==1);
    outputObject(false);assert(requests.size()==3&&motorOff==1); // already unhomed, no second park
    std::puts("WITNESS/CONTROL: real Stop phase waits >2000 ms for target-off, >1000 ms for output; wrap and duplicate output control");
    reset();Printer::printJob.admitPrintMotion();assert(Printer::printJob.beginStop());assert(Printer::printJob.finishStop(0));
    Printer::printJob.service(2001);assert(Printer::printJob.beginThermalEmergency());
    Printer::printJob.servicePendingOutput(3002);assert(requests.empty()&&allows==0&&motorOff==0);
    std::puts("CONTROL: terminal latch prevents pending Stop output");
}
