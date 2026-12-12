#!/usr/bin/env python3
"""CU-037: independent bed-limit domain oracle; actual-source foreground seams.

Compare the owner-approved production candidate against independent literals
for the old stock and new commissioned domain. Hypothetical lower legacy
caps are retained only as historical counterexample oracles, not production
configuration. This is not an electrical, lease, EEPROM transaction or
linked timing proof. Keep those independent replays.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"

def source(name):
    return (FW / name).read_text(encoding="utf-8")

def section(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first + len(start))]

def macro(text, name):
    return re.search(r"^#define\s+" + name + r"\s+([^\n/]+)", text, re.M).group(1).strip()

config = source("Configuration.h")
room = int(macro(config, "MAX_ROOM_TEMPERATURE"))
assert room == 33, "review changed factory active target floor"
header = source("Extruder.h")
methods = section(header, "    enum : uint16_t { BedAbsoluteCeilingC=", "    // Foreground settings owner only.")
heating = section(header, "    static constexpr float minimumHeatingTargetC", "    bool heatingRequested()")
target_request = section(header, "    enum class TargetRequest", "    bool setTargetTemperature(")
control = source("TemperatureControl.cpp")
target = section(control, "BedTemperatureLimit TemperatureController::bedLimit_", "// A fresh conversion is necessary")
# Execute the actual admission body, stopping immediately before experiment
# setup. Only transform the return type and early returns for observation.
tune = section(control, "__attribute__((noinline)) void TemperatureController::autotunePIDPrepared(", "    // No other heater may perturb the experiment.")
tune = "bool TemperatureController::probeTune(float temp) {" + tune[tune.index("{")+1:]
tune = re.sub(r"\breturn\s*;", "return false;", tune) + "\n    return true;\n}\n"
bed = section(source("Extruder.cpp"), "void Extruder::setHeatedBedTemperature(", "} // setHeatedBedTemperature") + "}\n"
panel = section(source("UiSettings.cpp"), "    case UI_ACTION_HEATED_BED_TEMP:", "#if NUM_EXTRUDER > 1\n    case UI_ACTION_EXTRUDER_OFFSET_X:")
preheat = source("PreheatProfiles.cpp")
preheat = preheat[preheat.index("bool PreheatProfiles::readStored("):]

prefix = r"""
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <initializer_list>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "BedTemperatureLimit.h"
#include "HotendTemperatureLimit.h"
#include "PidPower.h"
#include "RMath.h"
#include "PreheatProfiles.h"
#include "PrintJob.h"
#include "PrintPause.h"
#include "MachineInactivity.h"
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
PrintPause pause;
MachineInactivity inactivity;
bool blockAll=false;
bool inhibit=false;
bool heatingInhibited(){return inhibit;}
}
// This fixture isolates the real bed-domain/target setter from the pause
// owner. The actual private ledger is independently exercised by CU046.
void PrintPause::hotendTargetChanged(uint8_t channel, HotendTargetChange) {
    assert(channel < NUM_TEMPERATURE_LOOPS);
}
namespace Com {
const char* tTargetBedColon="TargetBed";
void printFLN(const char*,float,int) {}
void printErrorFLN(const char*) {}
}
namespace HAL {
uint32_t timeInMilliseconds(){return 10000U;}
uint8_t duty[NUM_TEMPERATURE_LOOPS]={};
void setHeaterDuty(uint8_t ch,uint8_t val){duty[ch]=val;}
}
uint8_t autotuneIndex=255;
bool autotuneAbortRequested=false;
namespace HotendCoolers {void refresh(uint8_t){}}
namespace ThermalEmergency {struct SensorObservation {};}
class TemperatureController {
public:
    const uint8_t pwmIndex;
    const uint16_t heaterCutoffC;
    float currentTemperatureC=20, targetTemperatureC=0, tempIState=0;
    uint8_t sensorType=3, pidMax=255;
    bool pidHistoryValid=false, defect=false, decoupled=false, calibrated=true, sampleValid=true;
    static BedTemperatureLimit bedLimit_;
    TemperatureController(uint8_t ch,uint16_t cutoff):pwmIndex(ch),heaterCutoffC(cutoff){}
    bool isSensorDefect()const{return defect;}
    bool isSensorDecoupled()const{return decoupled;}
    bool pidCalibrationValid()const{return calibrated && PidPower::usable(pidMax) && sensorType!=0;}
    bool heatingRequested() const { return isHeatingTarget(targetTemperatureC); }
    void stopDecouple(){}
    bool sampleForControl(void*,ThermalEmergency::SensorObservation&){return sampleValid;}
    bool setBedEmergencyCutoff(uint8_t);
    void clearTargetTemperature();
    void clearTargetTemperatureState();
""" + target_request + r"""
    bool setTargetTemperature(float, TargetRequest = TargetRequest::Ordinary);
    bool probeTune(float);
"""
suffix = r"""
};
TemperatureController hot0(0,275), heatedBedController(NUM_EXTRUDER,150);
#if NUM_EXTRUDER > 1
TemperatureController hot1(1,270);
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS]={&hot0,&hot1,&heatedBedController};
#else
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS]={&hot0,&heatedBedController};
#endif
namespace ThermalEmergency {
bool checkAbsoluteCutoff(uint8_t,TemperatureController& c,bool valid,SensorObservation&){
    // Isolate target admission from the separately replayed fault ledger.
    return valid && c.currentTemperatureC>c.effectiveCutoffC();
}
}
struct Extruder {
    static void setHeatedBedTemperature(float);
    static void setTemperatureForExtruder(float t,uint8_t ch){tempController[ch]->setTargetTemperature(t);}
};
constexpr int UI_ACTION_HEATED_BED_TEMP=1,UI_ACTION_EXTRUDER0_TEMP=2,UI_ACTION_EXTRUDER1_TEMP=3;
"""
checks = r"""
static bool validByte(int x){return x==0 || (x>=40 && x<=150);}
static int targetMax(int x){return x>=40 && x<=150?x-10:0;}
static int lesser(int a,int b){return a<b?a:b;}
static float expectedTarget(float x,int maxTarget,int targetCap,bool blocked,bool pid){
    const int limit=lesser(maxTarget,targetCap);
    if(x>limit)x=(x>=33 && limit<33)?0:float(limit);
    if(!(x>=0 && x<=maxTarget) || blocked || (x>=33 && !pid))x=0;
    return x;
}
static bool expectedTune(float t,int maxTarget,int targetCap,int flags) {
    // At nominal 20 C, healthy sensor and PWM, the bed's independent
    // tune lower limit is strictly 33+.375; targetMax leaves 10 C margin.
    return flags==0 && t>33.375f && t<=maxTarget && t<=targetCap;
}
static void resetFixture(int cutoff){
    auto& b=heatedBedController;
    Printer::inhibit=false; Printer::blockAll=false; b.defect=b.decoupled=false; b.calibrated=b.sampleValid=true;
    assert(Printer::inactivity.setStepperTimeoutSeconds(1));
    Printer::inactivity.recordActivity(0);
    b.sensorType=3; b.pidMax=255; b.currentTemperatureC=20;
    autotuneIndex=255; autotuneAbortRequested=false;
    b.clearTargetTemperature();
    assert(b.setBedEmergencyCutoff(uint8_t(cutoff))==validByte(cutoff));
}
int main(){
    using P=PreheatProfiles;
    auto& b=heatedBedController;
    unsigned long transitionCases=0,targetCases=0,tuneCases=0,panelCases=0,storedCases=0;
    unsigned long lowerTargetDiff=0,lowerUiDiff=0,lowerStoredDiff=0,lowerTuneDiff=0;
    // Check the actual controller target limit for every owner-state transition.
    for(int before=0;before<256;++before)for(int after=0;after<256;++after){
        auto& limit=TemperatureController::bedLimit_;
        limit=BedTemperatureLimit{uint8_t(before)};
        const int monitor=before>=40&&before<=150?before:120;
        assert(limit.commissioned()==(validByte(before)?before:0));
        assert(limit.monitor()==monitor && b.maximumTargetC()==targetMax(before));
        assert(limit.publish(uint8_t(after))==validByte(after));
        assert(limit.commissioned()==(validByte(after)?after:0));
        assert(limit.monitor()==(after>=40&&after<=150?after:monitor));
        assert(b.maximumTargetC()==targetMax(after));
        ++transitionCases;
    }
    const float special[]={-std::numeric_limits<float>::infinity(),-0.0f,
        std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN(),
        32.999f,33.0f,33.375f,33.376f,139.999f,140.0f,140.001f,160.f,180.f};
    for(int raw=0;raw<256;++raw){
        resetFixture(raw);
        const int maxTarget=targetMax(raw);
        assert(b.maximumTargetC()==maxTarget && hot0.maximumTargetC()==270);
        for(int k=-8;k<=400+int(sizeof(special)/sizeof(*special));++k){
            const float request=k<=400?k*.5f:special[k-401];
            for(int flags=0;flags<5;++flags){
                resetFixture(raw);
                Printer::inhibit=flags==1; b.defect=flags==2; b.decoupled=flags==3; b.calibrated=flags!=4;
                const float expected=expectedTarget(request,maxTarget,180,flags>0&&flags<4,flags!=4);
                const float noLegacy=expectedTarget(request,maxTarget,150,flags>0&&flags<4,flags!=4);
                Extruder::setHeatedBedTemperature(request);
                assert(b.targetTemperatureC==expected);
                assert(expected==noLegacy);
                if(expected!=expectedTarget(request,maxTarget,80,flags>0&&flags<4,flags!=4))++lowerTargetDiff;
                ++targetCases;
                resetFixture(raw);
                Printer::inhibit=flags==1; b.defect=flags==2; b.decoupled=flags==3; b.pidMax=flags==4?0:255;
                const bool expectedPid=expectedTune(request,maxTarget,180,flags);
                assert(b.probeTune(request)==expectedPid);
                assert(expectedPid==expectedTune(request,maxTarget,150,flags));
                if(expectedPid!=expectedTune(request,maxTarget,80,flags))++lowerTuneDiff;
                ++tuneCases;
            }
        }
        // Model the current live target as a real previously admitted value;
        // the UI may lower/raise it but the setter remains final authority.
        for(int start=0;start<=maxTarget;++start)for(int inc : {-127,-10,-1,0,1,10,127}){
            resetFixture(raw);
            b.setTargetTemperature(float(start));
            const int before=int(b.targetTemperatureC);
            int next=before<33?(inc>0?33:0):before+inc;
            int noLegacy=lesser(next,maxTarget);
            if(noLegacy<33)noLegacy=0;
            const int oldLowerUi=lesser(next,lesser(maxTarget,80));
            next=lesser(next,lesser(maxTarget,160));
            if(next<33)next=0;
            editCurrentTemp(UI_ACTION_HEATED_BED_TEMP,inc);
            const float expected=expectedTarget(float(next),maxTarget,180,false,true);
            assert(b.targetTemperatureC==expected);
            assert(Printer::inactivity.stepperTimeoutExpired(10000U)==!(next!=before && expected>=33));
            assert(next==noLegacy);
            if(next!=(oldLowerUi<33?0:oldLowerUi))++lowerUiDiff;
            ++panelCases;
        }
    }
    // Complete signed live / unsigned persisted numeric domain (not a
    // transaction replay). Keep EEPROM address/field width independent.
    for(int raw=-32768;raw<=65535;++raw){
        const bool expected=raw==0 || (raw>=33 && raw<=140);
        assert(P::validStoredTemperature(raw,P::Heater::Bed)==expected);
        if(expected!=(raw==0 || (raw>=33 && raw<=80)))++lowerStoredDiff;
        ++storedCases;
    }
    for(int cap=0;cap<256;++cap){
        resetFixture(cap);
        P p;
        const int preference=140;
        assert(!p.readStored(P::Profile::B,{int16_t(preference),210}));
        const int effective=targetMax(cap);
        const bool changed=p.adjust(P::Profile::B,P::Heater::Bed,-1);
        const int next=effective<33?preference:lesser(preference-1,effective);
        assert(changed==(next!=preference) && p.get(P::Profile::B).bed==next);
        assert(p.get(P::Profile::B).hotend==210);
    }
    resetFixture(120); b.setTargetTemperature(100); HAL::duty[NUM_EXTRUDER]=180;
    assert(b.setBedEmergencyCutoff(40)); // lower cutoff revokes duty/target
    assert(b.targetTemperatureC==0 && HAL::duty[NUM_EXTRUDER]==0 && b.maximumTargetC()==30);
    Extruder::setHeatedBedTemperature(33); assert(b.targetTemperatureC==0);
    Extruder::setHeatedBedTemperature(29); assert(b.targetTemperatureC==29 && HAL::duty[NUM_EXTRUDER]==0);
    assert(b.setBedEmergencyCutoff(0)); assert(b.maximumTargetC()==0 && b.effectiveCutoffC()==40);
    assert(!b.setBedEmergencyCutoff(151)); assert(b.maximumTargetC()==0 && b.effectiveCutoffC()==40);
    resetFixture(120); autotuneIndex=NUM_EXTRUDER; HAL::duty[NUM_EXTRUDER]=90;
    Extruder::setHeatedBedTemperature(0);
    assert(autotuneAbortRequested && HAL::duty[NUM_EXTRUDER]==0);
    // The historical lower-cap counterexamples remain demonstrable with
    // independent literals; those separate restrictions were retired by owner.
    assert(lowerTargetDiff>0 && lowerTuneDiff>0 && lowerUiDiff>0 && lowerStoredDiff==60);
    for(int ch=0;ch<NUM_EXTRUDER;++ch){
        auto& hot=*tempController[ch];
        for(int start:{0,69,70,260,270})for(int inc:{-127,-1,0,1,127}){
            resetFixture(120);
            hot.setTargetTemperature(float(start));
            const int before=int(hot.targetTemperatureC);
            int next=before<70?(inc>0?70:0):before+inc;
            next=lesser(next,ch ? 265 : 270);
            if(next<70)next=0;
            editCurrentTemp(ch?UI_ACTION_EXTRUDER1_TEMP:UI_ACTION_EXTRUDER0_TEMP,inc);
            assert(hot.targetTemperatureC==next);
            assert(Printer::inactivity.stepperTimeoutExpired(10000U)==!(next!=before && next>=33));
        }
    }
    std::printf("CU-037 tools=%d transition=%lu target=%lu tune=%lu panel=%lu stored=%lu historical lower-cap diff(target,tune,ui,stored)=%lu,%lu,%lu,%lu\n",
        NUM_EXTRUDER,transitionCases,targetCases,tuneCases,panelCases,storedCases,
        lowerTargetDiff,lowerTuneDiff,lowerUiDiff,lowerStoredDiff);
}
"""

def main():
    with TemporaryDirectory(prefix="cu037-bed-") as directory:
        path = Path(directory)
        cpp = path / "domain.cpp"
        exe = path / "domain"
        cpp.write_text(prefix + methods + heating + suffix
                       + target + tune + bed + preheat
                       + "\nvoid editCurrentTemp(int action,int increment){switch(action){\n"
                       + panel + "\n}}\n" + checks, encoding="utf-8")
        for tools in (1, 2):
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", "-I", str(FW),
                            "-DMOTHERBOARD=DEVICE_TYPE_RF2000", f"-DNUM_EXTRUDER={tools}", str(cpp), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)
    # Full maintained-source candidate inventory for the integrator, including
    # raw source extractions. Do not mistake lexical hits for runtime calls.
    token = re.compile(r"\b(?:HEATED_BED_MAX_TEMP|UI_SET_MAX_HEATED_BED_TEMP)\b")
    files = 0
    production_hits = []
    for root in ("Repetier", "tests", "tools"):
        for path in sorted((ROOT / root).rglob("*")):
            if not path.is_file() or path.suffix not in (".h", ".hpp", ".cpp", ".c", ".ino", ".py", ".js", ".cjs", ".sh", ".cmake", ".txt") or path.resolve()==Path(__file__).resolve():
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            files += 1
            for index,line in enumerate(lines,1):
                if token.search(line):
                    print(f"CU-037 token {path.relative_to(ROOT)}:{index}: {line.strip()}", flush=True)
                    if root == "Repetier":
                        production_hits.append(f"{path.relative_to(ROOT)}:{index}")
    assert not production_hits, f"retired production cap references: {production_hits}"
    print(f"CU-037: {files} maintained source/tool/test text files inventoried; two actual-source commissioned-domain profiles passed", flush=True)

if __name__ == "__main__":
    main()
