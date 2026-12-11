#include <algorithm>
#include "selection-runtime-fixture.inc"
// Foreground contexts change between service calls; Timer1 can publish its
// terminal inside preparation. The adc-commit matrix owns six driver cuts.
static void driverCut(unsigned, uint8_t) { assert(!cutArmed); }
using namespace Printer;
static void enter(unsigned phase){
    // Independent named scenarios constructed through actual PrintJob API.
    assert(printJob.isIdle());
    if(phase==0)return;
    if(phase==3){assert(printJob.beginCompletion());return;} // finishing idle
    printJob.admitPrintMotion();
    if(phase==2||phase==4)assert(printJob.beginCompletion());
    if(phase==4)assert(printJob.beginPresentation());
    if(phase==5)assert(printJob.beginStop());
    if(phase==6)assert(printJob.beginMotionEmergency());
}
static void selectionReset(){
    reset();assert(senseOffsetControl.setThresholdDigits(1000));
    assert(zOffset.setPersistentOffset({0,-10},0,100));
    {InterruptProtectedBlock lock;senseOffsetControl.expectOffsetLocked(zOffset.effectiveSteps());}
    recalculateZCompensation();settleZ();
}
static void eligibility(){
    unsigned cases=0,unexpected=0,forgotten=0,lifts=0;
    for(unsigned phase=0;phase<7;++phase)
    for(bool cmp:{false,true})for(bool paused:{false,true})
    for(bool prime:{false,true})for(bool above:{false,true}){
        selectionReset();enter(phase);
        if(!cmp){InterruptProtectedBlock lock;zMotion.disableCompensationLocked();}
        pause.ready=!paused;startLine.running=prime;
        if(above)activate(40); // above the actual already-executed20-step minimum
        // Distinct physical conversions, admitted queued positive E and
        // coupled CMP/application are driven through the installed service.
        for(unsigned n=0;n<2000;++n)tick();
        const bool expected=(phase==1||phase==2)&&cmp&&!paused&&!prime&&!above;
        const bool lifted=zOffset.senseMicrometers()>0;
        assert(lifted==expected&&senseOffsetControl.inLearningRange()==expected);
        unexpected+=lifted&&!expected;lifts+=lifted;
        forgotten+=senseOffsetControl.limits().thresholdDigits!=1000;
        assert(senseOffsetControl.limits().maxMicrometers==180);
        assert(zOffset.manualMicrometers()==-10);++cases;
    }
    assert(cases==112&&lifts==2&&!unexpected&&!forgotten);
    std::printf("Task0043 actual settings versus eligibility: cases=%u eligibleLifts=%u nonprintLift=%u forgottenSelection=%u PASS\n",cases,lifts,unexpected,forgotten);
}
static void lateTransition(){
    unsigned admitted=0,cases=0;
    for(auto hook:{+[]{assert(printJob.beginStop());},+[]{assert(printJob.beginMotionEmergency());},
                   +[]{assert(printJob.beginCompletion()&&printJob.beginPresentation());},
                   +[]{startLine.running=true;}}){
        selectionReset();enter(1);
        if(cases==1){
            // Timer1 can latch MotionPending during unmasked preparation.
            duringScale=hook;decisions(1);
            assert(!duringScale&&acceptedConversions==10);
        }else{
            // No foreground callout exists in stepsPerMm/numeric preparation.
            // Supply the other contexts at a real service boundary with nine
            // accepted samples. Full Stop/completion selection resets belong
            // to job-boundary, not these isolated admission inputs.
            for(unsigned n=0;acceptedConversions<9&&n<2000;++n)tick();
            assert(acceptedConversions==9&&!completedDecisions);
            assert(senseOffsetControl.hasNumericHistory()&&senseOffsetControl.inLearningRange());
            {InterruptProtectedBlock lock;assert(senseOffsetControl.collectingLocked());}
            const auto priorPublication=DriverWitness::published.trigger;
            hook();
            for(unsigned n=0;n<2000;++n)tick();
            assert(DriverWitness::published.trigger>priorPublication);
            assert(acceptedConversions==9&&!completedDecisions);
            assert(!senseOffsetControl.hasNumericHistory()&&!senseOffsetControl.inLearningRange());
        }
        admitted+=zOffset.senseMicrometers()>0;
        assert(zOffset.manualMicrometers()==-10&&senseOffsetControl.limits().thresholdDigits==1000);
        ++cases;
    }
    assert(cases==4&&!admitted);
    std::printf("Task0043 actual late context: cases=%u foregroundCuts=3 terminalPrepareCuts=1 unwitnessedCommit=%u PASS\n",cases,admitted);
}
static void cap(){
    unsigned cases=0,lowered=0;
    for(int16_t applied=0;applied<=300;++applied)
    for(int16_t limit=1;limit<=300;++limit)
    for(uint8_t increment:{1,5,25}){
        assert(zOffset.setPersistentOffset({0,-10},applied,1280));
        const int32_t previous=zOffset.effectiveSteps();
        zOffset.applySenseIncrement(zOffset.prepareSenseIncrement(increment,limit,1280));
        const int16_t expected=std::max<int>(applied,std::min<int>(int(applied)+increment,limit));
        assert(zOffset.senseMicrometers()==expected&&zOffset.effectiveSteps()>=previous);
        lowered+=zOffset.senseMicrometers()<applied;
        assert(zOffset.manualMicrometers()==-10);++cases;
    }
    assert(cases==270900&&!lowered);
    std::printf("Task0043 actual applied cap: cases=%u lowerClearance=%u PASS\n",cases,lowered);
}
int main(){eligibility();lateTransition();cap();}
