// Selected minimum policy, actual offset/controller/ADC/Z owners. Active
// slots and foreground/interrupt interleavings are supplied by this fixture;
// actual planner activation is covered by the separate first-model replay.
#include "minimum-reset-config.inc"
#include "SenseOffsetControl.h"
namespace minimumReset {
constexpr int32_t oneMM=100; // this existing Z fixture uses 100 steps/mm
#include "task0043-first-model-policy.inc"

static PrintLine flat() {
    PrintLine slot;
    slot.dir=153;slot.joinFlags=FLAG_JOIN_EXTRUDING;
    slot.delta[X_AXIS]=5;slot.delta[E_AXIS]=2;slot.stepsRemaining=4;
    return slot;
}
static void nominalTo(int32_t z) {
    while(zMotion.nominalSteps()!=z)
        assert(step(Path::Queued,zMotion.nominalSteps()<z?1:-1));
}

struct Session {
    FirstModelLayer layer;
    ZOffset offset;
    SenseOffsetControl controller{300};
    zadc::Collector observer;
    unsigned notifications=0,services=0;
    PrintLine active;

    Session(int16_t sense=95,int32_t manual=5) {
        reset(30);Printer::meshAvailable=false;task0043Fence=SettleFence{};
        assert(offset.setPersistentOffset({12800,manual},sense,100.0f));
        controller.setThresholdDigits(1500);
        active=flat();
        {InterruptProtectedBlock lock;
         assert(layer.publish(active,30,true,false,true,oneMM));
         assert(layer.activate(active,30)==FirstModelLayer::Change::First);}
        publish();settleCorrection();task0043Fence.observe(0,true);
        assert(zMotion.task0043CorrectionSettled());
    }
    void publish() {
        assert(interruptsEnabled);
        Printer::zOffset.steps=offset.effectiveSteps();
        task0043Fence.arm(offset.effectiveSteps());
        const auto before=task0043Publications;
        recalculateZCompensation();
        assert(task0043Publications==before+1);
        assert(zMotion.correctionTarget()==offset.effectiveSteps());
    }
    void lowerNotification() {
        assert(!interruptsEnabled);
        assert(layer.resetPending());++notifications;
        observer.fence.revokeLocked(); // minimum-owner notification
    }
    FirstModelLayer::Change activate(int32_t z) {
        PrintLine next=flat();
        {InterruptProtectedBlock lock;assert(layer.publish(next,z,true,false,true,oneMM));}
        // This supplied nominal move runs the actual Z step owner. It is not
        // an XY/E planner schedule or a material-deposition measurement.
        nominalTo(z);active=next;
        InterruptProtectedBlock lock;
        const auto change=layer.activate(active,zMotion.nominalSteps());
        if(change==FirstModelLayer::Change::Lower)lowerNotification();
        return change;
    }
    bool geometric() {
        InterruptProtectedBlock lock;
        return layer.eligible(&active,zMotion.nominalSteps(),true,!layer.resetPending());
    }
    void foreground(uint32_t now,bool prepared,int32_t lowerDuringReset=0) {
        assert(interruptsEnabled);
        {InterruptProtectedBlock lock;
         assert(layer.resetPending());
         // Freshness closes before the sticky request is consumed. A later
         // Lower can set pending again; there is no final unconditional clear.
         task0043Fence.observe(now,false);
         assert(layer.takeResetLocked());}
        ++services;
        // Supplied activation after foreground take and before reset finishes.
        // The second obligation must survive this foreground service.
        if(lowerDuringReset)
            assert(activate(lowerDuringReset)==FirstModelLayer::Change::Lower);
        assert(offset.clearSenseOffset(100.0f));
        controller.resetWindow();
        const auto selected=controller.limits();
        assert(selected.thresholdDigits==1500&&selected.maxMicrometers==300);
        if(prepared) {
            // The outstanding request retains its revoked/Prepared fence
            // until disposition; do not replace it with an Idle block.
            observer.armed=false;observer.block.revoke();
        } else observer.discard();
        publish();
        assert(!task0043Fence.fresh(now));
    }
};

static void geometry() {
    Session s;
    assert(s.offset.effectiveSteps()==20&&motorPosition==50);
    assert(s.offset.adjustWithBedButton(5,10000,100.0f));
    assert(s.offset.adjustWithBedButton(-5,10000,100.0f));
    assert(s.offset.manualMicrometers()==10&&s.offset.senseMicrometers()==90);
    assert(s.offset.effectiveSteps()==20);
    assert(s.activate(40)==FirstModelLayer::Change::None&&!s.geometric());
    assert(!s.layer.resetPending()&&s.offset.senseMicrometers()==90&&zMotion.correctionTarget()==20);
    assert(s.activate(30)==FirstModelLayer::Change::None&&s.geometric());
    assert(s.offset.senseMicrometers()==90&&motorPosition==50);
    assert(s.activate(20)==FirstModelLayer::Change::Lower&&!s.geometric());
    assert(s.layer.resetPending()&&s.offset.senseMicrometers()==90&&s.services==0);
    assert(s.activate(19)==FirstModelLayer::Change::Lower&&!s.geometric());
    assert(s.notifications==2&&s.layer.resetPending()&&s.services==0&&s.offset.senseMicrometers()==90);
    const int beforeMotor=motorPosition;
    s.foreground(100,false);
    assert(s.services==1&&!s.layer.resetPending()&&s.offset.senseMicrometers()==0);
    assert(s.offset.manualMicrometers()==10&&s.offset.persistentOffset().referenceFine==12800);
    assert(s.offset.effectiveSteps()==11&&zMotion.correctionTarget()==11);
    assert(motorPosition==beforeMotor&&!zMotion.task0043CorrectionSettled());
    unsigned ticks=0;
    while(!zMotion.task0043CorrectionSettled()){tick();++ticks;assert(ticks<=9);}
    assert(ticks==9&&motorPosition==30&&zMotion.motorOffsetSteps()==11);
    task0043Fence.observe(109,true);
    assert(!task0043Fence.fresh(109)&&task0043Fence.fresh(110)&&s.geometric());
    assert(s.activate(35)==FirstModelLayer::Change::None&&!s.geometric());
    assert(s.offset.senseMicrometers()==0&&!s.layer.resetPending());
    std::puts("Task0043 minimum reset: higher/equal retain S; two lower activations coalesce; manual/reference/5um transfer retained; nine actual reset pulses PASS");
}

static void pendingLifetime() {
    Session s;
    assert(s.activate(20)==FirstModelLayer::Change::Lower);
    {
        InterruptProtectedBlock lock;
        s.layer.loseReference();
        assert(s.layer.resetPending()&&!s.layer.unusedOpening()
               &&"reference loss discarded a pending lower reset");
        s.layer.beginSelection();
        assert(s.layer.resetPending()&&s.layer.unusedOpening()
               &&"selection boundary discarded a pending lower reset");
    }
    s.foreground(100,false);
    assert(s.services==1&&!s.layer.resetPending()&&s.offset.senseMicrometers()==0);
    assert(s.activate(20)==FirstModelLayer::Change::First);
    assert(s.activate(19)==FirstModelLayer::Change::Lower);
    s.foreground(200,false,18);
    assert(s.services==2&&s.notifications==3&&s.layer.resetPending()&&!s.geometric()
           &&"foreground reset completion lost a later lower activation");
    {
        InterruptProtectedBlock lock;
        assert(s.layer.minimumHeight()==18);
    }
    s.foreground(201,false);
    assert(s.services==3&&!s.layer.resetPending()&&s.offset.senseMicrometers()==0);
    assert(s.offset.manualMicrometers()==5&&s.offset.persistentOffset().referenceFine==12800);
    {
        InterruptProtectedBlock lock;
        assert(!s.layer.takeResetLocked());
    }
}

static void resetWindowProbe(Session& s) {
    const auto limits=s.controller.limits();
    // Both the partial window and a prior larger average must disappear.
    // Otherwise an early decision or the stale falling-trend response wins.
    for(unsigned i=0;i<10;++i) {
        const auto decision=s.controller.observe(3000,s.offset.senseMicrometers(),limits);
        assert(decision.completed==(i==9)&&decision.increment==(i==9?13:0));
    }
}

static void adcCase(bool late) {
    Session s(100,0);
    const uint32_t origin=UINT32_MAX-700;
    // Re-arm at a known chronology origin, keeping the actual settled target.
    task0043Fence=SettleFence{};s.publish();settleCorrection();task0043Fence.observe(origin-1,true);
    const auto limits=s.controller.limits();
    for(unsigned i=0;i<14;++i) {
        const auto decision=s.controller.observe(5000,100,limits);
        assert(decision.completed==(i==9)&&decision.increment==(i==9?17:0));
    }
    adc.continuous=true;adc.disconnected=false;adc.stuckBusy=false;adc.checkedReady=false;
    adc.conversionMs=125;adc.triggers.clear();oracleStarts=oraclePublications=oracleRetries=0;
    StrainGauge gauge;adc.readyAt=origin+39;gauge.begin(origin);
    bool resetDone=false;
    unsigned decisions=0,commits=0,vetoes=0,oldConversionDrops=0;
    uint32_t resetAt=0,settledAt=origin-1;
    for(uint32_t t=0;t<2200;++t) {
        const uint32_t now=origin+t;
        if(!late&&!resetDone&&s.observer.accepted==2) {
            assert(t==303&&s.observer.armed&&s.observer.block.weight==258);
            assert(s.activate(20)==FirstModelLayer::Change::Lower);
            assert(s.layer.resetPending()&&s.offset.senseMicrometers()==100);
            s.foreground(now,false);resetAt=now;resetDone=true;
            assert(!s.observer.armed&&!s.observer.block.weight&&!s.observer.block.seen);
            resetWindowProbe(s);
        }
        tick();
        if(resetDone&&task0043Fence.state==SettleFence::State::Apply&&zMotion.task0043CorrectionSettled())
            settledAt=now;
        task0043Fence.observe(now,true);
        const bool eligible=s.geometric()&&task0043Fence.fresh(now);
        if(!eligible&&(s.observer.armed||s.observer.block.weight))s.observer.discard();
        const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
        const unsigned confirmationsBeforeService = oracleConfirmations;
        const auto event=gauge.service(now);
        using Event=StrainGauge::ServiceEvent;
        assert(event==((oracleStarts!=a?Event::Started:0)|(oraclePublications!=p?Event::Published:0)|(oracleRetries!=r?Event::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0)));
        assert(!(event&Event::Failed));
        if(event&Event::Started)adc.nextResult=3000;
        if(event&Event::Published) {
            assert(t==173+129*(oraclePublications-1));
            StrainGauge::Sample sample{};
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            if(resetDone&&sample.startedAtMs-resetAt>=0x80000000UL) {
                assert(!s.observer.armed);++oldConversionDrops;
            }
            if(s.observer.armed&&resetDone)
                assert(sample.startedAtMs-settledAt>0&&sample.startedAtMs-settledAt<0x80000000UL);
        }
        const int request=s.observer.observe(gauge,now,event,true,eligible,false);
        if(request<0)continue;
        assert(request==4&&eligible&&s.observer.block.weight==0);
        ++decisions;
        const auto prepared=s.offset.prepareSenseIncrement(uint8_t(request),300,100.0f);
        if(late) {
            assert(decisions==1&&t==560&&s.offset.senseMicrometers()==100);
            assert(s.activate(20)==FirstModelLayer::Change::Lower);
            assert(s.layer.resetPending()&&s.offset.senseMicrometers()==100);
            // Supplied foreground interleaving after actual preparation. This
            // is not a captured uninterrupted planner/ADC/interrupt schedule.
            s.foreground(now,true);resetWindowProbe(s);
            settleCorrection();task0043Fence.observe(now+1,true);
            assert(s.geometric()&&task0043Fence.fresh(now+2));
            assert(s.offset.senseMicrometers()==0&&s.offset.effectiveSteps()==10);
            assert(zMotion.correctionTarget()==10&&motorPosition==30);
            // Isolate the sticky notification gate: all current endpoint
            // guards are true, so the mutant has no unrelated rejection path.
            {InterruptProtectedBlock lock;
             if(s.observer.retire(false)){s.offset.applySenseIncrement(prepared);++commits;}
             else ++vetoes;}
            assert(s.offset.senseMicrometers()==0&&"old prepared increment restored SenseOffset after minimum reset");
            assert(s.offset.effectiveSteps()==10&&zMotion.correctionTarget()==10&&motorPosition==30);
            assert(commits==0&&vetoes==1&&s.services==1&&s.notifications==1);
            break;
        }
        assert(resetDone&&((decisions==1&&t==947)||(decisions==2&&t==1592)));
        {InterruptProtectedBlock lock;
         assert(s.observer.retire(false));s.offset.applySenseIncrement(prepared);++commits;}
        assert(s.offset.senseMicrometers()==int(4*commits));
        task0043Fence.observe(now,false);s.publish();
        if(decisions==2){settleCorrection();break;}
    }
    assert(!oracleRetries);
    if(late) {
        assert(oraclePublications==4&&s.observer.accepted==4);
        std::puts("Task0043 minimum reset: actual prepared increment vetoed after lower owner and foreground reset; restored current eligibility cannot reauthorize old request PASS");
    } else {
        assert(decisions==2&&commits==2&&vetoes==0&&oldConversionDrops==1);
        assert(s.offset.senseMicrometers()==8&&s.offset.manualMicrometers()==0);
        assert(s.offset.persistentOffset().referenceFine==12800&&s.offset.effectiveSteps()==11);
        assert(motorPosition==31&&zMotion.task0043CorrectionSettled());
        assert(s.observer.accepted==10&&s.observer.skipped==2&&oraclePublications==12);
        std::puts("Task0043 minimum reset: old ADC aperture and partial block discarded; controller window reset; target/applied settlement before two fresh actual-ADC decisions PASS");
    }
    TwiTransfer::finishActive();
}
}
static void task0043MinimumReset() {
    minimumReset::geometry();
    minimumReset::pendingLifetime();
    minimumReset::adcCase(false);
    minimumReset::adcCase(true);
}
