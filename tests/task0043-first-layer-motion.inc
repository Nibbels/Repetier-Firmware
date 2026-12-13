// Task0043 private replay: use the same first-layer tag policy on actual
// host queue publications and actual completed-slot effects. Geometry and
// expected membership are fixed by the independent command sequence.
// No production instrumentation, physical DMS aperture or epoch proof.
// This remains the historical strict-height comparison, not a test of the
// installed decreasing minimum. Its fixture owns the tag; the actual minimum
// and resets are checked independently by first-model/minimum/fresh-runtime.
namespace {
static_assert(::FLAG_JOIN_FIRST_LAYER==32,"review shared marker representation");
constexpr int32_t oneMM=1280;
#include "task0043-first-layer-policy.inc"
FirstLayerTag tagPolicy;
struct TagExpected {
    int32_t z=0,total=0,completed=0;
    bool tag=false,close=false,pending=false,rounded=false;
};
TagExpected tagSlots[MoveQueue::capacity]{};
TagExpected tagRepeats[MoveQueue::capacity]{};
TagExpected tagNext;
bool tagOn=false,tagClosed=false;
unsigned tagPublications=0,taggedPublications=0,tagEffects=0,tagObserved=0,tagAfterClosure=0,tagLegacyFalse=0;
unsigned tagTickEffects=0,tagTickRises[2]{};
uint8_t tagTickAxis=E_AXIS;
bool tagTickTagged=false;
std::FILE* tagTrace=nullptr;
std::FILE* tagDemandTrace=nullptr;
OutputSnapshot tagTickOutput{};
uint32_t tagTickBaseForward=0,tagTickBaseReverse=0;
int16_t tagTickLead=0;
bool tagTickPositive=false;
uint64_t tagTickAt=0;
int32_t tagTickZ=0;
uint32_t tagTickOwner=0;
bool tagTickEligible=false,tagTickGuard=false;
uint8_t tagBoundaryEvents=0;
unsigned tagLegalJoins=0,tagDeniedJoins=0,tagSuffixes=0;
bool tagContext(){
    return !Printer::startLine.active() && Printer::printJob.isPrinting()
        && Printer::pause.allowsQueueAdvance() && !PrintLine::directMoveActive()
        && !Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked()
        && !Printer::extrusionOutput.blocked() && Printer::areAxisHomed()
        && Printer::zMotion.compensationEnabled()
        && !Printer::xyMotion.hasQueuedOvertravel() && !Printer::zMotion.hasQueuedOvertravel()
        && fixedToolContext();
}
void captureTagTick(){
    if(!tagOn)return;
    tagTickEffects=0;tagTickTagged=false;tagTickAxis=E_AXIS;
    tagTickRises[0]=xyPulseRise[X_AXIS];tagTickRises[1]=xyPulseRise[Y_AXIS];
    if(tagTrace){
        tagTickAt=elapsedCpu;
        if(tagDemandTrace){
            tagTickOutput=captureOutput();tagTickLead=Printer::extrusionOutput.leadSteps_;
            tagTickBaseForward=task0043BaseForward;tagTickBaseReverse=task0043BaseReverse;
            tagTickPositive=false;
        }tagTickZ=Printer::zMotion.nominalSteps();
        tagTickOwner=task0043OwnerRevocations;tagTickGuard=tagContext();
        tagTickEligible=tagPolicy.eligible(PrintLine::queue.active(),tagTickZ,
                                            StepExecutor::queuedMotionMoving(),tagTickGuard);
    }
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
    bool expected=false,endTagged=false;
    if(p&&!p->isWarmUp()&&p->queueTaskId()==QueueTask::None){
        const auto& e=tagSlots[q.readIndex()];
        assert(e.total>0&&e.completed<=e.total);
        assert(bool(p->joinFlags&FLAG_JOIN_FIRST_LAYER)==e.tag);
        endTagged=e.tag;
        expected=endTagged&&moving&&continuous&&e.completed>0&&e.completed<e.total;
        if(expected)assert(z==e.z&&p->primaryAxis<=Y_AXIS);
    }
    assert(tagPolicy.eligible(p,z,moving,continuous)==expected);
    assert(!tagPolicy.eligible(p,z,false,continuous)&&!tagPolicy.eligible(p,z,moving,false));
    if(expected)++tagObserved;
    tagLegacyFalse+=moving&&continuous&&z<=Printer::layers.fadeStartSteps()&&!expected;
    if(tagTrace){
        // Independent expected command membership at the actual completed
        // physical primary edge, and at the actual following owner. Do
        // not use the candidate's boundary mask to determine interval truth.
        const bool actual=tagTickTagged&&tagTickEffects==1&&tagTickGuard&&continuous
            &&endTagged&&moving&&tagTickZ==z&&tagTickOwner==task0043OwnerRevocations;
        assert(elapsedCpu>tagTickAt&&elapsedCpu-tagTickAt<=UINT32_MAX);
        assert(std::fprintf(tagTrace,"T %llu %lu %u %u %u %u\n",
            static_cast<unsigned long long>(tagTickAt),static_cast<unsigned long>(elapsedCpu-tagTickAt),
            unsigned(tagTickEligible),unsigned(actual),unsigned(tagBoundaryEvents),unsigned(expected))>0);
        if(tagDemandTrace){
            const auto after=captureOutput();
            checkOutputBalance(tagTickOutput,after);
            assert(task0043BaseForward>=tagTickBaseForward&&task0043BaseReverse>=tagTickBaseReverse);
            const auto base=task0043BaseForward-tagTickBaseForward,reverse=task0043BaseReverse-tagTickBaseReverse;
            const auto forwardPulses=after.forward-tagTickOutput.forward,reversePulses=after.reverse-tagTickOutput.reverse;
            const int32_t beforeQ=int32_t(tagTickOutput.pending)-tagTickLead;
            const int32_t afterQ=int32_t(after.pending)-Printer::extrusionOutput.leadSteps_;
            if(actual){
                assert(!reverse&&base<=1&&tagTickPositive==(base!=0));
                assert(after.discarded==tagTickOutput.discarded);
                assert(int64_t(forwardPulses)-reversePulses==int64_t(base)-(int64_t(afterQ)-beforeQ));
            }
            assert(std::fprintf(tagDemandTrace,"D %llu %lu %u %u %u %u %u %lu %lu %lu %lu %ld %ld\n",
                static_cast<unsigned long long>(tagTickAt),static_cast<unsigned long>(elapsedCpu-tagTickAt),
                unsigned(tagTickEligible),unsigned(actual),unsigned(tagBoundaryEvents),unsigned(expected),
                unsigned(tagTickPositive),static_cast<unsigned long>(base),static_cast<unsigned long>(reverse),
                static_cast<unsigned long>(forwardPulses),static_cast<unsigned long>(reversePulses),
                static_cast<long>(beforeQ),static_cast<long>(afterQ))>0);
        }
        tagBoundaryEvents=0;
    }
}
}

// The actual join and initial E suffix hooks are shared with the scoped
// join runner. Marks are sticky until the next coherent test snapshot.
void task0043TagBreak(uint8_t reason){if(tagTrace)tagBoundaryEvents|=reason;}
// Separate witness at the first successful queued base-add effect;
// the independent counters below also count ECMP and direct additions.
void task0043TagDemand(bool queued,bool forward){
    if(tagDemandTrace&&queued&&forward)tagTickPositive=true;
}
void task0043TagGap(){if(tagTrace){tagBoundaryEvents|=1;++tagSuffixes;}}
// Retain the second independently declared command before the staging
// slot is reused. Each of its effects still needs its own assertion.
void task0043TagPacked(){
    if(!tagOn)return;
    auto& q=PrintLine::queue;
    uint8_t i=q.writeIndex();MoveQueue::previousIndex(i);
    assert(q.slot(i).flags&FLAG_REPEAT);
    const auto& b=tagSlots[q.writeIndex()];
    const auto& a=tagSlots[i];
    assert(a.total==b.total&&a.z==b.z&&a.tag==b.tag&&!a.completed&&!b.completed);
    tagRepeats[i]=b;
}
void task0043TagJoin(const PrintLine& before,const PrintLine& after,uint16_t entry){
    if(!tagOn)return;
    auto& q=PrintLine::queue;
    uint8_t next=q.readIndex();
    if(&before==&after){
        assert(before.flags&FLAG_REPEAT);
        assert(tagSlots[next].completed==tagSlots[next].total);
        assert(tagRepeats[next].total>0&&!tagRepeats[next].completed);
        tagSlots[next]=tagRepeats[next];
        tagRepeats[next]=TagExpected{};
    }else MoveQueue::nextIndex(next);
    if(!tagTrace)return;
    assert(&before==q.active()&& &after==&q.slot(next));
    assert(bool(before.joinFlags&FLAG_JOIN_FIRST_LAYER)==tagSlots[q.readIndex()].tag);
    assert(bool(after.joinFlags&FLAG_JOIN_FIRST_LAYER)==tagSlots[next].tag);
    if(entry&&(before.joinFlags&FLAG_JOIN_FIRST_LAYER)&&(after.joinFlags&FLAG_JOIN_FIRST_LAYER))
        ++tagLegalJoins;
    else {++tagDeniedJoins;tagBoundaryEvents|=2;}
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
    if(tagNext.rounded){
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
    for(unsigned scenario=0;scenario<6;++scenario){
        const unsigned depth=scenario==0?1:scenario==1?8:20;
        const bool shortJoins=scenario==3,sparse=scenario>=4;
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
        if(sparse)Printer::extrusionPlanner.restoreStepRemainder(0); // independent sparse-path initial fixture
        const float carry=Printer::extrusionPlanner.stepRemainder();
        const int delivered=extruder[1].deliveredSteps;
        const unsigned fwd=task0043BaseForward,rev=task0043BaseReverse;
        const unsigned xRise=xyPulseRise[X_AXIS];
        if(shortJoins||sparse){
            const char* name=shortJoins?"short":scenario==4?"sparse1":"sparse12";
            char path[1024];const int n=shortJoins
                ?std::snprintf(path,sizeof(path),"%s/tagged-short-joins.txt",dir)
                :std::snprintf(path,sizeof(path),"%s/tagged-%s.txt",dir,name);
            assert(n>0&&unsigned(n)<sizeof(path)&&!tagTrace&&!tagDemandTrace);
            tagTrace=std::fopen(path,"w");assert(tagTrace);
            const int d=std::snprintf(path,sizeof(path),"%s/tagged-demand-%s.txt",dir,name);
            assert(d>0&&unsigned(d)<sizeof(path));
            tagDemandTrace=std::fopen(path,"w");assert(tagDemandTrace);
            tagBoundaryEvents=0;tagLegalJoins=tagDeniedJoins=tagSuffixes=0;
        }
        const auto queue=[&](float x,float z,float e,float feed,int32_t height,int32_t slots,bool tagged,bool closes=false,bool rounded=false){
            while(q.count()>=depth)primeTimerTick();
            GCode cmd;
            cmd.F=feed;if(x)cmd.X=x;if(z)cmd.Z=z;if(e)cmd.E=e;
            tagNext.z=height;tagNext.total=slots;tagNext.completed=0;
            tagNext.tag=tagged;tagNext.close=closes;tagNext.pending=true;tagNext.rounded=rounded;
            const auto prior=tagPublications;
            assert(Printer::queueGCodeCoordinates(&cmd));
            assert(!tagNext.pending&&tagPublications==prior+1);
        };
        // Rejected and accepted no-motion requests cannot open the epoch.
        {GCode bad;bad.X=NAN;bad.F=600;assert(!Printer::queueGCodeCoordinates(&bad));}
        {GCode zero;zero.X=80;zero.F=600;assert(!Printer::queueGCodeCoordinates(&zero));}
        assert(!tagPublications&&!q.count());
        if(shortJoins){
            // Two 10mm deposition runs, each forty short collinear G1s.
            // The intervening travel and later-layer return are real
            // queued motion, not supplied revocation events.
            queue(0,.25f,0,120,320,128,false);
            queue(81.25f,0,0,600,320,200,false);
            for(unsigned i=1;i<=40;++i)
                queue(81.25f+i*.25f,0,1+i*.015625f,600,320,40,true);
            queue(91.5f,0,0,600,320,40,false);
            for(unsigned i=1;i<=40;++i)
                queue(91.5f-i*.25f,0,1.625f+i*.015625f,600,320,40,true);
            queue(0,.5f,0,120,640,320,false);
            queue(81.75f,0,2.375f,600,640,40,false,true);
            queue(0,.25f,0,120,320,320,false);
            queue(82,0,2.5f,600,320,40,false);
            queue(0,.35f,0,120,448,128,false);
            queue(80,0,0,600,448,320,false);
            drainAll();
            assert(!q.count()&&!q.active());
            expectPosition(12800,9600,0,160);
            assert(Printer::zMotion.nominalSteps()==448);
            assert(tagPublications==89&&taggedPublications==80);
            assert(extruder[1].deliveredSteps-delivered==420);
            assert(task0043BaseForward-fwd==420&&task0043BaseReverse==rev);
            assert(xyPulseRise[X_AXIS]-xRise==3840);
            assert(std::fabs(Printer::extrusionPlanner.stepRemainder()-carry)<.00001f);
            // The real planner may stop instead of transferring into an
            // incompatible successor. Require positive tagged joins; the
            // scoped transfer test separately forces rare denied/suffix paths.
            assert(tagEffects==4736&&tagLegalJoins&&tagObserved);
            assert(std::fclose(tagTrace)==0&&std::fclose(tagDemandTrace)==0);tagTrace=tagDemandTrace=nullptr;tagOn=false;
            std::printf("Task0043 actual short tagged path: published=%u tags=%u effects=%u legalJoins=%u deniedJoins=%u E-suffix=%u PASS\n",
                        tagPublications,taggedPublications,tagEffects,tagLegalJoins,tagDeniedJoins,tagSuffixes);
            continue;
        }
        if(sparse){
            // Deliberately sparse positive E intent over actual 40mm flat
            // moves. Same tool/Advance and real queue/step executor.
            const unsigned steps=scenario==4?1:12;
            queue(0,.25f,0,120,320,128,false);
            queue(81.25f,0,0,600,320,200,false);
            queue(121.25f,0,1.0f+steps/280.0f,600,320,6400,true);
            queue(121.5f,0,0,600,320,40,false);
            queue(81.5f,0,1.0f+2*steps/280.0f,600,320,6400,true);
            queue(0,.35f,0,120,448,128,false);
            queue(80,0,0,600,448,240,false);
            drainAll();
            assert(!q.count()&&!q.active()&&!Printer::extrusionOutput.pendingSteps());
            expectPosition(12800,9600,0,160);
            assert(Printer::zMotion.nominalSteps()==448);
            assert(tagPublications==7&&taggedPublications==2&&tagEffects==13536&&tagObserved);
            assert(extruder[1].deliveredSteps-delivered==int(2*steps));
            assert(task0043BaseForward-fwd==2*steps&&task0043BaseReverse==rev);
            assert(xyPulseRise[X_AXIS]-xRise==13280);
            assert(std::fabs(Printer::extrusionPlanner.stepRemainder()-carry)<.0001f);
            assert(std::fclose(tagTrace)==0&&std::fclose(tagDemandTrace)==0);
            tagTrace=tagDemandTrace=nullptr;tagOn=false;
            std::printf("Task0043 actual sparse tagged path: E=%u/6400 primary, publications=%u tags=%u effects=%u PASS\n",
                        steps,tagPublications,taggedPublications,tagEffects);
            continue;
        }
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
        queue(86.25f,0,1.25f+1.0f/8192,600,640,200,false,true,true);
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
