#!/usr/bin/env python3
"""CU-051: foreground physical endpoint admission/settlement, real guard body.

The pulse path has independent task0034-guarded-drive and linked tests.
Here inject executor settlement, loss of reference and reentrant admission;
no simulated pulse timing or physical clearance claim.
"""
from pathlib import Path
import argparse
import subprocess
import tempfile
import hashlib

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('firmware',type=Path,nargs='?',default=Path(__file__).resolve().parents[1]/'Repetier')
p.add_argument('--expect-git-blob',default=None)
a=p.parse_args()
fw=a.firmware

def read(name):
    s=(fw/name).read_text()
    return s.split('\n',1)[1] if s.startswith('#line ') else s

motion=read('Motion.cpp')
if a.expect_git_blob:
    raw=motion.encode()
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==a.expect_git_blob
header=read('Motion.h')
kind=header[header.index('enum class GuardedStop'):header.index('enum class QueueMoveResult')]
guard=motion[motion.index('int32_t PrintLine::guardedAxisPosition('):motion.index('GuardedMoveResult PrintLine::runScanMove(')]
code=r'''
#include <cassert>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <limits>
#include <initializer_list>
#include "DirectPosition.h"
#include "PrintJob.h"
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr uint32_t F_CPU=16000000;
using std::isfinite;
static bool irq, locked, scan, paused, queue, active, cmp, residual;
static bool homed[3];
static int32_t motor[3], maximum[3], requested[4];
static float scale[3], limit[3];
static DirectPosition positions[4];
static unsigned reservations, preparations, serviceCalls, activity, exclusions;
static int outcome, inject;
static void mutate();
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;if(inject){mutate();inject=0;}}
    ~InterruptProtectedBlock(){irq=saved;}
};
struct UIDisplay {struct ScopedActionExclusion {
    bool owns;
    explicit ScopedActionExclusion(UIDisplay&,bool exclude=true):owns(exclude){assert(irq);if(owns)++exclusions;}
    ~ScopedActionExclusion(){assert(irq);if(owns)--exclusions;}
};}uid;
namespace HAL {uint32_t timeInMilliseconds(){return 0;}}
static bool isAnyScanRunning(){return scan;}
namespace Printer {
    PrintJob printJob;
    bool blockAll;
    bool movementUnlocked(){return !locked;}
    bool isAxisHomed(uint8_t a){assert(a<=Z_AXIS);return homed[a];}
    bool areAxisHomed(){return homed[0]&&homed[1]&&homed[2];}
    struct Pause{bool blocksCalibration()const{return paused;}}pause;
    struct XY{
        int32_t motorSteps(uint8_t a)const{assert(a<Z_AXIS);return motor[a];}
        void requestDirect(uint8_t a,int32_t d){assert(!irq);positions[a].request(d);}
    }xyMotion;
    struct Z{
        int32_t motorSteps()const{return motor[Z_AXIS];}
        bool compensationEnabled()const{return cmp;}
        bool correctionCleared()const{return !residual;}
        void requestDirectMove(int32_t d){assert(!irq);positions[Z_AXIS].request(d);}
    }zMotion;
    int32_t softwareEndstopSteps(uint8_t a){return maximum[a];}
    float mmPerStep(uint8_t a){return 1.0f/scale[a];}
    float axisMaxFeedrate(uint8_t a){return limit[a];}
    const DirectPosition& directPosition(uint8_t a){return positions[a];}
    void stopDirectAxis(uint8_t a){assert(!irq && a==E_AXIS);positions[a].stop();}
    struct Activity{void recordActivity(uint32_t){assert(irq);++activity;}}inactivity;
}
static void mutate(){
    switch(inject){case 1:locked=true;break;case 2:++motor[Y_AXIS];break;
    case 3:Printer::printJob.beginThermalEmergency();break;case 4:queue=true;break;default:assert(false);}
}
struct Direct {uint8_t flags;};
static Direct direct;
constexpr uint8_t FLAG_GUARDED_STOP_MASK=96;
constexpr int Calibrating=1;
namespace Commands{void checkForPeriodicalActions(int);}
struct PrintLine{
    static int32_t guardedAxisPosition(uint8_t);
    static GuardedMoveResult runGuardedMoveTo(uint8_t,int32_t,uint16_t,GuardedStop,
                                              GuardedMoveOwner owner=GuardedMoveOwner::Diagnostic);
    static bool hasLines(){return queue;}
    static bool directMoveActive(){return active;}
    static void reserveDirectMove(bool stoppable){assert(!irq&&!stoppable&&!active);active=true;++reservations;}
    static void prepareDirectMove(const int32_t* steps,bool stoppable,float speed,GuardedStop stop){
        assert(irq && active && !stoppable && speed>0 && isfinite(speed));
        unsigned used=0;
        for(uint8_t a=0;a<4;++a){requested[a]=steps[a];used+=steps[a]!=0;}
        assert(used==1 && !requested[E_AXIS]);
        direct.flags=static_cast<uint8_t>(stop);++preparations;
        if(outcome==4){active=false;for(auto& p:positions)p.stop();}
    }
};
void Commands::checkForPeriodicalActions(int state){
    assert(irq && active && state==Calibrating && exclusions==unsigned(!Printer::printJob.presenting()));++serviceCalls;
    // One foreground Stop confirmation, not one Stop request per motor.
    if(outcome==5)assert(!exclusions && Printer::printJob.beginStop());
    for(uint8_t a=0;a<3;++a){
        int32_t d=requested[a];
        if(outcome==1) d/=2; // real target missed at travel limit
        if(outcome==2){d/=2;Printer::printJob.beginThermalEmergency();}
        if(outcome==3){d/=2;homed[a]=false;}
        if(outcome==5)d/=2;
        motor[a]+=d;
        int32_t origin=positions[a].steps();positions[a].restoreSettled(origin+d);
    }
    active=false;
}
'''
checks=r'''
static void reset(){
    irq=true;locked=scan=paused=queue=active=cmp=residual=false;Printer::blockAll=false;
    Printer::printJob=PrintJob{};outcome=inject=0;reservations=preparations=serviceCalls=activity=exclusions=0;
    for(uint8_t a=0;a<3;++a){homed[a]=true;motor[a]=1000;maximum[a]=100000;scale[a]=160;limit[a]=80;}
    for(uint8_t a=0;a<4;++a){positions[a].reset();requested[a]=0;}
}
static void reject(int32_t target=2000,uint16_t rate=5000,uint8_t axis=Y_AXIS){
    auto r=PrintLine::runGuardedMoveTo(axis,target,rate,GuardedStop::Distance);
    assert(r.status==GuardedMoveStatus::Denied && !reservations && !preparations && !serviceCalls && irq && !exclusions);
}
int main(){
    unsigned completed=0,denied=0;
    // Deliberately different accumulated direct positions and motor
    // positions: absolute endpoint must use motor, not direct or G-code.
    for(uint8_t a=0;a<3;++a)for(int32_t delta:{-900,0,1,10000})for(int kind=0;kind<5;++kind){
        reset();positions[a].restoreSettled(177);outcome=kind;
        int32_t target=motor[a]+delta;
        auto r=PrintLine::runGuardedMoveTo(a,target,5000,GuardedStop::Distance);
        assert(irq&&!exclusions);
        if(!delta){assert(r.status==GuardedMoveStatus::PositionReached&&r.positionSteps==1000&&!reservations&&!preparations&&!serviceCalls);}
        else{
            auto want=kind==0?GuardedMoveStatus::PositionReached:
                      kind==2||kind==3?GuardedMoveStatus::Cancelled:GuardedMoveStatus::Limit;
            assert(r.status==want&&r.positionSteps==motor[a]&&requested[a]==delta&&reservations==1&&preparations==1);
            assert(serviceCalls==unsigned(kind!=4));
            if(kind==0)assert(r.positionSteps==target&&positions[a].steps()==177+delta);
            else assert(r.positionSteps!=target);
        }++completed;
    }
    // All admission reasons independently; retain the valid zero-move
    // gate only after the actual admission predicate has succeeded.
    for(unsigned reason=0;reason<16;++reason){reset();int32_t target=2000;uint16_t rate=5000;uint8_t axis=Y_AXIS;
        switch(reason){case 0:Printer::blockAll=true;break;case 1:locked=true;break;
        case 2:Printer::printJob.admitPrintMotion();break;case 3:paused=true;break;
        case 4:queue=true;break;case 5:active=true;break;case 6:scan=true;break;
        case 7:homed[Y_AXIS]=false;break;case 8:cmp=true;break;case 9:residual=true;break;
        case 10:rate=0;break;case 11:axis=E_AXIS;break;case 12:maximum[Y_AXIS]=0;break;
        case 13:target=INT32_MAX;break;case 14:positions[Y_AXIS].restoreSettled(INT32_MAX);break;
        case 15:limit[Y_AXIS]=0;break;}
        reject(target,rate,axis);++denied;
    }
    for(int i=1;i<=4;++i){reset();inject=i;reject();++denied;}
    reset();residual=true;reject(motor[Y_AXIS]);++denied;
    // A very slow/large legal integer displacement may exceed the current
    // guarded duration preflight. It must not publish a wrapped request.
    reset();maximum[Y_AXIS]=100000000;scale[Y_AXIS]=160;reject(99999999,1);++denied;
    // Completion may use only the Y/Z physical distance path, never a
    // diagnostic switch search. The normal diagnostic owner stays idle-only.
    for(uint8_t axis:{Y_AXIS,Z_AXIS})for(int kind=0;kind<6;++kind){
        reset();assert(Printer::printJob.beginCompletion()&&Printer::printJob.beginPresentation());
        outcome=kind;
        const auto r=PrintLine::runGuardedMoveTo(axis,2000,5000,GuardedStop::Distance,GuardedMoveOwner::Presentation);
        const auto want=kind==0?GuardedMoveStatus::PositionReached:
                        kind==2||kind==3||kind==5?GuardedMoveStatus::Cancelled:GuardedMoveStatus::Limit;
        assert(r.status==want&&r.positionSteps==motor[axis]&&reservations==1&&preparations==1);
        assert(irq&&!exclusions);
        ++completed;
    }
    for(unsigned reason=0;reason<5;++reason){
        reset();uint8_t axis=Y_AXIS;auto stop=GuardedStop::Distance;
        auto owner=GuardedMoveOwner::Presentation;
        if(reason!=0){assert(Printer::printJob.beginCompletion()&&Printer::printJob.beginPresentation());}
        if(reason==1)axis=X_AXIS;
        if(reason==2)stop=GuardedStop::Open;
        if(reason==3)homed[X_AXIS]=false;
        if(reason==4)owner=GuardedMoveOwner::Diagnostic;
        const auto r=PrintLine::runGuardedMoveTo(axis,2000,5000,stop,owner);
        assert(r.status==GuardedMoveStatus::Denied&&!reservations&&!preparations&&!serviceCalls&&irq);
        ++denied;
    }
    std::printf("CU-051 guarded foreground: %u result/physical-target cases, %u denial/reentry cases PASS\n",completed,denied);
}
'''
with tempfile.TemporaryDirectory() as td:
    work=Path(td)
    # The Arduino artifact has a leading #line on every source file;
    # no production content is substituted.
    for n in ('DirectPosition.h','PrintJob.h'):
        (work/n).write_text(read(n))
    # Enum declarations precede fixture references.
    pos=code.index('struct PrintLine{')
    # direct.flags appears before the class but depends only on uint8_t.
    text=code[:pos]+kind+code[pos:]+guard+checks
    (work/'test.cpp').write_text(text)
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(work),str(work/'test.cpp'),'-o',str(work/'test')],check=True)
    subprocess.run([str(work/'test')],check=True)
