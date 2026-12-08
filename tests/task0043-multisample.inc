// Actual StrainGauge service chronology, with the existing FreshBlock
// arithmetic and Fence. Motion/context/force inputs are fixture premises.
// This diagnostic neither applies Z nor implements a shipping controller.
namespace multisample {
static bool interruptsEnabled=true;
struct Lock {
    bool previous=interruptsEnabled;
    Lock(){interruptsEnabled=false;}
    ~Lock(){interruptsEnabled=previous;}
};
#include "task0043-observation-fence.inc"
#include "fresh-block.inc"
using Event=StrainGauge::ServiceEvent;

struct Collector {
    Fence fence;
    FreshBlock block;
    bool armed=false,supported=true;
    uint32_t started=0;
    unsigned accepted=0,skipped=0,breaks=0,late=0;

    void discard() {
        {Lock lock;fence.revokeLocked();fence.discardLocked();}
        armed=false;block.revoke();++breaks;
    }
    int observe(const StrainGauge& gauge,uint32_t now,uint8_t event,bool nextSupported) {
        if(event&Event::Failed){discard();return -1;}
        int result=-1;
        if(event&Event::Published) {
            StrainGauge::Sample sample{};
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready&&sample.readAtMs==now);
            if(armed) {
                assert(sample.startedAtMs==started);
                assert(!block.seen || (block.lastRead==started && uint16_t(sample.sequence-block.lastSeq)==1));
                const uint32_t dt=now-started;
                if(!dt||dt>200){++late;discard();}
                else {
                    const auto before=block.decisions;
                    const int request=block.visit({sample.sequence,started,now,gauge.correctedDigits(sample),600,true,supported},true);
                    ++accepted;
                    if(block.decisions!=before) {
                        Lock lock;assert(fence.prepareLocked());result=request;
                    }
                }
            } else ++skipped;
            armed=false;
        }
        if(event&Event::Started) {
            assert(!armed);
            // A real time gap ends partial collection, not an ordinary
            // contiguous conversion boundary. Retire only the old block.
            if(block.weight && block.lastRead!=now)discard();
            Lock lock;
            // Positive weight identifies the still-collecting block. A
            // completed block has zero weight but is Prepared, not Idle.
            armed=block.weight!=0 || fence.beginLocked();
            if(armed){started=now;supported=nextSupported;}
        }
        return result;
    }
    bool retire(bool revoke) {
        bool take;
        {Lock lock;
         if(revoke)fence.revokeLocked();
         assert(!fence.beginLocked()); // cannot overwrite prepared decision
         take=fence.takeLocked();assert(!fence.takeLocked());}
        assert(!armed&&!block.weight);
        block.revoke();return take;
    }
};

static int run(unsigned scenario) {
    assert(scenario<10);
    StrainGauge gauge;
    uint32_t now=UINT32_MAX-200;
    adc.readyAt=now+39;gauge.begin(now);
    Collector observer;
    unsigned decisions=0,commits=0,requests=0,revocations=0;
    uint32_t independentWeight=0;int32_t independentForce=0;
    const unsigned expectedDecisions=(scenario==0||scenario==5)?2:1;
    const unsigned firstPublication=(scenario==1||scenario==9)?7:(scenario==2||scenario==6)?6:4;
    for(unsigned visit=0;visit<4000;++visit,++now) {
        const auto starts=oracleStarts,pubs=oraclePublications,faults=oracleRetries;
        // Independent, prescribed fixture values; for the unequal-time
        // control the high-force conversions are longer (150 vs 125ms).
        adc.conversionMs=scenario==7 && starts%2?150:125;
        const auto mode=scenario==6 && pubs==1?StrainGauge::TriggerMode::Ready:StrainGauge::TriggerMode::Free;
        const auto event=gauge.service(now,mode);
        assert(event==((oracleStarts!=starts?Event::Started:0)|(oraclePublications!=pubs?Event::Published:0)|(oracleRetries!=faults?Event::Failed:0)));
        if(event&Event::Started) {
            assert(adc.triggers.size()==oracleStarts);
            adc.nextResult=scenario==4?1600:(scenario==7||scenario==8)?(oracleStarts%2?1000:2000):1400;
        }
        const bool nextSupported=!(scenario==3||scenario==4||scenario==7||scenario==8)||oracleStarts!=2;
        const auto result=observer.observe(gauge,now,event,nextSupported);
        if(event&Event::Started && oracleStarts==3) {
            if(scenario==1)observer.discard(); // supplied break and restoration, no ADC visit
            if(scenario==2)adc.disconnected=true;
            if(scenario==9)now+=85; // late trigger completion, still a successful conversion
        }
        if(event&Event::Failed) {
            assert(scenario==2&&oracleRetries==1);adc.disconnected=false;
        }
        if((scenario==7||scenario==8)&&(event&Event::Published)) {
            StrainGauge::Sample sample{};
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            const int32_t expected=oraclePublications%2?1000:2000;
            assert(gauge.correctedDigits(sample)==expected);
            const uint32_t duration=sample.readAtMs-sample.startedAtMs;
            assert(duration>=129&&duration<200);
            independentWeight+=duration;independentForce+=expected*int32_t(duration);
        }
        if(result>=0) {
            assert(event&Event::Published);
            assert(oraclePublications==(decisions?firstPublication+5:firstPublication));
            assert(result==((scenario==3||scenario==8)?0:4));
            const bool revoke=scenario==5&&!decisions;
            assert(observer.retire(revoke)==!revoke);
            ++decisions;revocations+=revoke;commits+=!revoke;
            requests+=!revoke&&result!=0;
            if(decisions==expectedDecisions)break;
        }
    }
    assert(decisions==expectedDecisions&&observer.block.decisions==decisions);
    assert(observer.accepted==4*decisions+((scenario==1||scenario==2||scenario==6||scenario==9)?2:0));
    assert(observer.skipped==((scenario==0||scenario==1||scenario==5)?1:0));
    assert(observer.breaks==unsigned(scenario==1||scenario==2||scenario==6||scenario==9));
    assert(observer.late==unsigned(scenario==9));
    assert(observer.block.fallback==unsigned(scenario==3||scenario==4||scenario==7||scenario==8));
    assert(revocations==unsigned(scenario==5)&&commits==decisions-revocations);
    assert(requests==commits-unsigned(scenario==3||scenario==8));
    assert(oracleRetries==unsigned(scenario==2));
    if(scenario==7||scenario==8) {
        assert(independentWeight>=500&&independentWeight<700);
        assert((independentForce>1500*int32_t(independentWeight))==(scenario==7));
        if(scenario==8)assert(independentForce==1500*int32_t(independentWeight));
    }
    assert(now<4000); // uint32 time wrap occurred
    std::printf("Task0043 multisample: case=%u publications=%u accepted=%u skipped=%u breaks=%u late=%u blocks=%u validDecisions=%u requests=%u fallback=%u PASS\n",
        scenario,oraclePublications,observer.accepted,observer.skipped,observer.breaks,observer.late,decisions,commits,requests,observer.block.fallback);
    return 0;
}
} // namespace multisample
