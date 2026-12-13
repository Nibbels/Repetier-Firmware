// Exercise the foreground jog owner with real XYZ, modal and planner ledgers.
// Only the delivered motor slots and external guards are driven by the fixture.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
constexpr uint8_t X_AXIS=0, Y_AXIS=1, Z_AXIS=2, E_AXIS=3;
#define INLINE inline
#define Z_ENDSTOP_DRIVE_OVER 0.1f
#define INVERT_Z_DIR false
#define DEVICE_TYPE_RF1000 1000
#define DEVICE_TYPE_RF2000 2000
#define DEVICE_TYPE_RF2000v2 2002
constexpr int LOW=0,HIGH=1,Z_MIN_PIN=0,Z_MAX_PIN=1,Z_STEP_PIN=2,Z_DIR_PIN=3;
int pins[4]={1,1,0,0};
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { pins[Number]=value; }
    static void high() { write(true); }
    static void low() { write(false); }
    static bool read() { return pins[Number]; }
};
}
bool irqEnabled=true;
struct InterruptProtectedBlock {
    bool saved=irqEnabled;
    InterruptProtectedBlock(){irqEnabled=false;}
    ~InterruptProtectedBlock(){unprotect();}
    void unprotect(){irqEnabled=saved;}
};
namespace HAL { void allowInterrupts(){} void forbidInterrupts(){} unsigned timeInMilliseconds(){return 10;} }
namespace RMath { using std::min; }
#include "RMathBounds.h"
#include "XYMotion.h"
#include "ZMotion.h"
#include "MoveTarget.h"
#include "CartesianPlanner.h"
#include "PrintJob.h"
#include "z-owner.inc"
enum class GuardedStop : uint8_t { Normal };
namespace PrintLine {
    bool active=false,lines=false,stopping=false,reject=false;
    int32_t requested[4];
    float feed=0;
    bool directMoveActive(){return active;}
    bool hasLines(){return lines;}
    void reserveDirectMove(bool stoppable){assert(stoppable&&!active);active=true;stopping=false;}
    void stopDirectMove(){if(active)stopping=true;}
    void abortDirectMoveForEmergency(){active=false;}
    void prepareDirectMove(const int32_t* steps,bool stoppable,float rate,GuardedStop guard,bool jog) {
        assert(active && stoppable && guard==GuardedStop::Normal && jog);
        std::copy(steps,steps+4,requested); feed=rate;
        if(reject)active=false;
    }

}
namespace EEPROM { bool valid=true; bool settingsReady(){return valid;} }
namespace Commands { bool entry=true;bool panelJogEntryAllowed(){return entry;} }
namespace TemperatureController { bool tuning=false;bool autotuneActive(){return tuning;} }
bool scan=false;
bool isAnyScanRunning(){return scan;}
struct Panel {
    bool held=true;
    unsigned closed=0;
    bool maintenanceHoldCurrentLocked()const{return held;}
    void leaveMaintenanceForHost(){++closed;}
} uid;
namespace Printer {
    XYMotion xyMotion;
    ZMotion zMotion(1280);
    PrintJob printJob;
    MoveTarget moveTarget;
    CartesianPlanner cartesianPlanner;
    struct {
        bool stable=false,paused=false;
        int32_t back=-50000;
        bool isSettled()const{return stable;}
        bool isPaused()const{return paused;}
        bool blocksCalibration()const{return paused;}
        int32_t limitZJog(int32_t s)const{return stable?std::max(back,s):s;}
    } pause;
    struct { bool active_=false;bool active(){return active_;} } startLine;
    bool needsHome=false,xyHomed[2]={true,true},minHit[2]={false,false};
    const float calibration[3]={80,100,1280};
    float stepsPerMm(uint8_t a){return calibration[a];}
    float mmPerStep(uint8_t a){return 1.0f/calibration[a];}
    int32_t softwareEndstopSteps(uint8_t a){return a==Z_AXIS ? zMotion.maxSteps():int32_t(200*calibration[a]);}
    bool isMinEndstopHit(uint8_t a){return a==Z_AXIS?ZMotion::minSwitchHit():minHit[a];}
    bool isZMaxEndstopHit(){return zMotion.maxEndstopHit();}
    bool isAxisHomed(uint8_t a){return a==Z_AXIS?zMotion.isHomed():xyHomed[a];}
    bool toolHomingRequired(){return needsHome;}
    void stopDirectAxis(uint8_t a){if(a==Z_AXIS)zMotion.stopDirectMove();else xyMotion.stopDirect(a);}
    const DirectPosition& directPosition(uint8_t a){return a==Z_AXIS?zMotion.directPosition():xyMotion.directPosition(a);}
    int32_t directSteps(uint8_t a){return directPosition(a).steps();}
    bool panelJogActive();
    bool canStartPanelJog();
    bool startPanelJog(int8_t,int8_t,int8_t,bool);
    void releasePanelJog();void servicePanelJog();void invalidatePanelJog();
}
#include "panel-owner.inc"

static void deliver(uint8_t a,int count) {
    using namespace Printer;
    assert(PrintLine::active);
    const int dir=PrintLine::requested[a]>0?1:-1;
    assert(count<=std::abs(PrintLine::requested[a]));
    for(int i=0;i<count;++i) {
        if(a==Z_AXIS) assert(zMotion.stepPath(ZMotion::Path::StoppableDirect,dir));
        else {xyMotion.recordMotorStep(a,dir);xyMotion.advanceDirect(a,dir);}
    }
}
static void finish(uint8_t a) {
    using namespace Printer;
    assert(panelJogActive() && PrintLine::active);
    if(a==Z_AXIS)zMotion.stopDirectMove();else xyMotion.stopDirect(a);
    PrintLine::active=false;servicePanelJog();servicePanelJog();
    assert(!panelJogActive());
}
int main() {
    using namespace Printer;
    zMotion.configureTravel(1280,200);zMotion.setHomed(true);
    moveTarget.setMachineMM(E_AXIS,17.0f,0.00001f);
    moveTarget.setWorkOffsetMM(X_AXIS,-6);moveTarget.setWorkOffsetMM(Y_AXIS,12);
    for(uint8_t a=0;a<3;++a) {
        const int base=1000;
        cartesianPlanner.setAxisSteps(a,base+8); // Existing correction belongs to the original target.
        moveTarget.setMachineMM(a,10.0f,0.00001f);
        if(a==Z_AXIS){zMotion.setNominalSteps(base);zMotion.setMotorReference(base);zMotion.requestDirectMove(3);
            for(unsigned i=0;i<3;++i)assert(zMotion.stepPath(ZMotion::Path::StoppableDirect,1));}
        else {xyMotion.setNominalSteps(a,base);xyMotion.setMotorSteps(a,base+3);xyMotion.requestDirect(a,3);for(unsigned i=0;i<3;++i)xyMotion.advanceDirect(a,1);}
        const int q=a==Z_AXIS?128:int(calibration[a]);
        assert(startPanelJog(a==0,a==1,a==2,false));
        assert(PrintLine::requested[a]==q && !PrintLine::stopping);
        assert(!startPanelJog(1,0,0,true) && panelJogActive());
        deliver(a,q/4);releasePanelJog();assert(PrintLine::stopping);
        deliver(a,2);finish(a); // Final accepted displacement includes the brake tail.
        const int closed=q/4+2;
        assert(directSteps(a)==3&&directPosition(a).target()==3);
        assert(cartesianPlanner.lastQueuedSteps(a)==base+8+closed);
        assert((a==Z_AXIS?zMotion.nominalSteps():xyMotion.nominalSteps(a))==base+closed);
        assert(std::fabs(moveTarget.machineMM(a)+moveTarget.remainderMM(a)-
                         (10.00001f+closed/calibration[a]))<1e-5f);
    }
    // Three clipped queue slots at Y-max have advanced only the nominal
    // ledger. A negative jog moves the motor immediately and keeps that debt
    // available for the next queued reversal. X retains its own direct offset.
    const int32_t yMax=softwareEndstopSteps(Y_AXIS);
    const int32_t xNominal=xyMotion.nominalSteps(X_AXIS);
    const int32_t xMotor=xyMotion.motorSteps(X_AXIS);
    xyMotion.setMotorSteps(Y_AXIS,yMax);
    xyMotion.setNominalSteps(Y_AXIS,yMax-3);
    for(int i=0;i<3;++i){
        xyMotion.recordSkippedStep(Y_AXIS,1);
        xyMotion.advanceNominal(Y_AXIS,1);
    }
    cartesianPlanner.setAxisSteps(Y_AXIS,yMax);
    moveTarget.setMachineMM(Y_AXIS,200.0f);
    assert(startPanelJog(0,-1,0,true));
    deliver(Y_AXIS,6);releasePanelJog();deliver(Y_AXIS,2);finish(Y_AXIS);
    assert(xyMotion.nominalSteps(Y_AXIS)==yMax-8 && xyMotion.motorSteps(Y_AXIS)==yMax-8);
    assert(cartesianPlanner.lastQueuedSteps(Y_AXIS)==yMax-8 && directSteps(Y_AXIS)==3);
    assert(xyMotion.queuedOvertravel(Y_AXIS)==3);
    for(int i=0;i<5;++i){
        const bool consumed=xyMotion.repayQueuedOvertravel(Y_AXIS,-1);
        assert(consumed==(i<3));
        if(!consumed)xyMotion.recordMotorStep(Y_AXIS,-1);
        xyMotion.advanceNominal(Y_AXIS,-1);
    }
    assert(xyMotion.queuedOvertravel(Y_AXIS)==0 && xyMotion.motorSteps(Y_AXIS)==yMax-10);
    assert(xyMotion.nominalSteps(Y_AXIS)==yMax-13 && directSteps(Y_AXIS)==3);
    assert(xyMotion.nominalSteps(X_AXIS)==xNominal && xyMotion.motorSteps(X_AXIS)==xMotor &&
           directSteps(X_AXIS)==3 && directPosition(X_AXIS).target()==3);
    // A held request on an unknown Z axis stays relative. RF1000 has a
    // software upper bound, whereas RF2000/v2 sample the physical switch.
    zMotion.setHomed(false);
    const int32_t savedMotor=zMotion.motorSteps();
    zMotion.setMotorReference(zMotion.maxSteps());
    pins[Z_MAX_PIN]=HIGH;
#if MOTHERBOARD == DEVICE_TYPE_RF1000
    assert(!startPanelJog(0,0,1,true));
#else
    pins[Z_MAX_PIN]=LOW;
    assert(!startPanelJog(0,0,1,true));
    pins[Z_MAX_PIN]=HIGH;
#endif
    zMotion.setMotorReference(savedMotor);
    assert(startPanelJog(0,0,1,true) && PrintLine::requested[Z_AXIS]==3*1280 && PrintLine::feed==1);
    deliver(Z_AXIS,3);finish(Z_AXIS);
    assert(!zMotion.isHomed());
    pins[Z_MIN_PIN]=LOW;
    assert(!startPanelJog(0,0,-1,false));
    assert(startPanelJog(0,0,1,false));
    deliver(Z_AXIS,1);finish(Z_AXIS);
    pins[Z_MIN_PIN]=HIGH;
    zMotion.setHomed(true);
    assert(moveTarget.workOffsetMM(X_AXIS)==-6&&moveTarget.workOffsetMM(Y_AXIS)==12);
    assert(moveTarget.machineMM(E_AXIS)==17&&moveTarget.remainderMM(E_AXIS)==0.00001f);
    assert(!startPanelJog(1,1,0,true)&&!startPanelJog(0,0,0,false)&&!startPanelJog(2,0,0,false));
    // Work-space end vote and signed controller limits.
    xyMotion.setMotorSteps(0,softwareEndstopSteps(0)-7);
    assert(startPanelJog(1,0,0,true)&&PrintLine::requested[0]==7);deliver(0,7);finish(0);
    assert(!startPanelJog(1,0,0,true));
    // Unequal X/Y calibration, with full slot delivery and both ledgers.
    // Unknown-axis hold is a finite 10 mm request, not the homed hold to
    // a travel/time limit. Also exercise ten unclipped 1 mm homed taps,
    // the normal case in a print pause.
    const auto checkX=[&](bool paused,bool held,int count) {
        const auto motor=xyMotion.motorSteps(X_AXIS);
        const auto nominal=xyMotion.nominalSteps(X_AXIS);
        const auto direct=directSteps(X_AXIS);
        const auto queued=cartesianPlanner.lastQueuedSteps(X_AXIS);
        const auto target=moveTarget.machineMM(X_AXIS)+moveTarget.remainderMM(X_AXIS);
        const auto yMotor=xyMotion.motorSteps(Y_AXIS);
        const auto yNominal=xyMotion.nominalSteps(Y_AXIS);
        const auto yDirect=directSteps(Y_AXIS);
        const auto yQueued=cartesianPlanner.lastQueuedSteps(Y_AXIS);
        assert(startPanelJog(1,0,0,held));
        assert(PrintLine::requested[X_AXIS]==count && !PrintLine::requested[Y_AXIS] &&
               !PrintLine::requested[Z_AXIS] && !PrintLine::requested[E_AXIS]);
        assert(PrintLine::feed==(isAxisHomed(X_AXIS)?30:5));
        deliver(X_AXIS,count);finish(X_AXIS);
        assert(xyMotion.motorSteps(X_AXIS)==motor+count);
        assert(xyMotion.nominalSteps(X_AXIS)==nominal+(paused?0:count));
        assert(directSteps(X_AXIS)==direct+(paused?count:0));
        assert(cartesianPlanner.lastQueuedSteps(X_AXIS)==queued+(paused?0:count));
        assert(std::fabs(moveTarget.machineMM(X_AXIS)+moveTarget.remainderMM(X_AXIS)-
                         (target+(paused?0:count/calibration[X_AXIS])))<1e-5f);
        assert(xyMotion.motorSteps(Y_AXIS)==yMotor && xyMotion.nominalSteps(Y_AXIS)==yNominal &&
               directSteps(Y_AXIS)==yDirect && cartesianPlanner.lastQueuedSteps(Y_AXIS)==yQueued);
    };
    xyHomed[0]=false;xyMotion.setMotorSteps(0,0);minHit[0]=true;
    assert(!startPanelJog(-1,0,0,true));
    minHit[0]=false;
    checkX(false,true,800);assert(!isAxisHomed(X_AXIS));
    xyHomed[0]=true;
    for(int i=0;i<10;++i)checkX(false,false,80);
    // A nonidle print remains ineligible across a host refill gap.
    printJob.admitPrintMotion();assert(!canStartPanelJog());
    pause.stable=pause.paused=true;pause.back=-11;PrintLine::lines=true;
    xyHomed[0]=false;
    checkX(true,true,800);assert(!isAxisHomed(X_AXIS));
    xyHomed[0]=true;
    for(int i=0;i<10;++i)checkX(true,false,80);
    xyMotion.setMotorSteps(X_AXIS,softwareEndstopSteps(X_AXIS)-7);
    checkX(true,true,7);
    assert(!startPanelJog(1,0,0,true));
    const auto oldZ=zMotion.nominalSteps();
    const auto priorZ=moveTarget.machineMM(Z_AXIS);
    assert(startPanelJog(0,0,-1,true)&&PrintLine::requested[2]==-11);
    deliver(2,11);finish(2);
    assert(zMotion.nominalSteps()==oldZ&&moveTarget.machineMM(Z_AXIS)==priorZ&&directSteps(2)==3-11);
    pause.stable=false;assert(!canStartPanelJog());
    pause.paused=false;PrintLine::lines=false;printJob.finishPrintMotion();
    // In-flight Z compensation can consume an accepted logical jog slot without a STEP edge.
    const auto before=zMotion.motorSteps();const auto pos=zMotion.nominalSteps();
    zMotion.requestCorrection(-4);
    assert(startPanelJog(0,0,1,false));deliver(2,4);finish(2);
    assert(zMotion.motorSteps()==before&&zMotion.nominalSteps()==pos+4&&directSteps(2)==3-11);
    {const auto saved=printJob;assert(printJob.beginMechanicalStop());assert(!canStartPanelJog());printJob=saved;}
    for(bool* guard:{&needsHome,&scan,&startLine.active_,&TemperatureController::tuning}){
        *guard=true;assert(!canStartPanelJog());*guard=false;
    }
    Commands::entry=false;assert(!canStartPanelJog());Commands::entry=true;
    EEPROM::valid=false;assert(!canStartPanelJog());EEPROM::valid=true;
    uid.held=false;assert(!startPanelJog(1,0,0,true));uid.held=true;
    PrintLine::reject=true;assert(!startPanelJog(0,1,0,true)&&!panelJogActive());PrintLine::reject=false;
    assert(startPanelJog(0,1,0,true));invalidatePanelJog();
    assert(uid.closed==1&&!panelJogActive()&&!PrintLine::active);
    assert(directPosition(Y_AXIS).remaining()==0);
    std::puts("Panel jog passes. XYZ click/hold, calibrated limits, G92/offset/Z correction preservation, partial stop, pause, unhomed, handoff and shutdown.");
}
