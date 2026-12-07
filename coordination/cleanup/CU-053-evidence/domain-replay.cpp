// Independent ordered menu oracle and millisecond predecessor comparison.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <vector>
#define MachineInactivity OldMachineInactivity
#include "MachineInactivity-old.h"
#undef MachineInactivity
#include "MachineInactivity-heat.h"

int main() {
    MachineInactivity m(600000);
    assert(m.heatTimeoutQuanta()==0 && m.heatTimeoutMinutes()==0);
    std::vector<uint8_t> choices{0};
    for (unsigned minutes=30; minutes<=360; minutes+=2) choices.push_back(uint8_t(minutes/2));
    assert(choices.size()==167);
    unsigned domain=0, moves=0, clocks=0, stepper=0;
    for (unsigned q=0; q<=255; ++q) {
        bool expected=false; for (auto k:choices) expected |= k==q;
        assert(MachineInactivity::validHeatTimeoutQuanta(q)==expected);
        assert(m.setHeatTimeoutQuanta(60));
        assert(m.setHeatTimeoutQuanta(q)==expected);
        assert(m.heatTimeoutQuanta()==(expected?q:60));
        assert(m.heatTimeoutMinutes()==2u*m.heatTimeoutQuanta());
        ++domain;
    }
    for (uint32_t q:{256UL,270UL,65536UL,65551UL,UINT32_MAX+0UL}) {
        assert(m.setHeatTimeoutQuanta(60)); assert(!m.setHeatTimeoutQuanta(q)); assert(m.heatTimeoutQuanta()==60); ++domain;
    }
    for (size_t i=0; i<choices.size(); ++i) {
        for (int delta=-128; delta<=127; ++delta) {
            assert(m.setHeatTimeoutQuanta(choices[i]));
            // Deliberately independent oracle: walk individual menu choices.
            size_t j=i;
            if(delta>=0) for(int n=0;n<delta;++n){if(j+1<choices.size())++j;}
            else for(int n=0;n>delta;--n){if(j>0)--j;}
            assert(m.nextHeatTimeoutQuanta(int8_t(delta))==choices[j]);
            assert(m.heatTimeoutQuanta()==choices[i]);
            assert(m.stepperTimeout()==600000); ++moves;
        }
        const uint32_t duration=uint32_t(choices[i])*2u*60u*1000u;
        OldMachineInactivity old(600000,duration);
        for (uint32_t origin:{0UL,1UL,1000UL,0x7FFFFFFFUL,0x80000000UL,0xFFFFFF00UL,0xFFFFFFFFUL}) {
            m.recordActivity(origin); old.recordActivity(origin);
            for (uint32_t elapsed:{0u,1u,duration?duration-1:0,duration,duration+1,0xFFFFFFFFu}) {
                const uint32_t now=origin+elapsed;
                const bool expected=duration!=0&&elapsed>duration;
                assert(m.heatTimeoutExpired(now)==expected);
                assert(m.heatTimeoutExpired(now)==old.shutdownTimeoutExpired(now));
                assert(m.stepperTimeoutExpired(now)==old.stepperTimeoutExpired(now)); ++clocks;
            }
        }
    }
    assert(m.setHeatTimeoutQuanta(180));
    OldMachineInactivity old(600000,21600000);
    for(int32_t s=0;s<=3600;++s){
        assert(m.setStepperTimeoutSeconds(s)); assert(old.setStepperTimeoutSeconds(s));
        assert(m.stepperTimeout()==old.stepperTimeout()); assert(m.heatTimeoutQuanta()==180);
        const uint32_t origin=UINT32_MAX-1000; m.recordActivity(origin); old.recordActivity(origin);
        for (uint32_t elapsed:{0u,uint32_t(s)*1000u,uint32_t(s)*1000u+1u}) {
            assert(m.stepperTimeoutExpired(origin+elapsed)==old.stepperTimeoutExpired(origin+elapsed)); ++stepper;
        }
    }
    for(int32_t s:{INT32_MIN,-1,3601,2147484,4294967,4294968,INT32_MAX}){
        assert(!m.setStepperTimeoutSeconds(s)); assert(!old.setStepperTimeoutSeconds(s));
        assert(m.stepperTimeout()==old.stepperTimeout()); assert(m.heatTimeoutQuanta()==180); ++stepper;
    }
    for(uint32_t duration:{0u,1u,3600000u,3600001u,0x7FFFFFFFu,UINT32_MAX}){
        m.setStepperTimeout(duration); old.setStepperTimeout(duration);
        assert(m.stepperTimeout()==old.stepperTimeout()); ++stepper;
    }
    printf("CU053: %u domain, %u menu transitions, %u clock cases, %u M84 checks PASS; host sizeof old/new %zu/%zu\n",domain,moves,clocks,stepper,sizeof(OldMachineInactivity),sizeof(MachineInactivity));
}
