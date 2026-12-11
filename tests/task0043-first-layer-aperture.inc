// Actual gauge-service chronology with supplied or captured tagged-path events.
// Compare aperture admission; optional weighted-window experiment uses
// supplied force, not measured material or delivery.
namespace LayerAperture {
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "layer-aperture-flags.inc"
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
class MoveQueue;
struct PrintLine {
    uint8_t joinFlags=0,flags=0,dir=153,primaryAxis=X_AXIS;
    int32_t delta[4]{200,0,0,35},stepsRemaining=199;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
    bool isWarmUp()const{return flags&FLAG_WARMUP;}
#include "layer-aperture-axis.inc"
};
#include "task0043-first-layer-policy.inc"
#include "task0043-observation-fence.inc"
#include "tagged-window-block.inc"
#include "task0043-tagged-window.inc"
#include "task0043-tagged-demand.inc"

struct Totals {
    unsigned publications=0, combined=0, faults=0, truth=0, endpoints=0,
        selective=0, allJoins=0, endpointFalse=0, legalJoins=0, hidden=0, unacked=0;
};

// One consumer for both timelines. Input interval truth is independent of
// the event mask; a good endpoint cannot heal an earlier invalid interval.
// Close a Published aperture before opening a simultaneous Started one.
class ApertureReplay {
    StrainGauge gauge;
    Fence selective,allJoins;
    const unsigned phase_;
    const bool requireCompleteYield_;
    TaggedWindow* const window_;
    TaggedDemandComparison* const demand_;
    bool begun=false,open=false,startEligible=false,startAcknowledged=false;
    uint32_t started=0;
    unsigned bad=0,startBad=0;
public:
    Totals out;
    ApertureReplay(unsigned phase,bool requireCompleteYield,TaggedWindow* window=nullptr,TaggedDemandComparison* demand=nullptr)
        :phase_(phase),requireCompleteYield_(requireCompleteYield),window_(window),demand_(demand){
        assert(phase<125&&interruptsEnabled&&!oracleStarts&&!oraclePublications&&!oracleRetries);
    }
    void visit(uint32_t elapsedMs,bool endpoint,bool badInterval,uint8_t mask,bool disconnected){
        assert(mask<=15);
        const uint32_t now=UINT32_MAX-400+elapsedMs;
        bad+=badInterval;
        if(window_)window_->boundary(mask,badInterval);
        {
            InterruptProtectedBlock lock;
            if(mask&7)selective.revokeLocked();
            if(mask&15)allJoins.revokeLocked();
        }
        if(!begun){
            if(elapsedMs<phase_)return;
            adc.readyAt=now;gauge.begin(now);begun=true;
        }
        adc.disconnected=disconnected;
        const auto os=oracleStarts,op=oraclePublications,of=oracleRetries;
        const auto triggerCount=adc.triggers.size();
        const unsigned confirmationsBeforeService = oracleConfirmations;
        const uint8_t event=gauge.service(now);
        const unsigned expected=(oracleStarts!=os?StrainGauge::Started:0)
            |(oraclePublications!=op?StrainGauge::Published:0)
            |(oracleRetries!=of?StrainGauge::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0);
        assert(event==expected);
        StrainGauge::Sample sample{};
        bool admitted=false,truth=false;
        {
        InterruptProtectedBlock lock;
        if(event&StrainGauge::Failed){
            ++out.faults;selective.discardLocked();allJoins.discardLocked();open=false;
        }
        if(event&StrainGauge::Published){
            assert(open&&startAcknowledged);
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            assert(sample.startedAtMs==started&&sample.readAtMs==now&&now-started>=125);
            const bool endpoints=startEligible&&endpoint;
            truth=endpoints&&bad==startBad;
            const bool preparedSelective=selective.prepareLocked();
            const bool preparedAll=allJoins.prepareLocked();
            if(!endpoint){selective.revokeLocked();allJoins.revokeLocked();}
            admitted=selective.takeLocked();
            const bool every=allJoins.takeLocked();
            assert(!admitted||preparedSelective);
            assert(!every||preparedAll);
            assert(!admitted||truth);
            assert(!every||admitted);
            if(requireCompleteYield_)assert(admitted==truth);
            assert(!selective.takeLocked()&&!allJoins.takeLocked());
            ++out.publications;out.truth+=truth;out.endpoints+=endpoints;
            out.selective+=admitted;out.allJoins+=every;
            out.endpointFalse+=endpoints&&!truth;
            out.combined+=bool(event&StrainGauge::Started);
            open=false;
        }
        if(event&StrainGauge::Started){
            // Started is a submitted request, not a physical ADC ACK.
            assert(!open&&adc.triggers.size()==triggerCount+unsigned(!adc.disconnected));
            startAcknowledged=!adc.disconnected;
            if(startAcknowledged){
                assert(adc.triggers.back()==now);
                if(window_)adc.nextResult=window_->input();
            }else ++out.unacked;
            assert(selective.beginLocked()&&allJoins.beginLocked());
            started=now;startBad=bad;startEligible=endpoint;open=true;
            if(!endpoint){selective.revokeLocked();allJoins.revokeLocked();}
        }
        }
        // Diagnostic comparison uses coherent captured interval effects;
        // it consumes the old aperture before the simultaneous next start.
        if(demand_){
            if(event&StrainGauge::Failed)demand_->fault();
            if(event&StrainGauge::Published)demand_->publication(sample,admitted,truth);
            if(event&StrainGauge::Started)demand_->start();
        }
        // Numerical work is unmasked. A supplied late veto also retires
        // the next already-open conversion and the independent truth epoch.
        if(window_){
            if(event&StrainGauge::Failed)window_->fault();
            if((event&StrainGauge::Published)&&window_->publication(sample,gauge.correctedDigits(sample),admitted,truth,endpoint)){
                InterruptProtectedBlock lock;selective.revokeLocked();allJoins.revokeLocked();++bad;
            }
        }
    }
    void report(const char* label)const{
        assert(out.publications==oraclePublications&&out.faults==oracleRetries);
        std::printf("Task0043 %s: phase=%u published=%u combined=%u faults=%u truth=%u endpoints=%u endpointFalse=%u selective=%u allJoins=%u joins=%u hidden=%u unacked=%u PASS\n",
            label,phase_,out.publications,out.combined,out.faults,out.truth,out.endpoints,out.endpointFalse,out.selective,out.allJoins,out.legalJoins,out.hidden,out.unacked);
    }
};

// Preserve the original independently specified phase/failure comparison.
int run(unsigned phase){
    ApertureReplay replay(phase,true);
    FirstLayerTag tag;
    tag.reset(); // supplied successful full-home prehistory
    PrintLine first,second,travel,retract,later,returned;
    travel.dir=17;travel.joinFlags=0;
    retract.dir=145;retract.joinFlags=FLAG_JOIN_RETRACTING;
    for(auto* p:{&first,&second,&later,&returned})p->joinFlags=FLAG_JOIN_EXTRUDING;
    assert(tag.publish(first,256,true,false));
    assert(tag.publish(second,256,true,false));
    assert(!tag.publish(travel,256,true,false));
    assert(!tag.publish(retract,256,true,false));
    assert(!tag.publish(later,512,true,false));
    assert(!tag.publish(returned,256,true,false));
    bool previousTruth=false;
    for(unsigned i=0;i<4200;++i){
        const unsigned region=i<250?0:i<1450?1:i<1480?2:i<2800?3:i<2840?4:i<3300?5:i<3550?6:7;
        const bool depositing=region==1||region==3||region==5;
        const bool shortJoin=depositing&&i%25==0;
        const bool entry=depositing&&!previousTruth;
        const bool boundary=i==0||i==250||i==1450||i==1480||i==2800||i==2840||i==3300||i==3550||shortJoin;
        const bool hidden=i==917||i==2173;
        PrintLine* p=depositing?((i/25)%2?&first:&second):region==4?&retract:region==6?&later:region==7?&returned:&travel;
        const int32_t z=region==6?512:256;
        p->stepsRemaining=(shortJoin||entry)?200:199;
        const bool expectedEndpoint=depositing&&!shortJoin&&!entry;
        assert(tag.eligible(p,z,true,true)==expectedEndpoint);
        assert(tag.taggedPath(p,z)==depositing);
        uint8_t mask=0;
        if(boundary){
            mask|=8;
            if(!previousTruth||!tag.taggedPath(p,z))mask|=2;
            replay.out.legalJoins+=shortJoin&&previousTruth;
        }
        if(hidden){mask|=1;++replay.out.hidden;}
        previousTruth=depositing;
        replay.visit(i,expectedEndpoint,!depositing||hidden,mask,i>=1800&&i<2020);
    }
    const auto& out=replay.out;
    assert(out.selective&&out.endpointFalse&&out.combined&&out.faults&&out.hidden==2&&out.legalJoins);
    assert(!out.allJoins&&out.selective==out.truth);
    replay.report("tagged aperture");
    return 0;
}

// Captured ideal executor intervals. Service only at coherent snapshot
// boundaries, including the final one; multiple visits in one ms are legal.
// Do not fabricate intermediate ADC visits during long motion waits.
// This is an ideal service schedule, not the linked foreground timing.
int runTrace(const char* path,unsigned phase,unsigned profile=0,bool withDemand=false){
    assert(!profile||!withDemand);
    TaggedWindow window(profile);TaggedDemandComparison demand;
    ApertureReplay replay(phase,false,profile?&window:nullptr,withDemand?&demand:nullptr);
    std::ifstream input(path);assert(input);
    uint64_t origin=0,previousEnd=0,start;
    uint32_t duration;
    unsigned rows=0,eligible,actual,mask,endEligible,previousEligible=0;
    char marker;
    while(input>>marker){
        assert(marker==(withDemand?'D':'T')&&bool(input>>start>>duration>>eligible>>actual>>mask>>endEligible));
        assert(duration&&eligible<=1&&actual<=1&&mask<=15&&endEligible<=1&&start<=UINT64_MAX-duration);
        if(!rows){
            origin=start;
            replay.visit(0,eligible,false,0,false);
        }else assert(start==previousEnd&&eligible==previousEligible);
        previousEnd=start+duration;previousEligible=endEligible;
        assert((previousEnd-origin)/16000<UINT32_MAX);
        replay.out.legalJoins+=mask==8;
        if(withDemand){
            TaggedDemandInterval e{};
            assert(bool(input>>e.marked>>e.base>>e.reverse>>e.forwardPulses>>e.reversePulses>>e.beforeQ>>e.afterQ));
            assert(e.marked<=1);
            if(actual)assert(!e.reverse&&e.marked==unsigned(e.base!=0));
            demand.interval(e,uint8_t(mask));
        }
        replay.visit(uint32_t((previousEnd-origin)/16000),endEligible,!actual,uint8_t(mask),false);
        ++rows;
    }
    assert(input.eof()&&rows&&replay.out.publications);
    if(withDemand){assert(demand.admitted==replay.out.selective);demand.report(phase);}
    else if(profile)window.report(phase);
    else replay.report("actual tagged aperture");
    return 0;
}
}
