// Finite actual-source C1 regression. Hardware/drain/thermal stubs are explicit.
// Extract and run through the sibling task0032-tool-motion.py driver.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <limits>
#include <sstream>
#include <string>
#include <vector>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"
#include "PhysicalEClock.h"
#include "clamps.inc"
#undef str
#undef xstr
using namespace EepromZones;
#define PSTR(x) x
std::vector<std::string> messages;
#define UI_STATUS(x) do { messages.emplace_back(x); } while (0)
#define UI_STATUS_UPD(x) UI_STATUS(x)
void injectTerminal();
extern bool lastOk;
bool injectThermalApply=false;
struct Device {
    std::array<uint8_t,4096> bytes;
    unsigned programs=0;
    bool allowForeground=true,dropNextWrite=false,terminalAtClean=false,resultPending=false;
    int terminalOnRead=-1;
    unsigned injectedProgram=0,injectedRead=0;
    Device(){bytes.fill(0xff);}
    bool foreground() const {return allowForeground;}
    bool ready() const {return true;}
    uint32_t now() const {return 0;}
    uint8_t readReady(uint16_t p) {
        assert(!resultPending || !lastOk);
        if(terminalOnRead==p) {terminalOnRead=-1;injectedRead=p;injectTerminal();}
        return bytes[p];
    }
    void updateReady(uint16_t p,uint8_t v) {
        assert(!resultPending || !lastOk);
        ++programs;
        if(dropNextWrite) {dropNextWrite=false;return;}
        bytes[p]=v;
        if(terminalAtClean && p==Header::StateInverse && v==uint8_t(~Header::Clean)) {
            terminalAtClean=false;injectedProgram=programs;injectTerminal();
        }
    }
    void service(){assert(false);}
} device;
bool busy=false,loaded=false,lastOk=false,settingsFaultLatched=false;
volatile bool outputsAdmitted=false;
bool publicationExpectedOwned=false;
Session<Device> session(){return Session<Device>(device,busy,configuredProfile());}
Field at(Field field,uint8_t delta){return shifted(field,delta);}

namespace Com {
    void printErrorFLN(const char* x){messages.emplace_back(x);}
    void printFLN(const char* x){messages.emplace_back(x);}
    void printF(const char* x){messages.emplace_back(x);}
    template<class T> void printFLN(const char* x,T v){std::ostringstream s;s<<x<<v;messages.push_back(s.str());}
    template<class T> void printF(const char* x,T v){printFLN(x,v);}
}
namespace HAL {float maxExtruderTimerFrequency(){return PhysicalEClock::timerHz;}}
namespace RMath {
    template<class T> T max(T a,T b){return std::max(a,b);}
    template<class T> T min(T a,T b){return std::min(a,b);}
}
bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool old=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=old;}
};
struct TemperatureController {
    float targetTemperatureC=0;
    uint8_t cutoff=120;
    void setTargetTemperature(float x){targetTemperatureC=x;}
    bool setBedEmergencyCutoff(uint8_t x){cutoff=x;return true;}
    void updateTempControlVars(){if(injectThermalApply){injectThermalApply=false;injectTerminal();}}
};
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
TemperatureController heaters[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
TemperatureController& heatedBedController=heaters[NUM_EXTRUDER];

struct Extruder {
    uint8_t id=0;
    float offsetMM[2]={},stepsPerMM=2,maxAcceleration=10000,maxFeedrate=1,maxEJerk=1,advanceL=0;
    TemperatureController tempControl;
    static Extruder* current;
    static void applyCurrentSettings();
    static bool selectExtruderById(uint8_t,bool=false);
#include "motion-jerk-getter.inc"
private:
    static float motionJerk_;
};
Extruder extruder[NUM_EXTRUDER];
Extruder* Extruder::current=extruder;
#include "motion-jerk-storage.inc"

struct Printer {
    static float axisStepsPerMM_[4],axisMMPerSteps_[4],maxFeedrate_[4];
    static float maxTravelAccelerationMMPerSquareSecond_[4],maxAccelerationMMPerSquareSecond_[4];
    static uint32_t maxTravelAccelerationStepsPerSquareSecond_[4],maxPrintAccelerationStepsPerSquareSecond_[4];
    static bool blockAll,locked,motionFault,menuPaused;
    struct Job {
        bool active=false,terminal=false;
        bool isBusy()const{return active;}
        bool isIdle()const{return !active;}
        bool commandsBlocked()const{return terminal;}
        bool emergencyLocked()const{return terminal;}
    };
    struct Manual {unsigned short steps=0;void setSteps(unsigned,unsigned short v){steps=v;}};
    struct Pause {long park=0;void setParkSteps(unsigned,long v){park=v;}};
    struct Output {
        enum class Inhibit:uint8_t {MotorsDisabled};
        uint32_t interval=0;
        bool enabled=false,inhibited=false;
        unsigned intervalPublications=0,advancePublications=0,directionResets=0;
        void setStepInterval(uint32_t v){assert(!publicationExpectedOwned || busy);interval=v;++intervalPublications;}
        void setAdvanceEnabled(bool v){assert(!publicationExpectedOwned || busy);enabled=v;++advancePublications;}
        void resetDirection(){++directionResets;}
        void inhibit(Inhibit){inhibited=true;}
    };
    static Job printJob;
    static Manual manualMotion;
    static Pause pause;
    static Output extrusionOutput;
    static void lockMovement(){locked=true;}
    static void latchMotionFault(){motionFault=true;injectTerminal();}
    static float stepsPerMm(unsigned a){return axisStepsPerMM_[a];}
    static float axisMaxFeedrate(unsigned a){return maxFeedrate_[a];}
    static void setAxisMaxFeedrate(unsigned a,float v){maxFeedrate_[a]=v;}
    static bool isMenuMode(unsigned){return menuPaused;}
    static bool isAxisHomed(unsigned){return false;}
    static void offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e){assert(!x&&!y&&!z&&!e);}
    static void applyAdvanceSettings();
#include "apply-tool.inc"
};
using ExtrusionOutput=Printer::Output;
float Printer::axisStepsPerMM_[4]={},Printer::axisMMPerSteps_[4]={},Printer::maxFeedrate_[4]={};
float Printer::maxTravelAccelerationMMPerSquareSecond_[4]={},Printer::maxAccelerationMMPerSquareSecond_[4]={};
uint32_t Printer::maxTravelAccelerationStepsPerSquareSecond_[4]={},Printer::maxPrintAccelerationStepsPerSquareSecond_[4]={};
bool Printer::blockAll=false,Printer::locked=false,Printer::motionFault=false,Printer::menuPaused=false;
Printer::Job Printer::printJob;
Printer::Manual Printer::manualMotion;
Printer::Pause Printer::pause;
Printer::Output Printer::extrusionOutput;
void injectTerminal(){
    Printer::printJob.terminal=true;Printer::locked=true;outputsAdmitted=false;
    Printer::extrusionOutput.inhibited=true;
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]->targetTemperatureC=0;
}
struct PrintLine {
    static bool queued,direct;
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
};
bool PrintLine::queued=false,PrintLine::direct=false;
bool scanActive=false;
bool isAnyScanRunning(){return scanActive;}
unsigned exclusionDepth=0,waitCalls=0;
bool waitAccepted=true;
std::function<void()> duringWait;
struct UIDisplay {
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&){++exclusionDepth;}
        ~ScopedActionExclusion(){--exclusionDepth;}
    };
    void changeExtruderSetting(int,int8_t);
    void setStatusP(const char* s){messages.emplace_back(s);}
    void refreshPage(){}
} uid;
struct Commands {
    enum class MotionWait:uint8_t {AllOutputs};
    enum class PauseWait:uint8_t {Resume,Cancel};
    static bool waitForMotion(MotionWait,PauseWait){assert(exclusionDepth);++waitCalls;if(duringWait)duringWait();return waitAccepted;}
};
struct {uint8_t mask=0xff;bool readyFor(uint8_t channels){return (mask&channels)==channels;}} motorWake;

#include "persist-owner.inc"
#include "store-tool.inc"
#include "apply-current.inc"
#include "apply-advance.inc"
#include "select-tool.inc"
#include "ui-tool.inc"

using Setting=EEPROM::ToolMotionSetting;
constexpr Setting fields[]={Setting::Steps,Setting::Advance,Setting::Acceleration,Setting::Feedrate,Setting::Jerk};
constexpr Field schema[]={Field::F_E0_STEPS_PER_MM,Field::F_E0_ADVANCE_L,Field::F_E0_MAX_ACCELERATION,Field::F_E0_MAX_FEEDRATE,Field::F_E0_MAX_START_FEEDRATE};
constexpr int actions[2][5]={
    {UI_ACTION_EXTR_STEPS_E0,UI_ACTION_ADVANCE_L_E0,UI_ACTION_EXTR_ACCELERATION_E0,UI_ACTION_EXTR_MAX_FEEDRATE_E0,UI_ACTION_EXTR_START_FEEDRATE_E0},
    {UI_ACTION_EXTR_STEPS_E1,UI_ACTION_ADVANCE_L_E1,UI_ACTION_EXTR_ACCELERATION_E1,UI_ACTION_EXTR_MAX_FEEDRATE_E1,UI_ACTION_EXTR_START_FEEDRATE_E1}};

bool storeTool(uint8_t tool,Setting setting,float proposed){
    device.resultPending=true;
    const bool result=EEPROM::storeToolMotion(tool,setting,proposed);
    device.resultPending=false;
    return result;
}
void editTool(int action,int8_t increment){
    device.resultPending=true;
    uid.changeExtruderSetting(action,increment);
    device.resultPending=false;
}
void assertEffectiveJerk(){
    // Independent real-number form; tolerate the production binary32 intermediates.
    const auto& tool=*Extruder::current;
    const double minimum=1.41*std::sqrt(2.0*tool.maxAcceleration/tool.stepsPerMM);
    const double expected=std::max(double(tool.maxEJerk),minimum);
    assert(std::fabs(double(Extruder::motionJerk())-expected)<=4*std::numeric_limits<float>::epsilon()*expected);
}

float live(uint8_t t,unsigned field){
    const auto& tool=extruder[t];
    switch(fields[field]){
    case Setting::Steps:return tool.stepsPerMM;
    case Setting::Advance:return tool.advanceL;
    case Setting::Acceleration:return tool.maxAcceleration;
    case Setting::Feedrate:return tool.maxFeedrate;
    case Setting::Jerk:return tool.maxEJerk;
    }
    assert(false);return 0;
}
float stored(uint8_t tool,unsigned field){
    auto s=session();uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
    assert(s.read(Extruder0Motion+tool,data,length(Extruder0Motion+tool),alerts)==Result::Ok);
    BlockDecoder d(Extruder0Motion+tool,data,length(Extruder0Motion+tool));
    return d.f32(shifted(schema[field],tool*SlotSize));
}
void seed(float feed=1,float jerk=1,float step=2,float accel=10000){
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&heaters[h];
    FactoryDefaults defaults(1.0f,5,true,false);auto s=session();Inspection state;
    assert(s.restore(defaults,state)==Result::Ok);
    for(uint8_t t=0;t<NUM_EXTRUDER;++t){
        const auto f=[&](Field field){return shifted(field,t*SlotSize);};
        const Patch values[]={Patch::real(f(schema[0]),step),Patch::real(f(schema[1]),0),Patch::real(f(schema[2]),accel),Patch::real(f(schema[3]),feed),Patch::real(f(schema[4]),jerk)};
        assert(s.patch(values,5)==Result::Ok);
        auto& e=extruder[t];e.id=t;e.stepsPerMM=step;e.maxAcceleration=accel;e.maxFeedrate=feed;e.maxEJerk=jerk;e.advanceL=10;
    }
    loaded=lastOk=outputsAdmitted=true;
    Extruder::applyCurrentSettings();Printer::applyAdvanceSettings();
    assert(!Printer::motionFault && !settingsFaultLatched && !Printer::printJob.terminal);
    assertEffectiveJerk();
}
void assertHealthy(){assert(!busy && !settingsFaultLatched && !Printer::printJob.terminal && !Printer::blockAll && outputsAdmitted);}
void assertTerminal(){assert(!busy && !lastOk && !outputsAdmitted && Printer::locked && (settingsFaultLatched || Printer::printJob.terminal));}
void assertOnlyField(uint8_t tool,unsigned field,float expected,const std::array<std::array<float,5>,NUM_EXTRUDER>& previous){
    for(unsigned t=0;t<NUM_EXTRUDER;++t)for(unsigned f=0;f<5;++f)
        assert(live(t,f)==((t==tool && f==field)?expected:previous[t][f]));
}
std::array<std::array<float,5>,NUM_EXTRUDER> snapshot(){
    std::array<std::array<float,5>,NUM_EXTRUDER> out{};
    for(unsigned t=0;t<NUM_EXTRUDER;++t)for(unsigned f=0;f<5;++f)out[t][f]=live(t,f);
    return out;
}

int main(int argc,char** argv){
    assert(argc==4);
    const std::string name=argv[1];const unsigned tool=unsigned(std::atoi(argv[2])),field=unsigned(std::atoi(argv[3]));
    assert(tool<2 && field<5);
    if((name=="store-field" || name=="ui-field" || name=="ui-fault-field") && tool>=NUM_EXTRUDER){
        printf("{\"name\":\"%s\",\"tool\":%u,\"field\":%u,\"skipped\":true}\n",name.c_str(),tool,field);return 0;
    }
    if(name=="uninitialized-cache"){
        assert(Extruder::motionJerk()==0 && !MotionNumericDomain::positive(Extruder::motionJerk()));
        printf("{\"name\":\"uninitialized-cache\",\"unadmitted\":true}\n");return 0;
    }
    if(name=="ui-high-feed")seed(90,80);
    else if(name=="ui-subunit-down" || name=="ui-subunit-up")seed(.75f,.1f);
    else if(name=="unrepresentable-period")seed(.0001f,1e-9f);
    else seed(name=="ui-field" || name=="ui-fault-field"?4:1);
    const unsigned before=device.programs;
    const auto prior=snapshot();
    const float priorJerk=Extruder::motionJerk();
    const uint32_t priorInterval=Printer::extrusionOutput.interval;
    const unsigned priorIntervalPubl=Printer::extrusionOutput.intervalPublications;
    const unsigned priorAdvancePubl=Printer::extrusionOutput.advancePublications;
    bool result=true;

    if(name=="store-field" || name=="ui-field"){
        Printer::maxAccelerationMMPerSquareSecond_[E_AXIS]=1234;
        Printer::maxTravelAccelerationMMPerSquareSecond_[E_AXIS]=2345;
        Printer::maxPrintAccelerationStepsPerSquareSecond_[E_AXIS]=2468;
        Printer::maxTravelAccelerationStepsPerSquareSecond_[E_AXIS]=4690;
        const float directValues[]={3,0,9800,2,.5f};
        const float uiValues[]={3,0,9800,5,2};
        const float expected=name=="store-field"?directValues[field]:uiValues[field];
        publicationExpectedOwned=true;
        if(name=="store-field")result=storeTool(tool,fields[field],expected);
        else editTool(actions[tool][field],field==1 || field==2?-1:1);
        publicationExpectedOwned=false;
        assert(result && lastOk);assertHealthy();assertOnlyField(tool,field,expected,prior);
        assert(stored(tool,field)==expected && stored(tool,1)==0);
        if(field==1){assert(device.programs==before);assert(extruder[tool].advanceL==0);}
        else{assert(device.programs>before);assert(extruder[tool].advanceL==10);}
        const bool apply=tool==0 && field!=1;
        assert(Printer::extrusionOutput.intervalPublications==priorIntervalPubl+unsigned(apply));
        assert(Printer::extrusionOutput.advancePublications==priorAdvancePubl+unsigned(tool==0 && field==1));
        if(!apply)assert(Extruder::motionJerk()==priorJerk && Printer::extrusionOutput.interval==priorInterval);
        assertEffectiveJerk();
        assert(Printer::extrusionOutput.enabled==(tool!=0 || field!=1));
        assert(Printer::maxAccelerationMMPerSquareSecond_[E_AXIS]==(apply?extruder[0].maxAcceleration:1234));
        assert(Printer::maxTravelAccelerationMMPerSquareSecond_[E_AXIS]==(apply?extruder[0].maxAcceleration:2345));
        assert(Printer::maxPrintAccelerationStepsPerSquareSecond_[E_AXIS]==(apply?uint32_t(extruder[0].maxAcceleration*extruder[0].stepsPerMM):2468));
        assert(Printer::maxTravelAccelerationStepsPerSquareSecond_[E_AXIS]==(apply?uint32_t(extruder[0].maxAcceleration*extruder[0].stepsPerMM):4690));
        if(name=="ui-field")assert(waitCalls==1 && exclusionDepth==0);
    }else if(name=="ui-fault-field"){
        device.bytes[address(shifted(schema[3],tool*SlotSize))]^=1;
        publicationExpectedOwned=true;
        editTool(actions[tool][field],field==1 || field==2?-1:1);
        publicationExpectedOwned=false;
        assertTerminal();assert(snapshot()==prior && device.programs==before && waitCalls==1 && exclusionDepth==0);
    }else if(name=="ui-c1-feed" || name=="ui-high-feed"){
        editTool(actions[0][3],1);
        assertHealthy();assert(lastOk && extruder[0].maxFeedrate==(name=="ui-high-feed"?91:2));
        assert(stored(0,3)==extruder[0].maxFeedrate && extruder[0].maxEJerk==prior[0][4]);
        assert(Extruder::motionJerk()==141);
    }else if(name=="ui-subunit-down" || name=="ui-subunit-up"){
        editTool(actions[0][4],name=="ui-subunit-down"?-1:1);
        assertHealthy();
        if(name=="ui-subunit-down")assert(snapshot()==prior && device.programs==before);
        else assert(lastOk && extruder[0].maxEJerk==.75f && stored(0,4)==.75f);
    }else if(name=="repeat-apply"){
        const auto count=messages.size();
        Extruder::applyCurrentSettings();Extruder::applyCurrentSettings();
        assert(messages.size()==count && snapshot()==prior && Extruder::motionJerk()==priorJerk);
    }else if(name=="cache-transition"){
        assert(storeTool(0,Setting::Acceleration,200));
        assertHealthy();assert(extruder[0].maxEJerk==1 && stored(0,4)==1 && Extruder::motionJerk()<priorJerk);
        assertEffectiveJerk();
        const auto count=messages.size();const auto next=Extruder::motionJerk();
        Extruder::applyCurrentSettings();assert(messages.size()==count && Extruder::motionJerk()==next);
        assert(storeTool(0,Setting::Acceleration,10000));assert(Extruder::motionJerk()==priorJerk);
        assertEffectiveJerk();
    }else if(name=="reject-invalid"){
        const float invalid[]={0,10,0,.5f,2};
        for(unsigned f=0;f<5;++f){assert(!storeTool(0,fields[f],invalid[f]));assert(!lastOk);assertHealthy();assert(snapshot()==prior && device.programs==before);}
    }else if(name=="corrupt-stored" || name=="transport-fault" || name=="write-fault" || name=="terminal-before-publish" || name=="preflight-terminal"){
        if(name=="corrupt-stored")device.bytes[address(schema[3])]^=1;
        if(name=="transport-fault")device.allowForeground=false;
        if(name=="write-fault")device.dropNextWrite=true;
        if(name=="terminal-before-publish")device.terminalAtClean=true;
        if(name=="preflight-terminal")device.terminalOnRead=address(schema[3]);
        result=storeTool(0,Setting::Feedrate,2);
        assert(!result);assertTerminal();assert(snapshot()==prior);
        if(name=="corrupt-stored" || name=="transport-fault" || name=="preflight-terminal")assert(device.programs==before);
        if(name=="terminal-before-publish")assert(device.injectedProgram>before && stored(0,3)==2 && extruder[0].maxFeedrate==1);
        if(name=="preflight-terminal")assert(device.injectedRead==address(schema[3]));
    }else if(name=="thermal-during-apply" || name=="unrepresentable-period"){
        if(name=="thermal-during-apply")injectThermalApply=true;
        const float proposed=name=="thermal-during-apply"?2:1e-8f;
        result=storeTool(0,Setting::Feedrate,proposed);
        assert(!result);assertTerminal();assert(stored(0,3)==proposed && extruder[0].maxFeedrate==proposed);
        if(name=="unrepresentable-period")assert(Printer::motionFault && !Printer::extrusionOutput.interval && Printer::axisMaxFeedrate(E_AXIS)==0 && Extruder::motionJerk()==0);
    }else if(name=="ui-wait-rejected"){
        waitAccepted=false;editTool(actions[0][3],1);
        assert(waitCalls==1 && exclusionDepth==0 && snapshot()==prior && device.programs==before);assertHealthy();
    }else if(name=="ui-steps-busy" || name=="ui-feed-busy-warm"){
        Printer::printJob.active=true;tempController[0]->targetTemperatureC=180;
        editTool(actions[0][name=="ui-steps-busy"?0:3],1);
        if(name=="ui-steps-busy")assert(snapshot()==prior && device.programs==before);
        else assert(lastOk && extruder[0].maxFeedrate==2 && stored(0,3)==2);
        assertHealthy();assert(tempController[0]->targetTemperatureC==180);
    }else if(name=="preexisting-terminal"){
        injectTerminal();result=storeTool(0,Setting::Feedrate,2);
        assert(!result && !lastOk && snapshot()==prior && device.programs==before && !outputsAdmitted);
    }else if(name=="invalid-cache"){
        // An invalid configured value must not reuse a formerly valid active cache.
        extruder[0].maxEJerk=std::numeric_limits<float>::quiet_NaN();
        Extruder::applyCurrentSettings();
        assert(!MotionNumericDomain::positive(Extruder::motionJerk()));
    }else if(name=="tool-switch" || name=="tool-switch-wait-rejected"){
#if NUM_EXTRUDER > 1
        assert(storeTool(1,Setting::Acceleration,200));
        assert(Extruder::motionJerk()==priorJerk);
        const auto oldCurrent=Extruder::current;
        duringWait=[&]{assert(Extruder::current==oldCurrent && Extruder::motionJerk()==priorJerk && Printer::extrusionOutput.interval==priorInterval);};
        waitAccepted=name!="tool-switch-wait-rejected";
        result=Extruder::selectExtruderById(1);
        assert(result==waitAccepted && waitCalls==1 && exclusionDepth==0);
        duringWait=nullptr;
        if(result){
            assert(Extruder::current==extruder+1 && Extruder::motionJerk()<priorJerk && extruder[1].maxEJerk==1);
            assertEffectiveJerk();
            assert(Extruder::selectExtruderById(0));assert(Extruder::motionJerk()==priorJerk && Extruder::current==extruder);
        }else assert(Extruder::current==oldCurrent && Extruder::motionJerk()==priorJerk);
#else
        printf("{\"name\":\"%s\",\"skipped\":true,\"reason\":\"single tool\"}\n",name.c_str());return 0;
#endif
    }else assert(false);
    std::ostringstream effectiveText,configuredText;
    if(std::isfinite(Extruder::motionJerk()))effectiveText<<Extruder::motionJerk();else effectiveText<<"null";
    if(std::isfinite(extruder[0].maxEJerk))configuredText<<extruder[0].maxEJerk;else configuredText<<"null";
    printf("{\"name\":\"%s\",\"tool\":%u,\"field\":%u,\"result\":%s,\"eepromWrites\":%u,\"lastOk\":%s,\"settingsFault\":%s,\"terminal\":%s,\"outputsAdmitted\":%s,\"effectiveJerk\":%s,\"configuredJerk\":%s}\n",
        name.c_str(),tool,field,result?"true":"false",device.programs-before,lastOk?"true":"false",settingsFaultLatched?"true":"false",Printer::printJob.terminal?"true":"false",outputsAdmitted?"true":"false",effectiveText.str().c_str(),configuredText.str().c_str());
}
