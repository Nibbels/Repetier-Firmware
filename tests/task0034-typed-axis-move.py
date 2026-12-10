#!/usr/bin/env python3
"""Compare surviving host G1 against the independent pre-conversion motion contract.

The removed single-axis script adapter's 32256 comparisons are preserved in
this file at qualified Main 98c703ab. The common completion owner does not dispatch G1;
its direct E/XYZ admission and unchanged modal state are replayed separately.
The historical synthetic internal-GCode cases remain pinned at a4334c38;
recheck that reference's origin difference separately, not via a live GCode flag.
Live internal motion is covered by cu011-command-origin and the lifecycle replays.
"""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]/"Repetier"
source=(root/"Printer.cpp").read_text()
body=source[source.index("inline bool isExtrusionAllowed("):source.index(r"/** \brief Move printer the given number of steps.")]
harness=r'''
#include <cassert>
#include <cmath>
using std::isfinite;
#include <cstdio>
#include <initializer_list>
#include <cstdint>
#include "Constants.h"
#include "ManualMotion.h"
#include "MoveTarget.h"
#include "MotionNumericDomain.h"
#include "GCodeModes.h"
#define EXTRUDE_MAXLENGTH 100
#define PSTR(x) x
static bool calibrated,inhibited,publishes,xyzPublished;
static unsigned planned,admitted,diagnostics;
static float plannedFeed,flow,digit;
struct GCode {
    unsigned mask; float X,Y,Z,E,F;
    bool hasX(){return mask&1;}bool hasY(){return mask&2;}
    bool hasZ(){return mask&4;}bool hasE(){return mask&8;}
    bool hasF(){return mask&16;}bool hasNoXYZ(){return !(mask&7);}
};
namespace Printer {
    bool homed = true;
    bool areAxisHomed(){return homed;}
    MoveTarget moveTarget;GCodeModes gcodeModes;float feedrate;int feedrateMultiply;
    float requestedFeedrate(){return feedrate;}
    float flowMultiplier(){return flow;}bool heatingInhibited(){return inhibited;}
    struct {float extrusionFactor(){return digit;}} digitCompensation;
    struct {void admitPrintMotion(){++admitted;}} printJob;
    void admitPrintMotion(){printJob.admitPrintMotion();}
    void setFeedrate(float);bool queueGCodeCoordinates(GCode*);
    bool oldQueueGCodeCoordinates(GCode*, bool historicalInternal);
}
namespace Com {void printFLN(const char*){++diagnostics;}void printErrorFLN(const char*){++diagnostics;}}
namespace Extruder {bool allHeatersCalibrated(){return calibrated;}}
enum class QueueMoveResult : uint8_t { Rejected, NoMotion, Published };
static bool scanAfterWait,scanActive,loseHomeDuringWait;
static bool profileReady=true;
bool bedCalibrationReady(){return profileReady;}
bool isAnyScanRunning(){return scanActive;}
namespace PrintLine {
    bool waitForXFreeLines(uint8_t){
        scanActive=scanAfterWait;
        if(loseHomeDuringWait) Printer::homed=false;
        return true;
    }
    QueueMoveResult prepareQueueMove(MoveTarget& draft,QueueMoveMode mode,bool b,float f,bool xyz,uint8_t,bool){
        assert(mode==QueueMoveMode::Ordinary&&b);++planned;plannedFeed=f;xyzPublished=xyz;
        Printer::moveTarget=draft;
        return publishes?QueueMoveResult::Published:QueueMoveResult::NoMotion;
    }
    bool prepareQueueMove(bool a,bool b,float f,bool xyz){
        assert(!a&&b);++planned;plannedFeed=f;xyzPublished=xyz;return publishes;
    }
}
''' + body + r'''
// Independent reference: old host implementation, before factoring.
bool Printer::oldQueueGCodeCoordinates(GCode* com, bool historicalInternal) {
    if (com->hasE() && !Extruder::allHeatersCalibrated()) {
        Com::printFLN(PSTR("Error: PID tune required before printing"));
        return false;
    }
    const bool isXYZMove = !com->hasNoXYZ();
    if (com->hasX())
        moveTarget.setFromGCodeMM(X_AXIS, com->X, gcodeModes.relativeXYZ());
    if (com->hasY())
        moveTarget.setFromGCodeMM(Y_AXIS, com->Y, gcodeModes.relativeXYZ());
    if (com->hasZ())
        moveTarget.setFromGCodeMM(Z_AXIS, com->Z, gcodeModes.relativeXYZ());
    float e = com->E;
    bool isEMove = com->hasE() && isExtrusionAllowed(e);
    if (isEMove) {
        if (gcodeModes.relativeE())
            moveTarget.addMM(E_AXIS, e);
        else
            moveTarget.setMachineMM(E_AXIS, e);
    }
    if (com->hasF())
        Printer::setFeedrate(com->F);
    if (!isXYZMove && !isEMove)
        return false;
    const bool published = PrintLine::prepareQueueMove(false, true, Printer::feedrate, isXYZMove);
    if (published && !historicalInternal)
        printJob.admitPrintMotion();
    return published;
}
struct Result {float coords[4],rem[4],feed,planFeed;unsigned p,a,d;bool xyz,ret;};
static void reset(bool rel,bool eRel,int multiplier){
    for(uint8_t a=0;a<4;++a){
        Printer::moveTarget.setMachineMM(a,10.12345f+a,.00000003f);
        if(a<3)Printer::moveTarget.setWorkOffsetMM(a,1.25f*a);
    }
    Printer::gcodeModes.setRelativeXYZ(rel);
    Printer::gcodeModes.setRelativeEOverride(eRel);
    Printer::feedrate=11.5f;Printer::feedrateMultiply=multiplier;
    planned=admitted=diagnostics=0;plannedFeed=0;xyzPublished=false;
}
static Result capture(bool ret){
    Result r{};
    for(uint8_t a=0;a<4;++a){
        r.coords[a]=Printer::moveTarget.machineMM(a);
        r.rem[a]=Printer::moveTarget.remainderMM(a);
    }
    r.feed=Printer::feedrate;r.planFeed=plannedFeed;
    r.p=planned;r.a=admitted;r.d=diagnostics;r.xyz=xyzPublished;r.ret=ret;return r;
}
static void equal(Result a,Result b){
    for(unsigned i=0;i<4;++i){
        assert(a.coords[i]==b.coords[i]);assert(a.rem[i]==b.rem[i]);
    }
    assert(a.feed==b.feed&&a.planFeed==b.planFeed&&a.p==b.p&&a.a==b.a&&
           a.d==b.d&&a.xyz==b.xyz&&a.ret==b.ret);
}
int main(){
    unsigned hostCases=0, historicalCases=0;
    for(bool rel:{false,true})for(bool eRel:{false,true})
    for(bool cal:{false,true})for(bool inhibit:{false,true})
    for(bool pub:{false,true})for(int mult:{30,100,170})
    for(float scale:{.5f,1.f,1.75f})
    for(float val:{-120.f,-90.f,-.5f,0.f,.008f,90.f,245.f})
    for(float f:{0.f,100.f,500.f,4800.f}){
        calibrated=cal;inhibited=inhibit;publishes=pub;flow=scale;digit=.9f;
        for(unsigned mask=0;mask<32;++mask){
            GCode c{mask,val,val,val,val,f};
            reset(rel,eRel,mult);auto old=capture(Printer::oldQueueGCodeCoordinates(&c,false));
            // Preserve the historical synthetic internal reference's independent
            // modal/coordinate result and lack of job admission.
            reset(rel,eRel,mult);auto historical=capture(Printer::oldQueueGCodeCoordinates(&c,true));
            assert(old.a==unsigned(old.ret));
            auto expectedHistorical=old;expectedHistorical.a=0;
            equal(expectedHistorical,historical);
            ++historicalCases;
            reset(rel,eRel,mult);equal(old,capture(Printer::queueGCodeCoordinates(&c)));
            ++hostCases;
        }

    }
    reset(false,false,100);
    GCode waiting{1,10,0,0,0,0};
    scanAfterWait=true;
    assert(!Printer::queueGCodeCoordinates(&waiting) && !planned && !admitted);
    scanAfterWait=false;
    profileReady=false;
    const auto priorProfileLoss=capture(false);
    assert(!Printer::queueGCodeCoordinates(&waiting) && !planned && !admitted);
    assert(diagnostics==priorProfileLoss.d+1);
    diagnostics=priorProfileLoss.d;
    equal(priorProfileLoss,capture(false));
    profileReady=true;
    loseHomeDuringWait=true;
    const Result beforeLoss=capture(false);
    assert(!Printer::queueGCodeCoordinates(&waiting) && !Printer::homed);
    assert(diagnostics==beforeLoss.d+1);
    diagnostics=beforeLoss.d;
    equal(beforeLoss,capture(false));
    assert(hostCases==258048 && historicalCases==258048);
    std::printf("%u actual host motion comparisons, %u historical origin comparisons PASS\n",hostCases,historicalCases);
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"move.cpp";exe=Path(d)/"move"
    p.write_text(harness)
    subprocess.run(["g++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-I",str(root),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
