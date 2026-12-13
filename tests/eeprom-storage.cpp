// Host-only zoned EEPROM owner replay, with actual LiveSettings and preheat methods.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <algorithm>
#include <array>
#include <string>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "PrintLayers.h"
#include "MachineInactivity.h"
#include "PreheatProfiles.h"
#include "ZOffset.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "WobbleCorrection.h"
#include "PressureProtection.h"
#include "PartFanControl.h"
using millis_t = uint32_t;
using PGM_P = const char*;
#define PROGMEM
static uint16_t pgm_read_word(const uint16_t* p) { return *p; }
#define PSTR(s) s
#define EEPROM_OFFSET 0
constexpr uint8_t LOW=0,HIGH=1;
#define COMPENSATION_MESH_MAX_X long((X_MAX_LENGTH_PRINT - heatBedScanXStartMm - heatBedScanXEndMm) / 10 + 4)
#define COMPENSATION_MESH_MAX_Y long((Y_MAX_LENGTH - 30 - 5) / 10 + 4)
constexpr int heatBedScanXStartMm = NUM_EXTRUDER == 2 ? 0 : 15, heatBedScanXEndMm = NUM_EXTRUDER == 2 ? 0 : 5, heatBedScanYStartMm = 30;
#include "RMathBounds.h"
namespace RMath { template<class A,class B> auto min(A a,B b) -> decltype(a+b) {return a<b?a:b;} }
struct GCode { int T=0,P=0; int32_t S=0; float X=0; bool hasT(){return true;} bool hasP(){return true;} bool hasS(){return true;} bool hasX(){return true;} };
#include "Eeprom.h"
static std::array<uint8_t,2048> image{};
static bool keys=false;
namespace HAL { extern bool fanPinHigh; }
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { assert(Number == X24_PIN); HAL::fanPinHigh = value; }
    static void high() { write(true); }
    static void low() { write(false); }
    static bool read() { return !keys; }
};
}
namespace HAL {
    uint8_t eprGetByte(int p){assert(p>=0 && size_t(p)<image.size());return image[p];}
    void eprSetByte(int p,uint8_t v){assert(p>=0 && size_t(p)<image.size());image[p]=v;}
    millis_t timeInMilliseconds(){static millis_t t=0;return ++t;}
    volatile uint8_t fanDivisor=PART_FAN_DEFAULT_PWM_SPEED_DIVISOR;
    uint8_t fanMinDuty=PART_FAN_PWM_MIN,fanMaxDuty=PART_FAN_PWM_MAX;
    uint8_t requestedFanSpeed=0;
    volatile uint8_t requestedDuty[1]={},fanPhase=0,fanDividerTicks=0;
    volatile uint16_t fanKickstart=0;
    constexpr uint8_t partFanChannel=0;
    struct InterruptProtectedBlock {};
    uint8_t partFanSpeed(){return requestedFanSpeed;} uint8_t partFanDivisor(){return fanDivisor;}
    uint8_t partFanMinDuty(){return fanMinDuty;} uint8_t partFanMaxDuty(){return fanMaxDuty;}
    #include "part-fan.inc"
    bool fanPinHigh = false;
    void partFanTick() {
        #include "part-fan-tick.inc"
    }
}
constexpr int Processing=0;
namespace Com { void printInfoFLN(const char*){} void printErrorFLN(const char*){} void printF(const char*){} void printFLN(const char*){} void println(){} const char* tFanspeed="Fan"; void printFLN(const char*,uint8_t v){assert(v==(HAL::requestedFanSpeed==1?2:HAL::requestedFanSpeed));} }
namespace Commands {void checkForPeriodicalActions(int){}
#include "part-fan-command.inc"
}
#include "part-fan-gcode.inc"
#define UI_TEXT_CONFIGURATION "config"
#define UI_TEXT_RESTORE_DEFAULTS "defaults"
#define UI_TEXT_FAIL "fail"
#define UI_TEXT_EXTRUDER1_ADD "add"
#define UI_TEXT_EXTRUDER1_REMOVED "remove"
void showInformation(const char*,const char*,const char*){}
struct Controller {
    uint8_t pidDriveMax=0,pidDriveMin=0,pidMax=0,sensorType=0,tunedSensorType=0,tunedPowerLimit=0;
    float pidPGain=0,pidIGain=0,pidDGain=0;
    bool pidCalibrationValid() const {
        return sensorType != 0 && tunedSensorType == sensorType && tunedPowerLimit == pidMax
            && pidMax >= 40 && pidPGain > 0 && pidPGain <= 1000 && pidIGain > 0 && pidIGain <= 1000 && pidDGain >= 0 && pidDGain <= 100000;
    }
    void invalidatePidCalibration(){tunedSensorType=tunedPowerLimit=0;}
    float target=0;
    void setTargetTemperature(float v){target=v;}
    void configureSensor(uint8_t type){invalidatePidCalibration();target=0;sensorType=type;}
    void updateTempControlVars(){}
    int16_t maximumTargetC()const{return 140;}
} heatedBedController;
using TemperatureController=Controller;
namespace HotendCoolers {
static uint8_t configured[NUM_EXTRUDER];
uint8_t speed(uint8_t tool) { return configured[tool]; }
void restoreSpeed(uint8_t tool, uint8_t value) { configured[tool] = value; }
}
#include "tool-offsets.inc"
struct Extruder {float stepsPerMM=0,maxFeedrate=0,maxEJerk=0,maxAcceleration=0,advanceL=0; ToolOffsets offsetMM{0,0}; Controller tempControl; static Extruder* current; static void applyCurrentSettings(){} static void initHeatedBed(){} } extruder[2]; Extruder* Extruder::current=extruder;
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
Controller* tempController[NUM_TEMPERATURE_LOOPS] = {&extruder[0].tempControl,
#if NUM_EXTRUDER>1
    &extruder[1].tempControl,
#endif
    &heatedBedController};
ZOffsetScanPoint point{}; float lift=ScanSettings::defaultLiftMm; void restoreZOffsetScanPoint(ZOffsetScanPoint p){point=p;} float scanStartLiftMm(){return lift;} void setScanStartLiftMm(float v){lift=v;}
namespace Drv8711 {
    uint8_t modes[5]={0,0,4,0,0}, currents[5]{};
    MicrostepMode microstepMode(MicrostepGroup group){return static_cast<MicrostepMode>(modes[group==MicrostepGroup::XY?X_AXIS:E_AXIS]);}
    void setMicrostepMode(MicrostepGroup group,MicrostepMode v){
        assert(validMicrostepMode(modeValue(v)));
        const uint8_t i=group==MicrostepGroup::XY?X_AXIS:E_AXIS;
        modes[i]=modes[i+1]=modeValue(v);
    }
    uint8_t configuredCurrent(uint8_t i){return currents[i];}
    void setConfiguredCurrent(uint8_t i,uint8_t v){currents[i]=v;}
}
using InterruptProtectedBlock = HAL::InterruptProtectedBlock;
#include "SenseOffsetControl.h"
namespace Printer {
    PreheatProfiles preheatProfiles; MachineInactivity inactivity; ZOffset zOffset; WobbleCorrection wobbleCorrection; PressureProtection pressureProtection;
    SenseOffsetControl senseOffsetControl{180};
    struct Digit {struct Flow{int16_t minDigits,maxDigits;};Flow p{};Flow flowProfile(){return p;}void setFlowProfile(Flow x){p=x;}} digitCompensation;
    struct Pause {void restoreDefaultParking(){}} pause; PrintLayers layers{ZAXIS_STEPS_PER_MM};
    float xy=0,z=0;
    #define AXIS_STORAGE(getter,setter) float getter##Values[4]{}; float getter(int i){return getter##Values[i];} void setter(int i,float v){getter##Values[i]=v;}
    float axisStepsPerMM_[4]{};
    #include "axis-calibration.inc"
    AXIS_STORAGE(axisMaxFeedrate,setAxisMaxFeedrate) AXIS_STORAGE(axisHomingFeedrate,setAxisHomingFeedrate) AXIS_STORAGE(printAcceleration,setPrintAcceleration) AXIS_STORAGE(travelAcceleration,setTravelAcceleration) AXIS_STORAGE(axisLengthMm,setAxisLengthMm)
    float xyJerkLimit(){return xy;} void setXYJerkLimit(float v){xy=v;} float zJerkLimit(){return z;} void setZJerkLimit(float v){z=v;}
    void disableAllSteppersNow(){} void updateDerivedParameter(){} void applyAdvanceSettings(){}
}
namespace AccessoryOutputs {
    enum class Output : uint8_t { CaseLight, Mains, Fet1, Fet2, Fet3 };
    char states[5]{};
    char state(Output o){return states[static_cast<uint8_t>(o)];}
    void stage(Output o,char v){states[static_cast<uint8_t>(o)]=v;}
}
// Record the CaseFan owner boundary. Its GPIO/timer implementation has its own
// replay; this fixture executes the actual EEPROM codec and live publication.
namespace CaseFan {
    bool automaticEnabled=true;
    unsigned restores=0;
    bool enabled(){return automaticEnabled;}
    void restoreEnabled(bool on){automaticEnabled=on;++restores;}
}
#include "preheat-owner.inc"
#include "EepromZoneDefaults.h"
#include "live-settings.inc"
// Test-only reverse projection of loaded values. These settings have no
// whole-block save in the firmware. Compare the published owners byte for
// byte with the independent factory payload, including reserved positions.
namespace EepromZones {
static bool projectRestored(uint8_t id,uint8_t* data,uint8_t n) {
    BlockEncoder w(id,data,n);
    switch(id) {
#if NUM_EXTRUDER == 1
    case Hotend1: {
        const uint8_t zeros[20]={};
        w.bytes(shifted(Field::F_E0_PID_PGAIN,SlotSize),zeros,sizeof(zeros));
        break;
    }
#endif
    case Geometry:
        assert(Printer::stepsPerMm(X_AXIS)==Printer::stepsPerMm(Y_AXIS));
        w.f32(Field::F_XYAXIS_STEPS_PER_MM,Printer::stepsPerMm(X_AXIS));
        w.u32(Field::ReservedYSteps,0);
        w.f32(Field::F_ZAXIS_STEPS_PER_MM,Printer::stepsPerMm(Z_AXIS));
        for(uint8_t a=0;a<3;++a) {
            w.f32(shifted(Field::F_X_LENGTH,4*a),Printer::axisLengthMm(a));
        }
        w.u8(Field::F_RF_MICRO_STEPS_XY,Drv8711::modeValue(Drv8711::microstepMode(Drv8711::MicrostepGroup::XY)));
        break;
    case Feedrates:
        for(uint8_t a=0;a<3;++a) {
            w.f32(shifted(Field::F_X_MAX_FEEDRATE,4*a),Printer::axisMaxFeedrate(a));
            w.f32(shifted(Field::F_X_HOMING_FEEDRATE_PRINT,4*a),Printer::axisHomingFeedrate(a));
        }break;
    case Jerk:
        w.f32(Field::F_MAX_XYJERK,Printer::xyJerkLimit());w.f32(Field::F_MAX_ZJERK,Printer::zJerkLimit());break;
    case Acceleration:
        for(uint8_t a=0;a<3;++a) {
            w.f32(shifted(Field::F_X_MAX_ACCEL,4*a),Printer::printAcceleration(a));
            w.f32(shifted(Field::F_X_MAX_TRAVEL_ACCEL,4*a),Printer::travelAcceleration(a));
        }
        // Keep the old CRC-covered record length and a canonical reserved word.
        w.u16(Field::ReservedPacking,3300);break;
    case MotorCurrent:
        for(uint8_t a=0;a<5;++a)w.u8(shifted(Field::F_RF_MOTOR_CURRENT,a),Drv8711::configuredCurrent(a));
        break;
    case ECalibration:
        w.u8(Field::F_RF_MICRO_STEPS_E,Drv8711::modeValue(Drv8711::microstepMode(Drv8711::MicrostepGroup::E)));
        for(uint8_t tool=0;tool<NUM_EXTRUDER;++tool) {
            const uint8_t delta=tool*CalibrationStride;
            w.f32(shifted(Field::F_E0_STEPS_PER_MM,delta),extruder[tool].stepsPerMM);
            w.f32(shifted(Field::F_E0_MAX_ACCELERATION,delta),extruder[tool].maxAcceleration);
        }
        break;
    case Extruder0Motion: case Extruder1Motion: {
        const uint8_t tool=id-Extruder0Motion, delta=tool*SlotSize;
        if(tool<NUM_EXTRUDER) {
            const auto& e=extruder[tool];
            w.f32(shifted(Field::F_E0_MAX_FEEDRATE,delta),e.maxFeedrate);
            w.f32(shifted(Field::F_E0_MAX_START_FEEDRATE,delta),e.maxEJerk);
            w.f32(shifted(Field::F_E0_ADVANCE_L,delta),e.advanceL);
            w.f32(shifted(Field::F_E0_X_OFFSET,delta),e.offsetMM[X_AXIS]);
            w.f32(shifted(Field::F_E0_Y_OFFSET,delta),e.offsetMM[Y_AXIS]);
        } else {
            const uint8_t zeros[20]={};w.bytes(shifted(Field::F_E0_MAX_FEEDRATE,delta),zeros,20);
        }
        break;
    }
    case ZOffset:w.u32(Field::F_RF_Z_OFFSET,0);break; // reserved schema-5 record
    case SenseOffset: {
        const auto saved=Printer::senseOffsetControl.storedLimits();
        w.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,saved.maxMicrometers);
        w.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS,saved.thresholdDigits);
        w.u8(Field::ReservedSenseOffsetAutoStart,0);
        w.u8(Field::ReservedDigitHoming,0);
        w.u8(Field::ReservedDigitCmp,0);break;
    }
    case Pressure: {
        const auto p=Printer::pressureProtection.pauseLimits(),s=Printer::pressureProtection.stopLimits();
        w.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMIN,p.minimum);w.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMAX,p.maximum);
        w.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMIN,s.minimum);w.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMAX,s.maximum);break;
    }
    case Scan: {
        const auto p=point;w.u8(Field::F_RF_MOD_ZOS_SCAN_POINT_X,p.x);
        w.u8(Field::F_RF_MOD_ZOS_SCAN_POINT_Y,p.y);w.f32(Field::F_ZSCAN_START_MM,scanStartLiftMm());break;
    }
    case Wobble: {
        const auto& p=Printer::wobbleCorrection.profile();w.u8(Field::F_RF_MOD_WOBBLE_FIX_PHASEXY,p.phase);
        w.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPX,p.xMicrometers);w.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPY1,p.yAtXMinMicrometers);
        w.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPY2,p.yAtXMaxMicrometers);break;
    }
    case Lighting: {
        w.u8(Field::F_RF_CASE_LIGHT_MODE,AccessoryOutputs::state(AccessoryOutputs::Output::CaseLight));
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
        w.u8(Field::F_RF_FET1_MODE,FET1_IS_ACCESSORY?AccessoryOutputs::state(AccessoryOutputs::Output::Fet1):0);
        w.u8(Field::F_RF_FET2_MODE,FET2_IS_ACCESSORY?AccessoryOutputs::state(AccessoryOutputs::Output::Fet2):0);
#if FET3_IS_ACCESSORY
        w.u8(Field::F_RF_FET3_MODE,AccessoryOutputs::state(AccessoryOutputs::Output::Fet3));
#elif X45_IS_CASE_FAN
        w.u8(Field::F_RF_FET3_MODE,!CaseFan::enabled());
#else
        w.u8(Field::F_RF_FET3_MODE,0);
#endif
#else
        w.u8(Field::F_RF_FET1_MODE,0);w.u8(Field::F_RF_FET2_MODE,0);w.u8(Field::F_RF_FET3_MODE,0);
#endif
        break;
    }
    case PartFan:
        w.u8(Field::F_RF_PART_FAN_SPEED,HAL::partFanDivisor());
        w.u8(Field::F_RF_PART_FAN_PWM_MIN,HAL::partFanMinDuty());w.u8(Field::F_RF_PART_FAN_PWM_MAX,HAL::partFanMaxDuty());break;
    case System:
        w.u8(Field::F_MOTOR_IDLE_QUANTA,Printer::inactivity.motorPreference());
        w.u8(Field::F_HEAT_IDLE_QUANTA,Printer::inactivity.heatPreference());break;
    default:return false;
    }
    return w.complete();
}
}

static void verifyCaseFanLive(EepromZones::LiveSettings& live,EepromZones::FactoryDefaults& defaults) {
    using namespace EepromZones;
    uint8_t data[MaxPayload],out[MaxPayload];
    assert(defaults(Lighting,data,length(Lighting)));
    const uint8_t offset=address(Field::F_RF_FET3_MODE)-address(Lighting)-PayloadOffset;
    assert(data[offset]==0); // previous images and factory defaults both allow Auto
    const unsigned before=CaseFan::restores;
    for(unsigned raw=0;raw<256;++raw) {
        data[offset]=uint8_t(raw);
        const bool acceptable=raw<=(X45_IS_CASE_FAN?1U:0U);
        CaseFan::automaticEnabled=false;
        assert(validBlock(Lighting,data,length(Lighting))==acceptable);
        assert(live.applyBlock(Lighting,data,length(Lighting),0)==acceptable);
        assert(CaseFan::enabled()==(X45_IS_CASE_FAN && raw==0));
        if(acceptable) {
            assert(projectRestored(Lighting,out,length(Lighting)));
            assert(!memcmp(data,out,length(Lighting)));
        }
    }
    assert(CaseFan::restores==before+(X45_IS_CASE_FAN?2U:0U));
    assert(defaults(Lighting,data,length(Lighting)));
    assert(live.applyBlock(Lighting,data,length(Lighting),0));
    assert(CaseFan::enabled()==bool(X45_IS_CASE_FAN));
    puts("CaseFan actual live record: legacy zero, saved Off, all 256 byte values and RF1000 exclusion PASS");
}
static void verifyIdleLive(EepromZones::LiveSettings& live) {
    using namespace EepromZones;
    auto& owner=Printer::inactivity;
    unsigned accepted=0,rejected=0;
    assert(length(System)==2);
    for(unsigned motor=0;motor<256;++motor)for(unsigned heat=0;heat<256;++heat) {
        uint8_t input[2]={uint8_t(motor),uint8_t(heat)};
        assert(owner.restorePreferences(7,13) && owner.setStepperTimeoutSeconds(123));
        owner.recordActivity(1000);
        const bool valid=motor<=72 && heat<=72;
        assert(validBlock(System,input,2)==valid);
        assert(live.applyBlock(System,input,2,0)==valid);
        assert(owner.motorPreference()==(valid?motor:7));
        assert(owner.heatPreference()==(valid?heat:13));
        assert(owner.effectiveMotorSeconds()==(valid?motor*300:123));
        assert(owner.stepperTimeoutExpired(1000)==false);
        // Persisted motor preference must not follow the M84 override.
        assert(owner.setStepperTimeoutSeconds(17));
        uint8_t out[4]={0xa7,0,0,0xa7};
        assert(projectRestored(System,out+1,2));
        assert(out[0]==0xa7 && out[3]==0xa7);
        assert(out[1]==(valid?motor:7) && out[2]==(valid?heat:13));
        assert(owner.effectiveMotorSeconds()==17);
        if(valid)++accepted;else ++rejected;
    }
    assert(accepted==5329 && rejected==60207);
    // Old eight-byte record length is not a current System payload.
    const uint8_t legacy[8]={0,0,0,0,0,0,0,0};
    assert(owner.restorePreferences(6,7) && owner.setStepperTimeoutSeconds(17));
    assert(!validBlock(System,legacy,8));
    assert(!live.applyBlock(System,legacy,8,0));
    assert(owner.motorPreference()==6 && owner.heatPreference()==7 && owner.effectiveMotorSeconds()==17);
    printf("System actual live projection: %u accepted, %u refused payload pairs; 65536 persistent-vs-volatile checks PASS\n",accepted,rejected);
}
// The new binding must neither read nor write the unowned lower bank.
static void zoneOwnerRoundTrip(){
    using namespace EepromZones;
    FactoryDefaults defaults(ScanSettings::defaultLiftMm,ZOffsetScanPoint::defaultIndex);
    LiveSettings live;
    const auto untouched=image;
    uint8_t before[Last+1][MaxPayload]={};
    for(uint8_t id=1;id<=Last;++id){
        const uint8_t n=length(id);
        assert(defaults(id,before[id],n));
        assert(validBlock(id,before[id],n));
        assert(live.applyBlock(id,before[id],n,AllAlerts));
    }
    Printer::layers.recordPlannedMove({100,true,true,true},Printer::stepsPerMm(Z_AXIS));
    assert(Printer::layers.currentLayerSteps()==100);
    live.finishMotion();
    assert(!Printer::layers.currentLayerSteps() && !Printer::layers.previousLayerSteps());
    assert(Printer::layers.fadeStartSteps()==int32_t(Printer::stepsPerMm(Z_AXIS)));
    assert(live.bedCutoff()==0);
    for(uint8_t id=1;id<=Last;++id){
        uint8_t out[MaxPayload];
        memset(out,0xa7,sizeof(out));
        const uint8_t n=length(id);
        const bool fullSave=id==Hotend0 || (id==Hotend1 && NUM_EXTRUDER==2) ||
                            id==BedPid || id==Preheat;
        assert(live(id,out,n)==fullSave);
        if(!fullSave) {
            for(uint8_t byte:out)assert(byte==0xa7);
            if(id==BedSafety)continue;
            assert(projectRestored(id,out,n));
        }
        assert(validBlock(id,out,n));
        if(memcmp(before[id],out,n)!=0){
            fprintf(stderr,"new settings roundtrip mismatch block %u\n",unsigned(id));
            abort();
        }
    }
    verifyCaseFanLive(live,defaults);
#if NUM_EXTRUDER == 1
    uint8_t absent[20]={};
    assert(live.applyBlock(Extruder1Motion,absent,sizeof(absent),0));
    assert(projectRestored(Extruder1Motion,absent,sizeof(absent)));
    for(uint8_t byte:absent)assert(byte==0);
#endif
    verifyIdleLive(live);
    assert(live.applyBlock(System,before[System],length(System),0));
    // A complete published profile is the only settings contract.
    auto applyFan = [&](uint8_t carrier,uint8_t minimum,uint8_t maximum) {
        BlockEncoder fan(PartFan,before[PartFan],length(PartFan));
        fan.u8(Field::F_RF_PART_FAN_SPEED,carrier);
        fan.u8(Field::F_RF_PART_FAN_PWM_MIN,minimum);
        fan.u8(Field::F_RF_PART_FAN_PWM_MAX,maximum);
        return live.applyBlock(PartFan,before[PartFan],length(PartFan),0);
    };
    assert(applyFan(1,20,220));
    assert(!applyFan(4,20,220) && !applyFan(5,20,220) && !applyFan(6,20,220) && !applyFan(1,0,220));
    assert(!applyFan(1,220,220));
    assert(HAL::partFanDivisor()==1 && HAL::partFanMinDuty()==20 && HAL::partFanMaxDuty()==220);
    GCode g; g.S=64; startPartFan(&g);
    assert(HAL::requestedDuty[0]==69 && HAL::fanKickstart==PartFanControl::KickTicks);
    for (unsigned i=0;i<100;++i) {HAL::partFanTick(); assert(HAL::fanPinHigh);}
    const auto remaining=HAL::fanKickstart;
    assert(applyFan(0,100,220));
    assert(HAL::requestedDuty[0]==129 && HAL::fanKickstart==remaining);
    g.S=80; startPartFan(&g); assert(HAL::fanKickstart==remaining);
    for (unsigned i=0;i<remaining;++i) {HAL::partFanTick(); assert(HAL::fanPinHigh);}
    assert(!HAL::fanKickstart);
    g.S=128; startPartFan(&g); assert(HAL::requestedDuty[0]==160 && !HAL::fanKickstart);
    assert(applyFan(7,20,220));
    assert(HAL::requestedDuty[0]==120 && !HAL::fanKickstart && !HAL::fanPhase && !HAL::fanDividerTicks);
    g.S=255; startPartFan(&g); assert(HAL::requestedDuty[0]==220);
    stopPartFan(); HAL::partFanTick(); assert(!HAL::fanPinHigh && !HAL::fanKickstart);

    // Independent integer oracle for every valid range and slicer byte.
    for (unsigned min=1;min<255;++min)
        for (unsigned max=min+1;max<=255;++max)
            for (unsigned s=0;s<=255;++s) {
                unsigned expected=s?min+(s-1)*(max-min)/254:0;
                assert(PartFanControl::scale(s,min,max)==expected);
            }
    // Exhaustively check the persisted carrier domain, including all retired dividers.
    for (unsigned c=0;c<=255;++c)
        assert(PartFanControl::validCarrier(c)==(c<=3 || c==7));
    assert(applyFan(7,254,255)); // even adjacent raw endpoints are valid
    constexpr uint8_t carriers[]={0,1,2,3,7};
    for (unsigned i=0;i<5;++i) {
        const auto carrier=carriers[i];
        assert(PartFanControl::nextCarrier(carrier,true)==carriers[(i+1)%5]);
        assert(PartFanControl::nextCarrier(carrier,false)==carriers[(i+4)%5]);
        assert(applyFan(carrier,1,255));
        const unsigned divider=carrier?carrier:1;
        for (unsigned duty=1;duty<=255;++duty) {
            g.S=duty; startPartFan(&g);
            assert(HAL::requestedDuty[0]==duty && HAL::fanKickstart==PartFanControl::KickTicks);
            for (unsigned tick=0;tick<PartFanControl::KickTicks;++tick) {
                HAL::partFanTick(); assert(HAL::fanPinHigh);
            }
            assert(!HAL::fanKickstart);
            HAL::partFanTick();
            assert(HAL::fanPinHigh==(duty==255));
            unsigned high=HAL::fanPinHigh;
            for (unsigned tick=1;tick<256*divider;++tick) {
                HAL::partFanTick(); high+=HAL::fanPinHigh;
            }
            assert(high==(duty==255?256:duty)*divider);
            // M107 wins at the next serviced tick for both modulation types.
            stopPartFan(); HAL::partFanTick(); assert(!HAL::fanPinHigh);
        }
        // Every possible interruption of the startup pulse, including the
        // request before its first serviced event. No future stale rearming.
        for (unsigned elapsed=0;elapsed<=PartFanControl::KickTicks;++elapsed) {
            g.S=1; startPartFan(&g);
            for (unsigned tick=0;tick<elapsed;++tick) HAL::partFanTick();
            stopPartFan();
            assert(!HAL::fanKickstart);
            for (unsigned tick=0;tick<256*divider+1;++tick) {
                HAL::partFanTick(); assert(!HAL::fanPinHigh);
            }
        }
        // Real modulation-state changes in both directions discard the
        // previous PWM phase / PDM accumulator without another kick.
        g.S=64; startPartFan(&g);
        for (unsigned tick=0;tick<PartFanControl::KickTicks+29;++tick) HAL::partFanTick();
        for (auto next:carriers) {
            const bool changed=next!=HAL::partFanDivisor();
            assert(applyFan(next,1,255));
            assert(!HAL::fanKickstart);
            if(changed) assert(!HAL::fanPhase && !HAL::fanDividerTicks);
            const unsigned period=256*(next?next:1);
            unsigned high=0;
            for (unsigned tick=0;tick<period;++tick) {HAL::partFanTick();high+=HAL::fanPinHigh;}
            assert(high==64*(next?next:1));
        }
        stopPartFan();HAL::partFanTick();
    }
    puts("X24: all valid curves, five carriers, actual M106/M107, 391-tick start, stop and mode changes PASS");

    // Reboot with a custom common XY scale and independent Z resolution.
    BlockEncoder geometry(Geometry,before[Geometry],length(Geometry));
    geometry.f32(Field::F_XYAXIS_STEPS_PER_MM,160.25f);
    geometry.f32(Field::F_ZAXIS_STEPS_PER_MM,1249.75f);
    geometry.u8(Field::F_RF_MICRO_STEPS_XY,6);
    assert(live.applyBlock(Geometry,before[Geometry],length(Geometry),0));
    assert(Drv8711::modes[Z_AXIS]==4 && Drv8711::modes[X_AXIS]==6 && Drv8711::modes[Y_AXIS]==6 && Printer::stepsPerMm(Z_AXIS)==1249.75f);
    assert(validBlock(Geometry,before[Geometry],length(Geometry)));
    uint8_t capturedGeometry[MaxPayload];
    assert(projectRestored(Geometry,capturedGeometry,length(Geometry)));
    BlockDecoder captured(Geometry,capturedGeometry,length(Geometry));
    assert(captured.u8(Field::F_RF_MICRO_STEPS_XY)==6);
    assert(Printer::stepsPerMm(X_AXIS)==160.25f && Printer::stepsPerMm(Y_AXIS)==160.25f);
    assert(captured.f32(Field::F_XYAXIS_STEPS_PER_MM)==160.25f && !captured.u32(Field::ReservedYSteps));
    assert(captured.f32(Field::F_ZAXIS_STEPS_PER_MM)==1249.75f);
    // One E mode applies to both physical outputs, with fitted calibration.
    BlockEncoder tool(ECalibration,before[ECalibration],length(ECalibration));
    tool.u8(Field::F_RF_MICRO_STEPS_E,6);
    tool.f32(Field::F_E0_STEPS_PER_MM,1055.5f);
    assert(live.applyBlock(ECalibration,before[ECalibration],length(ECalibration),0));
    assert(Drv8711::modes[E_AXIS]==6 && Drv8711::modes[E_AXIS+1]==6 && extruder[0].stepsPerMM==1055.5f);
    // Preserve a deliberately tuned drive pair including the historic
    // 40/40 combination. Calibration identity and coefficients are exact.
    auto& c=extruder[0].tempControl;
    c.pidDriveMin=c.pidDriveMax=40;
    c.pidPGain=12.5f;c.pidIGain=.5f;c.pidDGain=22.f;
    c.tunedSensorType=c.sensorType;c.tunedPowerLimit=c.pidMax;
    c.target=180;
    uint8_t out[MaxPayload];
    assert(live(Hotend0,out,length(Hotend0)));
    c.pidDriveMin=10;c.pidDriveMax=20;c.invalidatePidCalibration();
    assert(live.applyBlock(Hotend0,out,length(Hotend0),0));
    assert(c.pidDriveMin==40 && c.pidDriveMax==40 && c.pidCalibrationValid() && c.pidPGain==12.5f && c.target==0);
    // Simulate ordinary post-autotune DMAX fine tuning: update only the
    // selected drive limit while a target is active. The other saved value
    // must not overwrite an independent live value.
    c.target=180;
    c.pidDriveMin=27;
    const Patch dmax=Patch::byte(Field::F_E0_DRIVE_MAX,75);
    out[address(Field::F_E0_DRIVE_MAX)-address(Hotend0)-PayloadOffset]=75;
    assert(live.applyDriveLimits(Hotend0,out,length(Hotend0),&dmax,1));
    assert(c.pidDriveMax==75 && c.pidDriveMin==27 && c.target==180);
    assert(c.pidCalibrationValid() && c.pidPGain==12.5f);
    const Patch wrong=Patch::byte(Field::F_E0_SENSOR_TYPE,c.sensorType);
    assert(!live.applyDriveLimits(Hotend0,out,length(Hotend0),&wrong,1));
    assert(c.target==180 && c.pidCalibrationValid());
    // Stored/active SenseOffset remain distinct; no takeover/reset of the
    // live offset is introduced by this binding.
    Printer::senseOffsetControl.publishStoredLimits(3200,120);
    assert(projectRestored(SenseOffset,out,length(SenseOffset)));
    Printer::senseOffsetControl.publishStoredLimits(7500,25);
    assert(live.applyBlock(SenseOffset,out,length(SenseOffset),0));
    assert(Printer::senseOffsetControl.storedLimits().thresholdDigits==3200 && Printer::senseOffsetControl.storedLimits().maxMicrometers==120);
    // Both retired switches are inert. All raw byte values retain the
    // selected P/cap, Flow profile and exact seven-byte payload/CRC span.
    const auto flowBefore=Printer::digitCompensation.flowProfile();
    for(uint16_t address:{uint16_t(0x09C8),uint16_t(0x09C9)}) {
        const uint8_t retired=address-EepromZones::address(SenseOffset)-PayloadOffset;
        assert(retired==5 || retired==6);
        out[5]=out[6]=0;
        for(unsigned raw=0;raw<256;++raw) {
            out[retired]=uint8_t(raw);
            assert(validBlock(SenseOffset,out,length(SenseOffset)));
            assert(live.applyBlock(SenseOffset,out,length(SenseOffset),0));
            assert(Printer::senseOffsetControl.storedLimits().thresholdDigits==3200 && Printer::senseOffsetControl.storedLimits().maxMicrometers==120);
            const auto flowAfter=Printer::digitCompensation.flowProfile();
            assert(flowAfter.minDigits==flowBefore.minDigits && flowAfter.maxDigits==flowBefore.maxDigits);
            uint8_t canonical[MaxPayload]={};
            assert(projectRestored(SenseOffset,canonical,length(SenseOffset)));
            assert(!canonical[5] && !canonical[6]);
            canonical[retired]=uint8_t(raw);
            assert(!memcmp(out,canonical,length(SenseOffset)));
        }
    }
    const uint8_t cutoff=90;
    assert(live.applyBlock(BedSafety,&cutoff,1,blockBit(BedSafety)) && live.bedCutoff()==0);
    assert(live.applyBlock(BedSafety,&cutoff,1,0) && live.bedCutoff()==90);
    assert(!live(BedSafety,out,1) && !live(22,out,length(22)));
    // No malformed block may alter an owner.
    before[Geometry][0]=0; before[Geometry][1]=0;before[Geometry][2]=0;before[Geometry][3]=0;
    const float steps=Printer::stepsPerMm(X_AXIS);
    assert(!live.applyBlock(Geometry,before[Geometry],length(Geometry),0));
    assert(Printer::stepsPerMm(X_AXIS)==steps);
    assert(image==untouched);
}
int main(){
    for(size_t p=0;p<image.size();++p) image[p]=uint8_t(p*13U+7U);
    zoneOwnerRoundTrip();
    puts("New EEPROM live settings owner roundtrip PASS");
}
