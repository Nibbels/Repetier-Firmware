// Task0043 private replay: use the same first-layer tag policy on actual
// host queue publications and actual completed-slot effects. Geometry and
// expected membership are fixed by the independent command sequence.
// No production instrumentation, physical DMS aperture or epoch proof.
namespace {
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
#include "task0043-first-layer-policy.inc"
FirstLayerTag tagPolicy;
struct TagExpected {
    int32_t z=0,total=0,completed=0;
    bool tag=false,close=false,pending=false;
};
TagExpected tagSlots[MoveQueue::capacity]{};
TagExpected tagNext;
bool tagOn=false,tagClosed=false;
unsigned tagPublications=0,taggedPublications=0,tagEffects=0,tagObserved=0,tagAfterClosure=0,tagLegacyFalse=0;
unsigned tagTickEffects=0,tagTickRises[2]{};
uint8_t tagTickAxis=E_AXIS;
bool tagTickTagged=false;
bool tagContext(){
    return !Printer::startLine.active() && Printer::printJob.isPrinting()
        && Printer::pause.allowsQueueAdvance() && !PrintLine::directMoveActive()
        && !Printer::blockAll && !Printer::printJob.commandsBlocked()
        && !Printer::extrusionOutput.blocked() && Printer::areAxisHomed()
        && Printer::zMotion.compensationEnabled()
        && !Printer::xyMotion.hasQueuedOvertravel() && !Printer::zMotion.hasQueuedOvertravel()
        && fixedToolContext();
}
void captureTagTick(){
    if(!tagOn)return;
    tagTickEffects=0;tagTickTagged=false;tagTickAxis=E_AXIS;
    tagTickRises[0]=xyPulseRise[X_AXIS];tagTickRises[1]=xyPulseRise[Y_AXIS];
}
void observeTagTick(){
    if(!tagOn)return;
    assert(tagTickEffects<=1);
    if(tagTickTagged){
        assert(tagTickEffects==1&&tagTickAxis<=Y_AXIS);
        assert(xyPulseRise[tagTickAxis]-tagTickRises[tagTickAxis]==1);
    }
    auto& q=PrintLine::queue;
    auto* p=q.active();
    const int32_t z=Printer::zMotion.nominalSteps();
    const bool moving=StepExecutor::queuedMotionMoving(), continuous=tagContext();
    bool expected=false;
    if(p&&!p->isWarmUp()&&p->queueTaskId()==QueueTask::None){
        const auto& e=tagSlots[q.readIndex()];
        assert(e.total>0&&e.completed<=e.total);
        assert(bool(p->joinFlags&FLAG_JOIN_FIRST_LAYER)==e.tag);
        expected=e.tag&&moving&&continuous&&e.completed>0&&e.completed<e.total;
        if(expected)assert(z==e.z&&p->primaryAxis<=Y_AXIS);
    }
    assert(tagPolicy.eligible(p,z,moving,continuous)==expected);
    assert(!tagPolicy.eligible(p,z,false,continuous)&&!tagPolicy.eligible(p,z,moving,false));
    if(expected)++tagObserved;
    tagLegacyFalse+=moving&&continuous&&z<=Printer::layers.fadeStartSteps()&&!expected;
}
}

// Hooks called by the existing private actual-source overlay only.
// The publication record is supplied before the G1 call. The actual
// queue can drain older entries while waiting for admission; their
// immutable expectations are not replaced until this slot is published.
void task0043TagPublished(PrintLine& move,int32_t z,bool ordinaryHost,bool prime){
    if(!tagOn)return;
    auto& q=PrintLine::queue;
    assert(tagNext.pending&&ordinaryHost&&!prime&& &q.writeSlot()==&move);
    assert(z==tagNext.z&&move.stepsRemaining==tagNext.total);
    if(tagNext.close){
        assert(!move.isZMove()&&!move.isEMove()&&(move.joinFlags&FLAG_JOIN_EXTRUDING));
        // Independent expected rounded-zero later-layer positive E intent.
    }
    const bool got=tagPolicy.publish(move,z,ordinaryHost,prime);
    assert(got==tagNext.tag);
    tagSlots[q.writeIndex()]=tagNext;tagSlots[q.writeIndex()].pending=false;
    tagNext.pending=false;
    tagClosed|=tagNext.close;
    ++tagPublications;taggedPublications+=got;
}

void task0043TagEffect(PrintLine* move,bool queued){
    if(!tagOn||!queued)return;
    auto& q=PrintLine::queue;
    assert(move==q.active()&&!move->isWarmUp()&&move->queueTaskId()==QueueTask::None);
    auto& e=tagSlots[q.readIndex()];
    assert(e.total>0&&e.completed<e.total);
    ++e.completed;
    assert(move->stepsRemaining==e.total-e.completed);
    assert(bool(move->joinFlags&FLAG_JOIN_FIRST_LAYER)==e.tag);
    ++tagEffects;++tagTickEffects;
    if(e.tag){
        assert(Printer::zMotion.nominalSteps()==e.z&&move->primaryAxis<=Y_AXIS);
        tagTickTagged=true;tagTickAxis=move->primaryAxis;
        tagAfterClosure+=tagClosed;
    }
}

void task0043RunFirstLayerMotion(){
    const char* dir=std::getenv("TASK0043_STAGE_TRACE_DIR");
    if(!dir||task0043StageMode!=4||primeSkip||pauseQueueMode||task0043EntryDebt)return;
    // The existing mixed model ends at X80 Y60 Z.35, ratio=0 and settled
    // E. Reset only the test's declared layer epoch after all old checks.
    // The explicit real homing/completion/Stop boundary is a separate test.
    auto& q=PrintLine::queue;
    for(unsigned depth:{1U,8U,20U}){
        assert(!q.count()&&!q.active()&&!Printer::extrusionOutput.pendingSteps());
        expectPosition(12800,9600,0,160);
        assert(Printer::zMotion.nominalSteps()==448);
        assert(!Printer::extrusionCompensation.ratio());
        Printer::layers.resetTracking(oneMM);
        tagPolicy.reset();
        for(auto& e:tagSlots)e=TagExpected{};
        tagNext=TagExpected{};
        tagOn=true;tagClosed=false;
        tagPublications=taggedPublications=tagEffects=tagObserved=tagAfterClosure=tagLegacyFalse=0;
        Printer::setEPositionMM(1.0f);
        const float carry=Printer::extrusionPlanner.stepRemainder();
        const int delivered=extruder[1].deliveredSteps;
        const unsigned fwd=task0043BaseForward,rev=task0043BaseReverse;
        const unsigned xRise=xyPulseRise[X_AXIS];
        const auto queue=[&](float x,float z,float e,float feed,int32_t height,int32_t slots,bool tagged,bool closes=false){
            while(q.count()>=depth)primeTimerTick();
            GCode cmd;
            cmd.F=feed;if(x)cmd.X=x;if(z)cmd.Z=z;if(e)cmd.E=e;
            tagNext.z=height;tagNext.total=slots;tagNext.completed=0;
            tagNext.tag=tagged;tagNext.close=closes;tagNext.pending=true;
            const auto prior=tagPublications;
            assert(Printer::queueGCodeCoordinates(&cmd));
            assert(!tagNext.pending&&tagPublications==prior+1);
        };
        // Rejected and accepted no-motion requests cannot open the epoch.
        {GCode bad;bad.X=NAN;bad.F=600;assert(!Printer::queueGCodeCoordinates(&bad));}
        {GCode zero;zero.X=80;zero.F=600;assert(!Printer::queueGCodeCoordinates(&zero));}
        assert(!tagPublications&&!q.count());
        queue(0,.25f,0,120,320,128,false);
        queue(81.25f,0,0,600,320,200,false);
        queue(82.5f,0,1.125f,600,320,200,true);
        queue(0,.5f,0,120,640,320,false);
        queue(83.75f,0,0,600,640,200,false);
        queue(0,.25f,0,120,320,320,false);
        queue(0,0,.875f,120,320,70,false);
        queue(0,0,1.125f,120,320,70,false);
        queue(85,0,1.25f,600,320,200,true);
        queue(0,.5f,0,120,640,320,false);
        // Positive E intent which rounds to zero on the later layer must
        // close the first-layer epoch even before a real later E pulse.
        assert(carry>=-.5f&&carry<.45f);
        queue(86.25f,0,1.25f+1.0f/8192,600,640,200,false,true);
        queue(0,.25f,0,120,320,320,false);
        queue(85,0,1.375f,600,320,200,false);
        queue(0,.5f,0,120,640,320,false);
        queue(83.75f,0,1.5f,600,640,200,false);
        queue(0,.35f,0,120,448,192,false);
        queue(80,0,0,600,448,600,false);
        drainAll();
        assert(!q.count()&&!q.active());
        expectPosition(12800,9600,0,160);
        assert(Printer::zMotion.nominalSteps()==448);
        assert(tagPublications==17&&taggedPublications==2);
        // Exact requested net E=0.5mm, one 0.25mm retract and return,
        // zero ECMP and a settled physical output. All X moves total
        // 12.5mm; independent of slot flags and candidate admission.
        assert(extruder[1].deliveredSteps-delivered==140);
        assert(task0043BaseForward-fwd==210&&task0043BaseReverse-rev==70);
        assert(xyPulseRise[X_AXIS]-xRise==2000);
        assert(std::fabs(Printer::extrusionPlanner.stepRemainder()-carry)<.00001f);
        // All actual slots must have completed, not only the two tagged
        // moves. Independent sum: 1920 Z + 2000 X + 140 pure E slots.
        assert(tagEffects==4060&&tagObserved&&tagLegacyFalse);
        if(depth==20)assert(tagAfterClosure>0);
        if(depth==1)assert(!tagAfterClosure);
        std::printf("Task0043 actual first-layer tag: depth=%u published=%u tags=%u effects=%u observed=%u older-after-close=%u height-only-false=%u PASS\n",
            depth,tagPublications,taggedPublications,tagEffects,tagObserved,tagAfterClosure,tagLegacyFalse);
        tagOn=false;
    }
}
