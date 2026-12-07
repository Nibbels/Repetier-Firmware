// CU-050 actual fragments, fixture devices only. No timing/release claim.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <string>
#include <initializer_list>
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
#define MENU_MODE_PAUSED 1
struct InterruptProtectedBlock {
    InterruptProtectedBlock() {}
    ~InterruptProtectedBlock() {}
};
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
    void printF(const char* s,int32_t n){report+=s;report+=std::to_string(n);}
    void printF(const char* s,float n){report+=s;report+=std::to_string(n);}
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
} extruder[NUM_EXTRUDER];
Extruder* Extruder::current=&extruder[0];
float Extruder::motionJerk_=0;
struct MotorWake { bool readyFor(uint8_t) const{return true;} } motorWake;
bool scan=false, drainOk=true, toolOffsetOk=true, homing=false, loadOk=true;
bool isAnyScanRunning(){return scan;}
bool moveToolOffset(int32_t,int32_t,bool){return toolOffsetOk;}
namespace Commands {
    enum class MotionWait{AllOutputs};
    enum class PauseWait{Resume,Cancel};
    bool waitForMotion(MotionWait,PauseWait){return drainOk;}
}
namespace Printer {
    PrintPause pause;
    ExtrusionOutput extrusionOutput;
    struct {void cancel(){}} idleStatus;
    struct PrintJob {bool commandsBlocked() const{return false;}} printJob;
    bool blockAll=false;
    unsigned faults=0;
    float calibration[4]={80,100,1280,280},feed=20;
    int32_t positions[3]={}, physicalE=0, lastE=0;
    bool blockE=false;
    struct Pos {int32_t p;int32_t steps() const{return p;}};
    Pos directPosition(uint8_t a){return Pos{positions[a]};}
    void setMenuMode(int,bool){}
    bool toolHomingRequired(){return homing;}
    bool isAxisHomed(uint8_t){return true;}
    float stepsPerMm(uint8_t a){return calibration[a];}
    float mmPerStep(uint8_t a){return 1.0f/calibration[a];}
    int32_t softwareEndstopSteps(uint8_t){return 20000;}
    float axisMaxFeedrate(uint8_t){return feed;}
    void setAxisMaxFeedrate(uint8_t,float f){feed=f;}
    void applyToolMotionSettings(float steps,float f,float){calibration[E_AXIS]=steps;feed=f;}
    void latchMotionFault(){++faults;blockAll=true;}
    void offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e){
        positions[0]+=x;positions[1]+=y;positions[2]+=z;lastE=e;
        if(blockE)return;
        // Exact delivered pulse count in fixture; no timer or pressure model.
        physicalE+=e;
        int8_t sign=e<0?-1:1;
        for(int32_t n=0;n<RMath::absolute(e);++n)pause.recordDirectExtrusion(sign);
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
bool loadFull(bool reset,bool startup){
    assert(reset&&!startup);
    if(!loadOk)return false;
    Extruder::applyCurrentSettings();
    return true;
}
struct EEPROM {static void restoreEEPROMSettingsFromConfiguration();};
#include "factory.inc"
bool PrintPause::finishExtrusion(Phase){return drainOk;}
void PrintPause::park(){settle(0);}
void PrintPause::settle(uint32_t,uint32_t){phase_=Phase::Paused;}
#include "pause.inc"
void command(float e,unsigned mask=8,float x=0){
    GCode c;c.mask=mask;c.E=e;c.X=x;setPauseParkingOffsets(&c);
}
int32_t steps(float mm){return int32_t(mm*Extruder::current->stepsPerMM);}
void begin(int32_t expected){
    auto &p=Printer::pause;
    p.retract(PrintPause::Destination::InPlace);
    assert(p.isSettled()&&Printer::lastE==-expected&&p.extruderReturnSteps_==expected);
}
void resume(int32_t expected){
    auto &p=Printer::pause;
    p.phase_=PrintPause::Phase::Returning;
    assert(p.moveBackToPrintPosition()&&Printer::lastE==expected&&!p.extruderReturnSteps_);
    p.phase_=PrintPause::Phase::Running;
}
void cycle(int32_t expected){
    int32_t before=Printer::physicalE;
    begin(expected);resume(expected);
    assert(Printer::physicalE==before);
}
void reset(){
    Printer::pause=PrintPause{};
    Printer::blockAll=false;Printer::faults=0;Printer::physicalE=0;
    Printer::lastE=0;Printer::blockE=false;drainOk=true;loadOk=true;
    Extruder::current=&extruder[0];
    for(uint8_t i=0;i<NUM_EXTRUDER;++i){
        extruder[i]=Extruder{};
        extruder[i].id=i;
        extruder[i].stepsPerMM=i?133.25f:280.0f;
    }
    Extruder::applyCurrentSettings();
    Printer::pause.restoreDefaultParking();
}
int main(){
    unsigned ingress=0, lifetime=0, mismatches=0;
    const float requests[]={-100,-0.9f,0,0.9f,1,1.9f,2,3,3.9f,4,5,5.9f,100};
    const int mm[]={0,0,0,0,1,1,2,3,3,4,5,5,5};
    for(unsigned i=0;i<sizeof(requests)/sizeof(*requests);++i){
        reset();
        cycle(steps(SCRIPT_RETRACT_MM));
        Com::report.clear();
        command(requests[i]);
        assert(Com::report=="M3105: new extruder pause offset: "+std::to_string(mm[i])+" [mm]\n");
        cycle(steps(mm[i]));++ingress;
        auto check=[&]{
            int32_t wanted=steps(mm[i]), old=steps(SCRIPT_RETRACT_MM);
            if(!CANDIDATE&&wanted!=old)++mismatches;
            cycle(CANDIDATE?wanted:old);++lifetime;
        };
        Extruder::applyCurrentSettings();check();
        Extruder::current->maxFeedrate=15;Extruder::applyCurrentSettings();check();
        Extruder::current->maxAcceleration=800;Extruder::applyCurrentSettings();check();
        Extruder::current->stepsPerMM=560;Extruder::applyCurrentSettings();check();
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
    reset();command(3);
    auto& p=Printer::pause;
    p.setParkSteps(X_AXIS,17);
    for(float invalid:{std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity(),
                       -std::numeric_limits<float>::infinity()}){
        auto errors=Com::errors;command(invalid,9,10);
        assert(Com::errors==errors+1&&p.parkSteps(X_AXIS)==17);
        cycle(840);++ingress;
    }
    auto errors=Com::errors;command(0,0);assert(Com::errors==errors+1);cycle(840);++ingress;
    // Future setting changes must not rewrite a live return ledger.
    begin(840);command(5);resume(840);cycle(1400);
    // Fully blocked manual jog preserves the automatic retract; actual motion
    // starts from the prepared physical filament position after Play.
    begin(1400);p.returnBeforeJog_=p.extruderReturnSteps_;
    p.phase_=PrintPause::Phase::ManualExtrusion;Printer::blockE=true;
    Printer::offsetRelativeStepsCoordinates(0,0,0,20);Printer::blockE=false;
    p.finishManualExtrusion();resume(1400);assert(Printer::physicalE==0);
    begin(1400);p.returnBeforeJog_=p.extruderReturnSteps_;p.phase_=PrintPause::Phase::ManualExtrusion;
    Printer::offsetRelativeStepsCoordinates(0,0,0,20);
    p.finishManualExtrusion();resume(0);assert(Printer::physicalE==-1380);
    // An accepted but canceled pending pulse is not physical motion.
    reset();command(3);begin(840);p.returnBeforeJog_=p.extruderReturnSteps_;
    p.phase_=PrintPause::Phase::ManualExtrusion;p.recordDirectExtrusion(1);
    p.discardPendingExtrusion(1);p.finishManualExtrusion();resume(840);
    assert(Printer::physicalE==0);
    reset();command(5);loadOk=false;EEPROM::restoreEEPROMSettingsFromConfiguration();cycle(1400);
    loadOk=true;EEPROM::restoreEEPROMSettingsFromConfiguration();cycle(steps(SCRIPT_RETRACT_MM));
    // Late unrepresentable calibration: production apply/validation owns the
    // normal admission. The proposal's retract conversion independently fails closed.
#if CANDIDATE
    reset();command(5);Printer::calibration[E_AXIS]=1e10f;
    p.retract(PrintPause::Destination::InPlace);
    assert(Printer::faults==1&&Printer::physicalE==0&&Printer::blockAll);
#else
    assert(mismatches>0);
#endif
    std::printf("CU-050 proposal=%d tools=%d default=%.2f ingress=%u lifetime=%u old-reset-mismatches=%u; ledger/reset PASS\n",
        CANDIDATE,NUM_EXTRUDER,double(SCRIPT_RETRACT_MM),ingress,lifetime,mismatches);
}
