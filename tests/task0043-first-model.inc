// Bounded minimum-layer composition. Actual planner, queue, initialization,
// retirement, CMP and PrintJob owners; completed slots and hardware supplied.
// The private once-per-segment activation hook publishes only integer state
// and a sticky reset request. No linked ISR cost or physical reset is claimed.
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
#include "task0043-first-model-policy.inc"
#include "task0043-observation-fence.inc"
static FirstModelLayer strictLayer;
static Fence strictFence;
static unsigned strictPublications=0,strictTags=0,strictBoundaries=0,strictReferences=0;
static unsigned strictRetirements=0,strictDirectionCalls=0,strictTimerDiscards=0;
static unsigned strictActivations=0,strictFirstMinimums=0,strictLowerMinimums=0;
static volatile bool strictResetPending=false;
static FirstModelLayer::Change strictLastChange=FirstModelLayer::Change::None;
static bool strictExpectedTag=false,strictExpectedPublication=false;
static bool strictPublicationFromIdle=false;
static uint32_t strictWaitRemainder=0;
static uint8_t strictBeforeWrite=0,strictBeforeCount=0;
static bool strictOldActive=false,strictStopNext=false,strictDebtExpected=false;
static unsigned strictExecuted=0,strictDebtVisits=0;
StepExecutor::DirectionOwner StepExecutor::directionOwner=StepExecutor::DirectionOwner::Direct;
int32_t StepExecutor::queuedPrimarySteps=0;
float StepExecutor::nominalFeedrate_=0;
void StepExecutor::adjustDirections(PrintLine& move){
    assert(strictCase&&PrintLine::queue.active()==&move);++strictDirectionCalls;
}
namespace HAL {
void discardMotionWaitLocked(){
    assert(!interruptsEnabled);strictWaitRemainder=0;++strictTimerDiscards;
}
}
#include "strict-discard.inc"
int strictQueueCount(){return PrintLine::queue.count();}

void strictReferenceLoss(){
    if(!strictCase)return;
    InterruptProtectedBlock lock;
    strictLayer.loseReference();strictResetPending=false;
    strictFence.revokeLocked();++strictReferences;
}
void strictBeginSelection(){
    if(!strictCase)return;
    InterruptProtectedBlock lock;
    strictLayer.beginSelection();strictResetPending=false;
    strictFence.revokeLocked();++strictBoundaries;
}
static int32_t strictMinimumHeight(){InterruptProtectedBlock lock;return strictLayer.minimumHeight();}
static bool strictEligible(PrintLine* move,int32_t z,bool moving=true,bool continuous=true){
    InterruptProtectedBlock lock;
    // This is motion membership only. The separate reset composition proves
    // foreground S reset, settled Z and a newly accepted ADC conversion.
    return strictLayer.eligible(move,z,moving,continuous);
}
static bool strictTakeReset(){
    InterruptProtectedBlock lock;
    const bool pending=strictResetPending;strictResetPending=false;return pending;
}
void strictActivate(PrintLine& move){
    if(!strictCase)return;
    assert(PrintLine::queue.active()==&move&&!move.isWarmUp());
    InterruptProtectedBlock lock;
    strictLastChange=strictLayer.activate(move,Printer::zMotion.nominalStepsLocked());
    ++strictActivations;
    if(strictLastChange==FirstModelLayer::Change::First)++strictFirstMinimums;
    if(strictLastChange==FirstModelLayer::Change::Lower){
        strictResetPending=true;strictFence.revokeLocked();++strictLowerMinimums;
    }
}
void strictPublish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime){
    if(!strictCase)return;
    auto& q=PrintLine::queue;
    assert(strictExpectedPublication&&q.writeIndex()==strictBeforeWrite&&q.count()==strictBeforeCount
           &&"first model decision must precede all warmup publications");
    assert(move.queueTaskId()==QueueTask::None&&!move.isWarmUp());
    const bool supported=Printer::areAxisHomed()&&Printer::zMotion.compensationEnabled()
        &&Printer::pause.allowsQueueAdvance()&&!Printer::blockAll
        &&!Printer::printJob.commandsBlocked()&&!Printer::extrusionOutput.blocked()
        &&!PrintLine::directMoveActive()&&!Printer::xyMotion.hasQueuedOvertravel()
        &&!Printer::zMotion.hasQueuedOvertravel()&&!Printer::toolHomingRequired();
    InterruptProtectedBlock lock;
    const bool tagged=strictLayer.publish(move,z,ordinaryHost,prime,supported);
    assert((!strictExpectedTag||tagged)&&"eligible first model rejected after fresh prefix");
    assert(tagged==strictExpectedTag&&"strict first model membership differs from fixed command oracle");
    if(strictPublicationFromIdle)assert(Printer::printJob.isIdle());
    assert(bool(move.joinFlags&FLAG_JOIN_FIRST_LAYER)==strictExpectedTag);
    ++strictPublications;strictTags+=tagged;
}

// The finite motion seam supplies the completed slot only. Activation,
// initialized step/profile state, active pointer and FIFO retirement are real.
void strictRetireOne(){
    auto& q=PrintLine::queue;assert(q.count());
    const auto count=q.count(),index=q.readIndex();
    auto* p=q.active();
    const bool initialized=p!=nullptr;
    if(!p)p=q.activateFront();
    if(!p->isWarmUp()&&p->queueTaskId()==QueueTask::None){
        if(!initialized)StepExecutor::initializeQueuedPath(*p);
        assert(StepExecutor::queuedPrimarySteps==p->delta[p->primaryAxis]);
        assert((p->joinFlags&(FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED))
               ==(FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED));
        for(uint8_t a=0;a<3;++a){
            const int32_t signedSteps=p->isPositiveMoveOfAxis(a)?p->delta[a]:-p->delta[a];
            if(a<Z_AXIS){
                Printer::xyMotion.setNominalSteps(a,Printer::xyMotion.nominalSteps(a)+signedSteps);
                Printer::xyMotion.setMotorSteps(a,Printer::xyMotion.motorSteps(a)+signedSteps);
            }else{
                Printer::zMotion.setNominalSteps(Printer::zMotion.nominalSteps()+signedSteps);
                Printer::zMotion.setMotorReference(Printer::zMotion.motorSteps()+signedSteps);
            }
        }
    }
    p->stepsRemaining=0;
    StepExecutor::finishMove(*p,true);
    HAL::allowInterrupts();
    uint8_t next=index;MoveQueue::nextIndex(next);
    assert(!q.active()&&q.count()==count-1&&q.readIndex()==next);
    assert(p->queueTaskId()==QueueTask::None&&!p->isXYZMove()&&!p->isEMove());
    ++strictRetirements;
}
static void strictRetireAll(){while(PrintLine::queue.count())strictRetireOne();}
static void strictStart(PrintLine* selected){
    auto& q=PrintLine::queue;
    assert(!q.active());
    while(&q.slot(q.readIndex())!=selected){assert(q.count());strictRetireOne();}
    assert(q.activateFront()==selected&&!selected->isWarmUp());
    StepExecutor::initializeQueuedPath(*selected);
}

void strictPeriodic(FirmwareState){
    assert(strictCase&&interruptsEnabled);
    if(strictOldActive&&strictStopNext){
        strictStopNext=false;
        Printer::stopPrint();
        assert(Printer::printJob.commandsBlocked());
        clockMs+=2001;
        return;
    }
    clockMs+=strictOldActive?2001:1001;
    if(strictOldActive)return;
    if(PrintLine::queue.count()){strictRetireOne();return;}
    // Supplied pending-balance progress after the actual drain owner.
    // No claim of Timer0/physical E pulse execution in this composition.
    {
        InterruptProtectedBlock lock;
        const auto pending=Printer::extrusionOutput.pendingSteps();
        if(pending){
            if(strictDebtExpected){assert(pending==-(2-int(strictDebtVisits))&&strictBoundaries==0);++strictDebtVisits;}
            Printer::extrusionOutput.addSteps(pending>0?-1:1);return;
        }
    }
}

static void strictBoot(){
    assert(interruptsEnabled);
    strictCase=true;strictLayer=FirstModelLayer{};
    {InterruptProtectedBlock lock;strictFence.discardLocked();}
    PrintLine::queue=MoveQueue{};PrintLine::direct=PrintLine{};PrintLine::replayQueuePublication=true;
    PrintLine::linesCount=0;PrintLine::stopRequests=0;StepExecutor::queueMoving=false;
    Printer::printJob=PrintJob{};Printer::pause=PrintPause{};Printer::pause.restoreDefaultParking();
    Printer::startLine=StartLine{};Printer::blockAll=false;Printer::outputSafetyLatched=false;
    Printer::axesHomed=true;Printer::xyHomed[0]=Printer::xyHomed[1]=true;Printer::toolRehomeAxes=0;
    Printer::extrusionOutput=ExtrusionOutput{};Printer::extrusionOutput.setStepInterval(15);
    Printer::extrusionCompensation=ExtrusionCompensation{};
    Printer::extrusionPlanner=ExtrusionPlanner{};
    Printer::moveTarget=MoveTarget{};Printer::cartesianPlanner=CartesianPlanner{};
    Printer::wobbleCorrection=WobbleCorrection{};Printer::gcodeModes=GCodeModes{};
    Printer::menuExtrusionFactor=1;Printer::feedrate=20;Printer::feedrateMultiply=100;
    Printer::xyMotion=XYMotion{};Printer::extruderDirect=DirectPosition{};
    Printer::zMotion.setScanInProgress(false);Printer::zMotion.clearScanAndCorrection();
    Printer::zMotion.resetDirectPosition();
    Printer::zMotion.configureTravel(oneMM,200);Printer::zMotion.setHomed(true);
    Printer::zMotion.setNominalSteps(256);Printer::zMotion.setMotorReference(256);
    Printer::cartesianPlanner.setAxisSteps(Z_AXIS,256);Printer::moveTarget.setMachineMM(Z_AXIS,0.2f);
    fixtureReference(0);Printer::zMotion.enableCompensation();
    Printer::idleStatus.cancel();Printer::layers.resetTracking(oneMM);
    for(auto& tool:extruder){tool.tempControl.currentTemperatureC=20;tool.tempControl.targetTemperatureC=0;
        tool.tempControl.calibrationValid=true;tool.advanceL=0;}
    profileReady=meshAvailable=true;g_nHeatBedScanStatus=g_nZOSScanStatus=0;
    EXTRUDER_TIMSK=otherTimer0Interrupts;duringQueueAdmission=nullptr;duringPeriodicActions=nullptr;
    hostFrame=nullptr;commandQueue=CommandQueue{};clockMs=1000;
    strictExpectedPublication=false;strictPublicationFromIdle=false;
    strictResetPending=false;strictLastChange=FirstModelLayer::Change::None;
    strictWaitRemainder=0;strictBoundaries=0;strictReferences=0;
    strictOldActive=strictStopNext=strictDebtExpected=false;strictExecuted=strictDebtVisits=0;
    objectOutputs=0;outputAxes=0;motorShutdowns=0;
    assert(strictLayer.unusedOpening()&&Printer::printJob.isIdle());
}
static PrintLine* strictHost(int32_t dx,int32_t z,float eSteps,bool expected,bool allowed=true){
    auto& q=PrintLine::queue;
    GCode command;
    if(dx){command.X=Printer::moveTarget.machineMM(X_AXIS)+float(dx)/Printer::stepsPerMm(X_AXIS);command.explicitX=true;}
    if(z!=Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS))command.Z=float(z)/oneMM;
    if(eSteps)command.E=Printer::moveTarget.machineMM(E_AXIS)+eSteps/Printer::stepsPerMm(E_AXIS);
    command.F=1200;
    strictExpectedPublication=allowed;strictExpectedTag=expected;
    strictBeforeWrite=q.writeIndex();strictBeforeCount=q.count();
    const unsigned before=strictPublications;
    const bool published=Printer::queueGCodeCoordinates(&command);
    if(published!=allowed)std::fprintf(stderr,"strict host mismatch: dx=%ld z=%ld E=%g expected=%u publications=%u flow=%g blocked=%u homed=%u\n",
        long(dx),long(z),double(eSteps),unsigned(allowed),strictPublications,double(Printer::menuExtrusionFactor),
        unsigned(Printer::printJob.commandsBlocked()),unsigned(Printer::areAxisHomed()));
    assert(published==allowed);
    assert(strictPublications==before+(allowed?1:0));
    strictExpectedPublication=false;strictPublicationFromIdle=false;
    if(!allowed)return nullptr;
    uint8_t tail=q.writeIndex();MoveQueue::previousIndex(tail);
    if(q.count()==strictBeforeCount+5){
        uint8_t warmup=strictBeforeWrite;
        for(unsigned i=0;i<4;++i){
            assert(q.slot(warmup).isWarmUp()&&!(q.slot(warmup).joinFlags&FLAG_JOIN_FIRST_LAYER));
            MoveQueue::nextIndex(warmup);
        }
        assert(warmup==tail);
    }else assert(q.count()==strictBeforeCount+1);
    assert(Printer::printJob.isPrinting());
    assert(bool(q.slot(tail).joinFlags&FLAG_JOIN_FIRST_LAYER)==expected);
    return &q.slot(tail);
}
static void strictPreparedFence(){
    InterruptProtectedBlock lock;strictFence.discardLocked();
    assert(strictFence.beginLocked()&&strictFence.prepareLocked());
}
static void strictRevokedFence(){
    InterruptProtectedBlock lock;
    assert(!strictFence.takeLocked()&&"old prepared observation survived the accepted lifecycle boundary");
}

static void strictCompletion(bool validPark=true){
    assert(Printer::printJob.isPrinting());
    const auto before=strictBoundaries;
    if(!validPark)Printer::maxSoftEndstopSteps_[Y_AXIS]=3199;
    Printer::printJob.finishAndPresent();
    Printer::maxSoftEndstopSteps_[Y_AXIS]=245*160;
    assert(strictBoundaries==before+1&&strictLayer.unusedOpening());
    assert(!PrintLine::queue.count()&&!PrintLine::queue.active());
    assert(Printer::printJob.isIdle());
}
static void strictRestoreAfterPresentation(){
    // Supplied re-established physical reference. The actual CMP loss hook
    // keeps the unused opening; it does not create one for a consumed job.
    assert(!Printer::extrusionOutput.blocked()&&"only actual outer output may release Stop");
    Printer::disableCMPnow();
    Printer::axesHomed=true;Printer::xyHomed[0]=Printer::xyHomed[1]=true;
    Printer::zMotion.setNominalSteps(256);Printer::zMotion.setMotorReference(256);
    Printer::cartesianPlanner.setAxisSteps(Z_AXIS,256);Printer::moveTarget.setMachineMM(Z_AXIS,0.2f);
    Printer::zMotion.setHomed(true);Printer::zMotion.enableCompensation();
}

void strictExecuteHost(GCode* command){
    assert(interruptsEnabled&&command==GCodeInput::peekCurrentCommand());
    ++strictExecuted;
    if(command->M==100){
        strictOldActive=true;strictStopNext=true;
        assert(!Commands::waitForMotion(Commands::MotionWait::AllOutputs,Commands::PauseWait::Resume));
        assert(Printer::printJob.commandsBlocked()&&Printer::extrusionOutput.blocked());
        assert(!PrintLine::queue.count()&&!PrintLine::queue.active()&&!strictWaitRemainder);
        assert(strictLayer.unusedOpening()&&strictBoundaries==1);
        const auto rejected=strictBoundaries;
        Printer::stopPrint();assert(strictBoundaries==rejected);
        Commands::checkForPeriodicalActions(Processing);
        assert(Printer::printJob.commandsBlocked()&&"nested service released an old command frame");
        assert(command==GCodeInput::peekCurrentCommand());
        strictHost(160,256,28,false,false);
        assert(strictLayer.unusedOpening()&&strictBoundaries==1);
        strictOldActive=false;
    }else{
        assert(command->M==102&&!Printer::printJob.commandsBlocked());
        strictRestoreAfterPresentation();
        strictHost(16,256,0,false);
        strictHost(160,256,28,true);
    }
}
static void strictOuterStop(){
    strictBoot();Printer::extrusionOutput.postponeRelaxation();
    // Exercise stop with two physical slots even when duplicate G1s can share storage.
    strictHost(160,256,28,true);strictHost(161,256,28,true);
    PrintLine::queue.activateFront();strictPreparedFence();strictWaitRemainder=123456;
    const unsigned discarded=strictTimerDiscards;
    // Future commands remain in the real host FIFO throughout the old wait.
    commandQueue.writeSlot().M=100;commandQueue.publish();
    commandQueue.writeSlot().M=101;commandQueue.publish();
    assert(commandQueue.full());
    Commands::commandLoop();
    assert(!strictOldActive&&strictExecuted==1&&commandQueue.front()->M==101);
    assert(strictTimerDiscards==discarded+1&&Printer::printJob.commandsBlocked());
    assert(Printer::extrusionOutput.blocked()&&strictLayer.unusedOpening());
    Commands::commandLoop();
    assert(strictExecuted==1&&commandQueue.empty()&&!Printer::printJob.commandsBlocked());
    assert(!Printer::extrusionOutput.blocked()&&strictLayer.unusedOpening()&&strictBoundaries==1);
    commandQueue.writeSlot().M=102;commandQueue.publish();
    Commands::commandLoop();
    assert(strictExecuted==2&&commandQueue.empty()&&!strictLayer.unusedOpening());
    strictRevokedFence();strictRetireAll();
}
static void strictIdlePanel(){
    for(bool consumed:{false,true}){
        strictBoot();strictHost(160,256,consumed?28:0,consumed);strictRetireAll();
        assert(strictLayer.unusedOpening()==!consumed);
        Printer::printJob.finishPrintMotion();
        assert(Printer::printJob.isIdle());
        // Ordinary idle transition/re-admission does not create selection.
        Printer::admitPrintMotion();Printer::printJob.finishPrintMotion();
        assert(strictLayer.unusedOpening()==!consumed&&strictBoundaries==0);
        strictPreparedFence();
        assert(Printer::printJob.requestPresentation());
        Commands::commandLoop();
        assert(Printer::printJob.isIdle()&&outputAxes==2&&motorShutdowns==1);
        assert(strictLayer.unusedOpening()==!consumed&&strictBoundaries==0
               &&"idle panel output changed the unused first-model right");
        strictRevokedFence();strictRestoreAfterPresentation();
        strictHost(160,256,28,!consumed);strictRetireAll();
    }
}

static void strictMinimumPaths(){
    // All future lines are already queued while the first made line is still
    // unexecuted. Publication cannot lower the live minimum or request reset.
    strictBoot();
    strictHost(0,384,0,false);
    auto* made=strictHost(160,384,28,true);
    strictHost(0,512,0,false);
    auto* brim=strictHost(160,512,28,true);
    strictHost(0,256,0,false);
    auto* model=strictHost(160,256,28,true);
    strictHost(0,512,0,false);
    auto* second=strictHost(160,512,28,true);
    strictHost(0,448,0,false);
    auto* intermediate=strictHost(160,448,28,true);
    assert(strictMinimumHeight()==0&&!strictResetPending
           &&"lookahead changed the unexecuted minimum or reset request");
    strictStart(made);
    assert(strictMinimumHeight()==384&&strictLastChange==FirstModelLayer::Change::First&&!strictResetPending);
    --made->stepsRemaining;assert(strictEligible(made,384));strictRetireOne();
    strictStart(brim);
    assert(strictMinimumHeight()==384&&strictLastChange==FirstModelLayer::Change::None
           &&"higher extrusion closed or raised the minimum");
    --brim->stepsRemaining;assert(!strictEligible(brim,512)&&!strictResetPending);strictRetireOne();
    strictPreparedFence();strictStart(model);
    assert(strictMinimumHeight()==256&&strictLastChange==FirstModelLayer::Change::Lower&&strictResetPending
           &&"lower model did not replace the made-line minimum");
    strictRevokedFence();--model->stepsRemaining;assert(strictEligible(model,256));strictRetireOne();
    strictStart(second);--second->stepsRemaining;
    assert(strictMinimumHeight()==256&&!strictEligible(second,512));strictRetireOne();
    strictStart(intermediate);--intermediate->stepsRemaining;
    assert(strictMinimumHeight()==256&&!strictEligible(intermediate,448));strictRetireOne();
    assert(strictTakeReset()&&!strictTakeReset());

    // Z-hop/XY travel are not layer observations; an equal return is eligible
    // again. The same rule intentionally covers a later sequential object.
    strictBoot();strictHost(160,256,28,true);strictRetireAll();
    strictHost(0,768,0,false);strictHost(160,768,0,false);
    strictHost(0,256,0,false);auto* returned=strictHost(160,256,28,true);
    strictStart(returned);--returned->stepsRemaining;
    assert(strictMinimumHeight()==256&&strictLastChange==FirstModelLayer::Change::None
           &&strictEligible(returned,256)&&!strictResetPending
           &&"equal return after Z-hop did not resume minimum membership");
    strictRetireOne();

    // Same-height custom purge intentionally stays part of the same minimum.
    strictBoot();auto* samePurge=strictHost(160,256,28,true);
    // Distinct physical slots are required for the two activation calls.
    auto* sameModel=strictHost(161,256,28,true);
    strictStart(samePurge);strictRetireOne();strictStart(sameModel);
    --sameModel->stepsRemaining;
    assert(strictMinimumHeight()==256&&strictEligible(sameModel,256)&&!strictResetPending);
    strictRetireOne();
    // A lower custom purge intentionally excludes a later higher model.
    strictBoot();strictHost(0,128,0,false);strictHost(160,128,28,true);
    strictHost(0,256,0,false);auto* higherModel=strictHost(160,256,28,true);
    strictStart(higherModel);--higherModel->stepsRemaining;
    assert(strictMinimumHeight()==128&&!strictEligible(higherModel,256)&&!strictResetPending);
    strictRetireOne();

    // Height/XYZ geometry alone cannot permanently consume the useful plane.
    strictBoot();strictHost(0,1536,0,false);strictHost(160,1536,28,false);
    strictHost(0,256,0,false);auto* afterHigh=strictHost(160,256,28,true);
    strictStart(afterHigh);
    assert(strictMinimumHeight()==256&&strictLastChange==FirstModelLayer::Change::First);
    strictRetireOne();
    strictBoot();strictHost(160,512,28,false);
    strictHost(0,256,0,false);auto* afterDiagonal=strictHost(160,256,28,true);
    strictStart(afterDiagonal);
    assert(strictMinimumHeight()==256&&strictLastChange==FirstModelLayer::Change::First);
    strictRetireOne();
}

static void strictShortMinimums(){
    strictBoot();strictHost(0,512,0,false);strictHost(160,512,28,true);strictRetireAll();
    assert(strictMinimumHeight()==512);
    strictHost(0,384,0,false);auto* first=strictHost(1,384,1,true);
    strictHost(0,256,0,false);auto* second=strictHost(1,256,1,true);
    strictHost(0,128,0,false);auto* duringForeground=strictHost(1,128,1,true);
    const unsigned before=strictLowerMinimums;
    strictPreparedFence();strictStart(first);
    assert(first->delta[first->primaryAxis]==1&&strictMinimumHeight()==384&&strictResetPending
           &&"one-step lower segment lost its minimum or sticky reset");
    assert(!strictEligible(first,384));strictRetireOne();
    strictStart(second);
    assert(second->delta[second->primaryAxis]==1&&strictMinimumHeight()==256&&strictResetPending);
    strictRetireOne();strictRevokedFence();
    assert(strictLowerMinimums==before+2&&strictTakeReset()&&!strictResetPending);
    // The supplied scheduling seam runs another actual short activation after
    // the foreground's atomic take, before its expensive reset work finishes.
    // Clearing pending at the end of that work would lose this second request.
    strictStart(duringForeground);
    assert(duringForeground->delta[duringForeground->primaryAxis]==1
           &&strictMinimumHeight()==128&&strictResetPending
           &&"lower activation during foreground reset was lost");
    strictRetireOne();
    assert(strictLowerMinimums==before+3&&strictTakeReset()&&!strictTakeReset());
}

static void strictPrimeContext(){
    // Explicit policy-level prime=true input, using original PrintLine guards.
    // Actual M3912 production/phase timing remains in its existing replays;
    // no synthetic concurrent host dispatch during StartLine::run is invented.
    strictBoot();
    const auto primeAt=[](int32_t z){
        PrintLine prime{};
        prime.dir=153;prime.primaryAxis=X_AXIS;prime.delta[X_AXIS]=20;prime.delta[E_AXIS]=3;
        prime.stepsRemaining=19;prime.joinFlags=FLAG_JOIN_EXTRUDING|FLAG_JOIN_FIRST_LAYER;
        InterruptProtectedBlock lock;
        const auto before=strictLayer.minimumHeight();
        const bool unused=strictLayer.unusedOpening(),pending=strictResetPending;
        assert(!strictLayer.publish(prime,z,true,true,true)
               &&"known prime entered ordinary minimum classification");
        assert(!(prime.joinFlags&FLAG_JOIN_FIRST_LAYER));
        assert(strictLayer.activate(prime,z)==FirstModelLayer::Change::None);
        assert(strictLayer.minimumHeight()==before&&strictLayer.unusedOpening()==unused
               &&strictResetPending==pending&&"known prime changed minimum, pending or opening");
    };
    primeAt(128);
    assert(strictLayer.unusedOpening()&&!strictResetPending);
    strictHost(0,384,0,false);strictHost(160,384,28,true);strictRetireAll();
    primeAt(256);
    assert(strictMinimumHeight()==384&&!strictLayer.unusedOpening()&&!strictResetPending);
    strictPreparedFence();
    strictHost(0,256,0,false);strictHost(160,256,28,true);strictRetireAll();
    primeAt(128);
    assert(strictMinimumHeight()==256&&!strictLayer.unusedOpening()&&strictResetPending);
    strictRevokedFence();
}

void strictMain(){
    // Direct first model from idle must not require the later admitPrintMotion.
    strictBoot();strictPublicationFromIdle=true;
    auto* first=strictHost(160,256,28,true);
    assert(strictMinimumHeight()==0&&"publication changed the executed minimum");
    assert(!strictLayer.unusedOpening()&&!strictEligible(first,256,false,true));
    strictRetireAll();assert(strictMinimumHeight()==256);
    strictHost(0,512,0,false);strictHost(160,512,28,true);strictRetireAll();
    strictPreparedFence();Printer::disableCMPnow();Printer::zMotion.enableCompensation();
    assert(!strictLayer.unusedOpening()&&"reference loss reopened a consumed first-model right");
    strictHost(0,256,0,false);strictHost(160,256,28,false);strictRetireAll();
    assert(!strictLayer.unusedOpening()&&strictBoundaries==0);strictRevokedFence();

    // Travel and E-only prefix plus reference loss preserve the boot right.
    strictBoot();strictHost(160,256,0,false);strictHost(0,256,28,false);strictRetireAll();
    assert(strictLayer.unusedOpening()&&"travel or E-only prefix consumed the first-model right");
    Printer::disableCMPnow();Printer::zMotion.enableCompensation();
    strictHost(160,256,28,true);strictRetireAll();

    // Positive fractional intent consumes the lifecycle opening but, with no
    // executed E step, establishes no physical minimum and requests no reset.
    strictBoot();auto* fractional=strictHost(160,256,0.1f,false);
    assert(!fractional->isEPositiveMove()&&(fractional->joinFlags&FLAG_JOIN_EXTRUDING));
    assert(!strictLayer.unusedOpening());strictRetireAll();
    assert(strictMinimumHeight()==0&&!strictResetPending);
    strictHost(160,256,28,true);strictRetireAll();
    strictBoot();strictHost(160,256,0.1f,false);strictHost(0,512,0,false);
    strictHost(160,512,28,true);strictRetireAll();
    assert(strictMinimumHeight()==512&&!strictResetPending);

    // A real unsupported context remains a reference/lifecycle barrier.
    // Geometric XYZ/high prefixes are covered separately and do not close.
    strictBoot();Printer::disableCMPnow();strictHost(160,256,28,false);
    assert(!strictLayer.unusedOpening()&&"unsupported first model kept a delayed opening");
    // Keep distinct retirements on the two sides of the compensation boundary.
    Printer::zMotion.enableCompensation();strictHost(161,256,28,false);strictRetireAll();
    assert(!strictLayer.unusedOpening());
    strictBoot();strictHost(160,512,28,false);strictHost(160,512,28,true);strictRetireAll();
    assert(!strictLayer.unusedOpening()&&strictMinimumHeight()==512);

    // Internal positive E (the prime's publication class), invalid zero flow
    // and negative post-flow intent do not establish the model's first layer.
    strictBoot();
    auto internal=Printer::moveTarget;internal.addMM(X_AXIS,1);internal.addMM(E_AXIS,0.1f);
    strictBeforeWrite=PrintLine::queue.writeIndex();strictBeforeCount=0;
    strictExpectedPublication=true;strictExpectedTag=false;
    assert(PrintLine::prepareQueueMoveActual(internal,QueueMoveMode::Ordinary,false,20,false,0,false)==QueueMoveResult::Published);
    strictExpectedPublication=false;strictRetireAll();assert(strictLayer.unusedOpening());
    Printer::menuExtrusionFactor=0;strictHost(160,256,28,false,false);strictRetireAll();
    assert(strictLayer.unusedOpening());Printer::menuExtrusionFactor=1;
    strictHost(160,256,-14,false);strictRetireAll();assert(strictLayer.unusedOpening());
    strictHost(160,256,28,true);strictRetireAll();

    // Rejected host motion and actual zero-step preflight do not consume.
    strictBoot();Printer::axesHomed=false;strictHost(160,256,28,false,false);
    assert(strictLayer.unusedOpening());Printer::axesHomed=true;
    auto draft=Printer::moveTarget;
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,20,false,0,true)==QueueMoveResult::NoMotion);
    assert(strictLayer.unusedOpening()&&!PrintLine::queue.count());
    strictHost(160,256,28,true);strictRetireAll();

    // Same physical address after real retirement and accepted completion.
    // Prefix occupancy must not be mistaken for surviving old work.
    strictBoot();Printer::extrusionOutput.postponeRelaxation();
    first=strictHost(160,256,28,true);strictPreparedFence();strictRetireAll();
    assert(first==&PrintLine::queue.slot(0)&&PrintLine::queue.readIndex()==1);
    strictCompletion(false);strictRestoreAfterPresentation();
    for(unsigned i=0;i<MoveQueue::capacity-1U;++i)strictHost(16+(i&1),256,0,false);
    assert(PrintLine::queue.count()==MoveQueue::capacity-1U&&strictLayer.unusedOpening());
    auto* reused=strictHost(160,256,28,true);
    assert(reused==first&&PrintLine::queue.count()==MoveQueue::capacity&&!strictLayer.unusedOpening());
    strictRevokedFence();strictRetireAll();

    // Actual AllOutputs must drain Advance lead, even with zero initial pending.
    strictBoot();strictHost(160,256,28,true);strictRetireAll();
    {InterruptProtectedBlock lock;Printer::extrusionOutput.setAdvanceEnabled(true);
        Printer::extrusionOutput.setLeadSteps(2);Printer::extrusionOutput.addSteps(-2);
        assert(!Printer::extrusionOutput.pendingSteps());}
    strictDebtExpected=true;
    strictCompletion(false);
    assert(!Printer::extrusionOutput.pendingSteps()&&strictLayer.unusedOpening()&&strictDebtVisits==2
           &&"pending zero does not establish settled Advance");

    strictOuterStop();
    strictIdlePanel();
    strictBoot();strictHost(160,256,28,true);strictCompletion(true);
    assert(outputAxes==2&&motorShutdowns==1&&strictLayer.unusedOpening());
    strictMinimumPaths();strictShortMinimums();strictPrimeContext();

    std::printf("Task0043 executed layer minimum: publications=%u candidates=%u retired=%u activations=%u first=%u lower=%u; 0.3/0.4/0.2, hop/equal, same/lower purge, high/XYZ prefix, short pending, lookahead, prime policy and lifecycle PASS (completed motion supplied; reset service separate)\n",
                strictPublications,strictTags,strictRetirements,strictActivations,strictFirstMinimums,strictLowerMinimums);
}
