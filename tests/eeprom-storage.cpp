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
#include "Constants.h"
#include "Configuration.h"
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#else
#include "RF2000.h"
#endif
#define EXT0_HOTEND_PROFILE DEFAULT_HOTEND_PROFILE
#define EXT1_HOTEND_PROFILE DEFAULT_HOTEND_PROFILE
#define EXT0_TEMPSENSOR_TYPE DEFAULT_HOTEND_SENSOR_TYPE
#define EXT1_TEMPSENSOR_TYPE DEFAULT_HOTEND_SENSOR_TYPE
#define __AVR_ATmega2560__ 1
#include "Pins.h"
#include "ManualMotion.h"
#include "PrintLayers.h"
#include "MachineInactivity.h"
#include "PreheatProfiles.h"
#include "ZOffset.h"
#include "WobbleCorrection.h"
#include "PressureProtection.h"
using millis_t = uint32_t;
using PGM_P = const char*;
#define PROGMEM
static uint16_t pgm_read_word(const uint16_t* p) { return *p; }
#define PSTR(s) s
#define EEPROM_OFFSET 0
#define DRV8711_NUM_CHANNELS 5
#define PART_FAN_MODE_MAX 7
#define PART_FAN_MODE_PWM 0
#define PART_FAN_MODE_PDM 1
#define KOSYS_GCODE true
#define FEEDRATE_DIRECTCONFIG false
#define COMPENSATION_MESH_MAX_X long((X_MAX_LENGTH_PRINT - heatBedScanXStartMm - heatBedScanXEndMm) / 10 + 4)
#define COMPENSATION_MESH_MAX_Y long((Y_MAX_LENGTH - 30 - 5) / 10 + 4)
constexpr int heatBedScanXStartMm = NUM_EXTRUDER == 2 ? 0 : 15, heatBedScanXEndMm = NUM_EXTRUDER == 2 ? 0 : 5, heatBedScanYStartMm = 30;
constexpr float defaultHeatBedScanLiftMm = 1.0f;
constexpr uint8_t defaultZOffsetScanIndex = 5;
#define constrain(x,a,b) ((x)<(a)?(a):((x)>(b)?(b):(x)))
namespace RMath { template<class A,class B> auto min(A a,B b) -> decltype(a+b) {return a<b?a:b;} }
struct GCode { int T=0,P=0; int32_t S=0; float X=0; bool hasT(){return true;} bool hasP(){return true;} bool hasS(){return true;} bool hasX(){return true;} };
#include "Eeprom.h"
#include "PartFanSetup.h"
static std::array<uint8_t,2048> image{};
static bool keys=false;
#define READ(pin) (!keys)
namespace HAL {
    template<class T> T get(int p) {assert(p>=0 && size_t(p)+sizeof(T)<=image.size()); T v; memcpy(&v,image.data()+p,sizeof v); return v;}
    template<class T> void set(int p,T v){assert(p>=0 && size_t(p)+sizeof(T)<=image.size());memcpy(image.data()+p,&v,sizeof v);}
    uint8_t eprGetByte(int p){return get<uint8_t>(p);} int16_t eprGetInt16(int p){return get<int16_t>(p);} int32_t eprGetInt32(int p){return get<int32_t>(p);} float eprGetFloat(int p){return get<float>(p);}
    void eprSetByte(int p,uint8_t v){set(p,v);} void eprSetInt16(int p,int16_t v){set(p,v);} void eprSetInt32(int p,int32_t v){set(p,v);} void eprSetFloat(int p,float v){set(p,v);}
    millis_t timeInMilliseconds(){static millis_t t=0;return ++t;}
    uint8_t partFanSpeed();
    PartFanControl::StoredProfile partFanProfile();
    bool applyPartFanProfile(const PartFanControl::StoredProfile&);
    void setPartFanSpeed(uint8_t speed);
}
static uint8_t requestedDuty[1]={};
constexpr uint8_t partFanChannel=0;
constexpr uint8_t LOW=0;
struct InterruptProtectedBlock { InterruptProtectedBlock(){} };
static bool fanPinHigh=false;
#define WRITE(pin,value) do {assert(pin==FAN_PIN);fanPinHigh=(value);}while(0)
#include "part-fan-state.inc"
#include "part-fan.inc"
void partFanTick(){
    constexpr uint8_t partFanPwmStep=1,partFanPwmMask=255;
#include "part-fan-tick.inc"
}
#undef WRITE
constexpr int Processing=0;
namespace Commands {void checkForPeriodicalActions(int){} void setFanSpeed(uint8_t); }
namespace Com { const char* tEPRConfigResetDefaults="defaults"; const char* tEPRProtocolChanged="version"; void printInfoFLN(const char*){} void printErrorFLN(const char*){} void printF(const char*){} void printFLN(const char*){} void println(){} }
#define UI_TEXT_CONFIGURATION "config"
#define UI_TEXT_UPDATE "update"
#define UI_TEXT_RESTORE_DEFAULTS "defaults"
#define UI_TEXT_FAIL "fail"
#define UI_TEXT_EXTRUDER1_ADD "add"
#define UI_TEXT_EXTRUDER1_REMOVED "remove"
#define UI_TEXT_UPDATE_MESH "mesh"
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
struct Point {uint8_t x,y;}; Point point{}; float lift=defaultHeatBedScanLiftMm; void restoreZOffsetScanPoint(Point p){point=p;} Point zOffsetScanPoint(){return point;} float scanStartLiftMm(){return lift;} void setScanStartLiftMm(float v){lift=v;}
namespace Drv8711 {
    uint8_t modes[5]={0,0,4,0,0}, currents[5]{};
    uint8_t microstepMode(uint8_t i){return modes[i];}
    void setMicrostepMode(uint8_t i,uint8_t v){assert(i!=Z_AXIS);modes[i]=v;}
    uint8_t configuredCurrent(uint8_t i){return currents[i];}
    void setConfiguredCurrent(uint8_t i,uint8_t v){currents[i]=v;}
}
namespace Printer {
    PreheatProfiles preheatProfiles; MachineInactivity inactivity(0,0); ManualMotion manualMotion(0,0,0,0); ZOffset zOffset; WobbleCorrection wobbleCorrection; PressureProtection pressureProtection;
    struct Sense {struct Limits{int16_t maxMicrometers;};Limits l{};bool a=false; void setMaxMicrometers(int16_t v){l.maxMicrometers=v;} int16_t savedDigits=0,savedMaximum=0; void publishStoredLimits(int16_t d,int16_t m){savedDigits=d;savedMaximum=m;} struct Stored{int16_t thresholdDigits,maxMicrometers;}; Stored storedLimits() const{return {savedDigits,savedMaximum};} Limits limits(){return l;} bool autoStart(){return a;} void setAutoStart(bool v){a=v;}} senseOffsetControl;
    struct Gauge {bool v=true;bool zeroingEnabled(){return v;}void setZeroingEnabled(bool x){v=x;}} strainGauge;
    struct Digit {struct Flow{int16_t minDigits,maxDigits;};Flow p{};bool v=true;Flow flowProfile(){return p;}void setFlowProfile(Flow x){p=x;}bool digitZEnabled(){return v;}void setDigitZEnabled(bool x){v=x;}} digitCompensation;
    struct Pause {void restoreDefaultParking(){}} pause; PrintLayers layers{ZAXIS_STEPS_PER_MM};
    uint8_t ZMode=0;
    uint8_t zDisplayMode(){ return ZMode; }
    void restoreZDisplayMode(uint8_t value){ ZMode=value; }
    float xy=0,z=0;
    #define AXIS_STORAGE(getter,setter) float getter##Values[4]{}; float getter(int i){return getter##Values[i];} void setter(int i,float v){getter##Values[i]=v;}
    AXIS_STORAGE(stepsPerMm,setStepsPerMm) AXIS_STORAGE(axisMaxFeedrate,setAxisMaxFeedrate) AXIS_STORAGE(axisHomingFeedrate,setAxisHomingFeedrate) AXIS_STORAGE(printAcceleration,setPrintAcceleration) AXIS_STORAGE(travelAcceleration,setTravelAcceleration) AXIS_STORAGE(axisLengthMm,setAxisLengthMm)
    float xyJerkLimit(){return xy;} void setXYJerkLimit(float v){xy=v;} float zJerkLimit(){return z;} void setZJerkLimit(float v){z=v;}
    void disableAllSteppersNow(){} void updateDerivedParameter(){} void applyAdvanceSettings(){}
}
namespace AccessoryOutputs {
    enum class Output : uint8_t { CaseLight, Mains, Fet1, Fet2, Fet3 };
    char states[5]{};
    char state(Output o){return states[static_cast<uint8_t>(o)];}
    void stage(Output o,char v){states[static_cast<uint8_t>(o)]=v;}
}
static struct {
    void cancelPartFanSetup(){PartFanControl::cancelSetup();}
} uid;
namespace Printer { void setMenuMode(uint8_t,bool){} }
namespace Com { const char* tFanspeed="Fan speed"; void printFLN(const char*,int){} }
#include "DisplayModes.h"
#include "part-fan-command.inc"
#include "preheat-owner.inc"
#include "EepromZoneDefaults.h"
#include "live-settings.inc"
// The new binding must neither read nor write the unowned lower bank.
static void zoneOwnerRoundTrip(){
    using namespace EepromZones;
    FactoryDefaults defaults(defaultHeatBedScanLiftMm,defaultZOffsetScanIndex,KOSYS_GCODE,FEEDRATE_DIRECTCONFIG);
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
        if(!(LiveSettings::BulkMask&blockBit(id)))continue;
        uint8_t out[MaxPayload]={};
        const uint8_t n=length(id);
        assert(live(id,out,n));
        assert(validBlock(id,out,n));
        if(memcmp(before[id],out,n)!=0){
            fprintf(stderr,"new settings roundtrip mismatch block %u\n",unsigned(id));
            abort();
        }
    }
    // A published host range change takes effect with the fan already running.
    BlockEncoder fan(PartFan,before[PartFan],length(PartFan));
    fan.u8(Field::F_RF_PART_FAN_PWM_MIN,20);
    fan.u8(Field::F_RF_PART_FAN_PWM_MAX,220);
    assert(live.applyBlock(PartFan,before[PartFan],length(PartFan),0));
    HAL::setPartFanSpeed(128);
    assert(requestedDuty[0]==120 && !fanKickstart);
    auto setFanMinimum = [&](uint8_t minimum) {
        BlockEncoder changedFan(PartFan,before[PartFan],length(PartFan));
        changedFan.u8(Field::F_RF_PART_FAN_PWM_MIN,minimum);
        assert(live.applyBlock(PartFan,before[PartFan],length(PartFan),0));
    };
    setFanMinimum(100);
    assert(requestedFanSpeed==128 && requestedDuty[0]==160);
    // At low speed, editing the curve must neither start nor extend a kick.
    HAL::setPartFanSpeed(0);
    HAL::setPartFanSpeed(64);
    assert(fanKickstart==PART_FAN_KICKSTART_TIME_BOOST/10);
    fanKickstart=3;
    setFanMinimum(20);
    assert(requestedDuty[0]==70 && fanKickstart==3);
    fanKickstart=0;
    setFanMinimum(100);
    assert(requestedDuty[0]==130 && !fanKickstart);
    HAL::setPartFanSpeed(80);
    assert(fanKickstart==PART_FAN_KICKSTART_TIME_BOOST/10);
    for (uint8_t end : {0,255}) {
        HAL::setPartFanSpeed(end);
        assert(live.applyBlock(PartFan,before[PartFan],length(PartFan),0));
        assert(requestedDuty[0]==end);
    }

    // Stop during a kick after the ordinary PWM falling edge has passed.
    for (uint8_t mode : {PART_FAN_MODE_PWM,PART_FAN_MODE_PDM}) {
        assert(HAL::applyPartFanProfile({mode,7,1,220}));
        HAL::setPartFanSpeed(0);
        HAL::setPartFanSpeed(1);
        assert(requestedDuty[0]==1 && fanKickstart);
        for (int tick=0;tick<8*7;++tick) partFanTick();
        assert(fanPinHigh);
        HAL::setPartFanSpeed(0);
        assert(!fanKickstart);
        const int stopTicks = mode==PART_FAN_MODE_PWM ? 7 : 1;
        for (int tick=0;tick<stopTicks;++tick) partFanTick();
        for (int tick=0;tick<256*7+1;++tick) {
            assert(!fanPinHigh);
            partFanTick();
        }
    }

    // Real X24 timer branch: the raw preview bypasses the saved range,
    // a carrier change clears pulse history immediately, and no kick is used.
    using PartFanControl::Carrier;
    using PartFanControl::Step;
    HAL::setPartFanSpeed(0);
    assert(HAL::applyPartFanProfile({0,3,100,180}));
    auto& setup=PartFanControl::setup();
    assert(setup.begin(Carrier::Pwm3));
    assert(!fanPinHigh && !requestedDuty[0] && !fanPulseState);
    for(int n=0;n<12;++n)assert(setup.adjust(1));
    assert(requestedDuty[0]==12 && !fanKickstart);
    assert(HAL::partFanProfile().minimum==100);
    for(int n=0;n<30;++n)partFanTick();
    assert(setup.nextCarrier() && setup.carrier()==Carrier::Pdm);
    assert(!fanPinHigh && !fanPulseState && !pwm_count_part_fan && !counterSpeed15_3Div);
    // Compare all eight actual pin sequences at a fixed intermediate duty.
    std::array<std::array<bool,1792>,8> sequences{};
    for(uint8_t carrier=0;carrier<8;++carrier){
        PartFanControl::endSetup();
        assert(setup.begin(Carrier(carrier)));
        for(int n=0;n<128;++n)assert(setup.adjust(1));
        for(auto& pin:sequences[carrier]){partFanTick();pin=fanPinHigh;}
        for(uint8_t earlier=0;earlier<carrier;++earlier)assert(sequences[carrier]!=sequences[earlier]);
    }
    PartFanControl::endSetup();
    assert(!fanPinHigh && fanMode==PART_FAN_MODE_PWM && fanDivisor==3);
    assert(setup.begin(Carrier::Pwm3));
    for(int n=0;n<24;++n)assert(setup.adjust(1));
    assert(setup.acceptCarrier() && setup.stopForStartTest());
    assert(!fanPinHigh && !requestedDuty[0]);
    assert(setup.restartMinimum() && requestedDuty[0]==24 && !fanKickstart);
    assert(setup.acceptMinimum());
    assert(setup.adjust(1));
    PartFanControl::Profile result{};
    assert(setup.save(result));
    PartFanControl::endSetup();
    assert(!fanPinHigh && HAL::partFanProfile().minimum==100);
    // Validate and publish the narrow learned profile through real LiveSettings.
    BlockEncoder learnedFan(PartFan,before[PartFan],length(PartFan));
    learnedFan.u8(Field::F_RF_FAN_MODE,2);
    learnedFan.u8(Field::F_RF_PART_FAN_SPEED,uint8_t(result.carrier));
    learnedFan.u8(Field::F_RF_PART_FAN_PWM_MIN,result.minimum);
    learnedFan.u8(Field::F_RF_PART_FAN_PWM_MAX,result.maximum);
    assert(validBlock(PartFan,before[PartFan],length(PartFan)));
    assert(live.applyBlock(PartFan,before[PartFan],length(PartFan),0));
    GCode fanCommand;fanCommand.S=255;
    GCodeCommands::startPartFan(&fanCommand);
    assert(requestedDuty[0]==25 && !fanKickstart);
    fanCommand.S=1;GCodeCommands::startPartFan(&fanCommand);
    assert(requestedDuty[0]==24 && !fanKickstart);
    HAL::setPartFanSpeed(0);
    assert(!fanPinHigh && !requestedDuty[0]);
    assert(setup.begin(Carrier::Pdm) && setup.adjust(1));
    assert(HAL::partFanSpeed()==0);
    GCodeCommands::stopPartFan(); // M107, including the early equal-speed return
    assert(setup.step()==Step::Idle && !fanPinHigh && !requestedDuty[0]);
    uint8_t learnedCapture[MaxPayload]{};
    assert(live(PartFan,learnedCapture,length(PartFan)));
    assert(!memcmp(learnedCapture,before[PartFan],length(PartFan)));
    before[PartFan][address(Field::F_RF_PART_FAN_PWM_MAX)-address(PartFan)-PayloadOffset]=255;
    assert(!validBlock(PartFan,before[PartFan],length(PartFan)));
    assert(!live.applyBlock(PartFan,before[PartFan],length(PartFan),0));
    assert(HAL::partFanProfile().maximum==25);

    // Loading independently calibrated Z steps/mm and jog never programs the fixed Z16 driver.
    BlockEncoder geometry(Geometry,before[Geometry],length(Geometry));
    geometry.f32(Field::F_ZAXIS_STEPS_PER_MM,1249.75f);
    geometry.u16(Field::F_RF_MOD_Z_STEP_SIZE,127);
    geometry.u8(Field::ReservedGeometry,0xa5);
    assert(live.applyBlock(Geometry,before[Geometry],length(Geometry),0));
    assert(Drv8711::microstepMode(Z_AXIS)==4 && Printer::stepsPerMm(Z_AXIS)==1249.75f);
    assert(Printer::manualMotion.steps(Z_AXIS)==127);
    uint8_t capturedGeometry[MaxPayload];
    assert(live(Geometry,capturedGeometry,length(Geometry)));
    BlockDecoder captured(Geometry,capturedGeometry,length(Geometry));
    assert(captured.u8(Field::ReservedGeometry)==0);
    assert(captured.f32(Field::F_ZAXIS_STEPS_PER_MM)==1249.75f && captured.u16(Field::F_RF_MOD_Z_STEP_SIZE)==127);
    // The E menu ceiling is independent of the valid E128 storage calibration.
    BlockEncoder tool(Extruder0Motion,before[Extruder0Motion],length(Extruder0Motion));
    tool.u8(Field::F_RF_MICRO_STEPS_E0,7);
    tool.f32(Field::F_E0_STEPS_PER_MM,1055.5f);
    assert(live.applyBlock(Extruder0Motion,before[Extruder0Motion],length(Extruder0Motion),0));
    assert(Drv8711::microstepMode(E_AXIS)==7 && extruder[0].stepsPerMM==1055.5f);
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
    assert(live(SenseOffset,out,length(SenseOffset)));
    Printer::senseOffsetControl.publishStoredLimits(0,25);
    assert(live.applyBlock(SenseOffset,out,length(SenseOffset),0));
    assert(Printer::senseOffsetControl.savedDigits==3200 && Printer::senseOffsetControl.savedMaximum==120);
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
