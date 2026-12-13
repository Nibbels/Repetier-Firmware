// Task0043: real XY admission and E guard fragments, hardware-free.
// Independent expected ledgers; no full Timer1/Timer0 or plant model.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>

#define INLINE inline
#define _BV(n) (1U << (n))
static uint8_t EXTRUDER_TIMSK=0;
constexpr uint8_t EXTRUDER_OCIE=1;
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
#include "XYMotion.h"
#include "ExtrusionOutput.h"
#include "PrintJob.h"
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr uint8_t FOR_QUEUE=1,FOR_DIRECT=0;
constexpr uint16_t minimumStepIntervalTicks=512;
void ExtrusionOutput::startTimer(int16_t pending,uint8_t mask) {
    if(pending)EXTRUDER_TIMSK=mask|_BV(EXTRUDER_OCIE);
}
void ExtrusionOutput::stopTimer() { EXTRUDER_TIMSK=0; }
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
XYMotion xyMotion;
ExtrusionOutput extrusionOutput;
PrintJob printJob;
bool minHit[2]{},maxHit[2]{};
struct { bool debt=false; bool hasQueuedOvertravel() const { return debt; } } zMotion;
unsigned stopped=0;
bool isMinEndstopHit(uint8_t axis) { return minHit[axis]; }
bool isXYMaxEndstopHitLocked(uint8_t axis) { return maxHit[axis]; }
void stopDirectAxis(uint8_t) { ++stopped; }
}
namespace HAL { bool lease=false; bool heaterLeaseFault() { return lease; } }
struct PrintLine {
    int8_t dir=1;
    bool abort=false, finished=false, e=true;
    int32_t delta[4]{0,0,0,1};
    bool isPositiveMoveOfAxis(uint8_t) const { return dir>0&&!finished; }
    bool isNegativeMoveOfAxis(uint8_t) const { return dir<0&&!finished; }
    bool isAbortAtEndstops() const { return abort; }
    void setMoveOfAxisFinished(uint8_t) { finished=true; }
    bool isEMove() const { return e; }
    bool isEPositiveMove() const { return dir>0; }
};
static uint8_t sticky=0;
static void task0043ModelBreak(uint8_t reason) { sticky|=reason; }
#include "boundary-faults-firmware.inc"

static bool xyStep(unsigned axis,bool queued,PrintLine& move) {
    if(axis==0) return queued?canStepXY<0,FOR_QUEUE>(&move):canStepXY<0,FOR_DIRECT>(&move);
    return queued?canStepXY<1,FOR_QUEUE>(&move):canStepXY<1,FOR_DIRECT>(&move);
}
static void reset() {
    using namespace Printer;
    xyMotion=XYMotion{}; extrusionOutput=ExtrusionOutput{}; printJob=PrintJob{};
    minHit[0]=minHit[1]=maxHit[0]=maxHit[1]=false;
    zMotion.debt=HAL::lease=false; stopped=0; sticky=0; EXTRUDER_TIMSK=0;
}
static void debt(unsigned axis,int n) {
    for(int i=0;i<(n<0?-n:n);++i)Printer::xyMotion.recordSkippedStep(axis,n<0?-1:1);
}
int main() {
    using namespace Printer;
    unsigned xyCases=0,xySuppressed=0,xyConservative=0;
    // Independent small signed-debt oracle, including both switches,
    // abort-at-endstop, away from contact, and debt repayment in free air.
    for(unsigned axis:{0U,1U})for(bool queued:{false,true})
    for(int direction:{-1,1})for(unsigned contacts=0;contacts<4;++contacts)
    for(int initial:{-2,-1,0,1,2})for(bool abort:{false,true}) {
        reset(); debt(axis,initial);
        minHit[axis]=contacts&1;maxHit[axis]=contacts&2;
        PrintLine move;move.dir=direction;move.abort=abort;
        const int contact=(contacts&2)?((contacts&1)&&direction<0?-1:1):((contacts&1)?-1:0);
        const bool toward=contact==direction;
        const bool repay=queued && !toward && initial*direction<0;
        const bool edge=!toward&&!repay;
        const int expectedDebt=toward?(abort?(queued?0:initial):initial+direction)
                                     :initial+(repay?direction:0);
        assert(xyStep(axis,queued,move)==edge);
        assert(xyMotion.queuedOvertravel(axis)==expectedDebt);
        assert(move.finished==(toward&&abort));
        assert(stopped==unsigned(!queued&&toward&&abort));
        assert(sticky==0||sticky==4);
        if(queued&&!edge){assert(sticky==4);++xySuppressed;}
        if(queued&&edge&&sticky)++xyConservative;
        if(!queued)assert(!sticky); // direct owner revokes elsewhere
        ++xyCases;
    }
    // Same physical/nominal endpoint after clip plus repayment is not
    // uninterrupted deposition. No new sample is allowed to clear a mark.
    reset(); PrintLine move; maxHit[0]=true;
    assert(!xyStep(0,true,move));xyMotion.advanceNominal(0,1);
    maxHit[0]=false;move.dir=-1;
    assert(!xyStep(0,true,move));xyMotion.advanceNominal(0,-1);
    assert(!xyMotion.hasQueuedOvertravel()&&xyMotion.nominalSteps(0)==0&&xyMotion.motorSteps(0)==0);
    assert(sticky==4);
    sticky=0;move.dir=1;assert(xyStep(0,true,move)&&!sticky);

    unsigned retryCases=0,retries=0,guardCases=0,guarded=0;
    // Real E owner admission, including signed Advance q limits and the
    // stricter non-Advance debt rule. Timer effects are hardware fixtures.
    for(bool queued:{false,true})for(bool advance:{false,true})
    for(int dir:{-1,1})for(int pending:{-32767,-32766,-32765,-1,0,1,16382,16383,16384})
    for(bool eDue:{false,true})for(bool hasE:{false,true})for(bool blocked:{false,true}) {
        reset();extrusionOutput.setAdvanceEnabled(advance);
        if(pending)extrusionOutput.addSteps(int16_t(pending));
        if(blocked)extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Pressure);
        PrintLine m;m.dir=dir;m.e=hasE;
        const bool capacity=advance?(dir>0?pending<=16382:pending>=-32765):pending==0;
        const bool want=hasE&&!blocked&&eDue&&!capacity;
        const auto before=extrusionOutput.pendingSteps();
        assert(retryGuard(&m,queued,eDue)==(want?minimumStepIntervalTicks:0));
        assert(extrusionOutput.pendingSteps()==before&&sticky==(queued&&want?4:0));
        ++retryCases;retries+=want;
    }
    for(bool queued:{false,true})for(unsigned flags=0;flags<64;++flags)for(bool due:{false,true}) {
        reset();
        if(flags&1)extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Pressure);
        if(flags&2)assert(printJob.beginMechanicalStop());
        HAL::lease=flags&4;
        if(flags&8)assert(printJob.beginMotionEmergency());
        if(flags&16)debt(1,1);
        zMotion.debt=flags&32;
        const bool want=bool(flags&15)||(queued&&bool(flags&48));
        assert(eGuard(queued,due)==(due&&!want));
        assert(sticky==(queued&&want?4:0));
        ++guardCases;guarded+=want;
    }
    std::printf("Task0043 rare boundary fragments: XY=%u suppressed=%u conservative=%u retry=%u rejected=%u Eguard=%u inhibited=%u sticky recovery PASS\n",
        xyCases,xySuppressed,xyConservative,retryCases,retries,guardCases,guarded);
}
