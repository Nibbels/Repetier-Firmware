// Actual-source boundary replay. The proposal is substituted only into extracted test sources.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include "config.inc"
#include "profiles.inc"
#include "BedTemperatureLimit.h"
#include "proposal.h"
#define PSTR(x) (x)
#define UI_STATUS_UPD(x) ((void)0)
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER + 1)
#define DEVICE_TYPE_RF2000 13
#define DEVICE_TYPE_RF2000v2 14
#define MOTHERBOARD DEVICE_TYPE_RF2000
#define X45_IS_CASE_FAN 1
static_assert(HotendProfiles::v1.maxTemperatureC==275 && HotendProfiles::v2.maxTemperatureC==275 && HotendProfiles::v3.maxTemperatureC==275, "stock cutoffs changed");
constexpr uint16_t sharedHotendMaximumC = NUM_EXTRUDER==1 ? HotendLimitProposal::targetMaximum(CUT0) : HotendLimitProposal::sharedMaximum(CUT0,CUT1);
static_assert(HotendLimitProposal::validProfile(CUT0,UI_SET_MIN_EXTRUDER_TEMP,MAX_DEFECT_TEMPERATURE), "fixture profile invalid");
static_assert(NUM_EXTRUDER==1 || HotendLimitProposal::validProfile(CUT1,UI_SET_MIN_EXTRUDER_TEMP,MAX_DEFECT_TEMPERATURE), "fixture profile invalid");
#if CANDIDATE
static_assert(PREHEAT_A_HOTEND_C<=sharedHotendMaximumC && PREHEAT_B_HOTEND_C<=sharedHotendMaximumC, "invalid factory preset");
#endif
static bool inhibit, fault, calibrated=true, fresh=true, rawKnown=true, motionOK=true;
static uint8_t autotuneIndex=255, autotuneMethod=0;
static bool autotuneAbortRequested;
static float autotuneTargetC;
static unsigned absoluteReports, stopReports, tuneAccepted, waits;
static float tuneCutoff, lastThreshold;
namespace RMath { using std::min; }
namespace Com { const char* tTargetExtr="", *tColon=""; template<class... T> void printFLN(T...){} template<class... T> void printF(T...){} template<class... T> void printErrorFLN(T...){} }
namespace HAL { uint8_t duty[NUM_TEMPERATURE_LOOPS]; uint32_t timeInMilliseconds(){return 7;} void setHeaterDuty(uint8_t i,uint8_t v){duty[i]=v;} }
namespace Printer {
    bool heatingInhibited(){return inhibit;}
    bool isAnyTempsensorDefect(){return fault;}
    void stopForThermalFault(){++stopReports;} // reporting/latch boundary, NOT an electrical safety model
    struct {void recordActivity(uint32_t){}} inactivity;
    struct {void cancel(){} void schedule(uint32_t){}} idleStatus;
}
namespace HotendCoolers {void refresh(uint8_t){}}
namespace CaseFan {void updateFromHotendTargets(){}}
namespace PidPower {bool usable(uint8_t n){return n!=0;}}
namespace ThermalEmergency {
    struct Evidence { enum {Threshold=1,Delta=2,Profile=4}; float threshold=0,deltaC=0,targetC=0; uint8_t profile=0; unsigned valid=0; };
    struct SensorObservation {bool rawKnown; void apply(Evidence&) const{}};
    enum class Cause {OverTemperature};
}
#include "valid-sample.inc"
struct TemperatureController {
    const uint8_t pwmIndex;
    const uint16_t heaterCutoffC;
    uint8_t sensorType=13,pidMax=255,paused=0;
    float currentTemperatureC=20,targetTemperatureC=0,tempIState=0;
    bool pidHistoryValid=false;
    static BedTemperatureLimit bedLimit_;
    enum : uint16_t {BedTargetMarginC=BedTemperatureLimit::MarginC};
#include "limits.inc"
    TemperatureController(uint8_t index,uint16_t cutoff):pwmIndex(index),heaterCutoffC(cutoff){}
    static constexpr float minimumHeatingTargetC=MAX_ROOM_TEMPERATURE;
    static constexpr bool isHeatingTarget(float t){return t>=minimumHeatingTargetC;}
    bool pidCalibrationValid(){return calibrated;}
    bool isSensorDefect(){return fault;}
    bool isSensorDecoupled(){return false;}
    void stopDecouple(){}
    void updateTempControlVars(){}
    bool sampleForControl(void*,ThermalEmergency::SensorObservation& o){o.rawKnown=rawKnown;return fresh&&validTemperatureSample(sensorType!=0,currentTemperatureC);}
    void clearTargetTemperature();
    void setTargetTemperature(float target);
    void autotunePIDPrepared(float,uint8_t,int,bool,int);
    enum class WaitMode {GCode};
    void waitForTargetTemperature(WaitMode){++waits;}
};
BedTemperatureLimit TemperatureController::bedLimit_(120);
struct Extruder { TemperatureController tempControl; uint8_t id; Extruder(uint8_t i,uint16_t cutoff):tempControl(i,cutoff),id(i){} static Extruder* current; static void setTemperatureForExtruder(float,uint8_t); static void setTemperatureForAllExtruders(float); static void setHeatedBedTemperature(float t); };
Extruder extruder[NUM_EXTRUDER]={{0,CUT0}
#if NUM_EXTRUDER>1
    ,{1,CUT1}
#endif
};
Extruder* Extruder::current=&extruder[0];
TemperatureController heatedBedController(NUM_EXTRUDER,BedTemperatureLimit::AbsoluteC);
TemperatureController* tempController[]={&extruder[0].tempControl,
#if NUM_EXTRUDER>1
    &extruder[1].tempControl,
#endif
    &heatedBedController};
namespace ThermalEmergency {
    Evidence capture(TemperatureController&,bool,uint32_t){return Evidence{};}
    bool confirm(uint8_t,Cause,const Evidence& e){++absoluteReports;lastThreshold=e.threshold;return true;}
#include "absolute.inc"
}
#include "target.inc"
#include "setter.inc"
void Extruder::setHeatedBedTemperature(float t){heatedBedController.setTargetTemperature(t);} // bed implementation not under test
#include "PreheatProfiles.h"
#include "preheat.inc"
#include "tune.inc"
    // Observe successful initial admission, do not execute the relay experiment.
    (void)maxCycles; (void)storeValues; (void)method;
    ++tuneAccepted;tuneCutoff=cutoff;
}
void guard(TemperatureController& c){for(auto* act:{&c}) {
#include "guard.inc"
}}
enum {UI_ACTION_HEATED_BED_TEMP=0,UI_ACTION_EXTRUDER0_TEMP=1,UI_ACTION_EXTRUDER1_TEMP=2};
void panelEdit(int action,int8_t increment){switch(action){
#include "ui.inc"
    default:assert(false);
}}
namespace Commands {enum class MotionWait{QueueAndZ};enum class PauseWait{Resume};bool waitForMotion(MotionWait,PauseWait){return motionOK;}}
void reportTempsensorAndHeaterErrors(){}
struct GCode {int32_t S;uint8_t T;bool s,t,p;bool hasS(){return s;}bool hasT(){return t;}bool hasP(){return p;}};
namespace GCodeCommands {
#include "gcode.inc"
#include "wait-gcode.inc"
}
int main(){
    unsigned rawCases=0,targetCases=0,menuCases=0,preheatCases=0,tuneCases=0,absoluteCases=0,bedCases=0;
    for(unsigned n=0;n<65536;++n){
        const int expected=std::max(0,int(n)-5);
        assert(HotendLimitProposal::targetMaximum(uint16_t(n))==expected);
        assert(HotendLimitProposal::validProfile(uint16_t(n),70,300)==(n>=75&&n<300));
        ++rawCases;
    }
    assert(HotendLimitProposal::targetMaximum(350)==345 && !HotendLimitProposal::validProfile(350,70,300));
    assert(sizeof(((PreheatProfiles::Temperatures*)nullptr)->hotend)==2);
    const int common = CANDIDATE ? std::min(CUT0,NUM_EXTRUDER==1?CUT0:CUT1)-5 : 270;
    using P=PreheatProfiles::Profile;using H=PreheatProfiles::Heater;
    for(int n=-1;n<65536;++n){
        assert(PreheatProfiles::validStoredTemperature(n,H::Hotend)==(n==0||(n>=70&&n<=common)));
        assert(PreheatProfiles::validStoredTemperature(n,H::Bed)==(n==0||(n>=33&&n<=140)));
        ++preheatCases;
    }
    for(auto profile:{P::A,P::B}){
        PreheatProfiles p;
        int factory=profile==P::A?180:210;
        assert(p.get(profile).hotend==factory);
        for(int v:{-1,0,69,70,common-1,common,common+1,275,350,32767}){
            bool ok=v==0||(v>=70&&v<=common);
            assert(p.readStored(profile,{60,int16_t(v)})==!ok);
            assert(p.get(profile).hotend==(ok?v:factory));
            ++preheatCases;
        }
        for(int v=0;v<=common;++v){
            if(v>0&&v<70)continue;
            for(int step=-128;step<=127;++step){
                assert(!p.readStored(profile,{60,int16_t(v)}));
                int next=v;
                if(step){next=v+step;if(next<70)next=step>0?70:0;next=std::min(next,common);}
                assert(p.adjust(profile,H::Hotend,int8_t(step))==(next!=v));
                assert(p.get(profile).hotend==next);
                ++preheatCases;
            }
        }
        p.restoreDefaults();assert(p.get(profile).hotend==factory);
    }
    for(uint8_t i=0;i<NUM_EXTRUDER;++i){
        auto& c=extruder[i].tempControl;const int cutoff=i?CUT1:CUT0;
        const int maxTarget=cutoff-(CANDIDATE?5:0);
        assert(c.maximumTargetC()==maxTarget && c.effectiveCutoffC()==cutoff);
        for(int s=-1;s<=400;++s){
            int expected=std::max(0,std::min(s,maxTarget));
            for(bool denied:{false,true}){
                inhibit=denied;GCode cmd{s,i,true,true,false};
                c.targetTemperatureC=0;HAL::duty[i]=17;GCodeCommands::setHotendTemperature(&cmd);
                assert(c.targetTemperatureC==(denied?0:expected));
                if(denied||expected<33)assert(!HAL::duty[i]);
                waits=0;c.targetTemperatureC=0;GCodeCommands::waitForHotend(&cmd);
                assert(c.targetTemperatureC==(denied?0:expected));
                assert(waits==unsigned(!(s>0&&(denied||!expected))));
                ++targetCases;
            }
            inhibit=false;c.targetTemperatureC=0;HAL::duty[i]=17;c.setTargetTemperature(s);
            assert(c.targetTemperatureC==(s>=0&&s<=maxTarget?s:0));
            if(s<33||s>maxTarget)assert(!HAL::duty[i]);
            c.targetTemperatureC=s;HAL::duty[i]=17;guard(c);
            assert(c.targetTemperatureC==(s>=0&&s<=maxTarget?s:0));
            if(s<0||s>maxTarget)assert(!HAL::duty[i]);
            ++targetCases;
        }
        for(float bad:{std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity(),-std::numeric_limits<float>::infinity()}){
            c.setTargetTemperature(bad);assert(!c.targetTemperatureC&&!HAL::duty[i]);
            c.targetTemperatureC=bad;guard(c);assert(!c.targetTemperatureC&&!HAL::duty[i]);++targetCases;
        }
        calibrated=false;c.setTargetTemperature(100);assert(!c.targetTemperatureC);calibrated=true;
        motionOK=false;c.targetTemperatureC=100;GCode off{0,i,true,true,false};GCodeCommands::setHotendTemperature(&off);assert(!c.targetTemperatureC);motionOK=true;
        int uiMax=CANDIDATE?maxTarget:std::min(270,cutoff);
        for(int v:{0,69,70,uiMax-1,uiMax,uiMax+1,cutoff})for(int step=-128;step<=127;++step){
            c.targetTemperatureC=v;panelEdit(UI_ACTION_EXTRUDER0_TEMP+i,int8_t(step));
            int want=v<70?(step>0?70:0):v+step;want=std::min(want,uiMax);if(want<70)want=0;
            assert(c.targetTemperatureC==want);++menuCases;
        }
        for(int eighths=0;eighths<=3200;++eighths){
            const float t=eighths*0.125f;
            c.currentTemperatureC=20;tuneAccepted=0;
            c.autotunePIDPrepared(t,i,10,true,0);
            const float end=std::min(float(cutoff),t+20.f);
            bool ok=t>33.375f&&t+0.375f<end&&20<=end&&(!CANDIDATE||t<=maxTarget);
            assert(tuneAccepted==unsigned(ok));if(ok)assert(tuneCutoff==end);++tuneCases;
        }
        for(float measured:{float(cutoff)-0.125f,float(cutoff),std::nextafter(float(cutoff),301.f),300.f,301.f})
        for(bool raw:{false,true})for(bool sample:{false,true})for(bool tuning:{false,true})for(int target:{0,maxTarget}){
            c.currentTemperatureC=measured;c.targetTemperatureC=target;autotuneIndex=tuning?i:255;
            absoluteReports=stopReports=0;autotuneAbortRequested=false;
            ThermalEmergency::SensorObservation obs{raw};bool valid=sample&&validTemperatureSample(true,measured);
            const bool hit=ThermalEmergency::checkAbsoluteCutoff(i,c,valid,obs);
            bool expected=raw&&sample&&measured<=300&&measured>cutoff;
            assert(hit==expected&&absoluteReports==unsigned(expected)&&stopReports==unsigned(expected));
            if(hit)assert(lastThreshold==cutoff&&autotuneAbortRequested);
            ++absoluteCases;
        }
        autotuneIndex=255;c.currentTemperatureC=20;fresh=rawKnown=true;
        // Observe an already too-warm initial sample through actual tune admission.
        c.currentTemperatureC=std::nextafter(float(cutoff),301.f);absoluteReports=tuneAccepted=0;
        c.autotunePIDPrepared(float(maxTarget),i,10,true,0);assert(absoluteReports==1&&tuneAccepted==0);++tuneCases;
    }
    // Applying a shared preference uses the existing all-tool setter. It may
    // diverge on the old mixed profile, but never on the proposed domain.
    Extruder::setTemperatureForAllExtruders(common);
    for(uint8_t i=0;i<NUM_EXTRUDER;++i)assert(extruder[i].tempControl.targetTemperatureC==std::min(common,(i?CUT1:CUT0)-(CANDIDATE?5:0)));
    for(uint8_t v:{0,40,90,120,150}){
        assert(TemperatureController::bedLimit_.publish(v));
        assert(heatedBedController.maximumTargetC()==(v?v-10:0));
        ++bedCases;
    }
    std::printf("PASS candidate=%d tools=%d cutoffs=%d/%d: reserve/profile=%u target=%u panel=%u stored/edit=%u autotune-admission=%u absolute=%u bed=%u; target max=%u shared=%d\n",CANDIDATE,NUM_EXTRUDER,CUT0,CUT1,rawCases,targetCases,menuCases,preheatCases,tuneCases,absoluteCases,bedCases,extruder[0].tempControl.maximumTargetC(),common);
}
