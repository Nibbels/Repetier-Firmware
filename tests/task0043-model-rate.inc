// Task0043 model-only ideal-motion sidecar, after the unchanged prime/G1
// assertions. These are fixture observations, not a shipping rate owner.
namespace {
std::FILE* task0043ModelTrace=nullptr;
std::FILE* task0043ContextTrace=nullptr;
uint8_t modelBoundaryEvents=0;
unsigned modelCompleted=0;
bool modelDeposition=false;
uint8_t modelAxis=E_AXIS;

bool modelContext() {
    return !Printer::startLine.active() && Printer::printJob.isPrinting()
        && Printer::pause.allowsQueueAdvance() && !PrintLine::directMoveActive()
        && !Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked()
        && !Printer::extrusionOutput.blocked() && Printer::areAxisHomed()
        && Printer::zMotion.compensationEnabled()
        && Printer::zMotion.nominalSteps()<=Printer::layers.fadeStartSteps()
        && !Printer::xyMotion.hasQueuedOvertravel() && !Printer::zMotion.hasQueuedOvertravel()
        && fixedToolContext();
}

struct ModelBefore {
    uint64_t at;
    OutputSnapshot output;
    int32_t x,y,motorX,motorY,z,nominalZ,e,primary;
    unsigned rises[2];
    uint32_t period,ratio,forward,reverse,owner;
    bool guard,eligible;
};

ModelBefore task0043CaptureModel() {
    ModelBefore b{};
    if(!task0043ModelTrace)return b;
    modelCompleted=0;modelDeposition=false;modelAxis=E_AXIS;
    b.at=elapsedCpu;b.output=captureOutput();
    b.x=Printer::xyMotion.nominalSteps(X_AXIS);
    b.y=Printer::xyMotion.nominalSteps(Y_AXIS);
    b.motorX=Printer::xyMotion.motorSteps(X_AXIS);
    b.motorY=Printer::xyMotion.motorSteps(Y_AXIS);
    b.z=Printer::zMotion.motorSteps();b.nominalZ=Printer::zMotion.nominalSteps();
    b.rises[0]=xyPulseRise[X_AXIS];b.rises[1]=xyPulseRise[Y_AXIS];
    b.forward=task0043BaseForward;b.reverse=task0043BaseReverse;b.owner=task0043OwnerRevocations;
    b.ratio=ExtrusionCompensation::prepareRatio(Printer::extrusionCompensation.ratio());
    b.period=StepExecutor::stepIntervalTicks;
    b.guard=modelContext();
    auto* move=PrintLine::queue.active(); // isBlocked() is a non-const read accessor
    if(move && move->primaryAxis<=Y_AXIS) {
        b.e=move->delta[E_AXIS];b.primary=move->delta[move->primaryAxis];
        b.eligible=b.guard && StepExecutor::queuedMotionMoving()
            && move->stepsRemaining>0 && move->queueTaskId()==QueueTask::None
            && !move->isWarmUp() && !move->isBlocked() && !move->isAbortAtEndstops()
            && !move->isNoMove() && move->isEMove() && move->isEPositiveMove() && !move->isZMove();
    }
    return b;
}

void task0043ObserveModel(const ModelBefore& b) {
    if(!task0043ModelTrace)return;
    const auto after=captureOutput();checkOutputBalance(b.output,after);
    assert(task0043BaseForward>=b.forward&&task0043BaseReverse>=b.reverse);
    const auto forward=task0043BaseForward-b.forward,reverse=task0043BaseReverse-b.reverse;
    assert(modelCompleted<=1&&forward<=2&&reverse<=2);
    assert(b.ratio==uint32_t(ExtrusionCompensation::prepareRatio(Printer::extrusionCompensation.ratio())));
    const uint64_t duration=elapsedCpu-b.at;
    assert(duration>0&&duration<=UINT32_MAX);
    // Actual completed slot label, independent physical primary edge and
    // motor/nominal ledger. Do not copy candidate's active-slot predicate
    // into the after-effect label. Context before/after is still a fixture.
    const bool actual=b.guard&&modelContext()&&modelCompleted==1&&modelDeposition
        && modelAxis<=Y_AXIS&&xyPulseRise[modelAxis]-b.rises[modelAxis]==1
        && Printer::xyMotion.nominalSteps(X_AXIS)-b.x==Printer::xyMotion.motorSteps(X_AXIS)-b.motorX
        && Printer::xyMotion.nominalSteps(Y_AXIS)-b.y==Printer::xyMotion.motorSteps(Y_AXIS)-b.motorY
        && Printer::zMotion.motorSteps()==b.z&&Printer::zMotion.nominalSteps()==b.nominalZ
        && task0043OwnerRevocations==b.owner&&!reverse;
    assert(std::fprintf(task0043ModelTrace,"R %llu %lu %u %u %ld %ld %lu %lu %lu %lu\n",
        static_cast<unsigned long long>(b.at),static_cast<unsigned long>(duration),
        unsigned(b.eligible),unsigned(actual),static_cast<long>(b.e),static_cast<long>(b.primary),
        static_cast<unsigned long>(b.period),static_cast<unsigned long>(forward),
        static_cast<unsigned long>(reverse),static_cast<unsigned long>(b.ratio))>0);
    assert(task0043ContextTrace);
    assert(std::fprintf(task0043ContextTrace,"G %llu %lu %u\n",
        static_cast<unsigned long long>(b.at),static_cast<unsigned long>(duration),
        unsigned(modelBoundaryEvents))>0);
    modelBoundaryEvents=0;
}
} // namespace

// Called only at the separately selected event branches. The trace is
// deliberately independent of modelCompleted/modelDeposition/edge counts.
void task0043ModelBreak(uint8_t reason) {
    if(task0043ContextTrace)modelBoundaryEvents|=reason;
    task0043TagBreak(reason);
}

// Called only by test instrumentation at the actual completed-slot effect
// site, after the physical XYZ steps. No candidate estimator reads this.
void task0043ModelExecuted(bool deposition,uint8_t axis) {
    if(!task0043ModelTrace)return;
    ++modelCompleted;modelDeposition=deposition;modelAxis=axis;
}

// Existing fixture helpers are defined below primeTimerTick.
static void drainAll();
static void expectPosition(int32_t x,int32_t y,int32_t offsetX,int32_t offsetY);

void task0043RunMixedModel() {
    const char* dir=std::getenv("TASK0043_STAGE_TRACE_DIR");
    if(!dir||task0043StageMode!=4||primeSkip||pauseQueueMode||task0043EntryDebt)return;
    constexpr int64_t units=8388608;
    // Retain the original two complete paths first, including their
    // raw traces. Add a deliberately noncommensurate speed schedule
    // with identical commanded geometry and net/signed E totals.
    constexpr int feeds[20]={570,660,540,690,615,555,645,585,705,600,
                             525,675,630,570,690,555,600,645,585,660};
    for(unsigned scenario=0;scenario<4;++scenario) {
        const unsigned mode=scenario%2;
        const bool irregular=scenario>=2;
        assert(modelContext()&&!PrintLine::queue.count()&&!Printer::extrusionOutput.pendingSteps());
        expectPosition(12800,9600,0,160);
        const float carry=Printer::extrusionPlanner.stepRemainder();
        // Rebase logical E only; .125mm is exactly 35 base steps.
        // Start positive because this fixture represents absent E by zero.
        Printer::setEPositionMM(1.0f);
        assert(Printer::extrusionPlanner.stepRemainder()==carry);
        const auto initialRemainder=Printer::extrusionCompensation.remainderUnits();
        const auto ratio=ExtrusionCompensation::prepareRatio(mode?.05f:0.0f);
        assert(initialRemainder>=0&&initialRemainder<units);
        {
            InterruptProtectedBlock lock;
            Printer::extrusionCompensation.publishRatio(ratio);
        }
        const auto before=captureOutput();
        const auto fwd=task0043BaseForward,rev=task0043BaseReverse;
        const auto rises=xyPulseRise[X_AXIS];
        const int delivered=extruder[1].deliveredSteps;
        char path[1024];
        const int n=std::snprintf(path,sizeof(path),"%s/model-%s%u.txt",dir,irregular?"irregular-":"",mode);
        assert(n>0&&unsigned(n)<sizeof(path)&&!task0043ModelTrace);
        task0043ModelTrace=std::fopen(path,"w");assert(task0043ModelTrace);
        const int gateN=std::snprintf(path,sizeof(path),"%s/context-%s%u.txt",dir,irregular?"irregular-":"",mode);
        assert(gateN>0&&unsigned(gateN)<sizeof(path)&&!task0043ContextTrace);
        modelBoundaryEvents=0;
        task0043ContextTrace=std::fopen(path,"w");assert(task0043ContextTrace);
        int x=320,e=8,nominal=0;unsigned xSteps=0;
        const auto queue=[&](int nextX,int de,int feed,bool xy,bool extrusion) {
            GCode cmd;
            cmd.F=float(feed);
            if(xy){xSteps+=unsigned(std::abs(nextX-x))*40U;x=nextX;cmd.X=float(x)*.25f;}
            if(extrusion){e+=de;assert(e>0);cmd.E=float(e)*.125f;nominal+=35*de;}
            assert(Printer::queueGCodeCoordinates(&cmd));
        };
        // One 20mm 1mm/s E line, then alternating 1.25mm segments
        // (nominal 1 and 2mm/s E at 10mm/s XY). Deliberate excursions
        // above the previous two-knot reference's supported upper rate.
        queue(400,8,1200,true,true);
        for(unsigned i=0;i<20;++i)
            queue(x-5,i%2?2:1,irregular?feeds[i]:600,true,true);
        // No adaptive deposition credit for travel or pure E moves.
        queue(320,0,2400,true,false);
        queue(x,-2,120,false,true);queue(x,2,120,false,true);
        queue(400,8,1200,true,true);queue(320,4,2400,true,true);
        drainAll();
        assert(std::fclose(task0043ModelTrace)==0);task0043ModelTrace=nullptr;
        assert(std::fclose(task0043ContextTrace)==0);task0043ContextTrace=nullptr;
        const auto after=captureOutput();checkOutputBalance(before,after);
        // Independent rational trajectory total: no sum of planner slots.
        // ECMP's normalized carry makes signed net extra equal floor
        // ((old remainder + ratio * signed nominal) / Q23 unit).
        assert(nominal==1750&&xSteps==14400);
        const int64_t combined=int64_t(initialRemainder)+int64_t(ratio)*nominal;
        const int64_t extra=combined/units;
        const int64_t expected=nominal+extra;
        assert(after.discarded==before.discarded);
        assert(int64_t(task0043BaseForward-fwd)-int64_t(task0043BaseReverse-rev)==expected);
        // Net alone could conceal matching missing or surplus retract/reprime
        // steps. Independently derive signed demand from the rational
        // commands before, during and after the single retract, not the
        // observed queue/edge count. For negative ECMP use Euclidean floor
        // via a nonnegative numerator (C++ division truncates toward zero).
        constexpr int64_t preRetractNominal=35*(8+10+20);
        constexpr int64_t retractNominal=2*35;
        const int64_t preRetractCarry=(int64_t(initialRemainder)+int64_t(ratio)*preRetractNominal)%units;
        const int64_t extraReverse=(int64_t(ratio)*retractNominal+units-1-preRetractCarry)/units;
        const int64_t expectedReverse=retractNominal+extraReverse;
        assert(int64_t(task0043BaseReverse-rev)==expectedReverse);
        assert(int64_t(task0043BaseForward-fwd)==expected+expectedReverse);
        assert(extruder[1].deliveredSteps-delivered==expected);
        assert(Printer::extrusionCompensation.remainderUnits()==combined%units);
        assert(Printer::extrusionPlanner.stepRemainder()==carry);
        assert(!Printer::extrusionOutput.leadSteps_&&!Printer::extrusionOutput.pendingSteps());
        assert(xyPulseRise[X_AXIS]-rises==xSteps);
        expectPosition(12800,9600,0,160);
        std::printf("Task0043 %s model: ratioQ23=%ld nominal=%d extra=%ld signed=%ld Xsteps=%u reverseBase=%lu PASS\n",
            irregular?"irregular":"mixed",static_cast<long>(ratio),nominal,static_cast<long>(extra),static_cast<long>(expected),xSteps,
            static_cast<unsigned long>(task0043BaseReverse-rev));
        {
            InterruptProtectedBlock lock;
            Printer::extrusionCompensation.publishRatio(0);
        }
    }
}
