// Actual gauge-service chronology with supplied tagged-path/owner events.
// This compares aperture admission only, not pressure, material or delivery.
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

struct Totals {
    unsigned publications=0, combined=0, faults=0, truth=0, endpoints=0,
        selective=0, allJoins=0, endpointFalse=0, legalJoins=0, hidden=0, unacked=0;
};

// The current ADC aperture begins at the real accepted trigger submission
// and ends at actual publication. One event can close and open a window.
// The independent truth counts every supplied bad interval (including a
// transient wholly between two service visits), not the candidate's tag.
int run(unsigned phase){
    assert(phase<125&&interruptsEnabled&&!oracleStarts&&!oraclePublications&&!oracleRetries);
    StrainGauge gauge;
    FirstLayerTag tag;
    PrintLine first,second,travel,retract,later,returned;
    travel.dir=17;travel.joinFlags=0;
    retract.dir=145;retract.joinFlags=FLAG_JOIN_RETRACTING;
    for(auto* p:{&first,&second,&later,&returned})p->joinFlags=FLAG_JOIN_EXTRUDING;
    assert(tag.publish(first,256,true,false));
    assert(tag.publish(second,256,true,false));
    assert(!tag.publish(travel,256,true,false));
    assert(!tag.publish(retract,256,true,false));
    assert(!tag.publish(later,512,true,false)); // lookahead closes the layer
    assert(!tag.publish(returned,256,true,false));
    Fence selective,allJoins;
    Totals out;
    bool begun=false,open=false,startEligible=false,previousTruth=false,startAcknowledged=false;
    uint32_t started=0;
    unsigned bad=0,startBad=0;
    constexpr uint32_t origin=UINT32_MAX-400;
    for(unsigned i=0;i<4200;++i){
        const uint32_t now=origin+i;
        // Independent, explicit path schedule: three continuous runs of
        // short tagged segments, with travel/retract between them, then
        // later-layer positive E and return to the original height.
        const unsigned region=i<250?0:i<1450?1:i<1480?2:i<2800?3:i<2840?4:i<3300?5:i<3550?6:7;
        const bool depositing=region==1||region==3||region==5;
        const bool shortJoin=depositing&&i%25==0;
        const bool entry=depositing&&!previousTruth;
        const bool boundary=i==0||i==250||i==1450||i==1480||i==2800||i==2840||i==3300||i==3550||shortJoin;
        // A rest/foreign-owner ABA wholly between service visits. Both
        // sampled endpoints may be admissible. Event timing is supplied.
        const bool hidden=i==917||i==2173;
        PrintLine* p=depositing?((i/25)%2?&first:&second):region==4?&retract:region==6?&later:region==7?&returned:&travel;
        const int32_t z=region==6?512:256;
        p->stepsRemaining=(shortJoin||entry)?200:199;
        const bool expectedEndpoint=depositing&&!shortJoin&&!entry;
        assert(tag.eligible(p,z,true,true)==expectedEndpoint);
        assert(tag.taggedPath(p,z)==depositing);
        bad+=!depositing||hidden;
        {
            InterruptProtectedBlock lock;
            if(boundary){
                // A legal uninterrupted tagged-to-tagged initialization
                // is not a break. At all other motion/owner boundaries,
                // including entering from rest, revoke the old aperture.
                if(!previousTruth||!tag.taggedPath(p,z))selective.revokeLocked();
                allJoins.revokeLocked();
                out.legalJoins+=shortJoin&&previousTruth;
            }
            if(hidden){selective.revokeLocked();allJoins.revokeLocked();++out.hidden;}
        }
        previousTruth=depositing;
        if(!begun){
            if(i<phase)continue;
            adc.readyAt=now;gauge.begin(now);begun=true;
        }
        // Actual failure/retry path inside a nominally tagged run.
        adc.disconnected=i>=1800&&i<2020;
        const auto os=oracleStarts,op=oraclePublications,of=oracleRetries;
        const auto triggerCount=adc.triggers.size();
        const uint8_t event=gauge.service(now);
        const unsigned expected=(oracleStarts!=os?StrainGauge::Started:0)
            |(oraclePublications!=op?StrainGauge::Published:0)
            |(oracleRetries!=of?StrainGauge::Failed:0);
        assert(event==expected);
        InterruptProtectedBlock lock;
        if(event&StrainGauge::Failed){
            ++out.faults;selective.discardLocked();allJoins.discardLocked();open=false;
        }
        if(event&StrainGauge::Published){
            assert(open&&startAcknowledged);
            StrainGauge::Sample sample{};
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            assert(sample.startedAtMs==started&&sample.readAtMs==now&&now-started>=125);
            const bool endpoint=startEligible&&expectedEndpoint;
            const bool truth=endpoint&&bad==startBad;
            const bool preparedSelective=selective.prepareLocked();
            const bool preparedAll=allJoins.prepareLocked();
            if(!expectedEndpoint){selective.revokeLocked();allJoins.revokeLocked();}
            const bool admitted=selective.takeLocked();
            const bool every=allJoins.takeLocked();
            assert(!admitted||preparedSelective);
            assert(!every||preparedAll);
            assert(admitted==truth&&(!every||admitted));
            assert(!selective.takeLocked()&&!allJoins.takeLocked());
            ++out.publications;out.truth+=truth;out.endpoints+=endpoint;
            out.selective+=admitted;out.allJoins+=every;
            out.endpointFalse+=endpoint&&!truth;
            out.combined+=bool(event&StrainGauge::Started);
            open=false;
        }
        if(event&StrainGauge::Started){
            // Started is a submitted request, not a physical ADC ACK.
            // The supplied device may reject it and report Failed later.
            assert(!open&&adc.triggers.size()==triggerCount+unsigned(!adc.disconnected));
            startAcknowledged=!adc.disconnected;
            if(startAcknowledged)assert(adc.triggers.back()==now);
            else ++out.unacked;
            assert(selective.beginLocked()&&allJoins.beginLocked());
            started=now;startBad=bad;startEligible=expectedEndpoint;open=true;
            if(!expectedEndpoint){selective.revokeLocked();allJoins.revokeLocked();}
        }
    }
    assert(out.publications==oraclePublications&&out.faults==oracleRetries);
    assert(out.selective&&out.endpointFalse&&out.combined&&out.faults&&out.hidden==2&&out.legalJoins);
    // Every eligible deposition segment is shorter than one conversion.
    // Revoking every join therefore admits no full aperture in this path.
    assert(!out.allJoins&&out.selective==out.truth);
    std::printf("Task0043 tagged aperture: phase=%u published=%u combined=%u faults=%u truth=%u endpoints=%u endpointFalse=%u selective=%u allJoins=%u joins=%u hidden=%u unacked=%u PASS\n",
        phase,out.publications,out.combined,out.faults,out.truth,out.endpoints,out.endpointFalse,out.selective,out.allJoins,out.legalJoins,out.hidden,out.unacked);
    return 0;
}
}
