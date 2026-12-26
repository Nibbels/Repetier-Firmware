#!/usr/bin/env python3
"""Replay the standard M205/M206 entrypoints using the real checked session.

The storage transport and live settings publication are modeled; the session,
typed fields, codec, CaseFan owner, report iteration and admission/publication
callbacks are actual production code. Communication-format.py tests real Com formatting.
"""
from pathlib import Path
import difflib
import re
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
fw=root/"Repetier"
runtime=(fw/"EepromZoneRuntime.cpp").read_text()
comm=(fw/"Communication.cpp").read_text()
inventory=(fw/"EepromZoneHostFields.h").read_text()
def section(source,a,b):
    start=source.index(a)
    return source[start:source.index(b,start+len(a))]
labels=set(re.findall(r"Com::(t\w+)",inventory))|{"tEPR0","tEPR1","tEPR2","tEPR3","tExtrDot"}
strings=dict(re.findall(r'^FSTRINGVALUE\(Com::(t\w+), ("(?:[^"\\]|\\.)*")\)',comm,re.M))
assert labels<=strings.keys(), labels-strings.keys()
definitions="\n".join(f"const char {k}[]={strings[k]};" for k in sorted(labels))
case_fan=(fw/"CaseFan.cpp").read_text()
case_fan=case_fan[case_fan.index("namespace CaseFan {"):]
report=section(runtime,"const char zonePreheatABed","}\nbool EEPROM::settingsReady()")
report+=section(runtime,"void EEPROM::writeSettings()","bool EEPROM::storePidCalibration(")
report=report.replace("reinterpret_cast<PGM_P>(pgm_read_word(&field.label))","pgm_read_word(&field.label)")
owners=section(runtime,"bool driveOnly(","const char zonePreheatABed")
pre=r'''
#include <cassert>
#include <array>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <string>
#include <vector>
#include <sstream>
#include <iomanip>
#include <limits>
#include <initializer_list>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "AccessoryOutputs.h"
#include "CaseFan.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"
#include "ZOffset.h"
#undef str
#undef xstr
using namespace EepromZones;
static Field at(Field f,uint8_t delta){return shifted(f,delta);}
#define PROGMEM
#define PSTR(x) x
using PGM_P=const char*;
template<class T>T pgm_read_word(const T* p){return *p;}
uint8_t pgm_read_byte(const uint8_t* p){return *p;}
struct Device {
    std::array<uint8_t,4096> bytes;
    unsigned programs=0, reads=0;
    uint32_t clock=0;
    bool foreground()const{return true;}
    bool ready()const{return true;}
    uint32_t now()const{return clock;}
    uint8_t readReady(uint16_t pos){assert(pos>=Base&&pos<End);++reads;return bytes[pos];}
    void updateReady(uint16_t pos,uint8_t v){assert(pos>=Base&&pos<End);assert(bytes[pos]!=v);++programs;bytes[pos]=v;}
    void service(){++clock;}
} dev;
bool busy=false,loaded=true,settingsFaultLatched=false;
Session<Device> session(){return Session<Device>(dev,busy,configuredProfile());}
bool accept(Result r){return r==Result::Ok;}
bool readBlockChecked(uint8_t id,uint8_t* data,uint32_t& alerts){
    return loaded&&!settingsFaultLatched&&accept(session().read(id,data,length(id),alerts));
}
static std::string output;
static unsigned progressCalls=0,errors=0,admissions=0,applies=0,driveApplies=0,revocations=0,finishes=0;
static bool idleAllowed=true,cold=true,autotune=false,terminal=false;
void progress(){++progressCalls;}
namespace Com {
LABELS
template<class T> void print(T v){output+=std::to_string(v);}
void print(char c){output+=c;}
template<class T>void printF(const char* label,T v){output+=label;print(v);}
void printFloat(float v,uint8_t digits){char b[80];snprintf(b,sizeof b,"%.*f",int(digits),double(v));output+=b;}
void printFLN(const char* label){output+=label;output+="\r\n";}
void printFLN(const char*,int){}
void printErrorFLN(const char*){++errors;}
}
namespace Printer {
::ZOffset zOffset;
bool injectedFault=false;
struct Job{bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return terminal;}}printJob;
void disableAllSteppersNow(){assert(idleAllowed&&cold);++admissions;}
void setHomed(bool x,bool y,bool z){assert(!x&&!y&&!z);}
}
static bool profileReady=true;
static unsigned externalCommits=0;
static int32_t durableManual=0;
bool bedCalibrationReady(){return profileReady;}
namespace BedMesh {
bool setManualOffset(int32_t value){
    assert(idleAllowed&&cold&&!terminal&&!autotune&&!Printer::injectedFault);
    if(!profileReady || !Printer::zOffset.setManualMicrometers(value,100.0f))return false;
    if(durableManual!=value){durableManual=value;++externalCommits;}
    return true;
}
}
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
struct TemperatureController{
    float targetTemperatureC=0, currentTemperatureC=20;
    uint8_t sensorType=13;
    bool displayReadingFresh(uint32_t) const {return true;}
    static bool autotuneActive(){return autotune;}
    void invalidatePidCalibration(){++revocations;}
} controllers[3];
TemperatureController* tempController[]={&controllers[0],&controllers[1],&controllers[2]};
#if X45_IS_CASE_FAN
using millis_t=uint32_t;
namespace HAL {
millis_t caseFanNow=0;
millis_t timeInMilliseconds(){return caseFanNow;}
}
static bool caseFanPin=false,caseFanConfigured=false;
namespace Gpio {
template<int Number> struct Pin {
    static void setOutput(){assert(Number==X45_PIN);caseFanConfigured=true;}
    static void write(bool value){assert(Number==X45_PIN&&caseFanConfigured);caseFanPin=value;}
    static void high(){write(true);}
    static void low(){write(false);}
};
}
namespace ThermalEmergency {
struct Fault {bool active()const{return false;}};
Fault faultLedger(){return {};}
}
#include "MotorWake.h"
MotorWake motorWake;
namespace AccessoryOutputs { void applyAuto(bool) {} }
CASE_FAN_OWNER
#endif
TemperatureController& controller(uint8_t id){return controllers[id==BedPid?NUM_EXTRUDER:id-Hotend0];}
bool idle(){return idleAllowed;}
bool heatersOff(){return cold;}
unsigned meshInvalidations=0;
bool invalidateMeshes(){++meshInvalidations;return true;}
namespace AccessoryOutputs {
unsigned writes=0;
Output last=Output::Mains;
char level=0;
void set(Output output,char value){
    assert(output!=Output::Mains);++writes;last=output;level=value;
}
}
void failSettings(Result){settingsFaultLatched=true;++errors;}
struct LiveSettings{
    bool applyDriveLimits(uint8_t,const uint8_t*,uint8_t,uint32_t)=delete;
    bool applyDriveLimits(uint8_t id,const uint8_t* d,uint8_t n,const Patch* p,uint8_t count){
        assert(busy&&count==1&&p&&validBlock(id,d,n));++driveApplies;return true;
    }
    bool applyBlock(uint8_t id,const uint8_t* d,uint8_t n,uint32_t){
        assert(busy&&validBlock(id,d,n)&&!terminal);++applies;
        assert(id!=Ports); // Port changes must not republish the whole block.
        return true;
    }
    void finishMotion(){++finishes;}
};
struct Extruder { float stepsPerMM=100, maxAcceleration=1000, maxFeedrate=25; static Extruder* current; static void applyCurrentSettings(){++finishes;} } extruder[NUM_EXTRUDER];
Extruder* Extruder::current=extruder;
struct GCode{
    int32_t P=0,S=0;uint8_t T=0;float X=0;
    bool p=true,t=true,s=true,x=true;
    bool hasP()const{return p;}bool hasT()const{return t;}bool hasS()const{return s;}bool hasX()const{return x;}
};
'''
main=r'''
struct Expected {uint8_t wire;uint16_t pos;const char* label;uint8_t digits;bool writable;};
static const Expected fields[]={
#define EEPROM_HOST_FIELD_END ,
#define EEPROM_HOST_FIELD(type,start,label,digits,writable) {type,start,label,digits,writable}
#include "EepromZoneHostFields.h"
#undef EEPROM_HOST_FIELD
#undef EEPROM_HOST_FIELD_END
};
// Compare the runtime whitelist with the report inventory at every address/type.
static void verifyHostContract(){
    std::array<uint8_t,4096> wireAt{}, accessAt{};
    for(const auto& f:fields){
        assert(f.pos<wireAt.size() && f.wire<=3 && !wireAt[f.pos]);
        wireAt[f.pos]=f.wire+1;
        accessAt[f.pos]=uint8_t(f.writable?HostAccess::Writable:HostAccess::ReadOnly);
        // Python compares these ordered literal rows with the frozen independent
        // four-profile schema-6 oracle (not the current production inventory).
        printf("HOST_FIELD\t%04X\t%u\t%u\t%u\t%s\n",
               unsigned(f.pos),unsigned(f.wire),unsigned(f.digits),
               unsigned(f.writable),f.label);
    }
    for(int32_t pos=0;pos<4096;++pos)
        for(uint8_t wire=0;wire<5;++wire)
            assert(hostAccess(pos,wire)==(wireAt[pos]==wire+1
                ? static_cast<HostAccess>(accessAt[pos]):HostAccess::Unknown));
}
static void verifyReport(FactoryDefaults& defaults) {
    std::ostringstream expected;
    unsigned count=0;
    for(const auto& f:fields){
        const uint8_t id=blockOf(f.pos);
        uint8_t data[MaxPayload];assert(defaults(id,data,length(id)));
        const uint8_t* p=data+f.pos-address(id)-PayloadOffset;
        expected<<"EPR:"<<unsigned(f.wire)<<" "<<f.pos<<" ";
        if(f.wire==0)expected<<unsigned(*p);
        else if(f.wire==1){int16_t v;memcpy(&v,p,2);expected<<v;}
        else if(f.wire==2){int32_t v;memcpy(&v,p,4);expected<<(f.pos==address(Field::F_RF_Z_OFFSET)?durableManual:v);}
        else {float v;memcpy(&v,p,4);expected<<std::fixed<<std::setprecision(f.digits)<<v;}
        expected<<" ";
        const unsigned prefix=expectedPrefix(f.pos);
        if(prefix)expected<<"Extr."<<prefix<<" ";
        expected<<f.label<<"\r\n";
        ++count;
    }
    auto before=dev.bytes;
    unsigned writes=dev.programs;
    output.clear();progressCalls=0;
    EEPROM::writeSettings();
    if(output!=expected.str()){
        fprintf(stderr,"M205 expected:\n%s\nactual:\n%s",expected.str().c_str(),output.c_str());abort();
    }
    assert(progressCalls==count&&dev.bytes==before&&dev.programs==writes);
    printf("M205 exact standard report: %u fields PASS\n",count);
}
static void rejected(GCode c){
    auto old=dev.bytes;unsigned w=dev.programs,a=applies,d=driveApplies,r=revocations;
    const bool accepted=EEPROM::update(&c);
    const bool unchanged=dev.bytes==old&&dev.programs==w&&applies==a&&driveApplies==d&&revocations==r;
    if(accepted || !unchanged)
        fprintf(stderr,"Expected rejection without publication: P=%ld T=%u S=%ld accepted=%d unchanged=%d\n",
                long(c.P),unsigned(c.T),long(c.S),int(accepted),int(unchanged));
    assert(!accepted&&unchanged);
}
static void verifyPortHost(){
    using namespace AccessoryOutputs;
    for(int pos=0x0A60;pos<=0x0A7F;++pos) {
        GCode edit;edit.P=pos;edit.S=1;rejected(edit);
    }
    const Output target[]={Output::X19,Output::Fet1,Output::Fet2,Output::CaseLight};
    const int pos[]={0x0AE3,0x0AE4,0x0AE5,0x0AE7};
    unsigned expected=0;
    for(unsigned i=0;i<4;++i){
        GCode edit;edit.P=pos[i];edit.S=1;
        if(hostAccess(edit.P,0)!=HostAccess::Writable) {rejected(edit);continue;}
        for(int value:{1,2,0}) {
            edit.S=value;
            if(i==3 && value==2) {rejected(edit);continue;}
            assert(EEPROM::update(&edit));
            ++expected;
            assert(writes==expected && last==target[i] && level==value);
            assert(EEPROM::update(&edit) && writes==expected);
        }
        for(int value:{-1,3,255,256}) {edit.S=value;rejected(edit);}
    }
    assert(expected && writes==expected);
}
static void verifyCaseFanHost(){
#if X45_IS_CASE_FAN
    constexpr uint16_t pos=0x0AE6;
    assert(address(Field::F_RF_FET3_MODE)==pos);
    assert(hostAccess(pos,0)==HostAccess::ReadOnly);
    assert(std::string(Com::tEPRFET3Mode)=="X45 0=off 1=on 2=auto");
    CaseFan::initialize();
    for(uint8_t raw:{0,1,2}) {
        const Patch preference=Patch::byte(Field::F_RF_FET3_MODE,raw);
        assert(session().patch(&preference,1)==Result::Ok);
        // Deliberately different fixture-only live mode: M205 reports storage.
        const auto otherMode=static_cast<CaseFan::Mode>((raw+1)%3);
        CaseFan::restoreMode(otherMode);
        output.clear();EEPROM::writeSettings();
        const auto row=std::string("EPR:0 2790 ")+std::to_string(raw)
            +" X45 0=off 1=on 2=auto\r\n";
        assert(output.find(row)!=std::string::npos && CaseFan::mode()==otherMode);
        for(int32_t value:{0,1,2,3,255}) {
            GCode denied;denied.P=pos;denied.T=0;denied.S=value;
            if(value==raw) {
                const auto before=dev.bytes;
                const unsigned writes=dev.programs,published=applies;
                assert(EEPROM::update(&denied));
                assert(dev.bytes==before && dev.programs==writes && applies==published);
            } else rejected(denied);
            assert(CaseFan::mode()==otherMode);
        }
        const auto mode=static_cast<CaseFan::Mode>(raw);
        for(Field other:{Field::F_RF_X19_MODE,Field::F_RF_CASE_LIGHT_MODE,Field::F_RF_FET1_MODE,Field::F_RF_FET2_MODE}) {
            if(hostAccess(address(other),0)!=HostAccess::Writable)continue;
            uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
            assert(session().read(Ports,data,length(Ports),alerts)==Result::Ok);
            BlockDecoder decoded(Ports,data,length(Ports));
            GCode edit;edit.P=address(other);edit.T=0;edit.S=decoded.u8(other)==0;
            controllers[NUM_EXTRUDER].currentTemperatureC=60;
            CaseFan::setMode(mode);
            assert(caseFanPin==(raw!=0));
            const bool before=caseFanPin;
            assert(EEPROM::update(&edit));
            assert(caseFanPin==before && CaseFan::mode()==mode);
            assert(session().read(Ports,data,length(Ports),alerts)==Result::Ok);
            assert(BlockDecoder(Ports,data,length(Ports)).u8(Field::F_RF_FET3_MODE)==raw);
            controllers[NUM_EXTRUDER].currentTemperatureC=20;
            CaseFan::service();assert(caseFanPin==(raw==1));
        }
    }
    puts("X45 M205 saved modes, M206 read-only/echo and sibling-field isolation PASS");
#else
    assert(std::string(Com::tEPRFET3Mode)=="X45 0=off 1=on 2=auto");
#endif
}
int main(){
    dev.bytes.fill(0xff);FactoryDefaults defaults(1.0f,5);
    Inspection state;assert(session().restore(defaults,state)==Result::Ok);
    verifyHostContract();
    verifyReport(defaults);
    assert(session().acknowledge(AllAlerts&~blockBit(BedSafety))==Result::Ok);
    GCode c;
    // No stale host write can become a mode edit or hit another axis.
    for(uint16_t pos:{0x0823,0x0828,0x082C,0x0830,0x0834})
        assert(hostAccess(pos,3)==HostAccess::Writable);
    for(uint16_t pos:{0x0827,0x082B,0x082F,0x0833,0x0837,0x083B}) {
        for(uint8_t type=0;type<4;++type)assert(hostAccess(pos,type)==HostAccess::Unknown);
        c.P=pos;c.T=3;c.X=160.25f;rejected(c);
    }
    c.P=0x0827;c.T=0;c.S=6;rejected(c);
    const uint16_t retiredZButton=0x083e;
    assert(hostAccess(retiredZButton,1)==HostAccess::Unknown);
    c.P=retiredZButton;c.T=1;c.S=100;rejected(c);
    // Retired Digit Homing is always active after successful full homing.
    // Neither old On/Off nor any other byte may reintroduce a stored toggle.
    // Digit CMP is now also retired; its old byte must not be writable.
    for(int32_t pos:{int32_t(0x09C8),int32_t(0x09C9)}) {
        c.P=pos;c.T=0;
        assert(hostAccess(c.P,c.T)==HostAccess::Unknown);
        for(int32_t value=0;value<256;++value){c.S=value;rejected(c);}
    }
    // All formerly accepted values at the retired address must now fail
    // before admission, writes or live publication.
    c.P=0x0A46;c.T=0;
    for(int32_t oldValue : {1,2,3}) {c.S=oldValue;rejected(c);}
    unsigned denied=0;
    for(int32_t pos=0;pos<4096;++pos)for(uint8_t wire=0;wire<5;++wire){
        if(hostAccess(pos,wire)!=HostAccess::Unknown)continue;
        c.P=pos;c.T=wire;rejected(c);++denied;
    }
    // X24 settings are absent from M205 and not writable through M206.
    c.T=0; c.S=1;
    for(int32_t pos=0x0A83;pos<=0x0A86;++pos) {
        assert(hostAccess(pos,0)==HostAccess::Unknown);
        c.P=pos;rejected(c);
    }
    for(int32_t pos:{-1,65536+int(address(Field::F_E0_SENSOR_TYPE)),INT32_MAX,INT32_MIN}){
        c.P=pos;rejected(c);++denied;
    }
    c.P=address(Field::F_E0_DRIVE_MAX);c.S=73;
    idleAllowed=false;cold=false;
    assert(EEPROM::update(&c)&&driveApplies==1&&applies==0&&revocations==0);
    auto writes=dev.programs;
    assert(EEPROM::update(&c)&&driveApplies==1&&dev.programs==writes);
    // Pick a different value even if a future factory profile changes.
    uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
    assert(session().read(Hotend0,data,length(Hotend0),alerts)==Result::Ok);
    c.P=address(Field::F_E0_PID_MAX);
    c.S=BlockDecoder(Hotend0,data,length(Hotend0)).u8(Field::F_E0_PID_MAX)==80?81:80;
    rejected(c);
    idleAllowed=cold=true;
    // Test actual M206 wrapper's sensor/cap calibration revocation path.
    assert(EEPROM::update(&c)&&applies==1&&revocations==1);
    c.S=82;terminal=true;rejected(c);terminal=false;
    autotune=true;rejected(c);autotune=false;
    c.T=3;c.P=address(Field::F_E0_PID_PGAIN);
    c.X=std::numeric_limits<float>::quiet_NaN();rejected(c);
    assert(session().read(Hotend0,data,length(Hotend0),alerts)==Result::Ok);
    c.X=BlockDecoder(Hotend0,data,length(Hotend0)).f32(Field::F_E0_PID_PGAIN)==1.5f?2.f:1.5f;rejected(c);
    c.T=0;c.P=address(Field::F_RF_MOTOR_CURRENT);c.S=1;rejected(c);
    c.P=address(Field::F_NEW_BED_EMERGENCY_C);c.S=100;rejected(c);
    c.T=2;c.P=address(Field::F_RF_Z_OFFSET);c.S=50;
    durableManual=100;
    assert(Printer::zOffset.setManualMicrometers(100, 100.0f));
    terminal=true;rejected(c);terminal=false;
    idleAllowed=false;rejected(c);idleAllowed=true;
    cold=false;rejected(c);cold=true;
    profileReady=false;rejected(c);profileReady=true;
    c.S=10001;rejected(c);c.S=50;
    const auto internalBefore=dev.bytes;
    const auto offsetWrites=dev.programs;
    assert(EEPROM::update(&c) && externalCommits==1 && durableManual==50);
    assert(Printer::zOffset.manualMicrometers()==50 && dev.bytes==internalBefore && dev.programs==offsetWrites);
    assert(EEPROM::update(&c) && externalCommits==1 && dev.programs==offsetWrites);
    // M205 reports the external live value, not the reserved MCU block.
    output.clear();
    EEPROM::writeSettings();
    const auto row=std::string("EPR:2 ")+std::to_string(c.P)+" 50 ";
    assert(output.find(row)!=std::string::npos);
    c.T=0;
    c.P=address(Field::F_E0_PID_MAX);c.S=83;c.s=false;rejected(c);
    assert(!settingsFaultLatched);
    // Both persistent preferences are menu-only. The checked session may
    // change them internally; no M205 row or M206 type/value alias is allowed.
    const Patch preferences[]={Patch::byte(Field::F_MOTOR_IDLE_QUANTA,23),
                               Patch::byte(Field::F_HEAT_IDLE_QUANTA,41)};
    assert(session().patch(preferences,2)==Result::Ok);
    const auto systemImage=dev.bytes;
    const unsigned systemWrites=dev.programs,systemApplies=applies;
    output.clear();
    EEPROM::writeSettings();
    for(int32_t pos=0x0aa3;pos<=0x0aae;++pos)
        for(uint8_t wire=0;wire<5;++wire) {
            assert(hostAccess(pos,wire)==HostAccess::Unknown);
            const auto row=std::string("EPR:")+std::to_string(wire)+" "+std::to_string(pos)+" ";
            assert(output.find(row)==std::string::npos);
            for(int32_t value:{INT32_MIN,int32_t(-1),int32_t(0),int32_t(1),int32_t(72),int32_t(73),int32_t(3600000),INT32_MAX}) {
                GCode timeout;timeout.P=pos;timeout.T=wire;timeout.S=value;timeout.X=1;
                const unsigned reads=dev.reads;
                rejected(timeout);
                assert(dev.reads==reads);
            }
        }
    assert(dev.bytes==systemImage&&dev.programs==systemWrites&&applies==systemApplies&&!settingsFaultLatched);
    assert(session().read(System,data,2,alerts)==Result::Ok && data[0]==23 && data[1]==41);
    puts("M205/M206 actual wrapper: both System preferences menu-only, old address/type aliases denied before I/O PASS");
    // Field-only E calibration: keep the live counterpart and other tool
    // intact, even when they differ from the committed payload.
    for(uint8_t tool=0;tool<NUM_EXTRUDER;++tool) {
        for(auto& e:extruder){e.stepsPerMM=111;e.maxAcceleration=777;}
        GCode edit;edit.P=0x08c4+8*tool;edit.T=3;edit.X=400;
        assert(EEPROM::update(&edit));
        for(uint8_t i=0;i<NUM_EXTRUDER;++i){
            assert(extruder[i].stepsPerMM==(i==tool?400:111));
            assert(extruder[i].maxAcceleration==777);
        }
        edit.P=0x08c8+8*tool;edit.X=900;
        assert(EEPROM::update(&edit));
        for(uint8_t i=0;i<NUM_EXTRUDER;++i){
            assert(extruder[i].stepsPerMM==(i==tool?400:111));
            assert(extruder[i].maxAcceleration==(i==tool?900:777));
        }
        // The durable pair still fits; the live acceleration would overflow.
        extruder[tool].maxAcceleration=10000000;
        edit.P=0x08c4+8*tool;edit.X=500;
        const auto before=dev.bytes;
        const auto writes=dev.programs;
        assert(!EEPROM::update(&edit));
        assert(dev.bytes==before&&dev.programs==writes);
        assert(extruder[tool].stepsPerMM==400&&extruder[tool].maxAcceleration==10000000);
    }
    puts("M206 E calibration field-only and volatile counterpart rejection PASS");
    verifyPortHost();
    verifyCaseFanHost();
    GCode xy;xy.P=0x0823;xy.T=3;xy.X=160.25f;
    const auto oldApplies=applies,oldFinishes=finishes;
    idleAllowed=false;rejected(xy);idleAllowed=true;
    cold=false;rejected(xy);cold=true;
    assert(!meshInvalidations && EEPROM::update(&xy));
    assert(session().read(Geometry,data,length(Geometry),alerts)==Result::Ok);
    BlockDecoder geometry(Geometry,data,length(Geometry));
    assert(geometry.f32(Field::F_XYAXIS_STEPS_PER_MM)==xy.X && geometry.u8(Field::F_RF_MICRO_STEPS_XY)==5);
    assert(geometry.f32(Field::F_ZAXIS_STEPS_PER_MM)==1280.0f && geometry.good());
    assert(meshInvalidations==1 && applies==oldApplies+1 && finishes==oldFinishes+1);
    const auto programs=dev.programs;
    assert(EEPROM::update(&xy) && dev.programs==programs && meshInvalidations==1);
    xy.P=0x0827;rejected(xy);
    assert(meshInvalidations==1 && applies==oldApplies+1 && finishes==oldFinishes+1);
    // Only the Y travel would overflow the supported step range at the new scale.
    const Patch longY=Patch::real(Field::F_Y_LENGTH,3000000.0f);
    assert(session().patch(&longY,1)==Result::Ok);
    xy.P=0x0823;xy.X=180.0f;rejected(xy);
    assert(meshInvalidations==1);
    puts("M206 XY shared scale, Y-only travel limit, echo and retired Y field PASS");
    const float values[]={1249.75f,155.25f,175.5f,165.75f};
    for(uint8_t i=0;i<4;++i) {
        xy.P=0x0828+4*i;xy.X=values[i];
        assert(EEPROM::update(&xy) && meshInvalidations==unsigned(2+i));
    }
    assert(session().read(Geometry,data,length(Geometry),alerts)==Result::Ok);
    BlockDecoder finalGeometry(Geometry,data,length(Geometry));
    assert(finalGeometry.f32(Field::F_XYAXIS_STEPS_PER_MM)==160.25f);
    assert(finalGeometry.u8(Field::F_RF_MICRO_STEPS_XY)==5);
    assert(finalGeometry.f32(Field::F_ZAXIS_STEPS_PER_MM)==values[0]);
    assert(finalGeometry.f32(Field::F_X_LENGTH)==values[1]);
    assert(finalGeometry.f32(Field::F_Y_LENGTH)==values[2]);
    assert(finalGeometry.f32(Field::F_Z_LENGTH)==values[3] && finalGeometry.good());
    puts("M206 compact Geometry: Z calibration and independent XYZ travel edits PASS");

    printf("M206 standard wrapper: %u unknown/wrong-type address cases, idle/hot/terminal/read-only admission PASS\n",denied);
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"protocol.cpp";exe=Path(d)/"protocol"
    profiles = (("RF1000", [], 1), ("RF2000", [], 2), ("RF2000v2", [], 4),
                ("RF2000", ["-DNUM_EXTRUDER=1"], 8))
    fixture = root / "tests" / "fixtures" / "eeprom-host-schema6.tsv"
    rows = [line.split("\t") for line in fixture.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")]
    assert len(rows) == 81
    for model, extra, profile in profiles:
        prefix_cases = "".join(f"case 0x{pos}: return {prefix};"
                               for present, writable, pos, wire, digits, label, prefix in rows
                               if int(present, 16) & profile)
        prefix_function = "unsigned expectedPrefix(uint16_t pos){switch(pos){" + prefix_cases + "default: assert(false);return 0;}}\n"
        p.write_text(pre.replace("LABELS",definitions).replace("CASE_FAN_OWNER",case_fan)+owners+report+prefix_function+main)
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror","-I",str(fw),
                        "-DMOTHERBOARD=DEVICE_TYPE_"+model,*extra,str(p),"-o",str(exe)],check=True)
        result = subprocess.run([str(exe)], check=True, timeout=20, text=True, stdout=subprocess.PIPE)
        actual = []
        for line in result.stdout.splitlines():
            if line.startswith("HOST_FIELD\t"):
                actual.append(line[len("HOST_FIELD\t"):])
            else:
                print(line, flush=True)
        expected = ["\t".join((pos, wire, digits, str(int(bool(int(writable, 16) & profile))), label))
                    for present, writable, pos, wire, digits, label, prefix in rows
                    if int(present, 16) & profile]
        assert len(expected) == {1: 61, 2: 81, 4: 81, 8: 65}[profile]
        if actual != expected:
            raise AssertionError("".join(difflib.unified_diff(
                [line + "\n" for line in expected], [line + "\n" for line in actual],
                fromfile="frozen schema 6", tofile=f"actual profile {profile}")))
        print(f"{model} profile {profile}: {len(actual)} ordered host fields, exact types, labels, digits and permissions PASS", flush=True)
