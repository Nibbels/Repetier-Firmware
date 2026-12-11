// Task0043 conditional batch-restart experiment on the actual averaging owner.
// A trusted caller classifies a quality-only miss; it never masks a hard fault.
#include "PressureMeasurement.h"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>

namespace {
using Result=PressureMeasurement::Result;
enum class Sample : uint8_t { Good, QualityMiss, HardFault };
struct Outcome {
    unsigned completed=0, failed=0;
};

// The deadline is deliberately absolute and independent of restarts.
// All samples have fresh contiguous identities in this abstract fixture.
// An actual caller must prove this and check force/context on every sample.
void sequence(uint32_t origin,uint32_t period,unsigned encoded,unsigned length,
              uint32_t limit,Outcome& outcome) {
    PressureMeasurement measurement;
    measurement.begin({4,0,30},origin,250);
    unsigned streak=0,stableAt=0;
    bool hard=false;
    for(unsigned i=1;i<=length;++i) {
        const auto kind=Sample(encoded%3);encoded/=3;
        // Adjacent conversion starts at previous publication.
        const uint32_t started=origin+250+(i-1)*period;
        const uint32_t read=started+period;
        const uint32_t elapsed=read-origin;
        if(hard||stableAt)continue;
        if(kind==Sample::HardFault||elapsed>limit) {
            hard=true;measurement.readFailed();
        } else if(started-origin>=251) {
            assert(measurement.acceptsSample(started));
            if(kind==Sample::QualityMiss) {
                assert(measurement.discardPartialBatchAfter(started));
                streak=0;
            } else {
                ++streak;
                assert(measurement.record(started,read,int16_t(600+i),uint16_t(65530+i)));
                if(streak==4) {
                    stableAt=i;
                    assert(measurement.window().firstStartedAtMs==started-3*period);
                    assert(measurement.window().lastReadAtMs==read);
                    assert(measurement.window().lastSequence==uint16_t(65530+i));
                    assert(measurement.minimum()==600+int(i)-3);
                    assert(measurement.maximum()==600+int(i));
                    assert(measurement.average()==598+int(i));
                }
            }
        } else assert(!measurement.acceptsSample(started));
        assert(measurement.result()==(hard?Result::ReadError:stableAt?Result::Stable:Result::Pending));
    }
    outcome.completed+=bool(stableAt);outcome.failed+=hard;
}

void instabilityBudget() {
    PressureMeasurement m;
    constexpr uint32_t origin=UINT32_MAX-900;
    m.begin({4,0,30},origin,250);
    uint32_t t=origin+251;
    for(unsigned attempt=0;attempt<5;++attempt) {
        // A soft miss discards partial batch, not prior completed unstable
        // attempts or the extrema of previous accepted observations.
        assert(m.record(t,t+125,-100,uint16_t(attempt*6)));
        t+=125;
        assert(m.discardPartialBatchAfter(t));
        assert(m.allMinimum()==-100);
        assert(!m.acceptsSample(t));
        t+=125;
        for(unsigned j=0;j<4;++j) {
            assert(m.record(t,t+125,j%2?1000:600,uint16_t(attempt*6+j+2)));
            t+=125;
        }
        assert(m.result()==(attempt==4?Result::Unstable:Result::Pending));
        t+=101; // Existing unstable-batch settling delay, not reset by miss.
    }
    assert(!m.discardPartialBatchAfter(t));
    m.readFailed();assert(!m.discardPartialBatchAfter(t));
}
}
int main() {
    unsigned cases=0;Outcome result;
    for(uint32_t origin:{0U,UINT32_MAX-300U})
        for(uint32_t period:{125U,195U})
            for(uint32_t limit:{1000U,2000U,3000U})
                for(unsigned seq=0;seq<19683;++seq) {
                    sequence(origin,period,seq,9,limit,result);++cases;
                }
    instabilityBudget();
    assert(result.completed&&result.failed);
    std::printf("Task0043 quality-batch restart: %u sequences, %u stable, %u hard/deadline rejects; unstable budget preserved PASS\n",cases,result.completed,result.failed);
}
