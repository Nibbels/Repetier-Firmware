// Actual-source CU-050; fixture devices only, not a timing/release proof.
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <limits>
#include <string>
#include <vector>
#include "MotionNumericDomain.h"
#include "PhysicalEClock.h"
#include "RMathBounds.h"
#define private public
#include "pause-class.inc"
#undef private
enum { X_AXIS, Y_AXIS, Z_AXIS, E_AXIS };
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
#define DEFAULT_PAUSE_MM_Z_PRINT 5
struct InterruptProtectedBlock {
    InterruptProtectedBlock() {}
    ~InterruptProtectedBlock() {}
};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
#include "ZOffset.h"
struct UIDisplay {
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&) {}
        ~ScopedActionExclusion() {}
    };
    void exitmenu() {}
    void refreshPage() {}
    void setStatusP(const char*) {}
} uid;
namespace Com {
    std::string report;
    unsigned errors=0;
    void print(char c){report+=c;}
    void printF(const char* s){report+=s;}
    void printF(const char* s,float n,uint8_t digits){
        char b[80];std::snprintf(b,sizeof(b),"%.*f",int(digits),double(n));
        report+=s;report+=b;
    }
    void printFLN(const char* s){report+=s;report+='\n';}
    void printFLN(const char*,float){}
    void printErrorFLN(const char*){++errors;}
}
namespace HAL {
    float maxExtruderTimerFrequency(){return 250000.0f;}
    uint32_t timeInMilliseconds(){return 0;}
}
struct ExtrusionOutput {
    enum class Inhibit { MotorsDisabled };
    uint32_t interval=0;
    void inhibit(Inhibit){}
    void resetDirection(){}
    void setAdvanceEnabled(bool){}
    void setStepInterval(uint32_t n){interval=n;}
};
struct Extruder {
    uint8_t id=0;
    float stepsPerMM=280, maxFeedrate=20, maxAcceleration=1000, maxEJerk=5, advanceL=0;
    struct { int32_t steps(uint8_t) const{return 0;} } offsetMM;
    struct { void updateTempControlVars(){} } tempControl;
    static Extruder* current;
    static float motionJerk_;
    static bool selectExtruderById(uint8_t,bool);
    static void applyCurrentSettings();
    static void initHeatedBed(){}
} extruder[NUM_EXTRUDER];
Extruder* Extruder::current=&extruder[0];
float Extruder::motionJerk_=0;
struct MotorWake { bool readyFor(uint8_t) const{return true;} } motorWake;
bool scan=false, drainOk=true, toolOffsetOk=true, homing=false, loadOk=true;
bool terminalAfterLoad=false, busyAfterLoad=false, resetBusy=false;
bool isAnyScanRunning(){return scan;}
bool moveToolOffset(int32_t,int32_t,bool){return toolOffsetOk;}
namespace Commands {
    enum class MotionWait{AllOutputs};
    enum class PauseWait{Resume,Cancel};
    bool waitForMotion(MotionWait,PauseWait){return drainOk;}
}
using Move=std::array<int32_t,4>;
namespace Printer {
    SenseOffsetControl senseOffsetControl{180};
    PrintPause pause;
    ExtrusionOutput extrusionOutput;
    struct {void cancel(){}} idleStatus;
    bool injectedFault=false;
    struct PrintJob {bool machineFaulted() const { return injectedFault; } bool commandsBlocked() const{return false;}} printJob;

    unsigned faults=0;
    float calibration[4]={160,160,1280,280},travel[3]={250,250,200},feed=20;
    int32_t limits[3]={40000,40000,256000};
    int32_t positions[3]={}, physicalE=0;
    int clipAxis=-1;
    bool blockE=false;
    std::vector<Move> moves;
    std::function<void()> afterMove;
    struct Pos {int32_t p;int32_t steps() const{return p;}};
    Pos directPosition(uint8_t a){assert(a<3);return Pos{positions[a]};}
    bool toolHomingRequired(){return homing;}
    bool isAxisHomed(uint8_t){return true;}
    float stepsPerMm(uint8_t a){assert(a<4);return calibration[a];}
    int32_t softwareEndstopSteps(uint8_t a){assert(a<3);return limits[a];}
    float axisMaxFeedrate(uint8_t){return feed;}
    void setAxisMaxFeedrate(uint8_t,float f){feed=f;}
    void applyToolMotionSettings(float steps,float f,float){calibration[E_AXIS]=steps;feed=f;}
    void latchMotionFault(){++faults;injectedFault=true;}
    ZOffset zOffset;
    struct {void resetTracking(int32_t){}} layers;
    // Derived travel and durable transport are fixture boundaries; the real
    // LiveSettings::finishMotion and Extruder::applyCurrentSettings run below.
    void updateDerivedParameter(){
        for(uint8_t a=0;a<3;++a)limits[a]=int32_t(travel[a]*calibration[a]);
    }
    void applyAdvanceSettings(){}
    void offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e){
        moves.push_back({x,y,z,e});
        const int32_t xyz[]={x,y,z};
        for(int a=0;a<3;++a)positions[a]+=a==clipAxis?xyz[a]/2:xyz[a];
        const int32_t delivered=blockE?0:clipAxis==E_AXIS?e/2:e;
        physicalE+=delivered;
        int8_t sign=delivered<0?-1:1;
        for(int32_t n=0;n<RMath::absolute(delivered);++n)pause.recordDirectExtrusion(sign);
        if(afterMove){auto call=afterMove;afterMove=nullptr;call();}
    }
}
struct GCode {
    float X=0,Y=0,Z=0,E=0;
    int M=3105;
    unsigned mask=8;
    bool hasX()const{return mask&1;}
    bool hasY()const{return mask&2;}
    bool hasZ()const{return mask&4;}
    bool hasE()const{return mask&8;}
    bool hasNoXYZ()const{return !(mask&7);}
};
void showInvalidSyntax(int){++Com::errors;}
#include "m3105.inc"
#include "apply.inc"
#include "select.inc"
struct LiveSettings {void finishMotion();};
#include "live.inc"
bool idle(){return !Printer::injectedFault && !Printer::pause.isPaused() && !resetBusy;}
bool loadFull(bool reset,bool startup){
    assert(reset&&!startup);
    if(!loadOk||!idle())return false;
    LiveSettings{}.finishMotion();
    if(terminalAfterLoad)Printer::injectedFault=true;
    if(busyAfterLoad)resetBusy=true;
    return true;
}
struct EEPROM {static bool restoreEEPROMSettingsFromConfiguration();};
#include "factory.inc"
bool PrintPause::finishExtrusion(Phase phase){return drainOk && phase_==phase && !Printer::injectedFault;}
void PrintPause::settle(uint32_t,uint32_t){phase_=Phase::Paused;}
#include "pause.inc"

void command(float e,unsigned mask=8,float x=0,float y=0,float z=0){
    GCode c;c.mask=mask;c.E=e;c.X=x;c.Y=y;c.Z=z;setPauseParkingOffsets(&c);
}
std::array<float,4> wish(){
    const auto& m=Printer::pause.parkMm_;
    return {{m[0],m[1],m[2],m[3]}};
}
std::array<float,4> defaults(){return {{0,200,DEFAULT_PAUSE_MM_Z_PRINT,SCRIPT_RETRACT_MM}};}
std::array<int32_t,3> position(){return {{Printer::positions[0],Printer::positions[1],Printer::positions[2]}};}
int32_t eSteps(float mm){return int32_t(mm*Extruder::current->stepsPerMM);}
void begin(int32_t expected){
    auto &p=Printer::pause;
    Printer::moves.clear();
    p.retract(PrintPause::Destination::InPlace);
    assert(p.isSettled()&&Printer::moves.size()==1&&Printer::moves[0][3]==-expected);
    assert(p.extruderReturnSteps_==expected);
}
void resume(int32_t expected){
    auto &p=Printer::pause;
    p.phase_=PrintPause::Phase::Returning;
    assert(p.moveBackToPrintPosition()&&Printer::moves.back()[3]==expected&&!p.extruderReturnSteps_);
    p.cancelLocked();
}
void cycle(int32_t expected){
    int32_t before=Printer::physicalE;
    begin(expected);resume(expected);
    assert(Printer::physicalE==before);
}
void parkCycle(int32_t x,int32_t y,int32_t z,int32_t e){
    auto& p=Printer::pause;
    const auto before=position();
    const auto oldE=Printer::physicalE;
    Printer::moves.clear();
    p.retract(PrintPause::Destination::Park);
    assert(p.isSettled()&&p.parked_&&Printer::moves.size()==3);
    assert((Printer::moves[0]==Move{0,0,0,-e}));
    assert((Printer::moves[1]==Move{0,0,z,0}));
    assert((Printer::moves[2]==Move{x,y,0,0}));
    resume(e);assert(position()==before&&Printer::physicalE==oldE);
}
void reset(){
    Printer::pause=PrintPause{};
    Printer::injectedFault=false;Printer::faults=0;Printer::physicalE=0;
    Printer::moves.clear();Printer::afterMove=nullptr;Printer::blockE=false;Printer::clipAxis=-1;
    for(int a=0;a<3;++a){Printer::positions[a]=0;Printer::travel[a]=a==Z_AXIS?200:250;}
    Printer::calibration[X_AXIS]=Printer::calibration[Y_AXIS]=160;
    Printer::calibration[Z_AXIS]=1280;Printer::updateDerivedParameter();
    drainOk=loadOk=toolOffsetOk=true;scan=homing=terminalAfterLoad=busyAfterLoad=resetBusy=false;
    Extruder::current=&extruder[0];
    for(uint8_t i=0;i<NUM_EXTRUDER;++i){
        extruder[i]=Extruder{};
        extruder[i].id=i;
        extruder[i].stepsPerMM=i?133.25f:280.0f;
    }
    Extruder::applyCurrentSettings();
    Printer::pause.restoreDefaultParking();
    assert(wish()==defaults());
}

int main(){
    unsigned ingress=0,lifetime=0,geometry=0,ledger=0;
    const float requests[]={-100,-0.9f,0,0.001f,0.125f,0.9f,1,1.25f,1.9f,2,3,3.9f,4,4.999f,5,5.9f,100};
    const float mm[]={0,0,0,0.001f,0.125f,0.9f,1,1.25f,1.9f,2,3,3.9f,4,4.999f,5,5,5};
    for(unsigned i=0;i<sizeof(requests)/sizeof(*requests);++i){
        reset();cycle(eSteps(SCRIPT_RETRACT_MM));
        Com::report.clear();command(requests[i]);
        assert(wish()[E_AXIS]==mm[i]);
        if(requests[i]==1.25f)assert(Com::report=="M3105: new extruder pause offset: 1.2500 [mm]\n");
        cycle(eSteps(mm[i]));++ingress;
        auto check=[&]{assert(wish()[E_AXIS]==mm[i]);cycle(eSteps(mm[i]));++lifetime;};
        Extruder::applyCurrentSettings();check(); // former E3->E1 bug
        Extruder::current->maxFeedrate=15;Extruder::applyCurrentSettings();check();
        Extruder::current->maxAcceleration=800;Extruder::applyCurrentSettings();check();
        Extruder::current->stepsPerMM=560;Extruder::applyCurrentSettings();check();
        LiveSettings{}.finishMotion();check(); // actual M206/restore apply owner
#if NUM_EXTRUDER > 1
        assert(Extruder::selectExtruderById(1,true));check();
        assert(Extruder::selectExtruderById(1,true));check();
        assert(Extruder::selectExtruderById(255,true));check();
        drainOk=false;assert(!Extruder::selectExtruderById(0,true));drainOk=true;check();
        homing=true;assert(!Extruder::selectExtruderById(0,true));homing=false;check();
        scan=true;assert(!Extruder::selectExtruderById(0,true));scan=false;check();
        toolOffsetOk=false;assert(!Extruder::selectExtruderById(0,true));toolOffsetOk=true;check();
#endif
    }
    reset();auto& p=Printer::pause;
    command(1.25f,15,-10.125f,100.25f,0.125f);
    const auto original=wish();
    assert((original==std::array<float,4>{-10.125f,100.25f,0.125f,1.25f}));
    parkCycle(-1620,16040,160,350);++geometry;
    // Actual LiveSettings apply after a new raw geometry or tool calibration.
    Printer::calibration[X_AXIS]=200;Printer::calibration[Y_AXIS]=200;
    Printer::calibration[Z_AXIS]=1600;Extruder::current->stepsPerMM=320;
    LiveSettings{}.finishMotion();assert(wish()==original);
    parkCycle(-2025,20050,200,400);++geometry;
    // Unequal XY resolution and repeated up/down changes never round the wish.
    for(int i=0;i<16;++i){
        Printer::calibration[X_AXIS]=320;Printer::calibration[Y_AXIS]=640;
        Extruder::current->stepsPerMM=640;LiveSettings{}.finishMotion();
        parkCycle(-3240,64160,200,800);assert(wish()==original);++geometry;
        Printer::calibration[X_AXIS]=Printer::calibration[Y_AXIS]=160;
        Printer::calibration[Z_AXIS]=1280;Extruder::current->stepsPerMM=280;
        LiveSettings{}.finishMotion();parkCycle(-1620,16040,160,350);assert(wish()==original);++geometry;
        Printer::calibration[Z_AXIS]=1600;LiveSettings{}.finishMotion();
    }
    // A reduced travel bounds the effective steps, not the retained wish.
    Printer::travel[X_AXIS]=8;Printer::travel[Y_AXIS]=80;Printer::travel[Z_AXIS]=0.1f;
    LiveSettings{}.finishMotion();
    parkCycle(-1280,12800,160,350);assert(wish()==original);++geometry;
    Printer::travel[X_AXIS]=Printer::travel[Y_AXIS]=250;Printer::travel[Z_AXIS]=200;
    LiveSettings{}.finishMotion();parkCycle(-1620,16040,200,350);++geometry;
    // Entry bounds and all 15 nonempty field subsets; absent NaNs never read.
    command(9,15,1000,-1000,-1);
    assert((wish()==std::array<float,4>{250,-250,0,5}));
    for(unsigned mask=1;mask<16;++mask){
        reset();const auto before=wish();
        const float nan=std::numeric_limits<float>::quiet_NaN();
        const float values[]={-1.125f,2.25f,0.03125f,1.25f};
        command(mask&8?values[3]:nan,mask,mask&1?values[0]:nan,mask&2?values[1]:nan,mask&4?values[2]:nan);
        for(unsigned a=0;a<4;++a)assert(wish()[a]==((mask&(1U<<a))?values[a]:before[a]));
        ++ingress;
    }
    const float invalids[]={std::numeric_limits<float>::quiet_NaN(),
        std::numeric_limits<float>::infinity(),-std::numeric_limits<float>::infinity()};
    for(float invalid:invalids)for(unsigned a=0;a<4;++a){
        reset();command(1.25f,15,-1,2,3);const auto before=wish();const auto errors=Com::errors;
        float v[]={10,20,30,4};v[a]=invalid;command(v[3],15,v[0],v[1],v[2]);
        assert(wish()==before&&Com::errors==errors+1);++ingress;
    }
    reset();const auto before=wish();auto errors=Com::errors;
    command(0,0);assert(wish()==before&&Com::errors==errors+1);++ingress;
    errors=Com::errors;command(1,9,std::numeric_limits<float>::max());
    assert(wish()==before&&Com::errors==errors+1);++ingress;
    // Actual return ledger is unaffected by edits during a settled pause.
    reset();command(3);begin(840);command(5);resume(840);cycle(1400);++ledger;
    begin(1400);p.returnBeforeJog_=p.extruderReturnSteps_;
    p.phase_=PrintPause::Phase::ManualExtrusion;Printer::blockE=true;
    Printer::offsetRelativeStepsCoordinates(0,0,0,20);Printer::blockE=false;
    p.finishManualExtrusion();resume(1400);assert(Printer::physicalE==0);++ledger;
    begin(1400);p.returnBeforeJog_=p.extruderReturnSteps_;p.phase_=PrintPause::Phase::ManualExtrusion;
    Printer::offsetRelativeStepsCoordinates(0,0,0,20);
    p.finishManualExtrusion();resume(0);assert(Printer::physicalE==-1380);++ledger;
    reset();command(3);begin(840);p.returnBeforeJog_=p.extruderReturnSteps_;
    p.phase_=PrintPause::Phase::ManualExtrusion;p.recordDirectExtrusion(1);
    p.discardPendingExtrusion(1);p.finishManualExtrusion();resume(840);
    assert(Printer::physicalE==0);++ledger;
    // Partial actual retract must recover only the delivered pulses.
    reset();command(3);Printer::clipAxis=E_AXIS;p.retract(PrintPause::Destination::InPlace);
    assert(p.extruderReturnSteps_==420&&Printer::physicalE==-420);Printer::clipAxis=-1;
    resume(420);assert(Printer::physicalE==0);++ledger;
    // A setting edit during the lift affects only the next park snapshot.
    reset();command(1,15,-2,10,1);begin(280);
    p.phase_=PrintPause::Phase::ParkRequested;
    Printer::afterMove=[] {command(2,15,3,20,2);};
    Printer::moves.clear();p.park();
    assert((Printer::moves[0]==Move{0,0,1280,0}));
    assert((Printer::moves[1]==Move{-320,1600,0,0}));
    resume(280);parkCycle(480,3200,2560,560);++ledger;
    reset();command(1,15,2,3,1);begin(280);p.phase_=PrintPause::Phase::ParkRequested;
    Printer::afterMove=[&]{p.cancelLocked();};Printer::moves.clear();p.park();
    assert(!p.parked_&&p.allowsQueueAdvance()&&Printer::moves.size()==1);++ledger;
    // Late invalid calibration: no unrepresentable move and no parked success.
    reset();command(5);Printer::calibration[E_AXIS]=1e10f;p.retract(PrintPause::Destination::InPlace);
    assert(Printer::faults==1&&Printer::moves.empty()&&Printer::injectedFault&&!p.parked_);
    reset();command(1,15,2,3,1);begin(280);p.phase_=PrintPause::Phase::ParkRequested;
    Printer::calibration[Y_AXIS]=0;Printer::moves.clear();p.park();
    assert(Printer::faults==1&&Printer::moves.empty()&&!p.parked_);
    reset();command(1.25f,15,5,6,7);const auto configured=wish();
    loadOk=false;assert(!EEPROM::restoreEEPROMSettingsFromConfiguration());assert(wish()==configured);
    loadOk=true;terminalAfterLoad=true;assert(EEPROM::restoreEEPROMSettingsFromConfiguration());assert(wish()==configured);
    Printer::injectedFault=terminalAfterLoad=false;busyAfterLoad=true;assert(EEPROM::restoreEEPROMSettingsFromConfiguration());assert(wish()==configured);
    resetBusy=busyAfterLoad=false;p.servicingMotion_=true;assert(EEPROM::restoreEEPROMSettingsFromConfiguration());assert(wish()==configured);
    p.servicingMotion_=false;assert(EEPROM::restoreEEPROMSettingsFromConfiguration());assert(wish()==defaults());
    cycle(eSteps(SCRIPT_RETRACT_MM));
    std::printf("CU-050 tools=%d default=%.2f ingress=%u lifetime=%u geometry=%u ledger=%u reset and invalid-motion PASS\n",
        NUM_EXTRUDER,double(SCRIPT_RETRACT_MM),ingress,lifetime,geometry,ledger);
}
