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
axes=src[src.index("static __attribute__((noinline,noclone)) bool moveHomeAxis("):src.index("void Printer::homeDigits()")]
printer=(root/"Repetier/Printer.cpp").read_text()
enable=printer[printer.index("void Printer::enableCMPnow("):printer.index("void Printer::admitPrintMotion()")]
homing=src[src.index("__attribute__((noinline)) bool Printer::homeAxis("):]
motion=(root/"Repetier/GCodeMotion.cpp").read_text()
g28=motion[motion.index("void homeAxes("):motion.index("void selectAbsolutePositioning")]
extruder=(root/"Repetier/Extruder.cpp").read_text()
selectTool=extruder[extruder.index("bool Extruder::selectExtruderById("):extruder.index("void Extruder::applyCurrentSettings(")]
header=(root/"Repetier/Extruder.h").read_text()
toolOffsets=header[header.index("class ToolOffsets {"):header.index("class Extruder;")]
printerHeader=(root/"Repetier/Printer.h").read_text()
xyBits="\n".join(line for line in printerHeader.splitlines()
                 if line.startswith(("    static constexpr int xHomedMask = ",
                                     "    static constexpr int yHomedMask = ")))
assert len(xyBits.splitlines()) == 2
xyState=printerHeader[printerHeader.index("    static constexpr uint8_t toolHomingShift"):printerHeader.index("    static float feedrate;")]
permission=printerHeader[printerHeader.index("    static bool toolHomingRequired()"):printerHeader.index("    static INLINE uint8_t activeMenuModes()")]
rf=(root/"Repetier/RF.cpp").read_text()
admit=rf[rf.index("bool isMovingAllowed("):rf.index("bool hardwareTypeMatches(")]
toolMove=extruder[extruder.index("__attribute__((noinline)) int32_t ToolOffsets::steps("):extruder.index("void ToolOffsets::adjustSecondary(")]
prelude=r"""
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <initializer_list>
#include <string>
#include "Constants.h"
#include "ManualMotion.h"
#include "MotorWake.h"
#include "MotionSafety.h"
MotorWake motorWake;
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
constexpr float ENDSTOP_X_BACK_MOVE=1, ENDSTOP_Y_BACK_MOVE=2, ENDSTOP_Z_BACK_MOVE=1;
constexpr float Z_ENDSTOP_MAX_HYSTERESIS=0.1f;
constexpr float ENDSTOP_X_RETEST_REDUCTION_FACTOR=2, ENDSTOP_Y_RETEST_REDUCTION_FACTOR=4, ENDSTOP_Z_RETEST_REDUCTION_FACTOR=2;
enum Fault { None, NoSeekContact, StuckClosed, NoRetestContact, QueueReject,
             DriverLost, MechanicalStop, JobBlocked, OffsetShort };
static Fault fault;
static int faultAxis, moves[3], refs[3], offsetMoves, digits, reports, eResets;
static bool contacts[3], homed[3], masked, panel, homingMenu, drain, zSafe, scan, scanAbort, settings;
static int32_t motor[3], nominal[3];
static bool mode,modeDuringDrain,scanAdmittedDuringWait,externalScan,stopDuringDigits;
enum class MaintenanceHandoff { None, Released, Waited };
static MaintenanceHandoff maintenanceHandoff;
static int32_t targetCmp,appliedCmp,directZ,scanZ;
bool isAnyScanRunning(){return scan||externalScan;}
struct InterruptProtectedBlock {
    bool old=masked;
    InterruptProtectedBlock(){masked=true;}
    void unprotect(){masked=old;}
    ~InterruptProtectedBlock(){unprotect();}
};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
#include "ZOffset.h"
struct UIDisplay {
    void leaveMaintenanceForHost(){
        assert(panel && homingMenu && !masked && maintenanceHandoff==MaintenanceHandoff::None);
        maintenanceHandoff=MaintenanceHandoff::Released;
    }
    void setStatusP(const char*){assert(!masked);}
    void refreshPage(){assert(!masked);}
    struct ScopedActionExclusion {
        bool old=panel, oldHoming=homingMenu;
        explicit ScopedActionExclusion(UIDisplay&){panel=true;}
        void markHoming(){homingMenu=true;}
        ~ScopedActionExclusion(){panel=old;homingMenu=oldHoming;}
    };
};
static UIDisplay uid;
namespace HAL { uint32_t timeInMilliseconds(){return 0;} }
namespace Com {
std::string report;
void printF(const char* text){assert(!masked);report+=text;}
void printFLN(const char* text){printF(text);report+="\r\n";}
void printErrorFLN(const char*){assert(!masked);}
}
constexpr const char* ui_text_home="Home";
constexpr const char* ui_text_operation_denied="Operation denied";
constexpr const char* ui_text_home_unknown="Home unknown";
constexpr const char* ui_text_set_origin="Set origin";
void showError(const char*,const char*){assert(!masked);}
namespace EepromZones { bool machineSettingsReady(){return settings;} }
namespace EEPROM { bool settingsReady(){return settings;} }
namespace RMath { using std::min; using std::max; }
#include "RMathBounds.h"
enum class ScanAbort { EndstopProtection };
namespace Calibration {
struct Session {
    bool dispatching(){return scan;}
    void requestAbort(ScanAbort){scanAbort=true;}
} scanSession;
}
#include "tool-offsets.inc"
struct Extruder {
    ToolOffsets offsetMM;
    uint8_t id;
    float advanceL;
    static Extruder* current;
    static void applyCurrentSettings() {}
    static bool selectExtruderById(uint8_t,bool=false);
};
Extruder extruder[2]={{{0,0},0,0},{{2,3},1,0}};
static int expectedYClearance=300;
static uint8_t toolDivisor[2]={1,1};
struct ExtrusionOutput {
    enum class Inhibit { MotorsDisabled };
    void inhibit(Inhibit) {}
    void resetDirection() {}
    void setAdvanceEnabled(bool) {}
};
Extruder* Extruder::current=&extruder[0];
bool bedCalibrationReady(){return true;} // calibrated profile for the homing trace
namespace Printer {
bool injectedFault, movementUnlocked_;
uint8_t xyReferenceFlags;
void setHomed(int,int,int);
#include "permissions.inc"
ExtrusionOutput extrusionOutput;
struct Job {bool blocked; bool machineFaulted() const { return injectedFault; } bool commandsBlocked()const{return blocked;}} printJob;
struct { void recordActivity(uint32_t){assert(!masked);} } inactivity;
struct { void cancel(){} void schedule(uint32_t){} } idleStatus;
int32_t maxSoftEndstopSteps_[3]={10000,9876,10000};
float homingFeedrate_[3]={50,36,5},axisStepsPerMM_[3]={100,100,100};
// Catch a coordinate conversion read performed under the publication mask.
struct StepScale { float value; operator float() const { assert(!masked);return value; } };
StepScale axisMMPerSteps_[3]={{0.01f},{0.01f},{0.01f}};
float stepsPerMm(int a){return axisStepsPerMM_[a];}
float mmPerStep(int a){return axisMMPerSteps_[a];}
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
void servicePanelJog(){
    assert(panel && homingMenu && !masked && maintenanceHandoff==MaintenanceHandoff::Waited);
    maintenanceHandoff=MaintenanceHandoff::None;
}
void disableCMPnow(){assert(maintenanceHandoff==MaintenanceHandoff::None);mode=false;targetCmp=0;}
int32_t directSteps(int a){return motor[a];}
void setHomed(int x,int y,int z) {
    assert(!masked);
    int val[]={x,y,z};
    for(int a=0;a<3;++a)if(val[a]!=-1) {
        homed[a]=val[a]&&!printJob.commandsBlocked();
        if(a<Z_AXIS)setXYHomed(1U<<a,homed[a]);
    }
    if(!areAxisHomed()){mode=false;targetCmp=0;}
}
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
ZOffset zOffset;
SenseOffsetControl senseOffsetControl{180};
struct { void reset(){assert(masked);} } extrusionCompensation;
bool move(int axis,float distance,bool seek) {
    assert(panel&&homingMenu&&!masked&&!homed[axis]&&!mode&&!targetCmp);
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
        if(f==MechanicalStop)injectedFault=true;
        if(f==JobBlocked)printJob.blocked=true;
    }
    return true;
}
bool queueRelativeMMCoordinates(float x,float y,float z,float e,float speed,bool wait,QueueMoveMode mode) {
    assert(wait && !e && (bool(x) + bool(y) + bool(z)) == 1);
    const int axis = x ? X_AXIS : y ? Y_AXIS : Z_AXIS;
    const float distance = x ? x : y ? y : z;
    const bool seek = mode == QueueMoveMode::HomingToEndstop;
    assert(mode == (z > 0 ? QueueMoveMode::Homing : QueueMoveMode::HomingToEndstop));
    if (moves[axis] == 0) {
        const int clearance = NUM_EXTRUDER == 1 ? 0 : (x ? 200 : expectedYClearance);
        const int seekSteps = z ? -10050 : -2 * (maxSoftEndstopSteps_[axis] + 2 * clearance);
        assert(distance == seekSteps * float(axisMMPerSteps_[axis]));
        assert(speed == (x ? 50.0f : y ? 36.0f : 5.0f));
    } else if (z) {
        assert(distance == (z > 0 ? 0.1f : -1.1f));
        assert(speed == (z < 0 ? 2.5f : contacts[Z_AXIS] ? 12.5f : 5.0f));
    } else {
        const float backoff = x ? 1 : 2;
        assert(distance == (moves[axis] == 1 ? backoff : -2 * backoff));
        assert(speed == (x ? 25.0f : 9.0f));
    }
    return move(axis,distance,seek);
}
void offsetRelativeStepsCoordinates(long x,long y,long z,long e,DirectMoveMode mode=DirectMoveMode::Configured) {
    assert(!z&&!e&&!masked);
    assert(mode==(homed[x?X_AXIS:Y_AXIS]?DirectMoveMode::Configured:DirectMoveMode::Homing));
    ++offsetMoves;
    const long steps[]={x,y};
    for(int axis=0;axis<2;++axis) if(steps[axis]) {
        if(toolDivisor[axis]) motor[axis]+=steps[axis]/toolDivisor[axis];
        if(axis==faultAxis&&fault==OffsetShort)--motor[axis];
    }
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
enum class PauseWait { Cancel, Resume };
bool waitForMotion(MotionWait,PauseWait){
    assert(panel&&!masked);
    if(maintenanceHandoff==MaintenanceHandoff::Released){
        assert(homingMenu);
        maintenanceHandoff=MaintenanceHandoff::Waited;
    }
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
    masked=panel=homingMenu=scan=scanAbort=false;drain=zSafe=settings=true;
    Printer::printJob.blocked=Printer::injectedFault=false;
    Printer::xyReferenceFlags=Printer::xHomedMask|Printer::yHomedMask;
    Printer::lockMovement();
    toolDivisor[0]=toolDivisor[1]=1;
}
int main(){
    // Exercise the label and error reporting at the actual admission gate.
    reset(X_AXIS,None);
    assert(!isMovingAllowed() && Com::report=="G0/1: home axes first\r\n");
    Printer::allowMovement();
    Com::report.clear();
    assert(isMovingAllowed() && Com::report.empty());
    externalScan=true;
    Printer::injectedFault=true;
    assert(!isMovingAllowed() && Com::report.empty());
    Printer::injectedFault=false;
    assert(!isMovingAllowed() && Com::report=="G0/1: blocked during scan\r\n");
    unsigned count=0;
    for(int a=0;a<3;++a) {
        reset(a,None);assert(Printer::homeAxis(a==0,a==1,a==2));
        assert(homed[a]&&refs[a]==1&&nominal[a]==0&&contacts[a]);
        assert(Printer::movementUnlocked()&&!panel&&!homingMenu&&!masked&&reports==1&&modeDuringDrain&&!mode);
        assert(moves[a]==(a==Z_AXIS?4:3));
        ++count;
        for(Fault f:{NoSeekContact,StuckClosed,NoRetestContact,QueueReject,DriverLost,MechanicalStop,JobBlocked}) {
            reset(a,f);scan=true;assert(!Printer::homeAxis(a==0,a==1,a==2));
            assert(!homed[a]&&refs[a]==0&&!Printer::movementUnlocked()&&scanAbort&&!masked&&!panel&&!homingMenu);
            if(f==NoSeekContact||f==QueueReject)assert(moves[a]==1);
            if(f==StuckClosed)assert(moves[a]==(a==Z_AXIS?11:2));
            ++count;
        }
    }
#if NUM_EXTRUDER > 1
    for(int a:{X_AXIS,Y_AXIS}) {
        reset(a,OffsetShort);assert(!Printer::homeAxis(a==0,a==1,false));
        assert(!homed[a]&&refs[a]==1&&offsetMoves==1&&!Printer::movementUnlocked());
        ++count;
    }
#endif
    reset(X_AXIS,NoSeekContact);assert(!Printer::homeAxis(true,true,true));
    assert(!homed[X_AXIS]&&!moves[Y_AXIS]&&!moves[Z_AXIS]&&!digits);
    ++count;
    reset(Y_AXIS,NoSeekContact);zSafe=false;assert(!Printer::homeAxis(false,false,true));
    assert(!homed[Y_AXIS]&&!moves[Z_AXIS]&&!digits&&!Printer::movementUnlocked());
    ++count;
    reset(X_AXIS,None);drain=false;assert(!Printer::homeAxis(true,true,true));
    assert(!moves[0]&&!moves[1]&&!moves[2]&&!Printer::movementUnlocked()&&!digits&&!mode);
    ++count;
    reset(X_AXIS,None);GCode request;GCodeCommands::homeAxes(&request);
    assert(homed[0]&&homed[1]&&homed[2]&&digits==1&&Printer::movementUnlocked()&&mode);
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
    assert(!mode&&!Printer::movementUnlocked()&&!moves[Y_AXIS]&&!moves[Z_AXIS]&&!digits);
    reset(X_AXIS,None);request.fields=8;GCodeCommands::homeAxes(&request);
    assert(eResets==1&&!moves[X_AXIS]&&!moves[Y_AXIS]&&!moves[Z_AXIS]&&mode&&!reports);
    reset(X_AXIS,None);settings=false;assert(!Printer::homeAxis(true,true,true));
    assert(!moves[X_AXIS]&&mode&&targetCmp==21&&!reports);
    reset(Z_AXIS,None);stopDuringDigits=true;
    assert(!Printer::homeAxis(true,true,true)&&digits==1&&!mode);
    ++count;
#if NUM_EXTRUDER > 1
    // Millimetres at 100 steps/mm; expected motor positions measured from Y-min.
    // The fractional pairs exercise truncating each absolute origin before subtraction.
    for(uint8_t divisor : {0,2}) {
        reset(X_AXIS,None);
        Extruder::current=extruder;
        Printer::allowMovement();
        assert(isMovingAllowed());
        toolDivisor[X_AXIS]=divisor;
        assert(!Extruder::selectExtruderById(1));
        assert(Extruder::current==extruder+1 && !homed[X_AXIS] && homed[Y_AXIS]);
        Com::report.clear();
        assert(!Printer::movementUnlocked() && !isMovingAllowed());
        assert(Com::report=="G0/1: home after tool offset\r\n");
        Printer::allowMovement(); // ordinary panel key transition
        assert(!isMovingAllowed());
        assert(!Extruder::selectExtruderById(1) && !Extruder::selectExtruderById(0));
        toolDivisor[X_AXIS]=1;
        assert(Printer::homeAxis(false,true,false) && !isMovingAllowed());
        fault=NoRetestContact;
        assert(!Printer::homeAxis(true,false,false) && !isMovingAllowed());
        moves[X_AXIS]=0;fault=None;
        assert(Printer::homeAxis(true,false,false) && isMovingAllowed());
        assert(Extruder::selectExtruderById(1));
        ++count;
    }
    reset(Y_AXIS,None);
    Extruder::current=extruder;
    toolDivisor[X_AXIS]=toolDivisor[Y_AXIS]=0;
    assert(!Extruder::selectExtruderById(1) && !homed[X_AXIS] && !homed[Y_AXIS]);
    toolDivisor[X_AXIS]=toolDivisor[Y_AXIS]=1;
    assert(Printer::homeAxis(true,false,false) && !isMovingAllowed());
    assert(Printer::homeAxis(false,true,false) && isMovingAllowed());
    ++count;

    struct Geometry { float y0,y1; int clearance,position0,position1; };
    for(const Geometry g : {Geometry{0,-1,0,0,100}, {0,1.125f,112,112,0},
                            {0,-1.125f,0,0,112}, {0.0078125f,0.015625f,1,1,0},
                            {-0.0078125f,0.0078125f,0,0,0}}) {
        extruder[0].offsetMM.restoreAxis(Y_AXIS,g.y0);
        extruder[1].offsetMM.restoreAxis(Y_AXIS,g.y1);
        expectedYClearance=g.clearance;
        for(uint8_t first=0;first<2;++first) {
            reset(Y_AXIS,None);
            homed[X_AXIS]=homed[Y_AXIS]=false;
            Extruder::current=extruder;
            assert(Extruder::selectExtruderById(first));
            assert(Printer::homeAxis(false,true,false));
            assert(homed[Y_AXIS] && motor[Y_AXIS]==(first?g.position1:g.position0));
            assert(Extruder::selectExtruderById(1-first));
            assert(motor[Y_AXIS]==(first?g.position0:g.position1));
            assert(Extruder::selectExtruderById(first));
            assert(motor[Y_AXIS]==(first?g.position1:g.position0));
            ++count;
        }
    }
#endif
    printf("G28 contact/release/retest, reference and cancellation: %u cases PASS\n",count);
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"g28.cpp"
    exe=Path(d)/"g28"
    (Path(d)/"permissions.inc").write_text(xyBits+"\n"+xyState+permission)
    (Path(d)/"tool-offsets.inc").write_text(toolOffsets)
    p.write_text(prelude+"\n"+admit+"\n#if NUM_EXTRUDER > 1\n"+toolMove+"\n#endif\n"+"\n"+selectTool+"\n"+enable+"\n"+axes+"\n"+homing
                 +"\nnamespace GCodeCommands {\n"+g28+"\n}\n"+main)
    for count in (1,2):
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                        f"-DNUM_EXTRUDER={count}","-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
