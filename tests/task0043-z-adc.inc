// Actual gauge + Z owners, one conservative observation block. Geometry,
// service chronology and force are fixture inputs, not measured plant time.
#include <vector>
static unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
#include "z-adc-device.inc"
namespace zadc {
using Lock=InterruptProtectedBlock;
#include "task0043-observation-fence.inc"
#include "fresh-block.inc"
using Event=StrainGauge::ServiceEvent;
#include "task0043-multisample-collector.inc"

static void run(unsigned scenario) {
    reset(50);Printer::layers.resetTracking(100);task0043Fence=SettleFence{};
    assert(lineageMesh.begin({1,2,2,{128000,0}}));
    const uint16_t words[]={0,100,0,100,0,0,100,100};
    for(uint16_t i=0;i<8;++i)assert(lineageMesh.word(i,words[i]));
    assert(lineageMesh.finish());lineageMesh.publishVerifiedGeometry(1);
    useLineageMesh=true;Printer::xyMotion.x=0;Printer::xyMotion.y=5000;
    ZOffset offset;
    assert(offset.setPersistentOffset({128000,0},4,100.0f));
    assert(offset.effectiveSteps()==100);
    Printer::zOffset.steps=offset.effectiveSteps();recalculateZCompensation();settleCorrection();
    assert(motorPosition==150&&zMotion.task0043CorrectionSettled());
    // Initial logical commit, no new target yet. Even equality is stale.
    offset.applySenseIncrement(offset.prepareSenseIncrement(4,300,100.0f));
    assert(offset.senseMicrometers()==8&&offset.effectiveSteps()==101);
    Printer::zOffset.steps=offset.effectiveSteps();task0043Fence.arm(offset.effectiveSteps());
    assert(zMotion.task0043CorrectionSettled());
    if(scenario==4){maxContact=150;zMotion.configureTravel(100.0f,1.5f);}

    adc.continuous=true;adc.disconnected=false;adc.stuckBusy=false;adc.checkedReady=false;
    adc.conversionMs=125;adc.triggers.clear();oracleStarts=oraclePublications=oracleRetries=0;
    StrainGauge gauge;const uint32_t origin=UINT32_MAX-200;adc.readyAt=origin+39;gauge.begin(origin);
    Collector observer;TrackingSlope slope;slope.x=upperSlope(100,10000);slope.relief=100;
    constexpr unsigned tolerance=5; // fixture-only geometric steps
    uint32_t snapshot=0,holdUntil=190;int32_t snapshotX=0;uint64_t debt=0;
    unsigned decisions=0,commits=0,requests=0,rejected=0,staleDiscards=0,contextDiscards=0,publishes=0;
    bool havePublication=false,injected=false;
    const unsigned firstDecision=scenario==1?11:scenario==2?9:6;
    for(uint32_t t=0;t<5000;++t) {
        const uint32_t now=origin+t;
        if(t>=190&&scenario!=4)Printer::xyMotion.x=int32_t(t-190);
        // Force one missed publication interval after two accepted conversions.
        if(!injected&&observer.accepted==2&&(scenario==1||scenario==2)) {
            injected=true;
            if(scenario==1)holdUntil=t+350;
            else {
                // Actual manual edit/restore, supplied immediate owner notification.
                assert(offset.setManualMicrometers(5,100.0f));
                assert(offset.setManualMicrometers(0,100.0f));
                observer.discard();++contextDiscards;
                task0043Fence.observe(now,false);task0043Fence.arm(offset.effectiveSteps());
                holdUntil=t+16;havePublication=false;
            }
        }
        if(t>=holdUntil&&(!havePublication||t-snapshot>=16)) {
            snapshot=t;snapshotX=Printer::xyMotion.x;
            const auto prior=task0043Publications;
            recalculateZCompensation();assert(task0043Publications==prior+1);
            debt=abs64(int64_t(zMotion.correctionTarget())-(motorPosition-50));
            havePublication=true;++publishes;
        }
        tick();task0043Fence.observe(now,true);
        bool admitted=false;
        if(havePublication) {
            const uint32_t age=t-snapshot;
            assert(abs64(int64_t(Printer::xyMotion.x)-snapshotX)<=age);
            const auto error=abs64(int64_t(offset.effectiveSteps())+lineageMesh.shapeCorrectionAt(Printer::xyMotion.x,5000)-(motorPosition-50));
            const auto bound=debt+driftBound(slope,scenario==4?0:age,0);
            // Fixed Z/offset between publications; the intentional logical
            // change before the next publication is excluded by lineage.
            if(task0043Fence.state==SettleFence::State::Fresh)assert(error<=bound);
            admitted=task0043Fence.fresh(now)&&bound<=tolerance;
        }
        if(!admitted&&(observer.armed||observer.block.weight)) {
            observer.discard();++staleDiscards;
        }
        const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
        const unsigned confirmationsBeforeService = oracleConfirmations;
        const auto event=gauge.service(now);
        assert(event==((oracleStarts!=a?Event::Started:0)|(oraclePublications!=p?Event::Published:0)|(oracleRetries!=r?Event::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0)));
        if(event&Event::Started)adc.nextResult=scenario==5?1000:2000;
        if((event&Event::Published)&&observer.armed) {
            assert(admitted&&task0043Fence.fresh(observer.started));
            StrainGauge::Sample sample{};assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            assert(sample.startedAtMs==observer.started&&sample.readAtMs==now&&now-observer.started==129);
        }
        const int request=observer.observe(gauge,now,event,true,admitted);
        if(event&Event::Published) {
            // Independent schedule of the 125ms device fixture: 44ms
            // first trigger, then 129ms complete conversion intervals.
            assert(t==173+129*(oraclePublications-1));
            assert((request>=0)==(scenario!=4&&oraclePublications==firstDecision+5*decisions));
        }
        if(request<0)continue;
        assert(admitted&&event&Event::Published&&observer.block.weight==0);
        assert(request==(scenario==5?0:4));++decisions;
        const auto prepared=offset.prepareSenseIncrement(uint8_t(request),300,100.0f);
        const auto before=offset.senseMicrometers();
        const bool revoke=scenario==3&&decisions==1;
        {
            InterruptProtectedBlock lock;
            if(observer.retire(revoke)) {
                ++commits;
                if(request) {
                    offset.applySenseIncrement(prepared);++requests;
                    Printer::zOffset.steps=offset.effectiveSteps();task0043Fence.arm(offset.effectiveSteps());
                    havePublication=false;holdUntil=t+16;
                }
            } else ++rejected;
        }
        assert(offset.senseMicrometers()==before+(!revoke?request:0));
        if(decisions==2)break;
    }
    assert(!oracleRetries);
    if(scenario==4) {
        assert(!decisions&&!commits&&!observer.accepted&&motorPosition==150);
        assert(task0043Fence.state==SettleFence::State::Apply);
    } else {
        assert(decisions==2&&commits==2-unsigned(scenario==3));
        assert(requests==(scenario==5?0:commits));
        assert(rejected==unsigned(scenario==3));
        assert(staleDiscards==unsigned(scenario==1));
        assert(contextDiscards==unsigned(scenario==2));
        assert(observer.accepted==8+3*unsigned(scenario==1)+2*unsigned(scenario==2));
        assert(oraclePublications==firstDecision+5);
        assert(offset.senseMicrometers()==int(8+4*requests));
    }
    assert(publishes>10&&observer.skipped>=2);
    assert(observer.accepted+observer.skipped==oraclePublications);
    std::printf("Task0043 Z/ADC: case=%u publications=%u accepted=%u skipped=%u decisions=%u commits=%u requests=%u stale=%u context=%u rejected=%u PASS\n",
        scenario,oraclePublications,observer.accepted,observer.skipped,decisions,commits,requests,staleDiscards,contextDiscards,rejected);
    // Device model may retain a submitted transfer owned by this gauge.
    // The fixture uses a fresh process for each real ADC test normally;
    // finish the outstanding modeled transfer before destroying the gauge.
    TwiTransfer::finishActive();
    useLineageMesh=false;Printer::xyMotion.x=Printer::xyMotion.y=0;
}
#include "task0043-z-rearm.inc"
} // namespace zadc
static void task0043ZAdc() {
    for(unsigned scenario=0;scenario<6;++scenario)zadc::run(scenario);
    for(unsigned scenario=0;scenario<4;++scenario)
        for(bool wrap:{false,true})zadc::scalarRearm(scenario,wrap);
}
