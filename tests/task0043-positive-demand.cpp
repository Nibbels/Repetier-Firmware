// Actual guarded base/ECMP addition fragment and real ADC driver. The E
// output sink, XY slots, temperature and time are supplied, not pin pulses.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <algorithm>
#include "PrintJob.h"
#include "ExtrusionCompensation.h"
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
static unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
#include "device.inc"
constexpr uint8_t E_AXIS=3;
struct PrintLine {
    uint8_t dir=136;
    int32_t delta[4]{};
#include "axes.inc"
};
#include "errors.inc"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
ExtrusionCompensation extrusionCompensation;

// Independent effect oracle: record actual E addition calls, not the
// candidate notification or a reconstruction from requested E velocity.
struct Sink {
    bool inhibited=false;
    unsigned forward=0,reverse=0;
    bool blocked()const{return inhibited;}
    void addSteps(int16_t dir){assert(!interruptsEnabled&&(dir==1||dir==-1));forward+=dir>0;reverse+=dir<0;}
} extrusionOutput;
struct Pause {unsigned direct=0;void recordDirectExtrusion(int8_t){++direct;}} pause;
}
namespace HAL {
static bool leaseFault=false;
void allowInterrupts(){interruptsEnabled=true;}
void forbidInterrupts(){interruptsEnabled=false;}
bool heaterLeaseFault(){return leaseFault;}
}
static bool overtravel=false;
static bool hasQueuedOvertravel(){return overtravel;}
// Comparison: a sticky observation of at least one actual positive queued
// base addition. Extra ECMP steps need no additional notification.
static volatile bool forwardSeen=false;
static void noteDemand(bool queued,bool forward){
    assert(!interruptsEnabled);
    if(queued&&forward)forwardSeen=true;
}
template<bool forQueue>
static void slot(PrintLine* move,StepErrors& errors,int32_t primary){
    const int32_t queuedPrimarySteps=primary,directPrimarySteps=primary;
    InterruptProtectedBlock lock;
#include "e-effect.inc"
}
static void resetEffects(){
    Printer::printJob=PrintJob{};Printer::extrusionOutput=Printer::Sink{};
    Printer::pause.direct=0;Printer::extrusionCompensation.reset();
    HAL::leaseFault=overtravel=forwardSeen=false;
}
static void guardedEffects(){
    unsigned cases=0;
    for(bool queued:{false,true})for(bool forward:{false,true})for(bool extra:{false,true})
    for(unsigned xyz=0;xyz<8;++xyz)for(unsigned guard=0;guard<6;++guard){
        resetEffects();PrintLine move;move.dir=uint8_t(128+(xyz<<4)+(forward?8:0));move.delta[E_AXIS]=1;
        if(extra)Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::unitsPerStep);
        Printer::extrusionOutput.inhibited=guard==1;if(guard==2)assert(Printer::printJob.beginMechanicalStop());HAL::leaseFault=guard==3;
        if(guard==4){InterruptProtectedBlock lock;assert(Printer::printJob.beginMotionEmergency());}
        overtravel=guard==5;
        StepErrors errors;errors.start(1);
        if(queued)slot<true>(&move,errors,1);else slot<false>(&move,errors,1);
        const bool admitted=guard==0||(!queued&&guard==5);
        const bool deposit=queued&&forward&&(xyz&3);
        const unsigned expected=admitted?1+unsigned(deposit&&extra):0;
        assert(Printer::extrusionOutput.forward==(forward?expected:0));
        assert(Printer::extrusionOutput.reverse==(forward?0:expected));
        assert(forwardSeen==(admitted&&queued&&forward));
        assert(Printer::pause.direct==unsigned(admitted&&!queued));
        assert(errors.value[E_AXIS]==0); // direct accounts its phase before admission, too
        assert(interruptsEnabled);++cases;
    }
    assert(cases==384);
    std::printf("Task0043 actual E admission: %u queued/direct/direction/ECMP/guard cases PASS\n",cases);
}
// Same neutral-flow base amounts at different heights of the mesh.
// Keep an unfinished deposition fraction across repeated travel pairs.
static void travelPairs(){
    constexpr int32_t U=ExtrusionCompensation::unitsPerStep;
    const auto valley=ExtrusionCompensation::prepareRatio(.05f);
    for(int steps:{112,280})for(bool fromValley:{false,true}){
        resetEffects();
        auto& cmp=Printer::extrusionCompensation;
        cmp.restoreRemainderUnits(U-1);
        auto line=[&](uint8_t dir,int n,int32_t ratio){
            cmp.publishRatio(ratio);
            PrintLine move;move.dir=dir;move.delta[E_AXIS]=n;
            StepErrors errors;errors.start(n);
            for(int i=0;i<n;++i)slot<true>(&move,errors,n);
        };
        for(unsigned i=1;i<=20;++i){
            line(128,steps,fromValley?valley:0);
            line(136,steps,fromValley?0:valley);
            assert(Printer::extrusionOutput.reverse==i*steps);
            assert(Printer::extrusionOutput.forward==i*steps);
            assert(cmp.remainderUnits()==U-1);
        }
        line(136|32,1,valley);
        assert(Printer::extrusionOutput.forward==Printer::extrusionOutput.reverse+2);
        assert(cmp.remainderUnits()==valley-1);
    }
}
namespace {
#include "fresh-block.inc"
struct Totals {
    unsigned cases=0,publications=0,empty=0,baseline=0,perBlock=0,perAperture=0;
};
static void run(unsigned e,unsigned phase,bool wrap,bool extra,Totals& totals){
    resetEffects();adc=decltype(adc){};oracleStarts=oraclePublications=oracleRetries=0;
    if(extra)Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(.05f));
    const uint32_t origin=wrap?UINT32_MAX-400:1000;
    constexpr int primary=1024;
    PrintLine move;move.dir=136|16;move.delta[E_AXIS]=int32_t(e);
    StepErrors errors;StrainGauge gauge;adc.readyAt=origin+phase;gauge.begin(origin+phase);
    FreshBlock baseline,strict;
    bool open=false,blockSeen=false;
    unsigned blockBase=0,startBase=0;
    uint32_t start=0;
    unsigned publications=0,empty=0,whole=0,blockAccepted=0;
    for(unsigned ms=0;ms<4*primary;++ms){
        if(ms%primary==0)errors.start(primary);
        slot<true>(&move,errors,primary);
        // Independent nominal Bresenham integral after k slots, E starts
        // at zero phase: ceil(k*E/primary), plus normalized exact ECMP.
        const unsigned k=ms%primary+1;
        const unsigned base=(ms/primary)*e+(k*e+primary-1)/primary;
        const unsigned ecmp=extra?unsigned(uint64_t(base)*ExtrusionCompensation::prepareRatio(.05f)/ExtrusionCompensation::unitsPerStep):0;
        assert(Printer::extrusionOutput.forward==base+ecmp&&!Printer::extrusionOutput.reverse);
        if(ms<phase)continue;
        const uint32_t now=origin+ms;
        const auto os=oracleStarts,op=oraclePublications,of=oracleRetries;
        const unsigned confirmationsBeforeService = oracleConfirmations;
        const auto event=gauge.service(now);
        assert(event==((oracleStarts!=os?StrainGauge::Started:0)|(oraclePublications!=op?StrainGauge::Published:0)|(oracleRetries!=of?StrainGauge::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0)));
        assert(!(event&StrainGauge::Failed));
        if(event&StrainGauge::Published){
            StrainGauge::Sample s{};assert(open&&gauge.latest(now,s)==StrainGauge::Availability::Ready);
            assert(s.startedAtMs==start&&s.readAtMs==now&&now-start==129&&gauge.correctedDigits(s)==3000);
            const unsigned steps=Printer::extrusionOutput.forward-startBase;
            assert(forwardSeen==(steps!=0));
            ++publications;empty+=!steps;
            blockSeen|=forwardSeen;blockBase+=steps;
            const auto prior=baseline.decisions;
            const Sample sample{s.sequence,start,now,3000,0,true,false};
            const int request=baseline.visit(sample,false);
            if(baseline.decisions!=prior){
                assert(request==4&&blockSeen==(blockBase!=0));++whole;blockAccepted+=blockSeen;
                blockSeen=false;blockBase=0;
            }else assert(!request);
            if(forwardSeen)strict.visit(sample,false);else strict.revoke();
            open=false;
        }
        if(event&StrainGauge::Started){
            assert(!open);start=now;startBase=Printer::extrusionOutput.forward;
            {InterruptProtectedBlock lock;forwardSeen=false;}
            adc.nextResult=3000;open=true;
        }
    }
    assert(publications==oraclePublications&&publications>24&&baseline.decisions==whole);
    assert(blockAccepted<=whole&&strict.decisions<=whole);
    if(e==1)assert(empty&&blockAccepted<whole&&!strict.decisions);
    if(e>=8)assert(!empty&&blockAccepted==whole&&strict.decisions==whole);
    assert(interruptsEnabled);gauge.settleTerminalTransfer();
    ++totals.cases;totals.publications+=publications;totals.empty+=empty;
    totals.baseline+=whole;totals.perBlock+=blockAccepted;totals.perAperture+=strict.decisions;
}
}
int main(){
    guardedEffects();travelPairs();
    for(unsigned e:{1U,4U,8U,64U}){
        Totals totals;
        for(bool extra:{false,true})for(bool wrap:{false,true})for(unsigned phase=0;phase<125;++phase)run(e,phase,wrap,extra,totals);
        assert(totals.cases==500);
        std::printf("Task0043 positive demand: E=%u/1024 slots cases=%u publications=%u zeroDemand=%u geometryBlocks=%u blockPositive=%u everyAperturePositive=%u PASS\n",
                    e,totals.cases,totals.publications,totals.empty,totals.baseline,totals.perBlock,totals.perAperture);
    }
}
