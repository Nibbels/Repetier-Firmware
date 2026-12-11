"""Task0043: compare thermal cache age gates for learning, not heater grants.

Actual TemperatureController reading metadata and predicates. Raw batch,
converted temperatures, service cadence and independent fault events supplied.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def fragments(fw):
    thermal = (fw / "TemperatureControl.cpp").read_text()
    controller = section((fw / "Extruder.h").read_text(),
                         "constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL", "class ToolOffsets {")
    metadata = section(thermal, "namespace {\n// Foreground-only metadata", "void Printer::clearHeaterTargets()")
    valid = section(thermal, "static bool validTemperatureSample(", "static void stopAllHeaters()")
    harness = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <cfloat>
#include <cstring>
#include <initializer_list>
#include <algorithm>
#include "BedTemperatureLimit.h"
#include "HotendTemperatureLimit.h"
#include "PidPower.h"
#include "TemperatureReading.h"
#include "TemperatureAdcDomain.h"
#define NUM_EXTRUDER 2
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define MAX_ROOM_TEMPERATURE 33
#define MIN_DEFECT_TEMPERATURE -10
#define MAX_DEFECT_TEMPERATURE 300
#define DECOUPLING_TEST_MAX_HOLD_VARIANCE 20
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define TEMP_TOLERANCE 2.0f
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
namespace Printer {SenseOffsetControl senseOffsetControl{180};}
using millis_t=uint32_t;
static uint32_t clockNow=0,rawAt=0;
static bool rawValid=true,rawKnown=true;
static float measured=200;
namespace HAL {struct HeaterSample {};uint32_t timeInMilliseconds(){return clockNow;}}
namespace ThermalEmergency {struct SensorObservation {bool rawKnown=false;uint32_t publishedAt=0;};}
#include "controller.inc"
static TemperatureController heater{0,1,260,100,0,1.0f,1.0f,0.0f,100};
// Supply the selected-hotend identity; conversion and reading metadata are
// still the actual thermal owner and use the actual observation controller.
struct Extruder {TemperatureController& tempControl;static Extruder* current;};
static Extruder selected{heater};
Extruder* Extruder::current=&selected;
#include "reading.inc"
BedTemperatureLimit TemperatureController::bedLimit_{BedTemperatureLimit::DefaultC};
// Actual conversion and heater reservation tests remain in the canonical
// thermal replay. Here supply its result, not a second ADC converter.
bool TemperatureController::updateCurrentTemperature(HAL::HeaterSample*,ThermalEmergency::SensorObservation* o){
    currentTemperatureC=measured;o->rawKnown=rawKnown;o->publishedAt=rawAt;
    return rawValid;
}
void TemperatureController::invalidatePidCalibration(){tunedSensorType=tunedPowerLimit=0;}
static void publish(uint32_t now,uint32_t raw){
    clockNow=now;rawAt=raw;ThermalEmergency::SensorObservation o;
    assert(heater.sampleForControl(nullptr,o)==(rawValid&&measured>=-10&&measured<=300));
}
static void reset(){
    rawValid=rawKnown=true;measured=200;
    heater.sensorType=heater.tunedSensorType=1;heater.tunedPowerLimit=100;
    heater.flags=0;heater.targetTemperatureC=200;
}
// Comparison only. No additional permission to heat or extrude, no
// material-specific minimum and no replacement of the actual fail-off.
static bool processReady(){
    return heater.sensorType&&!heater.isSensorDefect()&&!heater.isSensorDecoupled()
        &&heater.pidCalibrationValid()&&heater.heatingRequested()
        &&heater.targetTemperatureC<=heater.maximumTargetC()
        &&heater.currentTemperatureC<heater.effectiveCutoffC()
        &&heater.withinTargetTolerance(2.0f);
}
static bool ready(bool diagnostic){
    return processReady()&&(diagnostic?heater.displayReadingFresh():heater.readingFresh());
}
static uint32_t clockMs(uint32_t tick){return tick/4*1024/1000;}
static void cadence(){
    unsigned n=0,strictCoverage=0,diagnosticCoverage=0;
    unsigned strictLongest=0,diagnosticLongest=0,oldest=0;
    // Same nominal Timer0 arithmetic as display-service-phase. Alternate
    // immediate and 63-tick-delayed service to include the 16ms key tick.
    for(unsigned channels:{2U,3U,4U})for(bool delay:{false,true})
    for(unsigned phase=0;phase<TemperatureAdcDomain::SamplesPerBatch*channels;++phase){
        reset();const unsigned rotation=TemperatureAdcDomain::SamplesPerBatch*channels;
        constexpr unsigned start=4096, duration=12000;
        unsigned next=start,pass=0,latest=0,run[2]{},longest[2]{};
        for(unsigned tick=start;tick<start+duration;++tick){
            clockNow=clockMs(tick);
            if(tick==next){
                latest=clockMs(tick-(tick+phase)%rotation-1);
                publish(clockNow,latest);assert(heater.readingFresh());
                ++pass;next=start+pass*391+(delay&&(pass&1)?63:0);
            }
            const unsigned age=clockNow-latest;oldest=std::max(oldest,age);
            const bool actual[]={ready(false),ready(true)};
            assert(actual[0]==(age<=100)&&actual[1]==(age<=150));
            for(unsigned k=0;k<2;++k){
                run[k]=actual[k]?run[k]+1:0;longest[k]=std::max(longest[k],run[k]);
            }
        }
        strictCoverage+=longest[0]*256>=500000;
        diagnosticCoverage+=longest[1]*256>=500000;
        strictLongest=std::max(strictLongest,longest[0]);
        diagnosticLongest=std::max(diagnosticLongest,longest[1]);++n;
    }
    assert(n==576&&strictCoverage<diagnosticCoverage&&diagnosticCoverage==n);
    std::printf("Task0043 thermal cadence: cases=%u strict500=%u diagnostic500=%u longestUs=%u/%u oldestMs=%u PASS (nominal schedule)\n",
                n,strictCoverage,diagnosticCoverage,strictLongest*256,diagnosticLongest*256,oldest);
}
static void controls(){
    unsigned n=0;
    for(uint32_t origin:{1000UL,UINT32_MAX-40UL}){
        reset();publish(origin,origin);assert(ready(false)&&ready(true));
        clockNow=origin+101;assert(!ready(false)&&ready(true));
        rawAt=clockNow; // newer raw alone does not refresh converted result
        clockNow=origin+150;assert(ready(true));++clockNow;assert(!ready(true));
        clockNow=origin;assert(!ready(true)); // expiry survives clock wrap
        publish(origin,origin);assert(ready(true));++n;
        rawValid=false;publish(origin+1,origin+1);assert(!ready(true));++n;
        reset();rawKnown=false;publish(origin+2,origin+2);assert(!ready(true));++n;
        reset();publish(origin,origin);heater.configureSensor(2);
        heater.configureSensor(1);heater.tunedSensorType=1;heater.tunedPowerLimit=100;
        assert(!ready(true));++n;
        for(unsigned event=0;event<7;++event){
            reset();publish(origin,origin);assert(ready(true));
            switch(event){
            case 0:heater.targetTemperatureC=0;break;
            case 1:heater.targetTemperatureC=261;break;
            case 2:heater.tunedPowerLimit=0;break;
            case 3:heater.setSensorDefect(true);break;
            case 4:heater.setSensorDecoupled(true);break;
            case 5:measured=197;publish(origin+1,origin+1);break;
            case 6:heater.targetTemperatureC=260;measured=260;publish(origin+1,origin+1);break;
            }
            assert(!ready(true));++n;
        }
    }
    assert(n==22);std::printf("Task0043 thermal learning age: %u freshness/target/calibration/fault controls PASS (supplied outcomes)\n",n);
}
static void validForControls(){
    unsigned n=0,comparisons=0;
    const uint32_t ages[]={0,100,101,149,150,151};
    const uint16_t budgets[]={151,51,50,2,1,0};
    for(uint32_t origin:{0U,1000U,UINT32_MAX-40U,UINT32_MAX-150U}){
        reset();heater.configureSensor(1);
        assert(heater.displayReadingValidFor(origin)==0);
        for(unsigned i=0;i<6;++i){
            reset();publish(origin,origin);
            clockNow=origin+ages[i];
            rawAt=clockNow; // New raw publication must not renew the converted result.
            const uint16_t budget=heater.displayReadingValidFor(clockNow);
            assert(budget==budgets[i]);
            assert(heater.readingFresh(clockNow)==(ages[i]<=100));
            assert(heater.displayReadingFresh(clockNow)==(budget!=0));
            // The caller's elapsed test must match the existing predicate at
            // each later tick, including expiry and uint32_t clock rollover.
            for(uint32_t elapsed=0;elapsed<=152;++elapsed){
                const uint32_t commitAt=clockNow+elapsed;
                assert((uint32_t(commitAt-clockNow)<budget)
                       ==heater.displayReadingFresh(commitAt));
                ++comparisons;
            }
            ++n;
        }
        assert(heater.displayReadingValidFor(origin)==0); // Expiry remains latched.
        reset();publish(origin,origin);
        assert(!heater.readingFresh(origin+101));
        assert(heater.displayReadingValidFor(origin+100)==51);
        assert(!heater.readingFresh(origin+100)); // DisplayOnly is not Control.
        reset();rawKnown=false;publish(origin,origin);
        assert(heater.displayReadingValidFor(origin)==0);
        reset();rawValid=false;publish(origin,origin);
        assert(heater.displayReadingValidFor(origin)==0);
        reset();publish(origin,origin);heater.targetTemperatureC=0;
        assert(heater.displayReadingValidFor(origin)==151&&!processReady());
    }
    assert(n==24&&comparisons==3672);
    std::printf("Task0043 display-age budget: %u endpoint/state cases, %u elapsed/wrap comparisons PASS\n",n,comparisons);
}
int main(){cadence();controls();validForControls();}
'''
    return {"controller.inc": controller, "reading.inc": valid + metadata, "cadence.cpp": harness}


def main():
    fw = Path(__file__).resolve().parents[1] / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-thermal-cadence-") as temp:
        build = Path(temp)
        for name, value in fragments(fw).items():
            (build / name).write_text(value)
        cpp = build / "cadence.cpp"
        exe = build / "cadence"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
