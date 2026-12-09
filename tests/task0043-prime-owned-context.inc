// Actual context transitions share the existing scratch preset fence.
// Direct carriage displacement and the settled-wait result are fixtures.
static unsigned zeroWrites=0,toolSettings=0;
static bool eeZero=true,clipToolMove=false;
static bool persist(Patch p){assert(p.f==Field::F_RF_ZERO_DIGIT_STATE);++zeroWrites;eeZero=p.v==1;return true;}
namespace EEPROM {void storeDigitZeroing(bool);}
#include "zero-store.inc"
enum { UI_ACTION_DIGIT_HOMING };
static void toggleZero(){switch(UI_ACTION_DIGIT_HOMING){
#include "zero-action.inc"
}}
namespace GCodeInput {void serviceEmergencyInput(){}}
namespace HAL {void delayMilliseconds(unsigned){assert(false);}}
namespace Printer {
bool needsCMPwait(){return false;} // already settled, no physical wait proof
static int32_t directXY[2]{};
#if NUM_EXTRUDER > 1
static int32_t directSteps(uint8_t axis){assert(axis<=Y_AXIS);return directXY[axis];}
static void offsetRelativeStepsCoordinates(int32_t dx,int32_t dy,int32_t dz,int32_t de){
    assert(!dz&&!de&&interruptsEnabled);
    if(!clipToolMove){directXY[0]+=dx;directXY[1]+=dy;}
}
struct ExtrusionOutput {
    enum class Inhibit {MotorsDisabled};
    void inhibit(Inhibit){assert(!interruptsEnabled);}
    void resetDirection(){assert(!interruptsEnabled);}
    void setAdvanceEnabled(bool enabled){assert(!interruptsEnabled);advance=enabled;}
    bool advance=false;
} extrusionOutput;
#endif
}
#include "cmp-disable.inc"
#include "cmp-enable.inc"
#include "cmp-wait.inc"
#if NUM_EXTRUDER > 1
using Printer::ExtrusionOutput;
static struct MotorWake {bool readyFor(uint8_t channel){assert(channel==8||channel==16);return true;}} motorWake;
static constexpr const char* ui_text_home_unknown="home unknown";
static constexpr const char* ui_text_set_origin="set origin";
static void showError(const char*,const char*){}
#include "tool-move.inc"
#endif
void Extruder::applyCurrentSettings(){assert(interruptsEnabled);++toolSettings;}
#include "tool-switch.inc"
static void resetContext(){
    // Reset fixtures between actual prime frames, never during a live one.
    assert(!Printer::startLine.active());
    Printer::xyReferenceFlags=3;Printer::zMotion.setHomed(true);
    Printer::zMotion.enableCompensation();Printer::zMotion.clearScanAndCorrection();
    Printer::extrusionCompensation.publishRatio(0);
    Printer::directXY[0]=Printer::directXY[1]=0;
    Printer::blockAll=false;scan=clipToolMove=false;Commands::toolWaitOK=true;
    Extruder::current=&extruder[0];gauge.setZeroingEnabled(true);
    eeZero=true;zeroWrites=toolSettings=0;
    resetPauseThermal();
    resetDeposition();
}
static void cmpABA(){
    using namespace Printer;
    assert(areAxisHomed()&&zMotion.compensationEnabled());
    zMotion.requestCorrection(19);extrusionCompensation.publishRatio(1234);
    disableCMPnow();
    assert(!zMotion.compensationEnabled()&&!zMotion.correctionTarget()&&extrusionCompensation.ratio()==0);
    enableCMPnow();assert(zMotion.compensationEnabled());
}
static void homeABA(uint8_t axis){
    using namespace Printer;
    assert(areAxisHomed());
    setHomed(axis==X_AXIS?0:-1,axis==Y_AXIS?0:-1,axis==Z_AXIS?0:-1);
    assert(!areAxisHomed()&&!zMotion.compensationEnabled());
    setHomed(axis==X_AXIS?1:-1,axis==Y_AXIS?1:-1,axis==Z_AXIS?1:-1);
    enableCMPnow();assert(areAxisHomed()&&zMotion.compensationEnabled());
}
static void toolABA(){
    assert(Extruder::selectExtruderById(1,true));
#if NUM_EXTRUDER > 1
    assert(Extruder::current->id==1&&toolSettings==1&&Printer::extrusionOutput.advance);
    assert(Printer::directXY[0]==-extruder[1].offsetMM.steps(X_AXIS));
#else
    assert(Extruder::current->id==0&&!toolSettings);
#endif
    assert(Extruder::selectExtruderById(0,true));
    assert(Extruder::current->id==0&&!Printer::directXY[0]&&!Printer::directXY[1]);
#if NUM_EXTRUDER > 1
    assert(toolSettings==2&&!Printer::extrusionOutput.advance);
#endif
}
static const WriterEvent writerEvents[]={
    {"read-context",+[]{assert(Printer::areAxisHomed()&&Printer::zMotion.compensationEnabled()&&!Printer::toolHomingRequired());assert(gauge.zeroingEnabled()&&!gauge.effectiveZeroOffset());},false},
    {"CMP-ABA",+[]{cmpABA();},true},
    {"home-X-ABA",+[]{homeABA(X_AXIS);},true},
    {"home-Y-ABA",+[]{homeABA(Y_AXIS);},true},
    {"home-Z-ABA",+[]{homeABA(Z_AXIS);},true},
    {"home-noop",+[]{Printer::setHomed(1,1,1);assert(Printer::areAxisHomed()&&Printer::zMotion.compensationEnabled());},false},
    {"zero-toggle-ABA",+[]{toggleZero();assert(!gauge.zeroingEnabled()&&!eeZero&&zeroWrites==1);toggleZero();assert(gauge.zeroingEnabled()&&eeZero&&zeroWrites==2);},true},
    {"tool-ABA",+[]{toolABA();},NUM_EXTRUDER>1},
    {"tool-same",+[]{assert(Extruder::selectExtruderById(0,true));assert(!toolSettings);},false},
    {"tool-wait-denied",+[]{Commands::toolWaitOK=false;assert(!Extruder::selectExtruderById(1,true));Commands::toolWaitOK=true;assert(Extruder::current->id==0&&!toolSettings);},false},
    {"tool-scan-denied",+[]{scan=true;assert(Extruder::selectExtruderById(1,true)==(NUM_EXTRUDER==1));scan=false;assert(Extruder::current->id==0&&!toolSettings);},false},
#if NUM_EXTRUDER > 1
    {"tool-clipped",+[]{clipToolMove=true;assert(!Extruder::selectExtruderById(1,true));assert(Extruder::current->id==1&&Printer::toolHomingRequired()&&!Printer::areAxisHomed());Printer::enableCMPnow();assert(!Printer::zMotion.compensationEnabled());clipToolMove=false;Printer::setHomed(1,1,1);Printer::enableCMPnow();assert(Extruder::selectExtruderById(0,true));assert(!Printer::toolHomingRequired()&&Printer::zMotion.compensationEnabled());},true},
#endif
};
static constexpr unsigned contextCases=sizeof(writerEvents)/sizeof(writerEvents[0]);
static constexpr unsigned contextControls=NUM_EXTRUDER==1?6:5;
