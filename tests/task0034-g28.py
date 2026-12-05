#!/usr/bin/env python3
"""Replay G28's actual homing orchestration and reference publication.
The queue mock models settled switch observations, not the AVR trajectory.
The separate guarded-drive replay exercises physical pulse and limit paths.
"""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/Homing.cpp").read_text()
axes=src[src.index("__attribute__((noinline)) void Printer::homeXYAxis("):src.index("void Printer::homeDigits()")]
printer=(root/"Repetier/Printer.cpp").read_text()
enable=printer[printer.index("void Printer::enableCMPnow("):printer.index("void Printer::admitPrintMotion()")]
homing=src[src.index("__attribute__((noinline)) bool Printer::homeAxis("):]
motion=(root/"Repetier/GCodeMotion.cpp").read_text()
g28=motion[motion.index("void homeAxes("):motion.index("void selectAbsolutePositioningWithSource(")]
prelude=r"""
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <initializer_list>
#include "MotorWake.h"
MotorWake motorWake;
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
constexpr int X_AXIS=0,Y_AXIS=1,Z_AXIS=2;
constexpr float ENDSTOP_X_BACK_MOVE=1, ENDSTOP_Y_BACK_MOVE=2, ENDSTOP_Z_BACK_MOVE=1;
constexpr float Z_ENDSTOP_MAX_HYSTERESIS=0.1f;
constexpr float ENDSTOP_X_RETEST_REDUCTION_FACTOR=2, ENDSTOP_Y_RETEST_REDUCTION_FACTOR=4, ENDSTOP_Z_RETEST_REDUCTION_FACTOR=2;
enum Fault { None, NoSeekContact, StuckClosed, NoRetestContact, QueueReject,
             DriverLost, MechanicalStop, JobBlocked, OffsetShort };
static Fault fault;
static int faultAxis, moves[3], refs[3], offsetMoves, digits, reports, eResets;
static bool contacts[3], homed[3], masked, panel, drain, zSafe, scan, scanAbort, settings;
static int32_t motor[3], nominal[3];
static bool mode,modeDuringDrain,scanAdmittedDuringWait,externalScan,stopDuringDigits;
static int32_t targetCmp,appliedCmp,directZ,scanZ;
bool isAnyScanRunning(){return scan||externalScan;}
struct InterruptProtectedBlock {
    bool old=masked;
    InterruptProtectedBlock(){masked=true;}
    void unprotect(){masked=old;}
    ~InterruptProtectedBlock(){unprotect();}
};
struct UIDisplay {
    void setStatusP(const char*){assert(!masked);}
    void refreshPage(){assert(!masked);}
    struct ScopedActionExclusion {
        bool old=panel;
        explicit ScopedActionExclusion(UIDisplay&){panel=true;}
        ~ScopedActionExclusion(){panel=old;}
    };
};
static UIDisplay uid;
namespace HAL { uint32_t timeInMilliseconds(){return 0;} }
namespace Com { void printFLN(const char*){assert(!masked);} }
namespace EEPROM { bool settingsReady(){return settings;} }
namespace RMath { using std::min; using std::max; }
enum class ScanAbort { EndstopProtection };
namespace Calibration {
struct Session {
    bool dispatching(){return scan;}
    void requestAbort(ScanAbort){scanAbort=true;}
} scanSession;
}
struct Extruder { float offsetMM[2]; static Extruder* current; };
Extruder extruder[2]={{{0,0}},{{2,3}}};
Extruder* Extruder::current=&extruder[0];
namespace Printer {
bool blockAll, movementLocked;
struct Job {bool blocked; bool commandsBlocked()const{return blocked;}} printJob;
struct { void recordActivity(uint32_t){assert(!masked);} } inactivity;
struct { void cancel(){} void schedule(uint32_t){} } idleStatus;
int32_t maxSoftEndstopSteps_[3]={10000,9876,10000};
float homingFeedrate_[3]={50,36,5},axisStepsPerMM_[3]={100,100,100};
// Catch a coordinate conversion read performed under the publication mask.
struct StepScale { float value; operator float() const { assert(!masked);return value; } };
StepScale axisMMPerSteps_[3]={{0.01f},{0.01f},{0.01f}};
float stepsPerMm(int a){return axisStepsPerMM_[a];}
char anyHomeDir(uint8_t){return -1;}
void resetDirectAxis(int){}
bool isXMinEndstopHit(){return contacts[X_AXIS];}
bool isYMinEndstopHit(){return contacts[Y_AXIS];}
bool isMinEndstopHit(uint8_t axis){return contacts[axis];}
bool isZMinEndstopHit(){return contacts[Z_AXIS];}
bool zStepperEnabled(){return motorWake.readyFor(4);}
bool isAxisHomed(int a){return homed[a];}
bool isZHomeSafe(){return zSafe;}
bool areAxisHomed(){return homed[0]&&homed[1]&&homed[2];}
void enableCMPnow();
void disableCMPnow(){mode=false;targetCmp=0;}
bool movementUnlocked(){return !movementLocked;}
void setHomed(int x,int y,int z) {
    assert(!masked);
    int val[]={x,y,z};
    for(int a=0;a<3;++a)if(val[a]!=-1)
        homed[a]=val[a]&&!printJob.commandsBlocked();
    if(!areAxisHomed()){mode=false;targetCmp=0;}
}
void allowMovement(){movementLocked=false;}
void lockMovement(){movementLocked=true;}
void setAxis(int a,int32_t s,float mm){assert(masked&&mm==s*0.01f);nominal[a]=s;++refs[a];}
void setXAxisSteps(int32_t s,float mm){setAxis(X_AXIS,s,mm);}
void setYAxisSteps(int32_t s,float mm){setAxis(Y_AXIS,s,mm);}
void setZAxisSteps(int32_t s,float mm){setAxis(Z_AXIS,s,mm);}
void setEPositionMM(float value){assert(value==0);++eResets;}
struct { void setMotorSteps(int a,int32_t s){assert(masked);motor[a]=s;} } xyMotion;
struct {
    int32_t maxSteps(){return 10000;}
    uint16_t minOvertravel(){return 25;}
    void resetDirectPosition(){assert(masked);directZ=0;}
    void clearScanAndCorrection(){assert(masked);scanZ=targetCmp=appliedCmp=0;}
    void enableCompensation(){mode=true;}
    void setMotorReference(int32_t s){assert(masked);motor[Z_AXIS]=s;}
    void setHomed(bool value){assert(masked);homed[Z_AXIS]=value;}
} zMotion;
struct { void resetTracking(int32_t oneMM){assert(!masked && oneMM==int32_t(axisStepsPerMM_[Z_AXIS]));} } layers;
struct { void clearSenseOffset(float){} } zOffset;
struct { void setThresholdDigits(int){} void resetWindow(){} } senseOffsetControl;
struct { void reset(){assert(masked);} } extrusionCompensation;
bool move(int axis,float distance,bool seek) {
    assert(panel&&!masked&&!homed[axis]&&!mode&&!targetCmp);
    ++moves[axis];
    const Fault f=axis==faultAxis?fault:None;
    if(f==QueueReject)return false;
    if(seek && moves[axis]==1) {
        assert(distance<0);
        contacts[axis]=f!=NoSeekContact;
        motor[axis]=-123;  // arbitrary uncalibrated ledger, not the command distance
    } else if(distance>0) {
        contacts[axis]=f==StuckClosed;
        motor[axis]+=10;
    } else {
        assert(seek&&!contacts[axis]);
        contacts[axis]=f!=NoRetestContact;
        motor[axis]=-117;
        if(f==DriverLost)motorWake.beforeDisable(uint8_t(1U<<axis));
        if(f==MechanicalStop)blockAll=true;
        if(f==JobBlocked)printJob.blocked=true;
    }
    return true;
}
bool queueRelativeStepsCoordinates(long x,long y,long z,long e,float speed,bool wait,bool seek) {
    assert(wait&&seek&&!e);
    if (x||y) {
        const int axis=x?X_AXIS:Y_AXIS;
        const int32_t clearance=NUM_EXTRUDER==1?0:(x?200:300);
        assert(!(x&&y)&&!z);
        assert((x?x:y)==-2*(maxSoftEndstopSteps_[axis]+2*clearance));
        assert(speed==(x?50.0f:36.0f));
    }
    return x?move(X_AXIS,x,seek):y?move(Y_AXIS,y,seek):move(Z_AXIS,z,seek);
}
bool queueRelativeMMCoordinates(float x,float y,float z,float e,float speed,bool wait,bool seek=false) {
    assert(wait&&!e);
    if (x||y) {
        const int axis=x?X_AXIS:Y_AXIS;
        assert(!(x&&y)&&!z&&seek);
        assert((x?x:y)==(moves[axis]==1?(x?1:2):(x?-2:-4)));
        assert(speed==(x?25.0f:9.0f));
    }
    return x?move(X_AXIS,x,seek):y?move(Y_AXIS,y,seek):move(Z_AXIS,z,seek);
}
void offsetRelativeStepsCoordinates(long x,long y,long z,long e) {
    assert(!z&&!e&&!masked);
    ++offsetMoves;
    const int axis=x?X_AXIS:Y_AXIS;
    motor[axis]+=x?x:y;
    if(axis==faultAxis&&fault==OffsetShort)--motor[axis];
}
void homeXYAxis(uint8_t);void homeZAxis();bool homeAxis(bool,bool,bool);
void homeAxesAndEnableCompensation(bool,bool,bool);
void homeDigits(){
    ++digits;
    if(stopDuringDigits)printJob.blocked=true;
    if(scan){
        // Reentrant periodic work at the end of full G28 sees the verified
        // switch reference with all non-scan ledgers still neutral.
        assert(!mode && !motor[Z_AXIS] && !nominal[Z_AXIS]);
        enableCMPnow();
        assert(!mode && !targetCmp && !appliedCmp && !directZ && !scanZ);
    }
}
}
struct PrintLine { static int32_t guardedAxisPosition(uint8_t a){return motor[a];} };
namespace Commands {
enum class MotionWait { AllOutputs };
enum class PauseWait { Cancel };
bool waitForMotion(MotionWait,PauseWait){
    assert(panel&&!masked);
    modeDuringDrain=mode;
    if(scanAdmittedDuringWait)externalScan=true;
    return drain;
}
void printCurrentPosition(){assert(!masked);++reports;}
}
struct GCode {
    unsigned fields=0;
    bool hasNoXYZ() const { return !(fields&7); }
    bool hasX() const { return fields&1; }
    bool hasY() const { return fields&2; }
    bool hasZ() const { return fields&4; }
    bool hasE() const { return fields&8; }
};
bool isHomingAllowed(GCode*){return settings&&!isAnyScanRunning();}
"""
main=r"""
void reset(int axis,Fault f) {
    faultAxis=axis;fault=f;offsetMoves=digits=reports=eResets=0;
    mode=true;targetCmp=21;appliedCmp=13;directZ=7;scanZ=8;
    modeDuringDrain=externalScan=scanAdmittedDuringWait=stopDuringDigits=false;
    motorWake.reset();
    motorWake.afterAsserted(7,0);
    motorWake.service(27);
    assert(motorWake.readyFor(7));
    for(int a=0;a<3;++a){
        moves[a]=refs[a]=0;contacts[a]=false;homed[a]=true;
        motor[a]=nominal[a]=100;
    }
    masked=panel=scan=scanAbort=false;drain=zSafe=settings=true;
    Printer::printJob.blocked=Printer::blockAll=false;Printer::movementLocked=true;
}
int main(){
    unsigned count=0;
    for(int a=0;a<3;++a) {
        reset(a,None);assert(Printer::homeAxis(a==0,a==1,a==2));
        assert(homed[a]&&refs[a]==1&&nominal[a]==0&&contacts[a]);
        assert(!Printer::movementLocked&&!panel&&!masked&&reports==1&&modeDuringDrain&&!mode);
        assert(moves[a]==(a==Z_AXIS?4:3));
        ++count;
        for(Fault f:{NoSeekContact,StuckClosed,NoRetestContact,QueueReject,DriverLost,MechanicalStop,JobBlocked}) {
            reset(a,f);scan=true;assert(!Printer::homeAxis(a==0,a==1,a==2));
            assert(!homed[a]&&refs[a]==0&&Printer::movementLocked&&scanAbort&&!masked&&!panel);
            if(f==NoSeekContact||f==QueueReject)assert(moves[a]==1);
            if(f==StuckClosed)assert(moves[a]==(a==Z_AXIS?11:2));
            ++count;
        }
    }
#if NUM_EXTRUDER > 1
    for(int a:{X_AXIS,Y_AXIS}) {
        reset(a,OffsetShort);assert(!Printer::homeAxis(a==0,a==1,false));
        assert(!homed[a]&&refs[a]==1&&offsetMoves==1&&Printer::movementLocked);
        ++count;
    }
#endif
    reset(X_AXIS,NoSeekContact);assert(!Printer::homeAxis(true,true,true));
    assert(!homed[X_AXIS]&&!moves[Y_AXIS]&&!moves[Z_AXIS]&&!digits);
    ++count;
    reset(Y_AXIS,NoSeekContact);zSafe=false;assert(!Printer::homeAxis(false,false,true));
    assert(!homed[Y_AXIS]&&!moves[Z_AXIS]&&!digits&&Printer::movementLocked);
    ++count;
    reset(X_AXIS,None);drain=false;assert(!Printer::homeAxis(true,true,true));
    assert(!moves[0]&&!moves[1]&&!moves[2]&&Printer::movementLocked&&!digits&&!mode);
    ++count;
    reset(X_AXIS,None);GCode request;GCodeCommands::homeAxes(&request);
    assert(homed[0]&&homed[1]&&homed[2]&&digits==1&&!Printer::movementLocked&&mode);
    ++count;
    reset(Z_AXIS,None);scan=true;mode=false;targetCmp=0;
    assert(Printer::homeAxis(true,true,true));
    assert(!mode && !targetCmp && !appliedCmp && !directZ && !scanZ);
    assert(!motor[Z_AXIS] && !nominal[Z_AXIS] && digits==1 && homed[Z_AXIS]);
    reset(Z_AXIS,None);mode=false;targetCmp=0;scanAdmittedDuringWait=true;
    request.fields=4;GCodeCommands::homeAxes(&request);
    assert(externalScan&&!moves[Z_AXIS]&&!refs[Z_AXIS]&&!digits&&!mode&&!reports);
    reset(Z_AXIS,None);scanAdmittedDuringWait=true;
    assert(!Printer::homeAxis(false,false,true));
    assert(externalScan&&!moves[Z_AXIS]&&!reports&&mode&&targetCmp==21);
    reset(X_AXIS,None);homed[X_AXIS]=false;mode=false;request.fields=1;
    GCodeCommands::homeAxes(&request);
    assert(homed[X_AXIS]&&mode&&refs[X_AXIS]==1&&!moves[Y_AXIS]&&!moves[Z_AXIS]);
    reset(X_AXIS,None);homed[Y_AXIS]=false;mode=false;
    GCodeCommands::homeAxes(&request);
    assert(homed[X_AXIS]&&!homed[Y_AXIS]&&!mode);
    reset(X_AXIS,NoSeekContact);request.fields=0;GCodeCommands::homeAxes(&request);
    assert(!mode&&Printer::movementLocked&&!moves[Y_AXIS]&&!moves[Z_AXIS]&&!digits);
    reset(X_AXIS,None);request.fields=8;GCodeCommands::homeAxes(&request);
    assert(eResets==1&&!moves[X_AXIS]&&!moves[Y_AXIS]&&!moves[Z_AXIS]&&mode&&!reports);
    reset(X_AXIS,None);settings=false;assert(!Printer::homeAxis(true,true,true));
    assert(!moves[X_AXIS]&&mode&&targetCmp==21&&!reports);
    reset(Z_AXIS,None);stopDuringDigits=true;
    assert(!Printer::homeAxis(true,true,true)&&digits==1&&!mode);
    ++count;
    printf("G28 contact/release/retest, reference and cancellation: %u cases PASS\n",count);
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"g28.cpp"
    exe=Path(d)/"g28"
    p.write_text(prelude+"\n"+enable+"\n"+axes+"\n"+homing
                 +"\nnamespace GCodeCommands {\n"+g28+"\n}\n"+main)
    for count in (1,2):
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                        f"-DNUM_EXTRUDER={count}","-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
