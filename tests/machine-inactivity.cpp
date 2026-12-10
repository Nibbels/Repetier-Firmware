#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "../Repetier/MachineInactivity.h"

int main() {
    // These are owner policy constants, independent of production conversion helpers.
    MachineInactivity a;
    static_assert(MachineInactivity::maximumStepperTimeoutSeconds==21600,"M84 range");
    assert(a.motorPreference()==6 && a.heatPreference()==6 && a.effectiveMotorSeconds()==1800);
    unsigned deadlineCases=0,invalid=0,edits=0;
    for (unsigned heat=0;heat<=72;++heat) {
        assert(a.restorePreferences(6,heat));
        for (int32_t sec=0;sec<=21600;++sec) {
            assert(a.setStepperTimeoutSeconds(sec));
            assert(a.motorPreference()==6 && a.heatPreference()==heat && a.effectiveMotorSeconds()==sec);
            for (uint32_t t : {uint32_t(50),UINT32_MAX-1000u}) {
                a.recordActivity(t);
                const uint32_t motor=uint32_t(sec)*1000u,heater=heat*300000u;
                for (uint32_t elapsed : {0u,motor,motor+1,heater,heater+1,21600001u}) {
                    assert(a.stepperTimeoutExpired(t+elapsed)==(sec!=0 && elapsed>motor));
                    assert(a.heatTimeoutExpired(t+elapsed)==(heat!=0 && elapsed>heater));
                    ++deadlineCases;
                }
            }
        }
    }
    for (int32_t sec : {INT32_MIN,int32_t(-2147484),int32_t(-1),int32_t(21601),int32_t(2147483),int32_t(2147484),int32_t(4294967),int32_t(4294968),INT32_MAX}) {
        assert(a.restorePreferences(7,13) && a.setStepperTimeoutSeconds(123));
        a.recordActivity(1000);
        assert(!a.setStepperTimeoutSeconds(sec));
        assert(a.motorPreference()==7 && a.heatPreference()==13 && a.effectiveMotorSeconds()==123);
        assert(a.stepperTimeoutExpired(124001) && !a.heatTimeoutExpired(124001));++invalid;
    }
    for (uint32_t q : {73u,255u,256u,65536u,UINT32_MAX}) {
        assert(a.restorePreferences(7,13) && a.setStepperTimeoutSeconds(123));
        assert(!a.restorePreferences(q,13) && !a.restorePreferences(7,q));
        assert(!a.setMotorPreference(q) && !a.setHeatPreference(q));
        assert(a.motorPreference()==7 && a.heatPreference()==13 && a.effectiveMotorSeconds()==123);invalid+=4;
    }
    for (unsigned m=0;m<=72;++m) for (unsigned h=0;h<=72;++h) {
        assert(a.restorePreferences(m,h) && a.setStepperTimeoutSeconds(123));
        assert(a.setMotorPreference(m) && a.effectiveMotorSeconds()==123); // no-op preserves M84
        assert(a.setHeatPreference((h+1)%73) && a.motorPreference()==m && a.effectiveMotorSeconds()==123);
        assert(a.setMotorPreference((m+1)%73) && a.effectiveMotorSeconds()==((m+1)%73)*300);
        assert(a.heatPreference()==(h+1)%73);
        assert(a.setStepperTimeoutSeconds(1));assert(a.restorePreferences(m,h));
        assert(a.effectiveMotorSeconds()==m*300 && a.heatPreference()==h);++edits;
    }
    a.recordActivity(UINT32_MAX-1000);assert(a.restorePreferences(1,2));
    assert(a.stepperTimeoutExpired(299000) && !a.heatTimeoutExpired(299000));
    a.recordActivity(299000);assert(!a.stepperTimeoutExpired(299000) && !a.heatTimeoutExpired(299000));
    std::printf("Machine inactivity: %u dual-deadline boundary/rollover, %u invalid, %u preference/override cases PASS\n",deadlineCases,invalid,edits);
}
