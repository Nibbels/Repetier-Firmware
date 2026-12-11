// Actual captured E/first-layer rows, actual driver confirmation and actual
// fixed-Off-profile Z publication/steps. The correction tick schedule and
// force are supplied. This is not captured Z geometry, a thermal/plant model,
// real TWI register timing or a linked interrupt-cost proof.
#include <fstream>
#include <cstring>

// Only the candidate notification changes the existing sticky block flag.
// Invocation and disabled target are observed independently by this hook.
static bool* task0043CapturedCmpWindow=nullptr;
static unsigned task0043CapturedCmpCalls=0;
static void task0043CapturedCmpDisabled(){
    assert(!interruptsEnabled);
    assert(!Printer::zMotion.compensationEnabled()&&Printer::zMotion.correctionTarget()==0);
    if(task0043CapturedCmpWindow){
        ++task0043CapturedCmpCalls;
        *task0043CapturedCmpWindow=true; // CMP-owner notification
    }
}

static bool* task0043CapturedConfirmation=nullptr;
static void task0043CaptureTriggerConfirmed(){
    if(task0043CapturedConfirmation){
        assert(interruptsEnabled&&!*task0043CapturedConfirmation);
        *task0043CapturedConfirmation=true;
    }
}

namespace zadc {
#include "captured-demand-bound.inc"
struct CapturedRow {
    uint64_t start=0;
    uint32_t duration=0;
    unsigned eligible=0,actual=0,mask=0,endEligible=0;
    unsigned marked=0,base=0,reverseBase=0,forward=0,reverse=0;
    int32_t beforeQ=0,afterQ=0;
};
static int capturedZ(const char* path,unsigned phase,unsigned scenario){
    assert(phase<125&&scenario<5);
    std::ifstream input(path);assert(input);
    reset(50);Printer::meshAvailable=false;task0043Fence=SettleFence{};
    assert(!task0043CapturedCmpWindow);task0043CapturedCmpCalls=0;
    ZOffset offset;assert(offset.setPersistentOffset({0,5},8,100.0f));
    Printer::zOffset.steps=offset.effectiveSteps();
    task0043Fence.arm(offset.effectiveSteps());recalculateZCompensation();settleCorrection();
    assert(motorPosition==51&&pulseCount==1&&zMotion.task0043CorrectionSettled());
    const uint32_t origin=UINT32_MAX-400;
    task0043Fence.observe(origin-1,true);
    bool targetPublished=true,applied=true;
    uint32_t publishedAt=origin-1,appliedAt=origin-1,publishDue=0;
    adc.continuous=true;adc.disconnected=false;adc.stuckBusy=false;adc.checkedReady=false;
    adc.conversionMs=125;adc.triggers.clear();oracleStarts=oraclePublications=oracleRetries=0;
    StrainGauge gauge;bool begun=false,open=false,armed=false,apertureDirty=true,windowDirty=true;
    FreshBlock policy;DemandLowerBound apertureDemand,blockDemand;
    uint64_t originTicks=0,priorEnd=0;
    unsigned previousEligible=0,rows=0,breaks=0,startBreaks=0;
    int32_t currentQ=0,startQ=0,blockQ=0;
    uint64_t totalBase=0,totalReverseBase=0,totalForward=0,totalReverse=0;
    uint64_t startBase=0,startReverseBase=0,startForward=0,startReverse=0;
    uint64_t innerMarks=0;
    uint64_t blockBase=0,blockForward=0,blockReverse=0;
    uint32_t started=0,lastRead=0;
    uint16_t lastSequence=0;
    bool seen=false,startValid=false,confirmationValid=false;
    unsigned published=0,admitted=0,confirmed=0,decisions=0,exact=0,bit=0,byte=0,writes=0,vetoes=0;
    unsigned settledSkips=0,unconfirmedMarks=0,rounded=0,capRequests=0,targetPublications=0;
    uint32_t writeAt[2]{},settledAtWrite[2]{};
    const auto resetBlock=[&](){policy.revoke();blockDemand.clear();seen=false;};
    const auto invalidate=[&](){apertureDirty=windowDirty=true;armed=false;apertureDemand.clear();resetBlock();};
    const auto targetWrite=[&](uint32_t elapsed){
        Printer::zOffset.steps=offset.effectiveSteps();
        task0043Fence.arm(offset.effectiveSteps());
        assert(!task0043Fence.fresh(origin+elapsed));
        targetPublished=applied=false;publishDue=elapsed+(scenario==1?350:16);
    };
    char marker;CapturedRow row;
    while(input>>marker){
        assert(marker=='D'&&bool(input>>row.start>>row.duration>>row.eligible>>row.actual>>row.mask>>row.endEligible
            >>row.marked>>row.base>>row.reverseBase>>row.forward>>row.reverse>>row.beforeQ>>row.afterQ));
        assert(row.duration&&row.eligible<=1&&row.actual<=1&&row.mask<=15&&row.endEligible<=1&&row.marked<=1);
        assert(row.start<=UINT64_MAX-row.duration);
        if(!rows){originTicks=row.start;currentQ=row.beforeQ;}
        else assert(row.start==priorEnd&&row.eligible==previousEligible&&row.beforeQ==currentQ);
        priorEnd=row.start+row.duration;previousEligible=row.endEligible;
        const uint64_t elapsed64=(priorEnd-originTicks)/16000;
        assert(elapsed64<0x80000000ULL);
        const uint32_t elapsed=uint32_t(elapsed64),now=origin+elapsed;
        // Consume this whole captured interval under its START-boundary
        // admission. End-boundary confirmation or Z settlement cannot
        // retroactively credit effects from the just-completed interval.
        if(row.actual)assert(!row.reverseBase&&row.marked==unsigned(row.base!=0));
        // Independent source-mark sum after successful confirmed return;
        // it does not read the candidate armed flag or bounded counter.
        if(open&&confirmationValid&&breaks==startBreaks)innerMarks+=row.marked;
        if(open&&armed)apertureDemand.note(row.marked!=0);
        else unconfirmedMarks+=row.marked;
        totalBase+=row.base;totalReverseBase+=row.reverseBase;
        totalForward+=row.forward;totalReverse+=row.reverse;currentQ=row.afterQ;
        breaks+=!row.actual;
        if(row.mask&7){++breaks;invalidate();}
        // One real correction-step opportunity per captured boundary.
        // No fabricated intermediate ADC visits during long rows.
        if(!targetPublished&&elapsed>=publishDue){
            const auto prior=task0043Publications;recalculateZCompensation();
            assert(task0043Publications==prior+1&&zMotion.correctionTarget()==offset.effectiveSteps());
            ++targetPublications;targetPublished=true;publishedAt=now;
        }
        tick();
        if(targetPublished&&!applied&&motorPosition==50+offset.effectiveSteps()){
            assert(zMotion.motorOffsetSteps()==offset.effectiveSteps());
            applied=true;appliedAt=now;
        }
        task0043Fence.observe(now,true);
        const bool settled=targetPublished&&applied&&uint32_t(now-appliedAt)>0&&uint32_t(now-appliedAt)<0x80000000UL;
        assert(task0043Fence.fresh(now)==settled);
        const bool endpoint=row.endEligible&&task0043Fence.fresh(now);
        if(!task0043Fence.fresh(now))invalidate();
        if(!begun){
            if(elapsed<phase){++rows;continue;}
            adc.readyAt=now;gauge.begin(now);begun=true;
        }
        const int32_t callQ=currentQ;
        const auto callBase=totalBase,callReverseBase=totalReverseBase,callForward=totalForward,callReverse=totalReverse;
        const auto oldStarts=oracleStarts,oldPublications=oraclePublications,oldRetries=oracleRetries;
        bool confirmation=false;task0043CapturedConfirmation=&confirmation;
        const unsigned confirmationsBeforeService = oracleConfirmations;
        const auto event=gauge.service(now);task0043CapturedConfirmation=nullptr;
        assert(event==((oracleStarts!=oldStarts?Event::Started:0)|(oraclePublications!=oldPublications?Event::Published:0)
            |(oracleRetries!=oldRetries?Event::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0)));
        assert(!(event&Event::Failed));
        StrainGauge::Sample sample{};
        bool accepted=false,truth=false;
        DemandLowerBound completedDemand;
        int32_t completedQ=0;
        uint64_t completedBase=0,completedForward=0,completedReverse=0;
        if(event&Event::Published){
            assert(open);++published;
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            assert(sample.startedAtMs==started&&sample.readAtMs==now);
            truth=startValid&&endpoint&&breaks==startBreaks;
            accepted=armed&&!apertureDirty&&endpoint&&task0043Fence.fresh(sample.startedAtMs);
            assert(accepted==(truth&&confirmationValid));
            if(accepted){
                assert(gauge.correctedDigits(sample)==3000);
                assert(targetPublished&&applied&&uint32_t(started-appliedAt)>0&&uint32_t(started-appliedAt)<0x80000000UL);
                assert(uint32_t(started-publishedAt)>0&&uint32_t(started-publishedAt)<0x80000000UL);
                assert(totalReverseBase==startReverseBase);
                assert(int64_t(totalForward-startForward)-int64_t(totalReverse-startReverse)==
                    int64_t(totalBase-startBase)-(int64_t(currentQ)-startQ));
                assert(apertureDemand.count()<=totalBase-startBase);
                assert(apertureDemand.count()==std::min(uint64_t(255),innerMarks));
                completedDemand=apertureDemand;completedQ=startQ;
                completedBase=startBase;completedForward=startForward;completedReverse=startReverse;
                ++admitted;
            }else{windowDirty=true;resetBlock();settledSkips+=!settled||!task0043Fence.fresh(started);}
            open=armed=false;apertureDemand.clear();
        }
        if(event&Event::Started){
            assert(!open);open=true;armed=false;apertureDirty=!endpoint;confirmationValid=false;
            apertureDemand.clear();innerMarks=0;started=now;startValid=row.endEligible&&settled;startBreaks=breaks;
            startQ=callQ;startBase=callBase;startReverseBase=callReverseBase;startForward=callForward;startReverse=callReverse;
            adc.nextResult=3000;
        }
        if(confirmation){
            assert(open&&!(event&(Event::Started|Event::Published|Event::Failed)));++confirmed;
            // Real successful Trigger-completion branch, then clean return.
            // This maintained device model acknowledges immediately; the
            // separate real-TWI replay proves delayed ACK/STOP ordering.
            if(!apertureDirty&&endpoint&&task0043Fence.fresh(started))armed=true;
            confirmationValid=startValid&&endpoint&&breaks==startBreaks;
            assert(armed==confirmationValid);
        }
        ++rows;
        if(!accepted)continue;
        if(windowDirty||(seen&&(uint16_t(sample.sequence-lastSequence)!=1||sample.startedAtMs!=lastRead)))resetBlock();
        windowDirty=false;
        const uint32_t dt=sample.readAtMs-sample.startedAtMs;
        if(!dt||dt>200){resetBlock();continue;}
        if(!policy.weight){
            blockQ=completedQ;blockBase=completedBase;blockForward=completedForward;blockReverse=completedReverse;
        }
        blockDemand.merge(completedDemand);seen=true;lastSequence=sample.sequence;lastRead=sample.readAtMs;
        const auto priorDecisions=policy.decisions;
        const int request=policy.visit({sample.sequence,sample.startedAtMs,sample.readAtMs,gauge.correctedDigits(sample),0,true,false},false);
        if(policy.decisions==priorDecisions){assert(!request);continue;}
        ++decisions;assert(request==4);
        const auto b=totalBase-blockBase;
        const int64_t net=int64_t(totalForward-blockForward)-int64_t(totalReverse-blockReverse);
        const int64_t debt=int64_t(currentQ)-blockQ;
        assert(net==int64_t(b)-debt&&blockDemand.count()<=b);
        const bool oracle=b&&net>0;
        const bool small=blockDemand.positiveNet(debt,true),large=blockDemand.positiveNet(debt,false);
        assert(!small||large);assert(!large||oracle);exact+=oracle;bit+=small;byte+=large;
        blockDemand.clear();
        if(!large)continue;
        if(offset.senseMicrometers()>=15){++capRequests;continue;}
        const auto increment=offset.prepareSenseIncrement(uint8_t(request),15,100.0f);
        const auto oldSteps=offset.effectiveSteps();
        const unsigned preparedBreaks=breaks;
        const bool cmpInterruption=scenario==3&&!writes&&!vetoes;
        const auto oldSense=offset.senseMicrometers();
        if(cmpInterruption){
            // Actual CMP owner between preparation and commit. There is no
            // correction pulse before the same target/current endpoint is
            // restored. Only the sticky owner notification can veto the old
            // request; the break counter is an independent replay oracle.
            const int oldMotor=motorPosition,oldPulses=pulseCount;
            const auto priorPublications=task0043Publications;
            assert(!windowDirty&&endpoint&&task0043Fence.fresh(sample.startedAtMs));
            task0043CapturedCmpWindow=&windowDirty;
            Printer::disableCMPnow();
            task0043CapturedCmpWindow=nullptr;
            ++breaks;
            assert(task0043CapturedCmpCalls==1);
            assert(!zMotion.compensationEnabled()&&zMotion.correctionTarget()==0);
            assert(offset.senseMicrometers()==oldSense&&offset.manualMicrometers()==5);
            Printer::enableCMPnow();recalculateZCompensation();++targetPublications;
            assert(zMotion.compensationEnabled()&&zMotion.correctionTarget()==oldSteps);
            assert(task0043Publications==priorPublications+1);
            assert(motorPosition==oldMotor&&pulseCount==oldPulses&&zMotion.task0043CorrectionSettled());
            assert(endpoint&&targetPublished&&applied&&task0043Fence.fresh(sample.startedAtMs));
        }
        if(scenario==4&&!writes&&!vetoes){
            // Retain the prior actual-manual-writer counterexample.
            // Same restored endpoint is not authorization for the request.
            assert(offset.setManualMicrometers(6,100.0f));
            ++breaks;invalidate();task0043Fence.observe(now,false);
            assert(offset.setManualMicrometers(5,100.0f));
            targetWrite(elapsed);
        }
        {
            InterruptProtectedBlock lock;
            if(!windowDirty&&endpoint&&task0043Fence.fresh(sample.startedAtMs)){
                assert((cmpInterruption||preparedBreaks==breaks)&&targetPublished&&applied);
                assert(writes<2);writeAt[writes]=elapsed;settledAtWrite[writes]=appliedAt-origin;
                offset.applySenseIncrement(increment);++writes;
                rounded+=offset.effectiveSteps()==oldSteps;targetWrite(elapsed);
            }else{assert(preparedBreaks!=breaks);++vetoes;}
        }
        if(cmpInterruption){
            assert(offset.senseMicrometers()==oldSense&&"prepared increment survived actual CMP-owner invalidation");
            assert(vetoes==1&&!writes&&offset.effectiveSteps()==oldSteps);
        }
        // Every actual logical write (including equal rounded steps) or
        // late owner veto retires the next already-submitted conversion.
        ++breaks;invalidate();
        if(scenario==2&&writes==1){
            maxContact=51;zMotion.configureTravel(100.0f,.51f);
        }
        assert(offset.manualMicrometers()==5&&offset.senseMicrometers()<=15);
    }
    assert(input.eof()&&rows&&published&&published==oraclePublications&&!oracleRetries);
    assert(decisions==policy.decisions&&admitted<=published&&bit<=byte&&byte<=exact);
    assert(offset.manualMicrometers()==5&&writes<=2&&rounded==unsigned(writes==2));
    assert(offset.senseMicrometers()==(writes==2?15:writes==1?12:8));
    if(writes==2)assert(writeAt[1]>writeAt[0]&&settledAtWrite[1]>writeAt[0]);
    if(scenario==2){
        assert(writes==1&&targetPublished&&!applied&&motorPosition==51&&pulseCount==1);
        assert(!zMotion.correctionCanMove()&&!StepExecutor::needCmpWait()&&settledSkips>10);
    }else{
        assert(targetPublished&&applied&&motorPosition==50+offset.effectiveSteps());
        assert(pulseCount==(writes?2:1));
    }
    assert(task0043CapturedCmpCalls==unsigned(scenario==3));
    if(scenario==3||scenario==4)assert(vetoes==1&&writes==2);
    else assert(!vetoes);
    assert(interruptsEnabled);
    std::printf("Task0043 captured Z: phase=%u scenario=%u rows=%u published=%u confirmed=%u admitted=%u decisions=%u exact=%u bit=%u byte=%u writes=%u rounded=%u veto=%u settleSkips=%u unarmedMarks=%u targets=%u capped=%u firstMs=%lu secondMs=%lu PASS\n",
        phase,scenario,rows,published,confirmed,admitted,decisions,exact,bit,byte,writes,rounded,vetoes,settledSkips,
        unconfirmedMarks,targetPublications,capRequests,(unsigned long)writeAt[0],(unsigned long)writeAt[1]);
    TwiTransfer::finishActive();
    return 0;
}
} // namespace zadc
static int task0043CapturedMain(int argc,char** argv){
    assert(argc==5&&!std::strcmp(argv[1],"--captured-z"));
    return zadc::capturedZ(argv[2],unsigned(std::atoi(argv[3])),unsigned(std::atoi(argv[4])));
}
