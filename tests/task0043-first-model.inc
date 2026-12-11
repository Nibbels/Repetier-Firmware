// Bounded first-model composition. Actual planner, queue, initialization,
// retirement, CMP and PrintJob owners; completed slots and hardware supplied.
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
#include "task0043-first-model-policy.inc"
#include "task0043-observation-fence.inc"
static FirstModelLayer strictLayer;
static Fence strictFence;
static unsigned strictPublications=0,strictTags=0,strictBoundaries=0,strictReferences=0;
static unsigned strictRetirements=0,strictDirectionCalls=0,strictTimerDiscards=0;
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
    strictLayer.loseReference();
    InterruptProtectedBlock lock;strictFence.revokeLocked();++strictReferences;
}
void strictBeginSelection(){
    if(!strictCase)return;
    strictLayer.beginSelection();
    InterruptProtectedBlock lock;strictFence.revokeLocked();++strictBoundaries;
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
    auto* p=q.activateFront();
    if(!p->isWarmUp()&&p->queueTaskId()==QueueTask::None){
        StepExecutor::initializeQueuedPath(*p);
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
    strictHost(160,256,28,true);strictHost(160,256,28,true);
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

void strictMain(){
    // Direct first model from idle must not require the later admitPrintMotion.
    strictBoot();strictPublicationFromIdle=true;
    auto* first=strictHost(160,256,28,true);
    assert(!strictLayer.unusedOpening()&&!strictLayer.eligible(first,256,false,true));
    strictRetireAll();strictHost(0,512,0,false);strictHost(160,512,28,false);strictRetireAll();
    strictPreparedFence();Printer::disableCMPnow();Printer::zMotion.enableCompensation();
    assert(!strictLayer.unusedOpening()&&"reference loss reopened a consumed first-model right");
    strictHost(0,256,0,false);strictHost(160,256,28,false);strictRetireAll();
    assert(!strictLayer.unusedOpening()&&strictBoundaries==0);strictRevokedFence();

    // Travel and E-only prefix plus reference loss preserve the boot right.
    strictBoot();strictHost(160,256,0,false);strictHost(0,256,28,false);strictRetireAll();
    assert(strictLayer.unusedOpening()&&"travel or E-only prefix consumed the first-model right");
    Printer::disableCMPnow();Printer::zMotion.enableCompensation();
    strictHost(160,256,28,true);strictRetireAll();

    // Post-flow positive fractional E defines first geometry but not a tag.
    strictBoot();auto* fractional=strictHost(160,256,0.1f,false);
    assert(!fractional->isEPositiveMove()&&(fractional->joinFlags&FLAG_JOIN_EXTRUDING));
    assert(!strictLayer.unusedOpening());strictHost(160,256,28,true);strictRetireAll();
    strictBoot();strictHost(160,256,0.1f,false);strictHost(0,512,0,false);
    strictHost(160,512,28,false);strictRetireAll();

    // Published unsupported first model consumes, rather than postpones, its opening.
    strictBoot();Printer::disableCMPnow();strictHost(160,256,28,false);
    assert(!strictLayer.unusedOpening()&&"unsupported first model kept a delayed opening");
    Printer::zMotion.enableCompensation();strictHost(160,256,28,false);strictRetireAll();
    assert(!strictLayer.unusedOpening());
    strictBoot();strictHost(160,512,28,false);strictHost(160,512,28,false);strictRetireAll();
    assert(!strictLayer.unusedOpening());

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
    for(unsigned i=0;i<23;++i)strictHost(16,256,0,false);
    assert(PrintLine::queue.count()==23&&strictLayer.unusedOpening());
    auto* reused=strictHost(160,256,28,true);
    assert(reused==first&&PrintLine::queue.count()==24&&!strictLayer.unusedOpening());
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

    std::printf("Task0043 strict first model: publications=%u tags=%u retired=%u; prepublication/idle/fractional/rejection/reference/unsupported/completion/slot reuse/Advance controls PASS (completed motion supplied)\n",
                strictPublications,strictTags,strictRetirements);
}
