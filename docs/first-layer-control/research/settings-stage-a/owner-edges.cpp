#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <string>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "PrintJob.h"

namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
bool blockAll=false, homed=true;
struct Motion { bool cmp=true; bool compensationEnabled()const{return cmp;} } zMotion;
struct Prime { bool on=false; bool active()const{return on;} } startLine;
struct Pause { bool advances=true; bool allowsQueueAdvance()const{return advances;} } pause;
struct Gauge { bool enabled=true; void setZeroingEnabled(bool v){enabled=v;} } strainGauge;
struct Digit { bool enabled=false; void setDigitZEnabled(bool v){enabled=v;} } digitCompensation;
bool areAxisHomed(){return homed;}
void disableAllSteppersNow();
void setHomed(bool x,bool y,bool z){assert(!x&&!y&&!z);homed=false;}
}
using namespace Printer;
enum class Fault {None,Restore,Mesh,BeforeDecode,AfterDecode,TerminalLoad,TerminalFinish,Cutoff};
static Fault fault=Fault::None;
static bool idleOK=true,coldOK=true,loaded=true,outputsAdmitted=true,settingsFault=false;
static unsigned revokes=0,disables=0,initializes=0,reports=0,decodes=0;
void Printer::disableAllSteppersNow(){++disables;}
static bool idle(){return idleOK;}
static bool heatersOff(){return coldOK;}
static void revokeOutputs(){++revokes;loaded=false;outputsAdmitted=false;}
enum class Result {Ok,Invalid};
static void failSettings(Result){settingsFault=true;blockAll=true;revokeOutputs();}
static bool accept(Result r){if(r==Result::Ok)return true;failSettings(r);return false;}
struct Com {template<class... T> static void printErrorFLN(T...) {}};
struct ScanSettings {static constexpr int defaultLiftMm=5;};
struct ZOffsetScanPoint {static constexpr int defaultIndex=1;};
struct FactoryDefaults {FactoryDefaults(int,int){}};
enum Zone {SenseOffset,Geometry};
constexpr uint32_t blockBit(Zone z){return 1UL<<unsigned(z);}
constexpr uint32_t OrdinaryAlerts=blockBit(Geometry);
static uint32_t pending=0, alerts=0;
struct Inspection {uint32_t alerts=0;};
static bool invalidateMeshes(){if(fault==Fault::Mesh){failSettings(Result::Invalid);return false;}return true;}
enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX,F_RF_MOD_SENSEOFFSET_AUTOSTART,F_RF_ZERO_DIGIT_STATE,F_RF_DIGIT_CMP_STATE};
static bool newAuto=true;
struct Decoder {
    uint16_t u16(Field f)const{return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?2400:200;}
    uint8_t u8(Field f)const{if(f==Field::F_RF_MOD_SENSEOFFSET_AUTOSTART)return newAuto;return f==Field::F_RF_ZERO_DIGIT_STATE?2:1;}
};
struct LiveSettings {
    bool applyBlock(uint8_t id,const uint8_t*,uint8_t,uint32_t){
        ++decodes; Decoder d;switch(id){
#include "decoder.inc"
        default:assert(false);}
        return true;
    }
    void finishMotion(){if(fault==Fault::TerminalFinish)assert(printJob.beginMotionEmergency());}
    uint8_t bedCutoff()const{return 100;}
};
struct Session {
    Result restore(const FactoryDefaults&,Inspection& state,bool){state.alerts=alerts;return fault==Fault::Restore?Result::Invalid:Result::Ok;}
    template<class Consumer> Result load(Consumer consume,Inspection& state){
        if(fault==Fault::BeforeDecode)return Result::Invalid;
        assert(consume(SenseOffset,nullptr,0,state.alerts));
        if(fault==Fault::TerminalLoad)assert(printJob.beginMotionEmergency());
        return fault==Fault::AfterDecode?Result::Invalid:Result::Ok;
    }
};
static Session session(){return {};}
struct Bed {bool setBedEmergencyCutoff(uint8_t v){assert(v==100);return fault!=Fault::Cutoff;}} heatedBedController;
namespace AccessoryOutputs {void initializeBoardOutputs(){++initializes;} void initializeCaseLight(){++initializes;}}
static void reportRecovery(){assert(loaded);++reports;}
#include "load.inc"

static void select(int16_t p,int16_t s,uint8_t mask){InterruptProtectedBlock lock;senseOffsetControl.selectFieldsLocked({p,s},mask);}
static void eq(int16_t p,int16_t s){auto a=senseOffsetControl.limits();assert(a.thresholdDigits==p&&a.maxMicrometers==s);}
static void reset(bool automatic,unsigned mask){
    printJob=PrintJob{};blockAll=settingsFault=false;homed=true;zMotion.cmp=true;startLine.on=false;pause.advances=true;
    loaded=outputsAdmitted=idleOK=coldOK=true;fault=Fault::None;pending=alerts=0;revokes=disables=initializes=reports=decodes=0;
    senseOffsetControl.publishStoredLimits(1000,180);senseOffsetControl.setAutoStart(automatic);senseOffsetControl.resetSelection();select(1200,90,uint8_t(mask));
}
static void loadCases(){
    unsigned n=0,success=0;
    for(bool oldAuto:{false,true})for(bool nextAuto:{false,true})for(unsigned mask=0;mask<4;++mask)
    for(bool startup:{false,true})for(unsigned scenario=0;scenario<10;++scenario){
        reset(oldAuto,mask);newAuto=nextAuto;
        if(scenario==1)idleOK=false;
        if(scenario==2)coldOK=false;
        if(scenario>=3)fault=static_cast<Fault>(scenario-2);
        if(fault==Fault::Mesh)alerts=OrdinaryAlerts;
        const bool denied=!startup&&(!idleOK||!coldOK);
        const bool ok=!denied&&fault==Fault::None;
        const bool decoded=!denied&&(fault==Fault::None||fault==Fault::AfterDecode||fault==Fault::TerminalLoad||fault==Fault::TerminalFinish||fault==Fault::Cutoff);
        assert(loadFull(false,startup)==ok);
        assert(decodes==unsigned(decoded)&&reports==unsigned(ok));
        assert(disables==unsigned(!denied&&!startup)&&initializes==unsigned(ok&&!startup)*2);
        // Failed reload can have already published the new default block;
        // it must not retire an explicit volatile override by accident.
        const int16_t savedP=decoded?2400:1000,savedS=decoded?200:180;
        const bool enabled=decoded?nextAuto:oldAuto;
        const auto stored=senseOffsetControl.storedLimits();assert(stored.thresholdDigits==savedP&&stored.maxMicrometers==savedS);
        eq(!ok&&(mask&1)?1200:enabled?savedP:0,!ok&&(mask&2)?90:savedS);
        if(denied){assert(loaded&&outputsAdmitted&&!revokes);}
        else if(ok){assert(loaded&&outputsAdmitted&&revokes==1);}
        else{assert(!loaded&&!outputsAdmitted);}
        success+=ok;++n;
    }
    assert(n==320&&success==64);
    // Valid recovered settings can be published while ordinary output
    // admission remains held pending acknowledgement.
    reset(true,3);newAuto=true;alerts=OrdinaryAlerts;
    assert(loadFull(false,false));eq(2400,200);
    assert(loaded&&!outputsAdmitted&&pending==OrdinaryAlerts&&reports==1);
    std::printf("Stage A actual loadFull: %u boundary cases, %u successful reloads PASS\n",n,success);
}

static constexpr const char* ui_text_off="Off";
static constexpr const char* ui_text_on="On";
static std::string rendered;
static void addStringP(const char* s){rendered+=s;}
static void addInt(int n,unsigned width){assert(width==5);rendered+=std::to_string(n);}
static std::string format(char c2){rendered.clear();
#include "format.inc"
return rendered;}
static void displayCases(){
    unsigned n=0;
    for(int16_t p:{0,1,11000})for(unsigned phase=0;phase<5;++phase)
    for(bool cmp:{false,true})for(bool homedNow:{false,true})for(bool blocked:{false,true})
    for(bool prime:{false,true})for(bool advance:{false,true})for(bool learning:{false,true}){
        reset(true,0);select(p,90,3);
        if(phase==1||phase==2||phase==3)printJob.admitPrintMotion();
        if(phase==2)assert(printJob.beginCompletion());
        if(phase==3)assert(printJob.beginCompletion()&&printJob.beginPresentation());
        if(phase==4)assert(printJob.beginMotionEmergency());
        zMotion.cmp=cmp;homed=homedNow;blockAll=blocked;startLine.on=prime;pause.advances=advance;
        if(learning)assert(!senseOffsetControl.observe(3000,0,senseOffsetControl.limits()));
        const bool caret=(phase==1||phase==2)&&cmp&&homedNow&&!blocked&&!prime&&advance&&learning;
        assert(format('M')==(p?std::string(caret?"^":"@")+std::to_string(p):"Off"));
        assert(format('m')=="1000"&&format('o')=="180"&&format('a')=="On");
        ++n;
    }
    std::printf("Stage A actual selected/learning formatter: %u logical display cases PASS (renderer sink fixture)\n",n);
}
int main(){loadCases();displayCases();}
