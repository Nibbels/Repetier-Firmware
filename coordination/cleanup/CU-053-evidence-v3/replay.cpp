// Independent contract oracle for the archived CU-053 v3 proposal.
// Real AVR/EEPROM/receiver/UI/thermal owners still need integrated CI.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <climits>
#include "MachineInactivity.proposed.h"
using millis_t = uint32_t;
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define MOTHERBOARD DEVICE_TYPE_RF2000
#define X45_IS_CASE_FAN 1
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
static uint32_t clockMs;
static bool queued, direct, jobBusy, paused, inhibited, tuning, disabled, deferred, terminal, blocked, scanning, priming, script, waitOK;
static bool homed, partFan, accessory, cooling, fullOffLatch, injectFault, injectActivity, injectPause, injectScan, injectTerminal;
static unsigned offCalls, motorCalls, fanCalls, coolerCalls, waits, errors, writes;
struct TemperatureController {
    float targetTemperatureC;
    uint8_t duty;
    static bool autotuneActive(){return tuning;}
};
static TemperatureController heaters[NUM_TEMPERATURE_LOOPS];
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
namespace Printer {
MachineInactivity inactivity;
bool blockAll=false;
struct {bool isPaused(){return paused;}bool blocksCalibration(){return paused;}} pause;
struct {bool active(){return priming;}} startLine;
struct {bool isBusy(){return jobBusy;} bool commandsBlocked(){return blocked||terminal;} bool emergencyLocked(){return terminal;} void finishPrintMotion(){}} printJob;
struct Idle {enum class Transition {Deferred,None,Ready}; Transition poll(uint32_t){return deferred?Transition::Deferred:Transition::None;}} idleStatus;
bool heatingInhibited(){return inhibited;}
void setAllSwitchedOff(bool b){fullOffLatch=b;}
bool areAllSteppersDisabled(){return disabled;}
void disableAllSteppersNow(){assert(!paused&&!terminal&&!scanning);++motorCalls;disabled=true;homed=false;}
}
using IdleStatus=Printer::Idle;
namespace HAL {uint32_t timeInMilliseconds(){return clockMs;}uint8_t outputDuty(uint8_t h){return heaters[h].duty;}}
struct Extruder {
    static void turnOff(unsigned i){
        ++offCalls;heaters[i]={0,0};
        if(injectFault){inhibited=terminal=true;for(auto& h:heaters)h={0,0};}
        if(injectActivity){injectActivity=false;clockMs+=3;Printer::inactivity.recordActivity(clockMs);heaters[i]={180,17};}
    }
    static void setTemperatureForExtruder(float t,uint8_t tool){assert(t==0&&tool<NUM_EXTRUDER);turnOff(tool);}
    static void setHeatedBedTemperature(float t){assert(t==0);turnOff(NUM_EXTRUDER);}
};
namespace PrintLine {bool hasLines(){return queued;}bool directMoveActive(){return direct;}}
namespace CaseFan {void service(){++coolerCalls;}}
namespace GCodeInput {bool flashScriptActive(){return script;}}
namespace Commands {
enum class MotionWait { AllOutputs }; enum class PauseWait { Resume };
bool waitForMotion(MotionWait m, PauseWait p){assert(m==MotionWait::AllOutputs&&p==PauseWait::Resume);++waits;if(injectPause)paused=true;if(injectScan)scanning=true;if(injectTerminal)terminal=true;return waitOK;}
void setFanSpeed(uint8_t v){assert(v==0);++fanCalls;partFan=false;}
}
bool isAnyScanRunning(){return scanning;} bool scanOwnsCoordinates(){return scanning;}
void showIdle(){}
// Wire masks and hasOnlyMFields expression match the pinned GCode.h/Fields.h;
// fixture exposes raw decoded flags, does not simulate the serial decoder.
namespace GCodeFields {enum:uint16_t{NField=1u<<0,MField=1u<<1,GField=1u<<2,XField=1u<<3,YField=1u<<4,ZField=1u<<5,EField=1u<<6,binaryMarker=1u<<7,FField=1u<<8,TField=1u<<9,SField=1u<<10,PField=1u<<11,version2=1u<<12,textField=1u<<15};constexpr uint16_t mMetadataFields=NField|MField|binaryMarker|version2;}
struct GCode {
    uint16_t params,params2;uint16_t M=84;int32_t S;
    GCode(uint16_t f,uint16_t ext,int32_t s):params(f|GCodeFields::MField),params2(ext),S(s){}
    bool hasOnlyMFields(uint16_t allowed) const {return !(params & ~(GCodeFields::mMetadataFields | allowed)) && !params2;}
    bool hasS(){return ((params & GCodeFields::SField) != 0);}
};
void showInvalidSyntax(uint16_t m){assert(m==84);++errors;}
static bool storageOK, storageTerminal;
static uint8_t durable[2];
static bool persistTimeoutByte(bool motor,uint8_t q){++writes;if(!storageOK)return false;durable[motor?0:1]=q;if(storageTerminal)terminal=true;return true;}
#include "standby.proposed.inc"
#include "m84.proposed.inc"
#include "storage.proposed.inc"
static void reset(){
    Printer::inactivity=MachineInactivity();Printer::blockAll=false;
    queued=direct=jobBusy=paused=inhibited=tuning=disabled=deferred=terminal=blocked=scanning=priming=script=false;
    injectFault=injectActivity=injectPause=injectScan=injectTerminal=storageTerminal=false;
    homed=partFan=accessory=cooling=waitOK=storageOK=true;fullOffLatch=false;
    offCalls=motorCalls=fanCalls=coolerCalls=waits=errors=writes=0;clockMs=0;
    durable[0]=durable[1]=6;
    for(auto& h:heaters)h={0,0};
}
static bool valid(unsigned q){return q<=72;}
int main(){
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)tempController[i]=&heaters[i];
    reset(); auto& m=Printer::inactivity;
    assert(m.motorPreference()==6&&m.heatPreference()==6&&m.effectiveMotorSeconds()==1800);
    unsigned payloads=0,transitions=0,wide=0,secondsCases=0,m84Flags=0,expiry=0,transactions=0,actors=0;
    for(unsigned a=0;a<256;++a)for(unsigned b=0;b<256;++b){
        assert(m.restorePreferences(6,7)); assert(m.setStepperTimeoutSeconds(299));
        assert(m.restorePreferences(a,b)==(valid(a)&&valid(b)));
        assert(m.motorPreference()==(valid(a)&&valid(b)?a:6));
        assert(m.heatPreference()==(valid(a)&&valid(b)?b:7));
        assert(m.effectiveMotorSeconds()==(valid(a)&&valid(b)?a*300:299));++payloads;
    }
    for(uint32_t x:{256u,328u,65536u,65542u,UINT32_MAX}){
        assert(m.restorePreferences(6,7));assert(m.setStepperTimeoutSeconds(299));
        assert(!m.setMotorPreference(x)&&!m.setHeatPreference(x)&&!m.restorePreferences(x,0)&&!m.restorePreferences(0,x));
        assert(m.motorPreference()==6&&m.heatPreference()==7&&m.effectiveMotorSeconds()==299);++wide;
    }
    for(unsigned q=0;q<=72;++q)for(int delta=-128;delta<=127;++delta){
        int expected=int(q);for(int d=delta;d>0;--d)if(expected<72)++expected;for(int d=delta;d<0;++d)if(expected>0)--expected;
        assert(MachineInactivity::nextQuanta(uint8_t(q),int8_t(delta))==expected);++transitions;
    }
    reset();
    for(int32_t s=0;s<=21600;++s){
        GCode c(GCodeFields::SField,0,s);configureStepperShutdown(&c);
        assert(m.effectiveMotorSeconds()==s&&m.motorPreference()==6&&m.heatPreference()==6);
        assert(!motorCalls&&!waits&&!writes&&!errors);++secondsCases;
        for(uint32_t origin:{0u,1u,UINT32_MAX-1000u}){
            m.recordActivity(origin);const uint32_t dur=uint32_t(s)*1000;
            for(uint32_t elapsed:{0u,dur?dur-1:0,dur,dur+1,UINT32_MAX}){
                assert(m.stepperTimeoutExpired(origin+elapsed)==(s!=0&&elapsed>dur));++expiry;
            }
        }
    }
    for(int32_t s:{INT32_MIN,-1,21601,65536,2147484,4294967,INT32_MAX}){
        const auto old=m.effectiveMotorSeconds();const auto e=errors;
        GCode c(GCodeFields::SField,0,s);configureStepperShutdown(&c);
        assert(errors==e+1&&m.effectiveMotorSeconds()==old&&!motorCalls&&!waits&&!writes);++secondsCases;
    }
    for(unsigned bit=0;bit<16;++bit)for(unsigned ext:{0u,1u,0x8000u})for(bool withS:{false,true}){
        const uint16_t field=uint16_t(1u<<bit);
        reset(); GCode c(field|(withS?GCodeFields::SField:0),uint16_t(ext),299);configureStepperShutdown(&c);
        const bool acceptable=ext==0&&(field&(GCodeFields::mMetadataFields|GCodeFields::SField));
        const bool timed=withS||field==GCodeFields::SField;
        assert(errors==unsigned(!acceptable));assert(waits==unsigned(acceptable&&!timed));
        assert(motorCalls==unsigned(acceptable&&!timed));assert(m.effectiveMotorSeconds()==(acceptable&&timed?299:1800));
        assert(!writes&&!offCalls&&m.motorPreference()==6&&m.heatPreference()==6);++m84Flags;
    }
    for(unsigned guard=0;guard<8;++guard){
        reset(); GCode c(0,0,0);waitOK=guard!=1;paused=guard==2;scanning=guard==3;terminal=guard==4;
        injectPause=guard==5;injectScan=guard==6;injectTerminal=guard==7;configureStepperShutdown(&c);
        assert(motorCalls==unsigned(guard==0)&&!offCalls&&!writes&&m.motorPreference()==6);++m84Flags;
    }
    for(unsigned q=0;q<=72;++q)for(uint32_t origin:{0u,1u,0x7fffffffu,UINT32_MAX-1000u,UINT32_MAX}){
        assert(m.setHeatPreference(q));m.recordActivity(origin);const uint32_t dur=q*300000u;
        for(uint32_t elapsed:{0u,dur?dur-1:0,dur,dur+1,UINT32_MAX}){assert(m.heatTimeoutExpired(origin+elapsed)==(q!=0&&elapsed>dur));++expiry;}
    }
    for(unsigned q=0;q<=72;++q)for(int32_t overrideSeconds:{0,1,299,300,359,3600,21600}){
        reset();assert(m.setStepperTimeoutSeconds(overrideSeconds));
        auto before=captureTimeouts();assert(before.motor==6&&before.heat==6);
        assert(storeIdleTimeout(false,q));assert(m.effectiveMotorSeconds()==overrideSeconds&&m.motorPreference()==6&&m.heatPreference()==q);
        assert(captureTimeouts().motor==6&&captureTimeouts().heat==q&&durable[0]==6&&durable[1]==q);
        assert(writes==unsigned(q!=6));
        assert(storeIdleTimeout(true,6));assert(m.effectiveMotorSeconds()==overrideSeconds);
        const auto n=writes; assert(storeIdleTimeout(true,q));assert(writes==n+unsigned(q!=6));
        assert(m.effectiveMotorSeconds()==(q==6?overrideSeconds:int(q)*300));
        assert(m.setStepperTimeoutSeconds(overrideSeconds));auto saved=captureTimeouts();
        assert(restoreTimeouts(saved));assert(m.effectiveMotorSeconds()==int(q)*300);
        assert(m.motorPreference()==q&&m.heatPreference()==q);++transactions;
    }
    for(bool motor:{false,true})for(unsigned fault=0;fault<3;++fault){
        reset();assert(m.setStepperTimeoutSeconds(299));storageOK=fault!=1;storageTerminal=fault==2;
        assert(storeIdleTimeout(motor,7)==(fault==0));
        assert(m.motorPreference()==(fault==0&&motor?7:6));assert(m.heatPreference()==(fault==0&&!motor?7:6));
        assert(m.effectiveMotorSeconds()==(fault==0&&motor?2100:299));assert(writes==1);++transactions;
    }
    for(uint32_t origin:{0u,UINT32_MAX-400000u})for(uint8_t motor:{uint8_t(0),uint8_t(1),uint8_t(6),uint8_t(72)})
    for(uint8_t heat:{uint8_t(0),uint8_t(1),uint8_t(6),uint8_t(72)})for(unsigned activity=0;activity<12;++activity)
    for(unsigned mask=0;mask<(1u<<NUM_TEMPERATURE_LOOPS);++mask){
        reset();assert(m.restorePreferences(motor,heat));m.recordActivity(origin);
        queued=activity==1;direct=activity==2;jobBusy=activity==3;paused=activity==4;scanning=activity==5;tuning=activity==6;
        priming=activity==7;script=activity==8;blocked=activity==9;deferred=activity==10;terminal=activity==11;
        for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)if(mask&(1u<<i))heaters[i]={180,17};
        const unsigned initial=__builtin_popcount(mask);unsigned wantHeat=0,wantMotor=0;
        for(uint32_t elapsed:{0u,300000u,300001u,1800000u,1800001u,21600000u,21600001u}){
            clockMs=origin+elapsed;
            if(!activity){if(heat&&elapsed>uint32_t(heat)*300000u)wantHeat=initial;if(motor&&elapsed>uint32_t(motor)*300000u)wantMotor=1;}
            handleStartStandby(clockMs);handleStartStandby(clockMs);
            assert(offCalls==wantHeat&&motorCalls==wantMotor&&fanCalls==wantMotor);
            assert(homed==!wantMotor&&partFan==!wantMotor&&accessory&&cooling);
        }
        ++actors;
    }
    reset();assert(m.restorePreferences(1,1));m.recordActivity(0);clockMs=300001;for(auto& h:heaters)h={180,17};injectActivity=true;
    handleStartStandby(clockMs);assert(offCalls==1&&!motorCalls&&homed&&partFan);assert(heaters[0].targetTemperatureC==180);
    handleStartStandby(clockMs);assert(offCalls==1&&!motorCalls);clockMs+=300001;handleStartStandby(clockMs);assert(motorCalls==1);
    reset();assert(m.restorePreferences(1,1));clockMs=300001;for(auto& h:heaters)h={180,17};injectFault=true;
    handleStartStandby(clockMs);assert(offCalls==1&&terminal&&!motorCalls&&homed);
    reset();assert(m.restorePreferences(0,1));clockMs=300001;heaters[0]={0,17};handleStartStandby(clockMs);assert(offCalls==1&&!motorCalls&&heaters[0].duty==0);
    reset();assert(m.restorePreferences(1,1));clockMs=4000000;m.recordActivity(clockMs);heaters[0]={180,17};handleStartStandby(clockMs);assert(!offCalls&&!motorCalls);
    printf("CU053 v3 (%u tools): %u payload pairs, %u wide rejects, %u menu transitions, %u M84 seconds, %u M84 flag/guard cases, %u expiry checks, %u persistence scenarios, %u actor scenarios + reentry PASS; host owner sizeof=%zu\n",unsigned(NUM_EXTRUDER),payloads,wide,transitions,secondsCases,m84Flags,expiry,transactions,actors,sizeof(MachineInactivity));
}
