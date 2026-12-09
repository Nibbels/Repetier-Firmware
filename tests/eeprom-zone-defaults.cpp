// Run with the same four board/retrofit flags as the legacy storage replay.
#include <cassert>
#include <cstdio>
#include <array>
#include <cstdint>
#include <initializer_list>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneStorage.h"
#include "EepromZoneHostAccess.h"
#include "EepromZoneValidation.h"
#include "EepromZoneSession.h"
using namespace EepromZones;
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
    unsigned programs=0, services=0, nestedRejected=0;
    explicit BusyDevice(bool& busy):owner(busy) {bytes.fill(0xff);}
    bool foreground() const {return irq;}
    bool ready() const {return !stuck && int32_t(clock-readyAt)>=0;}
    uint32_t now() const {return clock;}
    uint8_t readReady(uint16_t pos){assert(ready() && irq);return bytes[pos];}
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
bool blockAll=false, locked=false;
struct Job {
    bool fault=false,busy=false;
    bool isBusy()const{return busy;}
    bool commandsBlocked()const{return fault;}
    bool emergencyLocked()const{return fault;}
} printJob;
struct Pause {bool isPaused()const{return false;}} pause;
bool needsCMPwait(){return false;}
void lockMovement(){locked=true;}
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
    static bool autotuneActive(){return false;}
};
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
TemperatureController simulatedHeaters[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
TemperatureController& heatedBedController=simulatedHeaters[NUM_EXTRUDER];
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
static struct {void dismissRecoveryDialog(){assert(!outputsAdmitted&&Printer::blockAll);}} uid;
#include "runtime-menu.inc"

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
    auto noAdmission=[](uint8_t,uint32_t,const Patch*,uint8_t)->bool {assert(false);return false;};
    auto noPublish=[](uint8_t,const uint8_t*,uint8_t,uint32_t,const Patch*,uint8_t)->bool {assert(false);return false;};
    assert(session.hostEdit(address(Field::F_ZAXIS_STEPS_PER_MM),3,0,2.0f,noAdmission,noPublish)==Result::Invalid);
    assert(dev.programs==writes&&!busy);
    // A valid older schema-5 record must not cause recommissioning or
    // writes merely because its former preference is no longer live.
    for(uint8_t oldValue : {uint8_t(1),uint8_t(2),uint8_t(3),uint8_t(255)}) {
        struct OldRecord {
            uint8_t value;
            bool operator()(uint8_t id,uint8_t* data,uint8_t n) {
                assert(id==Reserved18 && n==6);
                const uint8_t oldBytes[]={1,1,1,value,0,1};
                memcpy(data,oldBytes,sizeof(oldBytes));return true;
            }
        } old{oldValue};
        {
            ReadyByteIO<BusyDevice> io(dev);
            Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
            SessionGuard guard(busy);
            assert(raw.commit(blockBit(Reserved18),old));
        }
        const auto image=dev.bytes;
        writes=dev.programs;
        assert(session.restore(defaults,state)==Result::Ok);
        assert(state.alerts==AllAlerts && dev.bytes==image && dev.programs==writes);
        count=0;
        assert(session.load(consumer,state)==Result::Ok && count==Last);
        const Patch retired=Patch::byte(static_cast<Field>(0x0A46),oldValue);
        assert(session.patch(&retired,1)==Result::Invalid && dev.bytes==image && dev.programs==writes);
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
        plan=recoveryPlan(before,blockBit(Geometry)|blockBit(Lighting));
        assert(plan.kind==RecoveryKind::Reset);
    }
    count=0;
    assert(session.load(consumer,state)==Result::NeedsRecovery && !count);
    assert(session.restore(defaults,state)==Result::Ok);
    {
        uint8_t lighting[MaxPayload];uint32_t alerts=0;
        assert(session.read(Lighting,lighting,length(Lighting),alerts)==Result::Ok);
        assert(BlockDecoder(Lighting,lighting,length(Lighting)).u8(Field::F_RF_CASE_LIGHT_MODE)==preferenceValue);
    }
    // Restore exact factory preference for the existing replay below.
    uint8_t lightingDefault[MaxPayload];assert(defaults(Lighting,lightingDefault,length(Lighting)));
    const Patch resetPreference=Patch::byte(Field::F_RF_CASE_LIGHT_MODE,
        BlockDecoder(Lighting,lightingDefault,length(Lighting)).u8(Field::F_RF_CASE_LIGHT_MODE));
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
        if(id==Lighting) assert(d.u8(Field::F_RF_CASE_LIGHT_MODE)==preferenceValue);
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
    // Early UART selection is read-only and validates the complete system
    // block and global commit state. An unrelated raw payload error is
    // not silently blessed; full boot inspection still finds it.
    uint8_t readback[MaxPayload];uint32_t alerts=AllAlerts;
    writes=dev.programs;
    assert(session.read(System,readback,length(System),alerts)==Result::Ok && !alerts);
    BlockDecoder systemRead(System,readback,length(System));
    assert(systemRead.u32(Field::F_MAX_INACTIVE_TIME)==uint32_t(MAX_INACTIVE_TIME)*1000 && dev.programs==writes);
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
    auto admit=[&](uint8_t id,uint32_t pending,const Patch* p,uint8_t count){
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
// Byte-exact baseline captured from the pre-compaction factory provider,
// including all constant blocks and varying runtime-provided defaults.
// Retired jog bytes are independently checked and reconstructed for the oracle.
// Schema 5 has one X24 carrier byte; compare against the pinned X24 factory image.
static void factoryImageReplay() {
    uint32_t digest=2166136261UL;
    unsigned bytes=0;
    for(float lift:{1.0f,0.3f,6.0f})
        for(unsigned idx:{0u,5u})
            for(bool xy:{false,true})
                for(bool fr:{false,true}) {
                    FactoryDefaults defaults(lift,idx);
                    for(uint8_t id=1;id<=Last;++id) {
                        uint8_t guard[MaxPayload+2];
                        for(auto& b:guard)b=0xa7;
                        const uint8_t n=length(id);
                        assert(defaults(id,guard+1,n));
                        assert(guard[0]==0xa7 && guard[n+1]==0xa7);
                        // Compare the surviving bytes to the pinned pre-jog image.
                        // A new image writes zero in every retired slot. Old images
                        // carrying each historical preference must still validate.
                        uint8_t* const payload=guard+1;
                        if(id==Geometry) {
                            const unsigned at=address(Field::ReservedZJogSteps) - address(Geometry) - PayloadOffset;
                            assert(!payload[at] && !payload[at+1]);
                            const uint16_t oldZJog=uint16_t(lroundf(ZAXIS_STEPS_PER_MM*0.01f));
                            payload[at]=uint8_t(oldZJog);
                            payload[at+1]=uint8_t(oldZJog>>8);
                            assert(validBlock(id,payload,n));
                        }
                        if(id==Reserved18) {
                            assert(n==6);
                            for(uint8_t i=0;i<n;++i)assert(!payload[i]);
                            payload[0]=payload[1]=payload[2]=1;
                            payload[4]=xy;payload[5]=fr;
                            for(unsigned oldValue=0;oldValue<256;++oldValue) {
                                payload[3]=uint8_t(oldValue);
                                assert(validBlock(id,payload,n));
                            }
                            // Reconstruct only the retired default for the
                            // independent historical digest, not production.
                            payload[3]=3;
                        }
                        for(uint8_t i=1;i<=n;++i) {
                            digest=(digest^guard[i])*16777619UL;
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
    case 0x0e11:expected=0x54c331adUL;break;
    default:assert(false);
    }
    assert(bytes==6600 && digest==expected);
    printf("Factory payload baseline: %u bytes match; PASS\n",bytes);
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
        BlockDecoder decoder(ZOffset,data,4);
        const auto f=Field::F_RF_Z_OFFSET;
        assert(decoder.u8(f)==uint8_t(value));
        assert(decoder.u16(f)==uint16_t(value));
        assert(decoder.u32(f)==(value|((~value&0xFFFFUL)<<16)));
        assert(decoder.good());
    }
    puts("EEPROM codec: 4325376 address/width checks and 65536 payload checks; PASS");
}
// The previously accepted on-media domain remains readable, but new edits
// cannot introduce another obsolete timeout. Exercise the real transaction
// and recovery engine, including a different field in the same System zone.
static void stepperTimeoutSessionReplay(FactoryDefaults& defaults) {
    bool busy=false;
    BusyDevice dev(busy);
    Session<BusyDevice> session(dev,busy,configuredProfile());
    Inspection state;
    assert(session.restore(defaults,state)==Result::Ok);
    assert(session.acknowledge(AllAlerts)==Result::Ok);
    assert(session.commission(90)==Result::Ok);
    for(uint32_t oldValue : {3600001UL,10080000UL,0x7FFFFFFFUL}) {
        struct OldSystem {
            uint32_t value;
            bool operator()(uint8_t id,uint8_t* d,uint8_t n) {
                assert(id==System && n==8);
                BlockEncoder e(id,d,n);
                e.u32(Field::F_MAX_INACTIVE_TIME,7200000UL);
                e.u32(Field::F_STEPPER_INACTIVE_TIME,value);
                return e.complete();
            }
        } old{oldValue};
        {
            ReadyByteIO<BusyDevice> io(dev);
            Storage<ReadyByteIO<BusyDevice>> raw(io,configuredProfile());
            SessionGuard guard(busy);
            assert(guard.entered() && raw.commit(blockBit(System),old));
        }
        const auto image=dev.bytes;
        const unsigned writes=dev.programs;
        assert(session.restore(defaults,state)==Result::Ok);
        assert(!state.alerts && dev.bytes==image && dev.programs==writes && !busy);
        uint8_t seen=0;
        auto consume=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t alerts){
            assert(!alerts);
            if(id==System) {
                BlockDecoder d(id,data,n);
                assert(d.u32(Field::F_MAX_INACTIVE_TIME)==7200000UL);
                assert(d.u32(Field::F_STEPPER_INACTIVE_TIME)==oldValue);
                ++seen;
            }
            return true;
        };
        assert(session.load(consume,state)==Result::Ok && seen==1);
        auto noAdmission=[](uint8_t,uint32_t,const Patch*,uint8_t)->bool {assert(false);return false;};
        auto noPublish=[](uint8_t,const uint8_t*,uint8_t,uint32_t,const Patch*,uint8_t)->bool {assert(false);return false;};
        for(uint32_t invalid : {3600001UL,0x7FFFFFFFUL,0x80000000UL,0xFFFFFFFFUL}) {
            const Patch edit=Patch::dword(Field::F_STEPPER_INACTIVE_TIME,invalid);
            assert(session.patch(&edit,1)==Result::Invalid);
        }
        // Even a host echo of the old, unchanged value must be rejected.
        for(int32_t invalid : {INT32_MIN,int32_t(-1),int32_t(3600001),int32_t(oldValue),INT32_MAX})
            assert(session.hostEdit(0x0AA7,2,invalid,0,noAdmission,noPublish)==Result::Invalid);
        assert(dev.bytes==image && dev.programs==writes && !busy);
        const Patch unrelated=Patch::dword(Field::F_MAX_INACTIVE_TIME,9000000UL);
        assert(session.patch(&unrelated,1)==Result::Ok);
        uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
        assert(session.read(System,data,length(System),alerts)==Result::Ok && !alerts);
        BlockDecoder retained(System,data,length(System));
        assert(retained.u32(Field::F_MAX_INACTIVE_TIME)==9000000UL);
        assert(retained.u32(Field::F_STEPPER_INACTIVE_TIME)==oldValue);
        unsigned publications=0;
        auto admit=[](uint8_t id,uint32_t alerts,const Patch* p,uint8_t count){
            return id==System && !alerts && count==1 && p->pos==0x0AA7;
        };
        uint32_t expected=0;
        auto publish=[&](uint8_t id,const uint8_t* d,uint8_t n,uint32_t alerts,const Patch*,uint8_t){
            assert(id==System && !alerts);
            BlockDecoder decoded(id,d,n);
            assert(decoded.u32(Field::F_MAX_INACTIVE_TIME)==9000000UL);
            assert(decoded.u32(Field::F_STEPPER_INACTIVE_TIME)==expected);
            ++publications;return true;
        };
        for(int32_t valid : {0,1,3600000}) {
            expected=uint32_t(valid);
            assert(session.hostEdit(0x0AA7,2,valid,0,admit,publish)==Result::Ok);
            const unsigned written=dev.programs;
            assert(session.hostEdit(0x0AA7,2,valid,0,noAdmission,noPublish)==Result::Ok);
            assert(dev.programs==written);
        }
        assert(publications==3 && !busy);
    }
    puts("Stepper timeout: legacy schema-5 records, unrelated System edit and strict new host/internal writes PASS");
}
int main(){
    codecReplay();
    factoryImageReplay();
    integerRangeReplay();
    FactoryDefaults defaults(1.0f,5);
    sessionReplay(defaults);
    stepperTimeoutSessionReplay(defaults);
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
    assert(geom.f32(Field::F_XAXIS_STEPS_PER_MM)==float(XAXIS_STEPS_PER_MM));
    assert(geom.f32(Field::F_Z_LENGTH)==float(Z_MAX_LENGTH));
    assert(geom.u16(Field::ReservedZJogSteps)==0);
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
    assert(length(System)==8 && system.u32(Field::F_MAX_INACTIVE_TIME)==uint32_t(MAX_INACTIVE_TIME)*1000);
    for(uint16_t pos=0x0AAB;pos<=0x0AAE;++pos)assert(fieldWidth(pos)==0);
    assert(system.u32(Field::F_STEPPER_INACTIVE_TIME)==uint32_t(STEPPER_INACTIVE_TIME)*1000);
    assert(store.readBlock(Lighting,block,length(Lighting)));
    BlockDecoder light(Lighting,block,length(Lighting));
    assert(length(Lighting)==4 && light.u8(Field::F_RF_CASE_LIGHT_MODE)==CASE_LIGHTS_DEFAULT_ON);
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
    rejected(Geometry,Field::F_XAXIS_STEPS_PER_MM,0,4);
    rejected(Geometry,Field::F_XAXIS_STEPS_PER_MM,1,4); // subnormal binary32
    const auto floatBits=[](float v){uint32_t bits;memcpy(&bits,&v,4);return bits;};
    rejected(Geometry,Field::F_XAXIS_STEPS_PER_MM,floatBits(700000.0f),4);
    rejected(Geometry,Field::F_YAXIS_STEPS_PER_MM,floatBits(700000.0f),4);
    rejected(Geometry,Field::F_ZAXIS_STEPS_PER_MM,floatBits(65536.0f),4);
    rejected(Geometry,Field::F_ZAXIS_STEPS_PER_MM,floatBits(65536.0f/Z_ENDSTOP_DRIVE_OVER+1.0f),4);
    rejected(Geometry,Field::F_YAXIS_STEPS_PER_MM,0x7FC00000UL,4);
    rejected(Geometry,Field::F_Z_LENGTH,0x7F800000UL,4);
    rejected(Geometry,Field::F_RF_MICRO_STEPS_X,9,1);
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
    rejected(Extruder0Motion,Field::F_E0_STEPS_PER_MM,0xBF800000UL,4);
    rejected(Extruder0Motion,Field::F_E0_STEPS_PER_MM,1,4);
    rejected(Extruder0Motion,Field::F_E0_STEPS_PER_MM,floatBits(0.25f),4);
    rejected(Extruder0Motion,Field::F_E0_STEPS_PER_MM,floatBits(65535.5f/DEFAULT_MANUAL_MM_E),4);
    rejected(Extruder0Motion,Field::F_E0_MAX_ACCELERATION,1,4);
    // 9999 steps/mm was already offered by the old UI. Verify that a
    // representable retrofit no longer conflicts with EEPROM policy.
    {
        uint8_t data[MaxPayload];
        const uint8_t n=length(Extruder0Motion);
        assert(defaults(Extruder0Motion,data,n));
        const uint32_t raw=floatBits(9999.0f);
        const uint8_t off=address(Field::F_E0_STEPS_PER_MM)-address(Extruder0Motion)-PayloadOffset;
        for(uint8_t i=0;i<4;++i)data[off+i]=uint8_t(raw>>(8*i));
        assert(validBlock(Extruder0Motion,data,n));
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
    rejected(ZOffset,Field::F_RF_Z_OFFSET,10001,4);
    rejected(SenseOffset,Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,301,2);
    rejected(Pressure,Field::F_RF_EMERGENCYZSTOPDIGITSMAX,0,2);
    rejected(Pressure,Field::F_RF_EMERGENCYPAUSEDIGITSMIN,32767,4);
    rejected(Scan,Field::F_RF_MOD_ZOS_SCAN_POINT_Y,255,1);
    rejected(Wobble,Field::F_RF_MOD_WOBBLE_FIX_AMPX,1000,2);
    rejected(Lighting,Field::F_RF_CASE_LIGHT_MODE,2,1);
    rejected(PartFan,Field::F_RF_PART_FAN_PWM_MIN,255,1);
    rejected(PartFan,Field::F_RF_PART_FAN_PWM_MIN,0,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,4,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,5,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,6,1);
    rejected(PartFan,Field::F_RF_PART_FAN_SPEED,8,1);
    rejected(System,Field::F_MAX_INACTIVE_TIME,0x80000000UL,4);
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
            :UI_SET_MAX_EXTRUDER_TEMP;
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
    // Reserved slot 18 has no patchable/public field, despite retaining
    // its original record length and CRC coverage in schema 5.
    assert(address(Reserved18)==0x0A40 && length(Reserved18)==6);
    for(uint16_t pos=0x0A40;pos<0x0A60;++pos) {
        assert(!fieldWidth(pos));
        for(uint8_t wire=0;wire<5;++wire)
            assert(hostAccess(pos,wire)==HostAccess::Unknown);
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
    assert(hostAccess(address(Field::F_E1_STEPS_PER_MM),3)==HostAccess::Unknown);
#endif
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
    if(HOTEND_COOLER_USES_PIN(X44_PIN))
        assert(hostAccess(address(Field::F_RF_FET2_MODE),0)==HostAccess::ReadOnly);
#endif
    printf("New EEPROM host whitelist: %u fields, 20480 address/type cases; PASS\\n",fields);
    printf("EEPROM zone factory profile %04x: all 21 blocks initialized; PASS\n",unsigned(configuredProfile()));
}
