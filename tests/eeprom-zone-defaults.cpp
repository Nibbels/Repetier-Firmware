// Run with the same four board/retrofit flags as the legacy storage replay.
#include <cassert>
#include <cstdio>
#include <array>
#include <cstdint>
#include <initializer_list>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "CaseFan.h"
#include "Eeprom.h"
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "DigitCompensation.h"
#include "ZOffset.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneStorage.h"
#include "EepromZoneHostAccess.h"
#include "EepromZoneValidation.h"
#include "EepromZoneSession.h"
using namespace EepromZones;
#ifndef EXPECTED_PREHEAT_MAX
#define EXPECTED_PREHEAT_MAX 270
#endif
struct Memory {
    std::array<uint8_t,4096> bytes;
    Memory(){bytes.fill(0xff);}
    uint8_t read(uint16_t pos){assert(pos>=Base && pos<End);return bytes[pos];}
    void update(uint16_t pos,uint8_t v){assert(pos>=Base && pos<End);bytes[pos]=v;}
};
struct BusyDevice {
    std::array<uint8_t,4096> bytes;
    bool irq=true, stuck=false;
    bool* injectedFault=nullptr;
    bool& owner;
    uint32_t clock=0xfffffff0UL, readyAt=clock;
    unsigned programs=0, services=0, nestedRejected=0, reads=0;
    explicit BusyDevice(bool& busy):owner(busy) {bytes.fill(0xff);}
    bool foreground() const {return irq;}
    bool ready() const {return !stuck && int32_t(clock-readyAt)>=0;}
    uint32_t now() const {return clock;}
    uint8_t readReady(uint16_t pos){assert(ready() && irq);++reads;return bytes[pos];}
    void updateReady(uint16_t pos,uint8_t v){
        assert(ready() && irq && owner && bytes[pos]!=v);
        bytes[pos]=v;++programs;readyAt=clock+4;
    }
    void service() {
        assert(owner && irq);
        SessionGuard nested(owner);
        assert(!nested.entered() && owner);++nestedRejected;
        ++clock;++services;
        if(injectedFault)*injectedFault=true;
    }
};
// Exercise the actual foreground recovery/commission/pressure functions
// with the production checked session and a deterministic EEPROM adapter.
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
DigitCompensation digitCompensation{1500,4500};
// Geometry is supplied by the minimum replay; count the successful load
// boundary while executing the actual Printer selection and offset owner.
struct Minimum {unsigned selections=0;void beginSelection(){++selections;}} senseOffsetMinimum;
::ZOffset zOffset;
void beginSenseOffsetSelection();
bool injectedFault=false, locked=false;
void stopForSettingsFault(){injectedFault=true;}
struct Job {
    bool fault=false,busy=false;
    bool isBusy()const{return busy;}
    bool commandsBlocked()const{return fault;}
    bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked()const{return fault;}
} printJob;
struct Pause {bool isPaused()const{return false;}bool blocksCalibration()const{return false;}void restoreDefaultParking(){}} pause;
bool needsCMPwait(){return false;}
void lockMovement(){locked=true;}
void disableAllSteppersNow(){}
void setHomed(bool,bool,bool){}
}
namespace PrintLine {
bool hasLines(){return false;}
bool directMoveActive(){return false;}
}
bool isAnyScanRunning(){return false;}
struct TemperatureController {
    float targetTemperatureC=0;
    uint8_t cutoff=0;
    void setTargetTemperature(float v){targetTemperatureC=v;}
    bool setBedEmergencyCutoff(uint8_t v){cutoff=v;return true;}
    void invalidatePidCalibration(){}
    static bool autotuneActive(){return false;}
};
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
TemperatureController simulatedHeaters[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
TemperatureController& heatedBedController=simulatedHeaters[NUM_EXTRUDER];
struct GCode {
    int T=0,P=0;
    int32_t S=0;
    float X=0;
    bool hasT()const{return true;}bool hasP()const{return true;}
    bool hasS()const{return true;}bool hasX()const{return true;}
};
struct Extruder {
    float stepsPerMM=1,maxAcceleration=1,maxFeedrate=25;
    static Extruder* current;
    static void applyCurrentSettings(){assert(false);}
} extruder[NUM_EXTRUDER];
Extruder* Extruder::current=extruder;
namespace BedMesh {bool setManualOffset(int32_t){assert(false);return false;}}
namespace HAL { uint8_t outputDuty(uint8_t){return 0;} }
namespace Com {
    void printErrorFLN(const char*){}
    template<class... T> void printFLN(T...){}
}
#define PSTR(x) x
#define UI_STATUS_UPD(x) do{}while(0)
#define UI_STATUS(x) do{}while(0)
void showInformation(const void*,const void*,const void*){}
namespace {
bool busyMenu=false,loaded=false,settingsFaultLatched=false;
volatile bool outputsAdmitted=false;
uint32_t pending=AllAlerts;
constexpr uint32_t OrdinaryAlerts=AllAlerts&~blockBit(BedSafety);
BusyDevice menuDevice(busyMenu);
Session<BusyDevice> session(){return Session<BusyDevice>(menuDevice,busyMenu,configuredProfile());}
}
static struct {void dismissRecoveryDialog(){assert(!outputsAdmitted&&Printer::injectedFault);}} uid;
// The production load/recovery/session/admission functions execute below.
// Live publication and physical board outputs are modeled here; the separate
// eeprom-storage replay exercises actual LiveSettings owner methods.
static uint16_t publishedPreheat[4]={};
namespace AccessoryOutputs {
enum class Output : uint8_t { CaseLight, Mains, X19, Fet1, Fet2 };
uint8_t states[5]={};
void stage(Output o,uint8_t v){states[uint8_t(o)]=v;}
void set(Output o,char v){assert(o!=Output::Mains);stage(o,v);}
void initializeBoardOutputs(){assert(loaded || !outputsAdmitted);}
void initializeCaseLight(){assert(loaded || !outputsAdmitted);}
}
namespace CaseFan {
Mode selected=Mode::Auto;
bool pinHigh=false;
unsigned initializations=0,restores=0;
Mode mode(){return selected;}
void restoreMode(Mode mode){selected=mode;++restores;}
void initialize(){assert(!outputsAdmitted);++initializations;pinHigh=selected==Mode::On;}
}
namespace EepromZones {
struct LiveSettings {
    uint8_t cutoff=0;
    bool applyBlock(uint8_t id,const uint8_t* data,uint8_t n,uint32_t alerts) {
        assert((!outputsAdmitted || id==Ports) && validBlock(id,data,n));
        BlockDecoder d(id,data,n);
        if(id==Preheat) {
            publishedPreheat[0]=d.u16(Field::F_RF_PREHEAT_A_BED);
            publishedPreheat[1]=d.u16(Field::F_RF_PREHEAT_A_HOTEND);
            publishedPreheat[2]=d.u16(Field::F_RF_PREHEAT_B_BED);
            publishedPreheat[3]=d.u16(Field::F_RF_PREHEAT_B_HOTEND);
        }
        if(id==BedSafety && !(alerts&blockBit(BedSafety)))cutoff=data[0];
        switch(id) {
            // Actual Ports and SenseOffset publication; the remaining
            // live owners stay modeled. Keep durable restore observable.
            #include "lighting-apply.inc"
            #include "sense-offset-apply.inc"
        default:break;
        }
        return d.good();
    }
    bool applyDriveLimits(uint8_t,const uint8_t*,uint8_t,const Patch*,uint8_t){assert(false);return false;}
    void finishMotion(){}
    uint8_t bedCutoff()const{return cutoff;}
};
}
unsigned meshInvalidations=0;
bool invalidateMeshes(){assert(!outputsAdmitted);++meshInvalidations;return true;}
#include "runtime-menu.inc"

static void caseFanPersistenceReplay(FactoryDefaults& defaults) {
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&simulatedHeaters[h];
    CaseFan::restores=CaseFan::initializations=0;
    CaseFan::selected=CaseFan::Mode::Off;
    assert(loadFull(false,true));
    assert(CaseFan::mode()==(X45_IS_CASE_FAN?CaseFan::Mode::Auto:CaseFan::Mode::Off));
    assert(!CaseFan::initializations); // boot GPIO initialization comes later
    assert(EEPROM::acknowledgeRecovery());
    auto s=session();
    const auto lighting=[&](){
        std::array<uint8_t,5> data{};uint32_t alerts=0;
        assert(length(Ports)==data.size());
        assert(s.read(Ports,data.data(),data.size(),alerts)==Result::Ok);
        return data;
    };
    assert(lighting()[3]==(X45_IS_CASE_FAN?2:0));
#if X45_IS_CASE_FAN
    for(uint8_t saved : {uint8_t(0),uint8_t(1),uint8_t(2)}) {
        EEPROM::storePortMode(3,saved);
        assert(lighting()[3]==saved);
        CaseFan::restoreMode(static_cast<CaseFan::Mode>((saved+1)%3));
        CaseFan::pinHigh=true;
        const auto initializations=CaseFan::initializations;
        assert(loadFull(false,true));
        assert(uint8_t(CaseFan::mode())==saved);
        assert(CaseFan::initializations==initializations);
        assert(CaseFan::pinHigh);
        for(bool outputBefore : {false,true}) {
            for(Field field : {Field::F_RF_X19_MODE,Field::F_RF_CASE_LIGHT_MODE,Field::F_RF_FET1_MODE,Field::F_RF_FET2_MODE}) {
                if(hostAccess(address(field),0)!=HostAccess::Writable)continue;
                CaseFan::pinHigh=outputBefore;
                const auto before=lighting();
                GCode edit;edit.P=address(field);
                edit.S=!before[address(field)-address(Ports)-PayloadOffset];
                assert(EEPROM::update(&edit));
                const auto after=lighting();
                assert(after[address(field)-address(Ports)-PayloadOffset]==edit.S);
                assert(after[3]==saved);
                assert(uint8_t(CaseFan::mode())==saved && CaseFan::pinHigh==outputBefore);
                assert(CaseFan::initializations==initializations);
            }
        }
        GCode denied;denied.P=address(Field::F_RF_FET3_MODE);denied.S=(saved+1)%3;
        const auto writes=menuDevice.programs;
        assert(!EEPROM::update(&denied) && menuDevice.programs==writes);
        assert(lighting()[3]==saved);
    }
    EEPROM::storePortMode(3,1);
    CaseFan::restoreMode(CaseFan::Mode::On);
    CaseFan::pinHigh=true;
    const auto initializations=CaseFan::initializations;
    assert(EEPROM::restoreEEPROMSettingsFromConfiguration());
    assert(lighting()[3]==2 && CaseFan::mode()==CaseFan::Mode::Auto);
    assert(CaseFan::initializations==initializations+1);
    assert(!CaseFan::pinHigh);
    puts("X45 actual EEPROM: save/reload 0/1/2, factory Auto, runtime Defaults, readonly host mode and M206 sibling isolation PASS");
#else
    const auto writes=menuDevice.programs;
    EEPROM::storePortMode(3,0);EEPROM::storePortMode(3,1);EEPROM::storePortMode(3,2);
    assert(menuDevice.programs==writes && !CaseFan::restores && !CaseFan::initializations);
    assert(EEPROM::restoreEEPROMSettingsFromConfiguration());
    assert(!CaseFan::restores && !CaseFan::initializations);
    puts("CaseFan EEPROM: RF1000 saves/reloads/defaults never access the absent owner PASS");
#endif
    // Preserve the following fault replay's independent cold start.
    menuDevice.bytes.fill(0xff);loaded=outputsAdmitted=false;pending=AllAlerts;
    (void)defaults;
}

// A lower fitted profile makes old CRC-valid shared preferences semantic
// errors. Exercise the real loadFull/recovery/admission sequence, not a local
// clamp, while preserving factory bytes and independent commissioned state.
static void preheatRecoveryReplay(FactoryDefaults& defaults) {
    for(auto* c:tempController)assert(!c); // cold static profile validation
    assert(HotendProfiles::commonMaximumTargetC==EXPECTED_PREHEAT_MAX);
    uint8_t factory[MaxPayload];
    assert(defaults(Preheat,factory,length(Preheat)) && validBlock(Preheat,factory,length(Preheat)));
    auto s=session();Inspection state;
    assert(s.restore(defaults,state)==Result::Ok);
    assert(s.acknowledge(AllAlerts)==Result::Ok && s.commission(90)==Result::Ok);
    unsigned admitted=0,published=0;
    auto admit=[&](uint8_t id,uint32_t alerts,const Patch*,uint8_t count,float){
        assert(id==Preheat && !alerts && count==1);++admitted;return true;
    };
    auto publish=[&](uint8_t id,const uint8_t* d,uint8_t n,uint32_t alerts,const Patch*,uint8_t count){
        assert(id==Preheat && !alerts && count==1 && validBlock(id,d,n));++published;return true;
    };
    for(Field field:{Field::F_RF_PREHEAT_A_HOTEND,Field::F_RF_PREHEAT_B_HOTEND}) {
        for(int32_t value:{0,69,70,EXPECTED_PREHEAT_MAX-1,EXPECTED_PREHEAT_MAX,
                           EXPECTED_PREHEAT_MAX+1,32767,32768,65535}) {
            const bool valid=value==0 || (value>=70 && value<=EXPECTED_PREHEAT_MAX);
            const auto before=menuDevice.bytes;const auto writes=menuDevice.programs;
            const auto admissions=admitted,publications=published;
            const auto result=s.hostEdit(address(field),1,value,0,admit,publish);
            assert(result==(valid?Result::Ok:Result::Invalid));
            if(valid)assert(admitted==admissions+1 && published==publications+1);
            else assert(menuDevice.bytes==before && menuDevice.programs==writes
                        && admitted==admissions && published==publications);
        }
    }
    assert(s.save(blockBit(Preheat),defaults)==Result::Ok);
    const uint8_t retainedLight=CASE_LIGHTS_DEFAULT_ON?0:1;
    const Patch preferences[]={Patch::byte(Field::F_RF_CASE_LIGHT_MODE,retainedLight),
                               Patch::word(Field::F_RF_PREHEAT_B_BED,90)};
    assert(s.patch(preferences,2)==Result::Ok);
    // In the 245/275 and 275/245 runs this is the formerly accepted 270 C.
    const uint16_t obsolete=EXPECTED_PREHEAT_MAX<270?270:EXPECTED_PREHEAT_MAX+1;
    const Patch bad[]={Patch::word(Field::F_RF_PREHEAT_A_HOTEND,obsolete),
                       Patch::byte(Field::F_RF_CASE_LIGHT_MODE,2)};
    for(unsigned failures:{1u,2u}) {
        {
            SessionGuard guard(busyMenu);assert(guard.entered());
            ReadyByteIO<BusyDevice> io(menuDevice);
            Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
            PatchProvider<decltype(raw)> provider{raw,bad,uint8_t(failures)};
            const uint32_t mask=blockBit(Preheat)|(failures==2?blockBit(Ports):0);
            assert(raw.commit(mask,provider));
            const auto before=raw.inspect();
            assert(before.headerValid && before.masterValid && before.clean && !before.invalid);
            assert(semanticInvalid(raw,before)==mask);
            const auto plan=recoveryPlan(before,mask);
            assert(plan.kind==(failures==1?RecoveryKind::Repair:RecoveryKind::Reset));
            assert(plan.mask==(failures==1?blockBit(Preheat):Active));
        }
        unsigned consumers=0;
        auto consume=[&](uint8_t,const uint8_t*,uint8_t,uint32_t){++consumers;return true;};
        assert(s.load(consume,state)==Result::NeedsRecovery && !consumers);
        for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h) {
            tempController[h]=&simulatedHeaters[h];
            simulatedHeaters[h].targetTemperatureC=180;
        }
        loaded=outputsAdmitted=true;pending=0;
        assert(loadFull(false,true));
        assert(loaded && !outputsAdmitted && EEPROM::recoveryPending() && !EEPROM::settingsReady());
        assert(pending==(failures==1?blockBit(Preheat):AllAlerts));
        for(const auto& heater:simulatedHeaters)assert(heater.targetTemperatureC==0);
        assert(publishedPreheat[0]==60 && publishedPreheat[1]==180
               && publishedPreheat[2]==100 && publishedPreheat[3]==210);
        assert(heatedBedController.cutoff==(failures==1?90:0));
        uint8_t light[MaxPayload];uint32_t alerts=0;
        assert(s.read(Ports,light,length(Ports),alerts)==Result::Ok);
        assert(BlockDecoder(Ports,light,length(Ports)).u8(Field::F_RF_CASE_LIGHT_MODE)
               ==(failures==1?retainedLight:CASE_LIGHTS_DEFAULT_ON));
        assert(EEPROM::acknowledgeRecovery() && EEPROM::settingsReady());
        assert(pending==(failures==1?0:blockBit(BedSafety)));
        for(const auto& heater:simulatedHeaters)assert(heater.targetTemperatureC==0);
        assert(heatedBedController.cutoff==(failures==1?90:0));
    }
    // Restore the existing menu fault replay's independent cold start.
    menuDevice.bytes.fill(0xff);loaded=outputsAdmitted=false;pending=AllAlerts;
    puts("Hotend preheat: cold profile bounds, M206 rejection, CRC-valid block repair/reset, explicit output acknowledgment PASS");
}
// Build a checksummed 25-byte schema-6 record independently of the current
// field table. Exercise both split XY and the zero placeholder from PR #267.
static void installPreviousGeometry(float y) {
    auto& bytes=menuDevice.bytes;
    const uint16_t pos=0x0820;
    uint8_t* const data=bytes.data()+pos+3;
    assert(bytes[pos+2]==21 && data[4]==5);
    const uint8_t mode=data[4];
    memmove(data+8,data+5,16); // Z scale and three travels
    if(y==0.0f) {
        const float customXY=160.25f;
        memcpy(data,&customXY,4);
    }
    memcpy(data+4,&y,4);
    data[24]=mode;
    bytes[pos+2]=25;
    assert(!validBlock(Geometry,data,25));
    uint16_t crc=0xffff;
    uint32_t master=0xffffffffUL;
    for(uint16_t i=Base;i<Base+8;++i) {
        crc=crc16Byte(crc,bytes[i]);
        master=crc32Byte(master,bytes[i]);
    }
    crc=crc16Byte(crc,Geometry);
    for(uint16_t i=pos+2;i<pos+28;++i)crc=crc16Byte(crc,bytes[i]);
    bytes[pos]=uint8_t(crc);bytes[pos+1]=uint8_t(crc>>8);
    for(uint8_t id=1;id<=Last;++id) {
        master=crc32Byte(master,id);
        master=crc32Byte(master,bytes[address(id)]);
        master=crc32Byte(master,bytes[address(id)+1]);
    }
    master=~master;
    for(uint8_t i=0;i<4;++i)bytes[Header::Master+i]=uint8_t(master>>(8*i));
}
static void xyRecoveryReplay(FactoryDefaults& defaults) {
    auto s=session();Inspection state;
    assert(s.restore(defaults,state)==Result::Ok);
    assert(s.acknowledge(AllAlerts)==Result::Ok && s.commission(90)==Result::Ok);
    const Patch light=Patch::byte(Field::F_RF_CASE_LIGHT_MODE,!CASE_LIGHTS_DEFAULT_ON);
    assert(s.patch(&light,1)==Result::Ok);
    for(float y : {152.38f,168.25f,0.0f}) {
        const Patch formerY=Patch::real(static_cast<Field>(0x0827),y);
        assert(s.patch(&formerY,1)==Result::Invalid);
        installPreviousGeometry(y);
        const auto old=menuDevice.bytes;
        {
            SessionGuard guard(busyMenu);assert(guard.entered());
            ReadyByteIO<BusyDevice> io(menuDevice);
            Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
            const auto before=raw.inspect();
            assert(before.headerValid && before.masterValid && before.clean && !before.alerts);
            assert(before.invalid==blockBit(Geometry));
        }
        const auto invalidations=meshInvalidations;
        assert(loadFull(false,true) && pending==blockBit(Geometry));
        assert(meshInvalidations==invalidations+1 && !outputsAdmitted && heatedBedController.cutoff==90);
        uint8_t restored[MaxPayload];uint32_t alerts=0;
        assert(s.read(Geometry,restored,length(Geometry),alerts)==Result::Ok);
        assert(menuDevice.bytes[0x0822]==21 && validBlock(Geometry,restored,21));
        uint8_t expected[MaxPayload];
        assert(defaults(Geometry,expected,21) && !memcmp(restored,expected,21));
        // Repair must never touch slack. Changes there cannot affect the CRC.
        for(uint16_t pos=0x0838;pos<0x0840;++pos) {
            assert(menuDevice.bytes[pos]==old[pos]);
            menuDevice.bytes[pos]^=0xff;
        }
        assert(s.read(Ports,restored,length(Ports),alerts)==Result::Ok);
        assert(BlockDecoder(Ports,restored,length(Ports)).u8(Field::F_RF_CASE_LIGHT_MODE)==!CASE_LIGHTS_DEFAULT_ON);
        assert(EEPROM::acknowledgeRecovery() && EEPROM::settingsReady());
        assert(loadFull(false,true) && !pending && meshInvalidations==invalidations+1);
    }
    menuDevice.bytes.fill(0xff);loaded=outputsAdmitted=false;pending=AllAlerts;
    puts("XY calibration: 25 to 21 bytes, mesh revocation, unused tail and clean second boot PASS");
}
static void menuRuntimeReplay(FactoryDefaults& defaults) {
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&simulatedHeaters[h];
    auto s=session();Inspection state;
    assert(s.restore(defaults,state)==Result::Ok);
    loaded=true;pending=state.alerts;
    assert(EEPROM::recoveryPending()&&!EEPROM::settingsReady());
    assert(!EEPROM::commissionBedCutoff(120) && !heatedBedController.cutoff);
    Printer::printJob.busy=true;
    assert(!EEPROM::acknowledgeRecovery());
    Printer::printJob.busy=false;
    assert(EEPROM::acknowledgeRecovery() && EEPROM::settingsReady());
    assert(!heatedBedController.cutoff);
    assert(!EEPROM::commissionBedCutoff(39));
    assert(!EEPROM::commissionBedCutoff(151));
    assert(EEPROM::commissionBedCutoff(100) && heatedBedController.cutoff==100);
    const unsigned before=menuDevice.programs;
    // A volatile live endpoint must not allow a contradictory durable pair.
    assert(!EEPROM::storePressureLimits(false,EMERGENCY_PAUSE_DIGITS_MAX+1L,0,true,false));
    assert(!EEPROM::storePressureLimits(true,65536L,0,true,false));
    assert(!EEPROM::storePressureLimits(true,0,0,true,false));
    assert(EEPROM::settingsReady() && menuDevice.programs==before);
    assert(EEPROM::storePressureLimits(false,-6000,6000,true,true));
    const unsigned writes=menuDevice.programs;
    assert(!EEPROM::storePressureLimits(false,6500,0,true,false));
    assert(EEPROM::settingsReady() && menuDevice.programs==writes);
    assert(EEPROM::storePressureLimits(false,-5000,0,true,false));
    uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
    assert(s.read(Pressure,data,length(Pressure),alerts)==Result::Ok);
    BlockDecoder d(Pressure,data,length(Pressure));
    assert(int32_t(d.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMIN))==-5000);
    assert(int32_t(d.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMAX))==6000);
    // Fault injected while EEPROM programming is in progress. Even if the
    // confirmed write completes, the bed must remain inhibited in this boot.
    menuDevice.injectedFault=&Printer::printJob.fault;
    assert(!EEPROM::commissionBedCutoff(110) && !heatedBedController.cutoff);
    assert(Printer::printJob.fault && !EEPROM::settingsReady());
    menuDevice.injectedFault=nullptr;
    Printer::printJob.fault=false;
    assert(s.restore(defaults,state,true)==Result::Ok);
    loaded=true;pending=state.alerts;outputsAdmitted=false;
    menuDevice.injectedFault=&Printer::printJob.fault;
    assert(!EEPROM::acknowledgeRecovery() && !EEPROM::settingsReady());
    assert(Printer::printJob.fault && !heatedBedController.cutoff);
    menuDevice.injectedFault=nullptr;
    puts("Actual menu recovery, pressure validation and thermal-fault publication: PASS");
}
static void advancePersistenceReplay(FactoryDefaults& defaults) {
    bool busy=false;
    BusyDevice dev(busy);
    Session<BusyDevice> session(dev,busy,configuredProfile());
    Inspection state;
    const Field fields[]={Field::F_E0_ADVANCE_L,Field::F_E1_ADVANCE_L};
    float expected[]={20.0f,20.0f};
    auto verify=[&](){
        for(uint8_t t=0;t<NUM_EXTRUDER;++t) {
            const uint8_t id=Extruder0Motion+t;
            uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
            assert(session.read(id,data,length(id),alerts)==Result::Ok);
            BlockDecoder d(id,data,length(id));
            assert(d.f32(fields[t])==expected[t] && d.good());
        }
    };
    assert(session.restore(defaults,state)==Result::Ok);
    verify();
    // A normal boot preserves each tool's explicit choice, including off.
    for(uint8_t t=0;t<NUM_EXTRUDER;++t) {
        for(float value:{0.0f,24.0f,32.0f}) {
            const Patch edit=Patch::real(fields[t],value);
            assert(session.patch(&edit,1)==Result::Ok);
            expected[t]=value;
            const unsigned writes=dev.programs;
            assert(session.restore(defaults,state)==Result::Ok);
            verify();
            assert(dev.programs==writes);
        }
    }
    assert(session.restore(defaults,state,true)==Result::Ok);
    for(float& value:expected)value=20.0f;
    verify();
    puts("Advance EEPROM factory L20, per-tool L0/L24/L32 reboot and reset PASS");
}
static void sessionReplay(FactoryDefaults& defaults) {
    bool busy=false;
    BusyDevice dev(busy);
    Session<BusyDevice> session(dev,busy,configuredProfile());
    Inspection state;
    assert(session.restore(defaults,state)==Result::Ok);
    assert(!busy && state.alerts==AllAlerts && dev.services==dev.nestedRejected && dev.programs>0);
    // Cold start crosses the uint32_t millisecond rollover.
    assert(dev.clock<0xfffffff0UL);
    unsigned count=0;
    auto consumer=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t alerts){
        assert(busy && alerts==AllAlerts && validBlock(id,data,n));++count;return true;
    };
    assert(session.load(consumer,state)==Result::Ok && count==Last && !busy);
    unsigned writes=dev.programs;
    assert(session.save(blockBit(Feedrates),defaults)==Result::Ok && dev.programs==writes);
    // The complete selectable acceleration range is now guaranteed
    // by the resolution domain. A previously possible incompatible
    // pair is rejected at Geometry ingress, not at a later command.
    const Patch badAxis=Patch::real(Field::F_ZAXIS_STEPS_PER_MM,2.0f);
    assert(session.patch(&badAxis,1)==Result::Invalid && dev.programs==writes);
    auto noAdmission=[](uint8_t,uint32_t,const Patch*,uint8_t,float)->bool {assert(false);return false;};
    auto noPublish=[](uint8_t,const uint8_t*,uint8_t,uint32_t,const Patch*,uint8_t)->bool {assert(false);return false;};
    assert(session.hostEdit(address(Field::F_ZAXIS_STEPS_PER_MM),3,0,2.0f,noAdmission,noPublish)==Result::Invalid);
    assert(dev.programs==writes&&!busy);
    // Former panel-byte keys remain unaddressable even though slot 18 now
    // stores tool motion. Recovery of a CRC-valid old schema is covered by
    // the archived joint schema replay, not by accepting retired payloads.
    for(uint8_t oldValue : {uint8_t(1),uint8_t(2),uint8_t(3),uint8_t(255)}) {
        const auto image=dev.bytes;
        const Patch retired=Patch::byte(static_cast<Field>(0x0A46),oldValue);
        assert(session.patch(&retired,1)==Result::Invalid);
        assert(session.hostEdit(0x0A46,0,oldValue,0.0f,noAdmission,noPublish)==Result::Invalid);
        assert(dev.bytes==image && dev.programs==writes && !busy);
    }
    // Construct an old CRC-correct geometry with resolution too small
    // for the full advertised acceleration range. Repair only Geometry;
    // a previously saved independent preference survives.
    const uint8_t preferenceValue=CASE_LIGHTS_DEFAULT_ON?0:1;
    const Patch preference=Patch::byte(Field::F_RF_CASE_LIGHT_MODE,preferenceValue);
    assert(session.patch(&preference,1)==Result::Ok);
    {
        ReadyByteIO<BusyDevice> io(dev);
        Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
        SessionGuard guard(busy);
        PatchProvider<decltype(raw)> provider{raw,&badAxis,1};
        assert(raw.commit(blockBit(Geometry),provider));
        const auto before=raw.inspect();
        assert(!before.invalid && semanticInvalid(raw,before)==blockBit(Geometry));
        auto plan=recoveryPlan(before,blockBit(Geometry));
        assert(plan.kind==RecoveryKind::Repair && plan.mask==blockBit(Geometry));
        plan=recoveryPlan(before,blockBit(Geometry)|blockBit(Ports));
        assert(plan.kind==RecoveryKind::Reset);
    }
    count=0;
    assert(session.load(consumer,state)==Result::NeedsRecovery && !count);
    assert(session.restore(defaults,state)==Result::Ok);
    {
        uint8_t lighting[MaxPayload];uint32_t alerts=0;
        assert(session.read(Ports,lighting,length(Ports),alerts)==Result::Ok);
        assert(BlockDecoder(Ports,lighting,length(Ports)).u8(Field::F_RF_CASE_LIGHT_MODE)==preferenceValue);
    }
    // Restore exact factory preference for the existing replay below.
    uint8_t lightingDefault[MaxPayload];assert(defaults(Ports,lightingDefault,length(Ports)));
    const Patch resetPreference=Patch::byte(Field::F_RF_CASE_LIGHT_MODE,
        BlockDecoder(Ports,lightingDefault,length(Ports)).u8(Field::F_RF_CASE_LIGHT_MODE));
    assert(session.patch(&resetPreference,1)==Result::Ok);
    writes=dev.programs;
#if NUM_EXTRUDER > 1
    // Independently admitted geometry and offsets compose safely.
    // An out-of-envelope offset is rejected before admission, and its
    // isolated repair must preserve a valid non-default geometry.
    const Patch badOffset=Patch::real(Field::F_E1_X_OFFSET,1e9f);
    assert(session.patch(&badOffset,1)==Result::Invalid && dev.programs==writes);
    assert(session.hostEdit(address(Field::F_E1_X_OFFSET),3,0,1e9f,noAdmission,noPublish)==Result::Invalid);
    assert(dev.programs==writes&&!busy);
    const Patch customGeometry=Patch::real(Field::F_X_LENGTH,180.0f);
    assert(session.patch(&customGeometry,1)==Result::Ok);
    {
        ReadyByteIO<BusyDevice> io(dev);
        Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
        SessionGuard guard(busy);
        PatchProvider<decltype(raw)> provider{raw,&badOffset,1};
        assert(raw.commit(blockBit(Extruder1Motion),provider));
        const auto before=raw.inspect();
        assert(!before.invalid && semanticInvalid(raw,before)==blockBit(Extruder1Motion));
        const auto plan=recoveryPlan(before,blockBit(Extruder1Motion));
        assert(plan.kind==RecoveryKind::Repair && plan.mask==blockBit(Extruder1Motion));
    }
    count=0;
    assert(session.load(consumer,state)==Result::NeedsRecovery && !count);
    assert(session.restore(defaults,state)==Result::Ok);
    uint8_t retainedGeometry[MaxPayload]; uint32_t retainedAlerts=0;
    assert(session.read(Geometry,retainedGeometry,length(Geometry),retainedAlerts)==Result::Ok);
    assert(BlockDecoder(Geometry,retainedGeometry,length(Geometry)).f32(Field::F_X_LENGTH)==180.0f);
    assert(session.save(blockBit(Geometry),defaults)==Result::Ok);
    writes=dev.programs;
#endif
    struct Edit {
        FactoryDefaults& base;
        uint16_t threshold;
        bool operator()(uint8_t id,uint8_t* data,uint8_t n) {
            if(!base(id,data,n) || id!=SenseOffset)return false;
            BlockEncoder(id,data,n).u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS,threshold);
            return true;
        }
    } edit{defaults,65535};
    assert(session.save(blockBit(SenseOffset),edit)==Result::Invalid && dev.programs==writes);
    edit.threshold=500;
    assert(session.save(blockBit(SenseOffset),edit)==Result::Ok && dev.programs>writes);
    // A field edit starts from the committed payload, including unrelated
    // live settings in the same block and the independent lighting preference.
    const Patch patches[]={Patch::byte(Field::F_RF_CASE_LIGHT_MODE,preferenceValue),
                           Patch::word(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,120)};
    assert(session.patch(patches,2)==Result::Ok);
    auto patched=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t){
        BlockDecoder d(id,data,n);
        if(id==Ports) assert(d.u8(Field::F_RF_CASE_LIGHT_MODE)==preferenceValue);
        if(id==SenseOffset) {
            assert(d.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS)==500);
            assert(d.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX)==120);
        }
        return true;
    };
    assert(session.load(patched,state)==Result::Ok);
    writes=dev.programs;
    assert(session.patch(patches,2)==Result::Ok && dev.programs==writes);
    const Patch wrong[]={Patch::word(Field::F_RF_CASE_LIGHT_MODE,1)};
    const Patch duplicate[]={patches[0],patches[0]};
    const Patch bed[]={Patch::byte(Field::F_NEW_BED_EMERGENCY_C,120)};
    const Patch bad[]={Patch::byte(Field::F_RF_CASE_LIGHT_MODE,2)};
    assert(session.patch(wrong,1)==Result::Invalid);
    assert(session.patch(duplicate,2)==Result::Invalid);
    assert(session.patch(bed,1)==Result::Invalid);
    assert(session.patch(bad,1)==Result::Invalid);
    assert(session.save(blockBit(BedSafety),defaults)==Result::Invalid);
    assert(dev.programs==writes);
    assert(session.acknowledge(AllAlerts)==Result::Ok);
    assert(session.commission(90)==Result::Ok);
    auto commissioned=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t alerts){
        assert(busy && !alerts && validBlock(id,data,n));
        if(id==BedSafety) assert(data[0]==90);
        return true;
    };
    assert(session.load(commissioned,state)==Result::Ok && !busy);
    // Read-only System access validates the committed payload and global
    // state, and must not program any EEPROM byte.
    uint8_t readback[MaxPayload];uint32_t alerts=AllAlerts;
    writes=dev.programs;
    assert(session.read(System,readback,length(System),alerts)==Result::Ok && !alerts);
    BlockDecoder systemRead(System,readback,length(System));
    assert(systemRead.u8(Field::F_MOTOR_IDLE_QUANTA)==6 && systemRead.u8(Field::F_HEAT_IDLE_QUANTA)==6 && dev.programs==writes);
    dev.bytes[address(System)+PayloadOffset]^=1;
    assert(session.read(System,readback,length(System),alerts)==Result::NeedsRecovery);
    dev.bytes[address(System)+PayloadOffset]^=1;
    const Patch limits[]={Patch::byte(Field::F_E0_DRIVE_MIN,55),Patch::byte(Field::F_E0_DRIVE_MAX,66)};
    unsigned publications=0;
    auto publish=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t pending,const Patch* p,uint8_t count){
        assert(busy && id==Hotend0 && !pending && p==limits && count==2);
        BlockDecoder decoder(id,data,n);
        assert(decoder.u8(Field::F_E0_DRIVE_MIN)==55 && decoder.u8(Field::F_E0_DRIVE_MAX)==66);
        assert(dev.ready());
        ++publications;return true;
    };
    assert(session.patchAndPublish(limits,2,publish)==Result::Ok && publications==1);
    writes=dev.programs;
    assert(session.patchAndPublish(limits,2,publish)==Result::Ok && publications==2 && dev.programs==writes);
    const Patch invalidLimit[]={Patch::byte(Field::F_E0_DRIVE_MIN,0)};
    assert(session.patchAndPublish(invalidLimit,1,publish)==Result::Invalid && publications==2 && dev.programs==writes);
    auto refuse=[](uint8_t,const uint8_t*,uint8_t,uint32_t,const Patch*,uint8_t){return false;};
    assert(session.patchAndPublish(limits,2,refuse)==Result::PublishRejected);
    assert(!busy);
    // Real M206 transaction semantics: exact typed address, no-op echo,
    // no mutation until admission, atomic revoke of tuning identity.
    struct Tuned {
        FactoryDefaults& base;
        bool operator()(uint8_t id,uint8_t* d,uint8_t n) {
            if(id!=Hotend0 || !base(id,d,n))return false;
            BlockDecoder decoder(id,d,n);
            const uint8_t sensor=decoder.u8(Field::F_E0_SENSOR_TYPE);
            const uint8_t power=decoder.u8(Field::F_E0_PID_MAX);
            const uint8_t tag=address(Field::F_PID_CALIBRATION_SLOT_0)-address(id)-PayloadOffset;
            d[tag]=0xA9;d[tag+1]=sensor;d[tag+2]=power;return true;
        }
    } tuned{defaults};
    assert(session.save(blockBit(Hotend0),tuned)==Result::Ok);
    unsigned admissions=0,applies=0;
    bool allow=true;
    auto admit=[&](uint8_t id,uint32_t pending,const Patch* p,uint8_t count,float){
        assert(busy && id==Hotend0 && !pending && p && count>=1 && count<=2);
        ++admissions;return allow;
    };
    auto hostPublish=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t pending,const Patch* p,uint8_t count){
        assert(busy && id==Hotend0 && !pending && p && dev.ready());
        BlockDecoder decoder(id,data,n);
        if(count==2) {
            assert(p[1].pos==address(Field::F_PID_CALIBRATION_SLOT_0));
            assert(decoder.u8(Field::F_PID_CALIBRATION_SLOT_0)==0);
        } else {
            assert(p[0].pos==address(Field::F_E0_DRIVE_MAX));
            assert(decoder.u8(Field::F_PID_CALIBRATION_SLOT_0)==0xA9);
        }
        ++applies;return true;
    };
    const int32_t dmaxPos=address(Field::F_E0_DRIVE_MAX);
    const int32_t gainPos=address(Field::F_E0_PID_PGAIN);
    const int32_t capPos=address(Field::F_E0_PID_MAX);
    const int32_t bedPos=address(Field::F_NEW_BED_EMERGENCY_C);
    assert(session.hostEdit(dmaxPos,0,73,0,admit,hostPublish)==Result::Ok && admissions==1 && applies==1);
    writes=dev.programs;
    assert(session.hostEdit(dmaxPos,0,73,0,admit,hostPublish)==Result::Ok);
    assert(session.hostEdit(bedPos,0,90,0,admit,hostPublish)==Result::Ok);
    assert(session.hostEdit(bedPos,0,120,0,admit,hostPublish)==Result::ReadOnly);
    // Motor current is menu-owned. Host echo is harmless, any change
    // must stop before admission, writes or hardware publication.
    uint8_t currents[5];
    assert(session.read(MotorCurrent,currents,length(MotorCurrent),alerts)==Result::Ok);
    for(uint8_t axis=0;axis<3+NUM_EXTRUDER;++axis) {
        const int32_t pos=address(Field::F_RF_MOTOR_CURRENT)+axis;
        assert(session.hostEdit(pos,0,currents[axis],0,admit,hostPublish)==Result::Ok);
        assert(session.hostEdit(pos,0,currents[axis]^1,0,admit,hostPublish)==Result::ReadOnly);
        assert(session.hostEdit(pos+65536L,0,currents[axis]^1,0,admit,hostPublish)==Result::Invalid);
        assert(session.hostEdit(pos,1,currents[axis]^1,0,admit,hostPublish)==Result::Invalid);
    }
    assert(session.hostEdit(dmaxPos,0,256,0,admit,hostPublish)==Result::Invalid);
    assert(session.hostEdit(dmaxPos,0,0,0,admit,hostPublish)==Result::Invalid);
    assert(session.hostEdit(dmaxPos,256,73,0,admit,hostPublish)==Result::Invalid);
    assert(session.hostEdit(dmaxPos+65536L,0,73,0,admit,hostPublish)==Result::Invalid);
    assert(session.hostEdit(gainPos,3,0,NAN,admit,hostPublish)==Result::Invalid);
    // All fitted heater coefficients are report-only. Identical host
    // echoes remain harmless and changed values never reach publication.
    for(uint8_t slot=0;slot<=NUM_EXTRUDER;++slot) {
        const uint8_t id=slot==NUM_EXTRUDER?BedPid:Hotend0+slot;
        const Field first=slot==NUM_EXTRUDER?Field::F_BED_PID_PGAIN:shifted(Field::F_E0_PID_PGAIN,slot*SlotSize);
        assert(session.read(id,readback,length(id),alerts)==Result::Ok);
        BlockDecoder thermal(id,readback,length(id));
        for(uint8_t k=0;k<3;++k) {
            const Field field=shifted(first,k*4);
            const float value=thermal.f32(field);
            assert(session.hostEdit(address(field),3,0,value,admit,hostPublish)==Result::Ok);
            assert(session.hostEdit(address(field),3,0,value==1?2:1,admit,hostPublish)==Result::ReadOnly);
        }
    }
    assert(dev.programs==writes && admissions==1 && applies==1);
    assert(session.read(Hotend0,readback,length(Hotend0),alerts)==Result::Ok);
    const uint8_t cap=BlockDecoder(Hotend0,readback,length(Hotend0)).u8(Field::F_E0_PID_MAX)==80?81:80;
    allow=false;
    assert(session.hostEdit(capPos,0,cap,0,admit,hostPublish)==Result::AdmissionRejected);
    assert(dev.programs==writes && admissions==2 && applies==1);
    allow=true;
    assert(session.hostEdit(capPos,0,cap,0,admit,hostPublish)==Result::Ok && admissions==3 && applies==2);
    assert(session.read(Hotend0,readback,length(Hotend0),alerts)==Result::Ok);
    BlockDecoder finalThermal(Hotend0,readback,length(Hotend0));
    assert(finalThermal.f32(Field::F_E0_PID_PGAIN)==EXT0_HOTEND_PROFILE.pidPGain && !finalThermal.u8(Field::F_PID_CALIBRATION_SLOT_0));
    assert(finalThermal.u8(Field::F_E0_PID_MAX)==cap);
    assert(finalThermal.u8(Field::F_E0_DRIVE_MAX)==73);
    // M206 may disable an installed heater. Reject the gap before admission,
    // calibration revocation or EEPROM writes, and allow minimum active power.
    assert(session.hostEdit(capPos,0,0,0,admit,hostPublish)==Result::Ok);
    writes=dev.programs;
    for (uint8_t invalid : {1,39})
        assert(session.hostEdit(capPos,0,invalid,0,admit,hostPublish)==Result::Invalid);
    assert(admissions==4 && applies==3 && dev.programs==writes);
    assert(session.read(Hotend0,readback,length(Hotend0),alerts)==Result::Ok);
    assert(BlockDecoder(Hotend0,readback,length(Hotend0)).u8(Field::F_E0_PID_MAX)==0);
    assert(session.hostEdit(capPos,0,40,0,admit,hostPublish)==Result::Ok);
    // Physical busy fault cannot hang or be mistaken for successful readback.
    dev.stuck=true;const uint32_t started=dev.clock;writes=dev.programs;
    assert(session.restore(defaults,state)==Result::TransportFault);
    assert(dev.clock-started==20 && dev.programs==writes && !busy);
    dev.stuck=false;
    dev.irq=false;
    assert(session.restore(defaults,state)==Result::TransportFault && dev.programs==writes);
    dev.irq=true;
    {
        SessionGuard outer(busy);
        assert(outer.entered() && session.restore(defaults,state)==Result::Busy);
        assert(busy);
    }
    assert(!busy);
    ReadyByteIO<BusyDevice> out(dev);
    assert(out.read(0)==0xff && !out.good()); // never access legacy region
    printf("EEPROM ready wait / checked session: %u services, recursion blocked; PASS\\n",dev.services);
}
// The relocated/replaced records have an independent, literal schema-6
// factory oracle. Do not derive their expected bytes from the provider, field
// enum, current defaults macros or decoder. Supported targets use little-endian
// IEEE binary32 (also required by the production factory provider).
static bool exactFactory6(uint8_t id,const uint8_t* payload,uint8_t n) {
    const uint16_t profile=configuredProfile();
    const bool dual=profile==0x0e20 || profile==0x0f20;
    const bool v2=profile==0x0f20;
    const bool rf1000=profile==0x0d10;
    assert(rf1000 || dual || profile==0x0e10 || profile==0x0e11);
    assert(NUM_EXTRUDER==(dual?2:1));
    switch(id) {
    case 1: {
        const float geometry[]={152.38f,1280.0f,
            rf1000?245.0f:v2?170.0f:dual?180.0f:230.0f,
            v2?290.0f:245.0f,rf1000?195.0f:v2?185.0f:200.0f};
        return n==21 && !memcmp(payload,geometry,4) && payload[4]==5
            && !memcmp(payload+5,geometry+1,16);
    }
    case 6: {
        const float steps=v2?256.0f:280.0f;
        const float calibration[]={steps,6000.0f,steps,6000.0f};
        return n==(dual?17:9) && payload[0]==5 && !memcmp(payload+1,calibration,n-1);
    }
    case 7: {
        const uint8_t wobble[7]={};
        return n==sizeof(wobble) && !memcmp(payload,wobble,n);
    }
    case 14: {
        // P7500 is literal little endian 0x1d4c; all retired bytes are zero.
        const uint8_t sense[]={180,0,0x4c,0x1d,0,0,0};
        return n==sizeof(sense) && !memcmp(payload,sense,n);
    }
    case 17: {
        const float motion[]={25.0f,12.0f,20.0f,0.0f,0.0f};
        return n==20 && !memcmp(payload,motion,n);
    }
    case 18: {
        const float motion[]={dual?25.0f:0.0f,dual?12.0f:0.0f,dual?20.0f:0.0f,
            dual?(v2?33.6f:33.9f):0.0f,dual&&!v2?0.1f:0.0f};
        return n==20 && !memcmp(payload,motion,n);
    }
    case 19: {
        const uint8_t expectedPorts[]={0,0,0,uint8_t(rf1000?0:2),0};
        return n==5 && !memcmp(payload,expectedPorts,n);
    }
    case 21:
        return n==2 && payload[0]==6 && payload[1]==6;
    default:assert(false);return false;
    }
}

static void factoryImageReplay() {
    uint32_t digest=2166136261UL;
    unsigned bytes=0,compactBytes=0,exactBytes=0,negative=0;
    // Pin record sizes independently of length(): no silently dropped bytes,
    // extra absent-tool calibration or surviving retired timeout records.
    const uint8_t sizes[]={0,21,24,8,26,5,uint8_t(NUM_EXTRUDER==2?17:9),7,
        20,20,19,1,8,4,7,12,6,20,20,5,3,2};
    const uint8_t changed[]={1,6,7,14,17,18,19,21};
    assert(Schema==6 && Last==21 && length(22)==0);
    for(float lift:{1.0f,0.3f,6.0f})
        for(unsigned idx:{0u,5u})
            for(bool xy:{false,true})
                for(bool fr:{false,true}) {
                    FactoryDefaults defaults(lift,idx);
                    uint8_t compact[Last+1][MaxPayload]={};
                    for(uint8_t id=1;id<=Last;++id) {
                        uint8_t guard[MaxPayload+2];
                        for(auto& b:guard)b=0xa7;
                        const uint8_t n=length(id);
                        assert(n==sizes[id]);
                        assert(defaults(id,guard+1,n));
                        assert(guard[0]==0xa7);
                        for(unsigned i=n+1;i<sizeof(guard);++i)assert(guard[i]==0xa7);
                        assert(validBlock(id,guard+1,n));
                        memcpy(compact[id],guard+1,n);
                        compactBytes+=n;
                    }
                    for(uint8_t id:changed) {
                        const uint8_t n=sizes[id];
                        uint8_t* const payload=compact[id];
                        assert(exactFactory6(id,payload,n));
                        exactBytes+=n;
                        // Every bit of each new/relocated payload is observed,
                        // including the absent tool and the replaced System.
                        for(uint8_t i=0;i<n;++i)for(uint8_t bit=0;bit<8;++bit) {
                            payload[i]^=uint8_t(1U<<bit);
                            assert(!exactFactory6(id,payload,n));
                            payload[i]^=uint8_t(1U<<bit);++negative;
                        }
                    }
                    // Historical independent byte oracle: reconstruct the
                    // old payload order explicitly, never accept it on-device.
                    // Geometry duplicated XY mode, padding, retired Z jog.
                    // Old tool blocks interleaved calibration and motion.
                    // Old Wobble occupied slot 17; panel settings slot 18.
                    for(uint8_t id=1;id<=Last;++id) {
                        uint8_t payload[MaxPayload]={};
                        uint8_t n=length(id);
                        if(id==1) {
                            n=29;memcpy(payload,compact[1],4);
                            memcpy(payload+4,payload,4); // historical Y default
                            memcpy(payload+8,compact[1]+5,16);
                            payload[24]=payload[25]=compact[1][4];
                            // Historic 0.01 mm jog at factory 1280 steps/mm.
                            payload[27]=13;
                        } else if(id==6 || id==7) {
                            const uint8_t t=id-6;
                            n=29;
                            if(t<NUM_EXTRUDER) {
                                memcpy(payload,compact[6]+1+8*t,4);
                                memcpy(payload+4,compact[17+t],8);
                                memcpy(payload+12,compact[6]+5+8*t,4);
                                // Historical L0 leaves bytes 16..19 zero.
                                // The current L20 is checked by exactFactory6.
                                memcpy(payload+20,compact[17+t]+12,8);
                            }
                            // Legacy had a mode even for the absent tool.
                            payload[28]=compact[6][0];
                        } else if(id==14) {
                            memcpy(payload,compact[id],n);
                            // Reconstruct the frozen historical defaults:
                            // P0, Digit Homing On and Digit CMP On. Current
                            // reserved zeros were checked above.
                            payload[2]=payload[3]=0;
                            payload[5]=payload[6]=1;
                        } else if(id==17) {
                            n=7;memcpy(payload,compact[7],n);
                        } else if(id==18) {
                            n=6;payload[0]=payload[1]=payload[2]=1;
                            payload[3]=3;payload[4]=xy;payload[5]=fr;
                        } else if(id==19) {
                            n=4; // Historical factory record contained four zero bytes.
                        } else if(id==21) {
                            // Pinned schema-5 configuration: MAX_INACTIVE_TIME
                            // 0 s, STEPPER_INACTIVE_TIME 600 s. Little endian ms.
                            // The schema-6 {6,6} bytes were checked above.
                            const uint8_t legacySystem[]={0,0,0,0,0xc0,0x27,0x09,0};
                            n=sizeof(legacySystem);memcpy(payload,legacySystem,n);
                        } else {
                            memcpy(payload,compact[id],n);
                        }
                        for(uint8_t i=0;i<n;++i) {
                            digest=(digest^payload[i])*16777619UL;
                            ++bytes;
                        }
                    }
                    // Normalize only the historical eight zero bytes at the
                    // end of each profile, to preserve the pinned oracle for
                    // all remaining factory defaults. No storage is accessed.
                    for (unsigned i=0;i<8;++i) digest*=16777619UL;
                }
    uint32_t expected=0;
    switch(configuredProfile()) {
    case 0x0d10:expected=0xfc281a3dUL;break;
    case 0x0e20:expected=0x15d67d55UL;break;
    case 0x0f20:expected=0x90eba785UL;break;
    case 0x0e10:
    case 0x0e11:expected=0x54c331adUL;break;
    default:assert(false);
    }
    assert(bytes==6600 && digest==expected);
    assert(compactBytes==24U*(NUM_EXTRUDER==2?255U:247U));
    assert(exactBytes==24U*(NUM_EXTRUDER==2?99U:91U) && negative==8*exactBytes);
    printf("Factory payload baseline: %u bytes match; schema 6: %u bytes, %u exact relocated/replaced bytes, %u rejected bit mutations; PASS\n",
        bytes,compactBytes,exactBytes,negative);
}
template<class T,class L,class H> static unsigned compareIntegerRange(int first,int last,L lo,H hi,bool (*range)(T,T,T)) {
    assert(float(T(lo))==float(lo) && float(T(hi))==float(hi));
    unsigned n=0;
    for(int i=first;i<=last;++i) {
        const T v=static_cast<T>(i);
        assert(range(v,T(lo),T(hi))==inRange(v,lo,hi));
        ++n;
    }
    return n;
}
static void integerRangeReplay() {
    unsigned n=0;
    n+=compareIntegerRange<uint16_t>(0,65535,3300,5000,rangeU16); // historical generic range oracle
    n+=compareIntegerRange<uint16_t>(0,65535,1,300,rangeU16);
    n+=compareIntegerRange<int16_t>(-32768,32767,-995,995,rangeI16);
    n+=compareIntegerRange<int8_t>(-128,127,-100,101,rangeI8);
    const uint8_t maxima[]=MOTOR_CURRENT_MAX;
    const uint8_t defaults[]=MOTOR_CURRENT_NORMAL;
    static_assert(sizeof(maxima)==5 && sizeof(defaults)==5, "five physical channels");
    assert(Drv8711::minimumCurrent==MOTOR_CURRENT_MIN);
    for(uint8_t axis=0;axis<5;++axis) {
        assert(Drv8711::maximumCurrent(axis)==maxima[axis]);
        assert(Drv8711::factoryCurrent(axis)==defaults[axis]);
        n+=compareIntegerRange<uint8_t>(0,255,MOTOR_CURRENT_MIN,maxima[axis],rangeU8);
    }
    n+=compareIntegerRange<uint8_t>(0,255,1,2,rangeU8);
    n+=compareIntegerRange<uint8_t>(0,255,1,5,rangeU8);
    n+=compareIntegerRange<uint8_t>(0,255,1,3,rangeU8);
    n+=compareIntegerRange<uint8_t>(0,255,1,7,rangeU8);
    assert(n==199168);
    printf("Integral settings bounds: %u cases match historical float comparison; PASS\n",n);
}
// Independent address/width oracle: preserve the old codec's byte order,
// full address domain and sticky invalid-read state, including padding.
static void codecReplay() {
    unsigned long reads=0;
    for(uint8_t id=1;id<=Last;++id) {
        uint8_t data[MaxPayload];
        for(uint8_t i=0;i<MaxPayload;++i)data[i]=uint8_t(137U+53U*i+17U*id);
        const uint8_t n=length(id);
        const uint32_t first=address(id)+PayloadOffset;
        for(uint32_t pos=0;pos<65536UL;++pos) {
            for(uint8_t width:{1,2,4}) {
                const bool valid=pos>=first && pos+width<=first+n;
                uint32_t expected=0;
                if(valid)for(uint8_t b=0;b<width;++b)expected|=uint32_t(data[pos-first+b])<<(8*b);
                BlockDecoder decoder(id,data,n);
                const Field f=static_cast<Field>(pos);
                const uint32_t actual=width==1?decoder.u8(f):width==2?decoder.u16(f):decoder.u32(f);
                assert(actual==expected && decoder.good()==valid);
                if(!valid) {
                    assert(decoder.u8(static_cast<Field>(first))==0);
                    assert(!decoder.good());
                }
                ++reads;
            }
        }
    }
    assert(reads==4128768UL);
    // Every 16-bit payload, with an independent byte pattern in the upper
    // word, covers all signed/unsigned bit patterns and fixed shifts.
    for(uint32_t value=0;value<65536UL;++value) {
        uint8_t data[4]={uint8_t(value),uint8_t(value>>8),uint8_t(~value),uint8_t((~value)>>8)};
        BlockDecoder decoder(EepromZones::ZOffset,data,4);
        const auto f=Field::F_RF_Z_OFFSET;
        assert(decoder.u8(f)==uint8_t(value));
        assert(decoder.u16(f)==uint16_t(value));
        assert(decoder.u32(f)==(value|((~value&0xFFFFUL)<<16)));
        assert(decoder.good());
    }
    puts("EEPROM codec: 4325376 address/width checks and 65536 payload checks; PASS");
}
// Current System menu preferences use two independent bytes. Historical
// schema-5 timeout tests remain pinned in Git; no old-format migration.
static void idlePreferenceSessionReplay(FactoryDefaults& defaults) {
    bool busy=false;BusyDevice dev(busy);Session<BusyDevice> session(dev,busy,configuredProfile());Inspection state;
    assert(session.restore(defaults,state)==Result::Ok);
    assert(session.acknowledge(AllAlerts)==Result::Ok);
    assert(session.commission(90)==Result::Ok);
    auto readSystem=[&](unsigned m,unsigned h) {
        uint8_t out[2]={0xff,0xff};uint32_t alerts=AllAlerts;
        assert(session.read(System,out,2,alerts)==Result::Ok);
        assert(out[0]==m && out[1]==h && !busy);
    };
    assert(length(System)==2);
    readSystem(6,6);
    const auto before=dev.bytes;const unsigned reads=dev.reads,writes=dev.programs;
    auto noAdmission=[](uint8_t,uint32_t,const Patch*,uint8_t,float)->bool{assert(false);return false;};
    auto noPublish=[](uint8_t,const uint8_t*,uint8_t,uint32_t,const Patch*,uint8_t)->bool{assert(false);return false;};
    unsigned denied=0;
    for(int32_t pos=0x0aa3;pos<=0x0aae;++pos)for(int32_t wire=0;wire<5;++wire)
        for(int32_t v:{INT32_MIN,int32_t(-1),int32_t(0),int32_t(1),int32_t(72),int32_t(73),int32_t(3600000),INT32_MAX}) {
            assert(hostAccess(pos,uint8_t(wire))==HostAccess::Unknown);
            assert(session.hostEdit(pos,wire,v,1.0f,noAdmission,noPublish)==Result::Invalid);++denied;
        }
    assert(dev.bytes==before&&dev.reads==reads&&dev.programs==writes&&!busy);
    unsigned invalid=0;
    for(Field f:{Field::F_MOTOR_IDLE_QUANTA,Field::F_HEAT_IDLE_QUANTA}) {
        for(uint32_t v:{73u,255u,256u,65536u,0x7fffffffu,0xffffffffu}) {
            const Patch bad{address(f),1,v};
            assert(session.patch(&bad,1)==Result::Invalid);++invalid;
        }
        for(uint8_t width:{uint8_t(0),uint8_t(2),uint8_t(4)}) {
            const Patch bad{address(f),width,17};
            assert(session.patch(&bad,1)==Result::Invalid);++invalid;
        }
    }
    assert(dev.bytes==before&&dev.reads==reads&&dev.programs==writes&&!busy);
    // Real durable transaction, including no-op and isolation of the other preference.
    unsigned writesValid=0,publications=0,expectM=6,expectH=6;
    auto publish=[&](uint8_t id,const uint8_t* d,uint8_t n,uint32_t alerts,const Patch*,uint8_t count){
        assert(busy&&id==System&&n==2&&!alerts&&count==1);
        assert(d[0]==expectM&&d[1]==expectH&&dev.ready());++publications;return true;
    };
    for(bool motor:{true,false})for(unsigned v=0;v<=72;++v) {
        if(motor)expectM=v;else expectH=v;
        const Patch p=Patch::byte(motor?Field::F_MOTOR_IDLE_QUANTA:Field::F_HEAT_IDLE_QUANTA,uint8_t(v));
        assert(session.patchAndPublish(&p,1,publish)==Result::Ok);++writesValid;
        readSystem(expectM,expectH);
        const auto image=dev.bytes;const auto written=dev.programs;
        assert(session.patchAndPublish(&p,1,publish)==Result::Ok);
        assert(dev.bytes==image && dev.programs==written && !busy);
    }
    assert(writesValid==146&&publications==292);
    for(unsigned invalidField=0;invalidField<2;++invalidField) {
        // Raw current-schema CRC-valid payload bypasses the menu validation.
        struct BadSystem { unsigned field; bool operator()(uint8_t id,uint8_t* d,uint8_t n){assert(id==System&&n==2);d[0]=23;d[1]=41;d[field]=73;return true;} } bad{invalidField};
        {
            SessionGuard guard(busy);assert(guard.entered());ReadyByteIO<BusyDevice> io(dev);Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
            assert(raw.commit(blockBit(System),bad));auto st=raw.inspect();assert(!st.invalid&&semanticInvalid(raw,st)==blockBit(System));
        }
        unsigned consumers=0;auto consume=[&](uint8_t,const uint8_t*,uint8_t,uint32_t){++consumers;return true;};
        assert(session.load(consume,state)==Result::NeedsRecovery&&!consumers);
        assert(session.restore(defaults,state)==Result::Ok);
        assert(state.alerts==blockBit(System));readSystem(6,6);
        uint8_t cutoff=0;uint32_t alerts=0;
        assert(session.read(BedSafety,&cutoff,1,alerts)==Result::Ok&&cutoff==90);
        assert(session.acknowledge(blockBit(System))==Result::Ok);
    }
    printf("System actual Session: %u host denials before I/O, %u invalid internal patches, %u valid edits + %u no-op replays, 2 semantic recoveries PASS\n",denied,invalid,writesValid,writesValid);
}
// The retired byte is inert on load and absent from host/internal patch
// admission. Exercise all raw values through actual CRC-valid records,
// checked Session and source-extracted live decoder without rewriting them.
static void retiredDigitCmpSessionReplay(FactoryDefaults& defaults) {
    assert(Schema==6 && SenseOffset==14 && length(SenseOffset)==7);
    assert(address(Field::ReservedDigitCmp)==0x09c9 && fieldWidth(0x09c9)==0);
    bool busy=false;
    BusyDevice dev(busy);
    Session<BusyDevice> session(dev,busy,configuredProfile());
    Inspection state;
    assert(session.restore(defaults,state)==Result::Ok);
    assert(session.acknowledge(AllAlerts)==Result::Ok);
    assert(session.commission(90)==Result::Ok);
    auto readSense=[&](uint8_t expected,uint16_t p,uint16_t cap) {
        uint8_t payload[7]={};uint32_t alerts=AllAlerts;
        assert(session.read(SenseOffset,payload,sizeof(payload),alerts)==Result::Ok);
        assert(payload[0]==uint8_t(cap) && payload[1]==uint8_t(cap>>8));
        assert(payload[2]==uint8_t(p) && payload[3]==uint8_t(p>>8));
        assert(!payload[4] && !payload[5] && payload[6]==expected && !busy);
    };
    readSense(0,7500,180);
    const auto pristine=dev.bytes;const auto reads=dev.reads,writes=dev.programs;
    auto noAdmission=[](uint8_t,uint32_t,const Patch*,uint8_t,float)->bool{assert(false);return false;};
    auto noPublish=[](uint8_t,const uint8_t*,uint8_t,uint32_t,const Patch*,uint8_t)->bool{assert(false);return false;};
    for(int32_t wire=0;wire<5;++wire)for(int32_t value=0;value<=255;++value) {
        assert(hostAccess(0x09c9,uint8_t(wire))==HostAccess::Unknown);
        assert(session.hostEdit(0x09c9,wire,value,1.0f,noAdmission,noPublish)==Result::Invalid);
    }
    for(unsigned value=0;value<=255;++value) {
        const Patch denied=Patch::byte(Field::ReservedDigitCmp,uint8_t(value));
        assert(session.patch(&denied,1)==Result::Invalid);
    }
    assert(dev.bytes==pristine && dev.reads==reads && dev.programs==writes && !busy);
    Printer::digitCompensation.setFlowProfile({1200,4200,-35,-42});
    LiveSettings live;
    unsigned publications=0;
    auto consume=[&](uint8_t id,const uint8_t* d,uint8_t n,uint32_t alerts) {
        assert(busy);
        if(id!=SenseOffset)return true;
        ++publications;
        return live.applyBlock(id,d,n,alerts);
    };
    auto checkLive=[&](uint16_t p,uint16_t cap) {
        const auto stored=Printer::senseOffsetControl.storedLimits();
        assert(stored.thresholdDigits==p && stored.maxMicrometers==cap);
        const auto flow=Printer::digitCompensation.flowProfile();
        assert(flow.minDigits==1200 && flow.maxDigits==4200 && flow.extrusionPercent==-35 && flow.speedPercent==-42);
        assert(Printer::digitCompensation.extrusionFactor()==1 && Printer::digitCompensation.feedrateFactor()==1);
        assert(!Printer::digitCompensation.intervalScale());
    };
    struct RawSense {
        uint16_t p;uint8_t retired;
        bool operator()(uint8_t id,uint8_t* data,uint8_t n) {
            assert(id==SenseOffset && n==7);
            const uint8_t raw[]={120,0,uint8_t(p),uint8_t(p>>8),0,0,retired};
            memcpy(data,raw,n);return true;
        }
    };
    for(unsigned value=0;value<=255;++value) {
        RawSense incoming{9000,uint8_t(value)};
        {
            SessionGuard guard(busy);assert(guard.entered());
            ReadyByteIO<BusyDevice> io(dev);
            Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
            assert(raw.commit(blockBit(SenseOffset),incoming));
            const auto checked=raw.inspect();
            assert(!checked.invalid && !semanticInvalid(raw,checked));
        }
        const auto image=dev.bytes;const auto programs=dev.programs;
        for(unsigned reload=0;reload<2;++reload) {
            assert(Printer::senseOffsetControl.publishStoredLimits(7500,180));
            assert(session.restore(defaults,state,false)==Result::Ok);
            assert(recoveryPlan(state).kind==RecoveryKind::None && !state.alerts);
            assert(session.load(consume,state)==Result::Ok);
            checkLive(9000,120);readSense(uint8_t(value),9000,120);
            assert(dev.bytes==image && dev.programs==programs && !busy);
        }
    }
    assert(publications==512);
    // P0 remains invalid independently of a formerly valid On byte.
    RawSense old{0,1};
    {
        SessionGuard guard(busy);assert(guard.entered());
        ReadyByteIO<BusyDevice> io(dev);
        Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
        assert(raw.commit(blockBit(SenseOffset),old));
        const auto before=raw.inspect();
        assert(!before.invalid && semanticInvalid(raw,before)==blockBit(SenseOffset));
        const auto plan=recoveryPlan(before,blockBit(SenseOffset));
        assert(plan.kind==RecoveryKind::Repair && plan.mask==blockBit(SenseOffset));
    }
    assert(session.load(consume,state)==Result::NeedsRecovery && publications==512);
    assert(session.restore(defaults,state,false)==Result::Ok);
    assert(state.alerts==blockBit(SenseOffset));
    assert(session.load(consume,state)==Result::Ok && publications==513);
    checkLive(7500,180);readSense(0,7500,180);
    uint8_t cutoff=0;uint32_t alerts=AllAlerts;
    assert(session.read(BedSafety,&cutoff,1,alerts)==Result::Ok && cutoff==90);
    assert(session.acknowledge(blockBit(SenseOffset))==Result::Ok);
    // Explicit reset canonicalizes the retired byte together with P/cap.
    RawSense beforeReset{9000,255};
    {
        SessionGuard guard(busy);assert(guard.entered());
        ReadyByteIO<BusyDevice> io(dev);
        Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
        assert(raw.commit(blockBit(SenseOffset),beforeReset));
    }
    assert(session.restore(defaults,state,true)==Result::Ok);
    assert(state.alerts==AllAlerts);
    assert(session.load(consume,state)==Result::Ok && publications==514);
    checkLive(7500,180);readSense(0,7500,180);
    puts("Retired Digit CMP actual Session: all256 bytes inert,512 write-free reloads,1280 host/256 patch denials before I/O, invalid-P0 repair and reset PASS");
}

int main(){
    codecReplay();
    factoryImageReplay();
    integerRangeReplay();
    FactoryDefaults defaults(1.0f,5);
    advancePersistenceReplay(defaults);
    retiredDigitCmpSessionReplay(defaults);
    sessionReplay(defaults);
    idlePreferenceSessionReplay(defaults);
    preheatRecoveryReplay(defaults);
    xyRecoveryReplay(defaults);
    caseFanPersistenceReplay(defaults);
    menuRuntimeReplay(defaults);
    Memory io;Storage<Memory> store(io,configuredProfile());
    assert(store.initialize(defaults));
    const auto state=store.inspect();
    assert(state.headerValid && state.masterValid && state.clean && !state.invalid && state.alerts==blockBit(BedSafety));
    for(uint8_t id=1;id<=Last;++id){
        const uint8_t n=length(id);
        uint8_t guard[MaxPayload+2];for(auto& b:guard)b=0xa7;
        assert(defaults(id,guard+1,n));
        assert(guard[0]==0xa7 && guard[n+1]==0xa7);
        uint8_t actual[MaxPayload];
        assert(store.readBlock(id,actual,n));
        for(uint8_t i=0;i<n;++i) assert(actual[i]==guard[i+1]);
        assert(validBlock(id,actual,n));
    }
    uint8_t block[MaxPayload];
    assert(store.readBlock(Geometry,block,length(Geometry)));
    BlockDecoder geom(Geometry,block,length(Geometry));
    assert(geom.f32(Field::F_XYAXIS_STEPS_PER_MM)==float(XYAXIS_STEPS_PER_MM));
    assert(geom.f32(Field::F_Z_LENGTH)==float(Z_MAX_LENGTH));
    assert(length(Geometry)==21 && !fieldWidth(0x083c) && !fieldWidth(0x083e));
    assert(geom.good());
    assert(store.readBlock(Hotend0,block,length(Hotend0)));
    BlockDecoder h0(Hotend0,block,length(Hotend0));
    assert(h0.f32(Field::F_E0_PID_PGAIN)==EXT0_HOTEND_PROFILE.pidPGain);
    assert(h0.u8(Field::F_E0_DRIVE_MAX)==EXT0_HOTEND_PROFILE.pidDriveMax);
    assert(h0.u8(Field::F_E0_SENSOR_TYPE)==EXT0_TEMPSENSOR_TYPE);
    assert(h0.u8(Field::F_PID_CALIBRATION_SLOT_0)==0);
    assert(store.readBlock(Hotend1,block,length(Hotend1)));
    BlockDecoder h1(Hotend1,block,length(Hotend1));
#if NUM_EXTRUDER > 1
    assert(h1.u8(Field::F_E1_SENSOR_TYPE)==EXT1_TEMPSENSOR_TYPE);
    assert(h1.f32(Field::F_E1_PID_PGAIN)==EXT1_HOTEND_PROFILE.pidPGain);
#else
    for(uint8_t i=0;i<length(Hotend1);++i)assert(block[i]==0);
#endif
    assert(store.readBlock(BedSafety,block,1) && block[0]==0 && !state.eligible(BedSafety));
    assert(store.readBlock(Preheat,block,length(Preheat)));
    BlockDecoder preheat(Preheat,block,length(Preheat));
    assert(preheat.u16(Field::F_RF_PREHEAT_B_BED)==PREHEAT_B_BED_C);
    assert(store.readBlock(System,block,length(System)));
    BlockDecoder system(System,block,length(System));
    assert(length(System)==2 && system.u8(Field::F_MOTOR_IDLE_QUANTA)==6);
    assert(system.u8(Field::F_HEAT_IDLE_QUANTA)==6);
    for(uint16_t pos=0x0AA5;pos<=0x0AAE;++pos)assert(fieldWidth(pos)==0);
    assert(store.readBlock(Ports,block,length(Ports)));
    BlockDecoder light(Ports,block,length(Ports));
    assert(length(Ports)==5 && light.u8(Field::F_RF_CASE_LIGHT_MODE)==CASE_LIGHTS_DEFAULT_ON);
    for(uint16_t pos=0x0A67;pos<=0x0A76;++pos)assert(fieldWidth(pos)==0);
    if(X44_PIN >= 0 && HOTEND_COOLER_USES_PIN(X44_PIN)) {
        assert(configuredProfile()&1);assert(light.u8(Field::F_RF_FET2_MODE)==0);
    }
    else assert(!(configuredProfile()&1));
    // Even CRC-valid values are not automatically safe. Test the actual
    // policy using complete board-specific payloads and an altered field.
    const auto rejected=[&](uint8_t id,Field field,uint32_t bits,uint8_t width) {
        uint8_t data[MaxPayload];
        const uint8_t n=length(id);
        assert(defaults(id,data,n) && validBlock(id,data,n));
        const uint8_t offset=address(field)-address(id)-PayloadOffset;
        assert(offset+width<=n);
        for(uint8_t i=0;i<width;++i) data[offset+i]=uint8_t(bits>>(8*i));
        assert(!validBlock(id,data,n));
    };
    rejected(Geometry,Field::F_XYAXIS_STEPS_PER_MM,0,4);
    rejected(Geometry,Field::F_XYAXIS_STEPS_PER_MM,1,4); // subnormal binary32
    const auto floatBits=[](float v){uint32_t bits;memcpy(&bits,&v,4);return bits;};
    rejected(Geometry,Field::F_XYAXIS_STEPS_PER_MM,floatBits(700000.0f),4);
    rejected(Geometry,Field::F_ZAXIS_STEPS_PER_MM,floatBits(65536.0f),4);
    rejected(Geometry,Field::F_ZAXIS_STEPS_PER_MM,floatBits(65536.0f/Z_ENDSTOP_DRIVE_OVER+1.0f),4);
    rejected(Geometry,Field::F_XYAXIS_STEPS_PER_MM,0x7FC00000UL,4);
    rejected(Geometry,Field::F_Z_LENGTH,0x7F800000UL,4);
    for(unsigned mode=0;mode<256;++mode) {
        for(uint8_t block : {uint8_t(Geometry),uint8_t(ECalibration)}) {
            uint8_t data[MaxPayload];
            const uint8_t n=length(block);
            assert(defaults(block,data,n));
            data[block==Geometry?4:0]=uint8_t(mode);
            assert(validBlock(block,data,n)==(mode>=4 && mode<=6));
        }
    }
    rejected(Feedrates,Field::F_X_HOMING_FEEDRATE_PRINT,0x447A0000UL,4);
    rejected(Jerk,Field::F_MAX_ZJERK,0,4);
    rejected(Acceleration,Field::F_X_MAX_ACCEL,0,4);
    // Retired word remains covered by the block CRC but has no semantic
    // effect. Every possible old payload is accepted with valid acceleration.
    {
        uint8_t data[MaxPayload];
        const uint8_t n=length(Acceleration);
        assert(n==26 && defaults(Acceleration,data,n));
        const uint16_t pos=address(Field::ReservedPacking);
        const uint8_t off=pos-address(Acceleration)-PayloadOffset;
        assert(off==24 && data[off]==uint8_t(3300) && data[off+1]==uint8_t(3300>>8));
        for(uint32_t value=0;value<=65535;++value) {
            data[off]=uint8_t(value);data[off+1]=uint8_t(value>>8);
            assert(validBlock(Acceleration,data,n));
        }
        for(uint16_t p=pos;p<pos+2;++p) {
            assert(!fieldWidth(p));
            for(uint8_t wire=0;wire<5;++wire)assert(hostAccess(p,wire)==HostAccess::Unknown);
        }
    }
    rejected(MotorCurrent,Field::F_RF_MOTOR_CURRENT,255,1);
    rejected(ECalibration,Field::F_E0_STEPS_PER_MM,0xBF800000UL,4);
    rejected(ECalibration,Field::F_E0_STEPS_PER_MM,1,4);
    rejected(ECalibration,Field::F_E0_STEPS_PER_MM,floatBits(0.25f),4);
    rejected(ECalibration,Field::F_E0_STEPS_PER_MM,floatBits(65535.5f/DEFAULT_MANUAL_MM_E),4);
    rejected(ECalibration,Field::F_E0_MAX_ACCELERATION,1,4);
    // 9999 steps/mm was already offered by the old UI. Verify that a
    // representable retrofit no longer conflicts with EEPROM policy.
    {
        uint8_t data[MaxPayload];
        const uint8_t n=length(ECalibration);
        assert(defaults(ECalibration,data,n));
        const uint32_t raw=floatBits(9999.0f);
        const uint8_t off=address(Field::F_E0_STEPS_PER_MM)-address(ECalibration)-PayloadOffset;
        for(uint8_t i=0;i<4;++i)data[off+i]=uint8_t(raw>>(8*i));
        assert(validBlock(ECalibration,data,n));
    }
    rejected(Extruder0Motion,Field::F_E0_ADVANCE_L,0x41200000UL,4);
    // Independent historical ID oracle against actual persisted-block validation.
    // Keep retired IDs 5–7, the disabled sentinel and the amplifier IDs distinct.
    for (unsigned type=0; type<256; ++type) {
        const bool expected = type<=4 || (type>=8 && type<=14) || type==53 || type==60 || type==100;
        assert(sensorSupported(uint8_t(type)) == expected);
        for (uint8_t id : {uint8_t(Hotend0), uint8_t(Hotend1), uint8_t(BedPid)}) {
            if (id==Hotend1 && NUM_EXTRUDER==1) continue;
            uint8_t data[MaxPayload];
            const uint8_t n=length(id);
            assert(defaults(id,data,n));
            const Field field=id==BedPid ? Field::F_RF_HEATED_BED_SENSOR_TYPE
                : shifted(Field::F_E0_SENSOR_TYPE,(id-Hotend0)*SlotSize);
            data[address(field)-address(id)-PayloadOffset]=uint8_t(type);
            assert(validBlock(id,data,n)==expected);
        }
    }
    rejected(Hotend0,Field::F_E0_SENSOR_TYPE,255,1);
    rejected(Hotend0,Field::F_E0_PID_IGAIN,0,4);
    rejected(Hotend0,Field::F_PID_CALIBRATION_SLOT_0,0xA9,1);
    rejected(BedPid,Field::F_BED_PID_MAX,39,1);
    rejected(BedSafety,Field::F_NEW_BED_EMERGENCY_C,151,1);
    rejected(Preheat,Field::F_RF_PREHEAT_A_BED,141,2);
    rejected(EepromZones::ZOffset,Field::F_RF_Z_OFFSET,10001,4);
    rejected(SenseOffset,Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,301,2);
    for(uint16_t p:{0,1,499,11001,65535})
        rejected(SenseOffset,Field::F_RF_MOD_SENSEOFFSET_DIGITS,p,2);
    rejected(Pressure,Field::F_RF_EMERGENCYZSTOPDIGITSMAX,0,2);
    rejected(Pressure,Field::F_RF_EMERGENCYPAUSEDIGITSMIN,32767,4);
    rejected(Scan,Field::F_RF_MOD_ZOS_SCAN_POINT_Y,255,1);
    rejected(Wobble,Field::F_RF_MOD_WOBBLE_FIX_AMPX,1000,2);
    rejected(Ports,Field::F_RF_CASE_LIGHT_MODE,2,1);
    rejected(PartFan,Field::F_RF_PART_FAN_PWM_MIN,255,1);
    rejected(PartFan,Field::F_RF_PART_FAN_PWM_MIN,0,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,4,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,5,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,6,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,8,1);
    rejected(System,Field::F_MOTOR_IDLE_QUANTA,73,1);
    rejected(System,Field::F_HEAT_IDLE_QUANTA,73,1);
    using PreheatHeater = PreheatProfiles::Heater;
    assert(PreheatProfiles::validStoredTemperature(100,PreheatHeater::Bed)); // preference, not permission
    assert(PreheatProfiles::validStoredTemperature(33,PreheatHeater::Bed)
        && PreheatProfiles::validStoredTemperature(45,PreheatHeater::Bed)
        && !PreheatProfiles::validStoredTemperature(32,PreheatHeater::Bed));
    // Exercise the real complete-block validator, not just its new helper.
    // The old unsigned-word acceptance oracle deliberately retains 140.
    for (Field field : {Field::F_RF_PREHEAT_A_BED,Field::F_RF_PREHEAT_B_BED,
                        Field::F_RF_PREHEAT_A_HOTEND,Field::F_RF_PREHEAT_B_HOTEND}) {
        const bool bed=field==Field::F_RF_PREHEAT_A_BED || field==Field::F_RF_PREHEAT_B_BED;
        const int32_t minimum=bed?UI_SET_MIN_HEATED_BED_TEMP:UI_SET_MIN_EXTRUDER_TEMP;
        const int32_t maximum=bed?140
            :EXPECTED_PREHEAT_MAX;
        uint8_t data[MaxPayload];
        const uint8_t n=length(Preheat);
        assert(defaults(Preheat,data,n));
        const auto offset=address(field)-address(Preheat)-PayloadOffset;
        assert(offset+1<n);
        for (int32_t raw=0;raw<=65535;++raw) {
            data[offset]=uint8_t(raw);
            data[offset+1]=uint8_t(raw>>8);
            const bool expected=raw==0 || (raw>=minimum && raw<=maximum);
            assert(validBlock(Preheat,data,n)==expected);
        }
    }
    std::puts("Preheat: exhaustive unsigned words for all four persisted fields PASS");
    // Store can contain a CRC-correct but semantically invalid payload.
    // The higher-level policy must discover this before applying it.
    struct InvalidProvider {
        FactoryDefaults& defaults;
        bool operator()(uint8_t id,uint8_t* data,uint8_t n) {
            if(!defaults(id,data,n)) return false;
            if(id==Feedrates) for(uint8_t a=0;a<4;++a) data[a]=0;
            return true;
        }
    } invalidProvider{defaults};
    assert(store.commit(blockBit(Feedrates),invalidProvider));
    const auto structural=store.inspect();
    assert(!structural.invalid && structural.masterValid);
    assert(semanticInvalid(store,structural)==blockBit(Feedrates));
    assert(store.repair(blockBit(Feedrates),defaults));
    assert(!semanticInvalid(store,store.inspect()));
    // Invalid block length and field/overlap are rejected, not a partial
    // provider silently completing an otherwise CRC-valid record.
    assert(!defaults(Admin,block,1) && !defaults(Geometry,block,1));
    BlockEncoder invalid(Geometry,block,length(Geometry));
    invalid.u32(static_cast<Field>(0x0AC3),0);assert(!invalid.complete());
    BlockEncoder overlap(BedSafety,block,1);
    overlap.u8(Field::F_NEW_BED_EMERGENCY_C,0);assert(overlap.complete());
    overlap.u8(Field::F_NEW_BED_EMERGENCY_C,0);assert(!overlap.complete());
    // M205/M206 use one inventory, including actual fitted-tool and
    // output ownership restrictions. No metadata, padding, old address,
    // alternate wire type or interior byte is accepted.
    uint8_t typeAt[4096]={};
    uint8_t accessAt[4096]={};
    unsigned fields=0;
#define EEPROM_HOST_FIELD(type,start,label,digits,writable) do { \
        const uint16_t pos=(start);const uint8_t id=blockOf(pos); \
        const uint8_t width=(type)==0?1:(type)==1?2:4; \
        assert(id && id<=Last && pos>=address(id)+PayloadOffset); \
        assert(pos+width<=address(id)+PayloadOffset+length(id)); \
        assert(!typeAt[pos]);typeAt[pos]=(type)+1; \
        accessAt[pos]=uint8_t((writable)?HostAccess::Writable:HostAccess::ReadOnly); \
        ++fields; \
    } while(false)
#include "EepromZoneHostFields.h"
#undef EEPROM_HOST_FIELD
    for(int32_t pos=0;pos<4096;++pos)
        for(uint8_t wire=0;wire<5;++wire) {
            const auto expected=typeAt[pos]==wire+1
                ? static_cast<HostAccess>(accessAt[pos]):HostAccess::Unknown;
            assert(hostAccess(pos,wire)==expected);
        }
    assert(hostAccess(-1,0)==HostAccess::Unknown);
    assert(hostAccess(65536L+address(Field::F_NEW_BED_EMERGENCY_C),0)==HostAccess::Unknown);
    assert(hostAccess(address(Field::F_NEW_BED_EMERGENCY_C),0)==HostAccess::ReadOnly);
    // Former panel byte/wire keys must not alias new float fields.
    assert(address(Extruder1Motion)==0x0A40 && length(Extruder1Motion)==20);
    for(uint16_t pos=0x0A40;pos<0x0A60;++pos) {
        for(uint8_t wire=0;wire<3;++wire)
            assert(hostAccess(pos,wire)==HostAccess::Unknown);
        assert((fieldWidth(pos)==4)==(pos>=0x0A43 && pos<=0x0A53 && (pos-0x0A43)%4==0));
    }
    // Removed slot stays outside the host and internal field inventories.
    for (uint16_t pos=0x0AC0;pos<0x0AE0;++pos) {
        assert(!fieldWidth(pos));
        for (uint8_t wire=0;wire<5;++wire)
            assert(hostAccess(pos,wire)==HostAccess::Unknown);
    }
    assert(length(22)==0 && !(Active&blockBit(22)));
    for(uint8_t axis=0;axis<5;++axis) {
        const auto access=hostAccess(address(Field::F_RF_MOTOR_CURRENT)+axis,0);
        assert(access==(axis<3+NUM_EXTRUDER?HostAccess::ReadOnly:HostAccess::Unknown));
    }
    assert(hostAccess(address(Field::F_PID_CALIBRATION_SLOT_0),0)==HostAccess::Unknown);
#if NUM_EXTRUDER == 1
    assert(!fieldWidth(0x08CC) && !fieldWidth(0x08D0));
    assert(hostAccess(0x08CC,3)==HostAccess::Unknown && hostAccess(0x08D0,3)==HostAccess::Unknown);
#endif
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
    if(HOTEND_COOLER_USES_PIN(X44_PIN))
        assert(hostAccess(address(Field::F_RF_FET2_MODE),0)==HostAccess::ReadOnly);
#endif
    printf("New EEPROM host whitelist: %u fields, 20480 address/type cases; PASS\\n",fields);
    printf("EEPROM zone factory profile %04x: all 21 blocks initialized; PASS\n",unsigned(configuredProfile()));
}
