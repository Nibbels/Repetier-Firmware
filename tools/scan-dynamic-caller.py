#!/usr/bin/env python3
"""Dynamic contact counterexamples through the real HBS caller and save path.

Reuses scan-scaled-caller's exact-source extraction, candidate request caps and
publication assertions. Replaces its static plant and driver, never production
source. Uses real RF.cpp dispatch exclusion, StrainGauge, ScanProbe and HBS.
The ADC has a finite rectangular aperture; mechanics/noise remain uncalibrated
sensitivity inputs. Z pulses advance physical time; XY has an explicit
requested-rate control. Homing reference changes are instantaneous, with an
optional homing wait. Actual mesh
preparation, coordinate validation and save admission are used; sector writes
copy the grid to test memory. RF1000 default single-extruder extents exercise
padding, with a 13-by-13 host matrix. Thermal transformation is not exercised.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("scaled_caller", ROOT / "tools/scan-scaled-caller.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
replace = base.replace


STATE = r'''
static ScanDynamic::Config callerConfig;
static ScanDynamic::Plant callerPlant(callerConfig,0,-500);
static ScanDynamic::Aperture callerAdc;
static uint64_t callerElapsedUs=0,callerMotionUs=0,callerHomingUs=0,callerXYUs=0;
static unsigned callerStepUs=200,callerHomeWaitMs=0,callerSeed=41;
static double callerHomeShiftUm=0,callerAdcStartedMs=0,callerAdcDurationMs=125;
static double callerWaveAmplitude=0,callerWaveOnsetMs=0,callerWavePeriodMs=1700;
static double callerIdleAt=-1,callerPreparedAt=-1,callerSavedAt=-1,callerReloadedAt=-1;
static unsigned callerRetries=0,callerDeferrals=0,callerRevisits=0,callerSaveCalls=0;
static unsigned callerSaturations=0,callerAccepted=0;
static bool callerCheckedCode=false;
static bool callerTimedXY=false;
static int16_t callerCode=0;
static long callerSavedGrid[10][10]{};
struct CallerObservation { double time,actual,freeSurface,force,truth; };
static CallerObservation callerPending{};
struct CallerCommit {
    int x,y; long z; double commitMs,homeUm; bool missing;
    CallerObservation observation;
};
static std::vector<CallerCommit> callerCommits;
static void callerAdvanceUs(uint64_t us);
static void callerPump();
static void callerHomeWait();
static void callerXYWait(float dx,float dy,float feedrate);
'''

PLANT = r'''
static double researchPhysicalZ() { return callerPlant.actualZ(); }
static double researchTruth() {
    return researchSurface((Printer::xyMotor[X_AXIS]-100)/100.,
                           (Printer::xyMotor[Y_AXIS]-100)/100.);
}
static void researchObserveLoad() {
    researchPeak=std::max(researchPeak,callerPlant.peakForce());
    if(!researchPoints.empty() && !meshPrepared)
        researchRepeatPeak=std::max(researchRepeatPeak,callerPlant.force());
}
static void researchPath(int32_t x,int32_t y,int32_t dx,int32_t dy) {
    if(!dx && !dy) return;
    // This diagnostic cohort uses a flat true bed; XY timing is a control.
    assert(researchShape=="flat");
    const double peak=std::max(researchSurface((x-100)/100.,(y-100)/100.),
        researchSurface((x+dx-100)/100.,(y+dy-100)/100.));
    const double gap=researchPhysicalZ()-peak;
    researchMinGapUm=std::min(researchMinGapUm,gap);
    researchCrossings+=gap<=0;
}
static double callerWave(double time) {
    return time<callerWaveOnsetMs ? 0 : callerWaveAmplitude*
        std::sin(6.2831853071795864769*(time-callerWaveOnsetMs)/callerWavePeriodMs);
}
static double callerWaveMean(double start,double duration) {
    const double begin=std::max(start,callerWaveOnsetMs),end=start+duration;
    if(end<=begin || callerWaveAmplitude==0) return 0;
    const double omega=6.2831853071795864769/callerWavePeriodMs;
    return callerWaveAmplitude*2*std::sin(omega*((begin+end)/2-callerWaveOnsetMs))*
        std::sin(omega*(end-begin)/2)/(omega*duration);
}
int16_t probeDigits() {
    const double raw=callerPlant.signal()+callerWave(callerPlant.timeMs());
    return int16_t(std::max(-32768.,std::min(32767.,std::round(raw))));
}
static void researchWitnessInputChange() {
    // This is a geometric-overlap witness, not a constant-signal assumption:
    // relaxation, drift and noise keep evolving inside accepted apertures.
    if(callerAdc.active() && !researchApertures.empty() && !researchApertures.back().changed) {
        researchApertures.back().changed=true;
        ++researchChangedApertures;
    }
    callerPlant.moveTo(1000.*Printer::zMotion.scanSteps()/Printer::stepsPerMm(Z_AXIS)+researchHomeUm);
    callerPlant.setSurface(researchTruth());
    researchObserveLoad();
}
static void researchAcceptAperture(uint32_t startedAtMs) {
    auto aperture=std::find_if(researchApertures.rbegin(),researchApertures.rend(),
        [=](const ResearchAperture& value) { return value.startedAtMs==startedAtMs; });
    assert(aperture!=researchApertures.rend() && !aperture->changed);
    StrainGauge::Sample sample{};
    assert(Printer::strainGauge.history(0,sample));
    assert(sample.startedAtMs==startedAtMs && sample.rawDigits==aperture->input);
    if(!aperture->accepted) {
        aperture->accepted=true; ++callerAccepted;
    }
}
static void callerAdvanceUs(uint64_t us) {
    callerAdc.advance(callerPlant,us/1000.);
    callerElapsedUs+=us;
    HAL::now=uint32_t(callerElapsedUs/1000);
    researchObserveLoad();
}
static void callerPump() {
    Printer::strainGauge.service(HAL::now,Calibration::scanPressure.conversionMode(HAL::now));
    // Real RF.cpp refuses reentrant scan/pressure dispatch during a move.
    handleScanWorkTasks(false);
}
static void callerHomeWait() {
    for(unsigned i=0;i<callerHomeWaitMs;++i) {
        callerAdvanceUs(1000); callerHomingUs+=1000; callerPump();
    }
}
static void callerXYWait(float dx,float dy,float feedrate) {
    if(!callerTimedXY || (!dx && !dy)) return;
    assert(feedrate>0 && Calibration::scanSession.dispatching());
    // Queue calls provide mm and mm/s. No acceleration or planner model is
    // implied. Flat truth makes the continuous XY route mechanically neutral;
    // every aperture overlapping its duration is still marked as moving.
    uint64_t remaining=uint64_t(std::llround(1000000.*std::hypot(double(dx),double(dy))/feedrate));
    while(remaining) {
        researchWitnessInputChange();
        const uint64_t dt=std::min(remaining,uint64_t(1000));
        callerAdvanceUs(dt); callerXYUs+=dt; remaining-=dt;
        callerPump();
    }
}
'''

TWI = r'''
#define I2C_ADDRESS_STRAIN_GAUGE 0x49
static int constrain(uint8_t value,int low,int high) { return std::max(low,std::min(high,int(value))); }
static bool researchChecked=false;
TwiTransfer* TwiTransfer::active_=nullptr;
bool TwiTransfer::write(uint8_t address,const uint8_t* bytes,uint8_t count,uint32_t now) {
    assert(address==I2C_ADDRESS_STRAIN_GAUGE && count==1 && !active_);
    active_=this;
    state_=Printer::strainGauge.disconnected ? State::Error : State::Done;
    if(state_==State::Error) return true;
    if(bytes[0]==0x9c) {
        assert(!callerAdc.active());
        ++researchConversions;
        callerAdcStartedMs=callerPlant.timeMs();
        callerAdc.start(callerPlant,callerAdcDurationMs);
        callerCheckedCode=false;
        researchApertures.emplace_back(now,now+uint32_t(std::ceil(callerAdcDurationMs)),0);
        researchChecked=false;
    } else assert(bytes[0]==0x1c);
    return true;
}
bool TwiTransfer::read(uint8_t address,uint8_t count,uint32_t) {
    assert(address==I2C_ADDRESS_STRAIN_GAUGE && count==3 && !active_);
    active_=this;
    state_=Printer::strainGauge.disconnected ? State::Error : State::Done;
    if(state_==State::Error) return true;
    const bool ready=!callerAdc.active();
    if(ready && callerAdc.ready() && !callerCheckedCode) {
        // Add the external, explicitly timed wave before the one quantizer.
        const double raw=callerAdc.unquantized()+callerWaveMean(callerAdcStartedMs,callerAdcDurationMs);
        const double rounded=std::round(raw);
        callerSaturations+=rounded < -32768 || rounded > 32767;
        callerCode=int16_t(std::max(-32768.,std::min(32767.,rounded)));
        assert(!researchApertures.empty());
        researchApertures.back().input=callerCode;
        callerCheckedCode=true;
    }
    const uint16_t value=ready && researchChecked && callerAdc.ready() ? uint16_t(callerCode) : 0x8000;
    bytes_[0]=value>>8; bytes_[1]=value&255; bytes_[2]=ready ? 0x1c : 0x9c;
    researchChecked=ready;
    return true;
}
void TwiTransfer::service(uint32_t) { if(busy()) active_=nullptr; }
#include "research-gauge.inc"
'''

MOVE = r'''
bool moveZ(long distance) {
    assertCellNotPublishedBeforeRetreat(distance);
    assert(distance && Calibration::scanSession.dispatching());
    if(distance<0) {
        assert(!eMotorPowered && !Printer::strainGauge.disconnected);
        assert(!moved || int32_t(acceptedAt-lastMoveAt)>0);
        ++negativeMoves;
    }
    const int sign=distance>0 ? 1 : -1;
    const unsigned count=unsigned(std::abs(distance));
    for(unsigned i=0;i<count;++i) {
        const uint32_t before=HAL::now;
        callerAdvanceUs(callerStepUs); callerMotionUs+=callerStepUs;
        Printer::zMotion.position+=sign;
        researchTravelUm+=1000./Printer::stepsPerMm(Z_AXIS);
        researchWitnessInputChange();
        if(HAL::now!=before) callerPump();
    }
    lastMoveAt=HAL::now; moved=true;
    return true;
}
'''

DISPATCH = r'''
bool heatBedScanRunning() { return heatBedScan.active(); }
namespace Calibration {
bool zOffsetScanRunning() { return false; }
void tickZOffsetScan() { assert(false); }
void tickHeatBedScan() { heatBedScan.tick(); }
void discardHeatBedScan() { heatBedScan.discard(); }
void discardZOffsetScan() {}
}
#include "research-dispatch.inc"
'''

MESH_IO = r'''
static void reportBedMeshField(const char*,long,int,int) {}
static const char* meshSizeLabel(uint8_t) { return "size"; }
static void printBedMeshMessage(const char*) {}
static void reportInvalidMeshCoordinates() {}
static void reportMeshWriteFailure() {}
#include "research-mesh-admission.inc"
// Only the hardware sector write is replaced. The production preparation and
// saveSector predicates run against the same cells that HBS committed.
bool WorkingBedMesh::writeSector(unsigned int address,bool clear) {
    assert(!clear && address==EEPROM_SECTOR_SIZE*2 && meshPrepared);
    assert(format()==EEPROM_FORMAT && lastIndex_[X_AXIS]==12 && lastIndex_[Y_AXIS]==12);
    assert(cells_[12][0]==Printer::axisLengthMm(X_AXIS));
    assert(cells_[0][12]==Printer::axisLengthMm(Y_AXIS));
    for(int x=0;x<10;++x) for(int y=0;y<10;++y) callerSavedGrid[x][y]=cells_[x+2][y+2];
    return true;
}
'''

DRIVER = r'''
int main(int argc,char** argv) {
    // scenario, K digits/um, policy, wave onset ms, seed, homing wait ms,
    // explicit post-first-home reference shift um, timed XY control.
    // No event-triggered noise.
    assert(argc==9);
    researchCase=argv[1]; researchShape="flat";
    researchStiffness=1000*std::atof(argv[2]); researchPolicy=std::atoi(argv[3]);
    callerWaveOnsetMs=std::atof(argv[4]); callerSeed=unsigned(std::atoi(argv[5]));
    callerHomeWaitMs=unsigned(std::atoi(argv[6])); callerHomeShiftUm=std::atof(argv[7]);
    callerTimedXY=std::atoi(argv[8])!=0;
    researchPhaseUm=.390625;
    Printer::axisStepsPerMM[Z_AXIS]=1280;
    const float calibration=Printer::stepsPerMm(Z_AXIS);
    scanSettings.fastApproachSteps=short(calibration*heatBedScanUpFastMm);
    scanSettings.slowApproachSteps=short(calibration*heatBedScanUpSlowMm);
    scanSettings.slowRetreatSteps=short(calibration*heatBedScanDownSlowMm);
    scanSettings.fastRetreatSteps=short(calibration*researchRetreatMm);
    scanSettings.maxTravelSteps=short(calibration*researchOvertravelMm);
    scanSettings.fastStepDelayMs=heatBedScanFastStepDelayMs;
    scanSettings.slowStepDelayMs=heatBedScanSlowStepDelayMs;
    scanSettings.idleDelayMs=heatBedScanIdleDelayMs;
    scanSettings.contactPressureDelta=heatBedScanContactPressureDelta;
    scanSettings.retryPressureDelta=heatBedScanRetryPressureDelta;
    scanSettings.pressureReadCount=heatBedScanPressureReads;
    scanSettings.pressureReadDelayMs=heatBedScanPressureReadDelayMs;
    scanSettings.pressureTolerance=heatBedScanPressureTolerance;
    scanSettings.idlePressureMin=heatBedScanIdlePressureMin;
    scanSettings.idlePressureMax=heatBedScanIdlePressureMax;
    Printer::axisStepsPerMM[X_AXIS]=Printer::axisStepsPerMM[Y_AXIS]=5;
    scanSettings.x.maxPositionSteps=scanSettings.y.maxPositionSteps=1000;
    largeGrid=true;
    callerConfig.baselineDigits=500;
    callerConfig.stiffnessDigitsPerUm=researchStiffness/1000.;
    callerConfig.seed=callerSeed;
    if(researchCase=="wave") callerWaveAmplitude=12;
    else if(researchCase=="drift+") callerConfig.driftDigitsPerSecond=4;
    else if(researchCase=="drift-") callerConfig.driftDigitsPerSecond=-4;
    else if(researchCase=="noise") { callerConfig.noiseAmplitude=8; callerConfig.noiseBinMs=73; }
    else if(researchCase=="relax73") { callerConfig.relaxedFraction=.5; callerConfig.tauMs=73; }
    else if(researchCase=="combined") {
        callerConfig.relaxedFraction=.65; callerConfig.tauMs=137;
        callerConfig.backlashUm=1.5; callerConfig.driftDigitsPerSecond=1;
        callerConfig.noiseAmplitude=4; callerConfig.noiseBinMs=37;
    } else assert(researchCase=="elastic");
    // The wave integral has a fixed physical-time onset and independent checks.
    if(callerWaveAmplitude) {
        assert(callerWaveMean(callerWaveOnsetMs-200,100)==0);
        assert(std::abs(callerWaveMean(callerWaveOnsetMs,callerWavePeriodMs))<1e-10);
        const double whole=callerWaveMean(callerWaveOnsetMs-50,175)*175;
        const double split=callerWaveMean(callerWaveOnsetMs,125)*125;
        assert(std::abs(whole-split)<1e-10);
    }
    callerPlant=ScanDynamic::Plant(callerConfig,0,researchTruth());
    assert(workingMesh.selectSlot(2));
    Printer::strainGauge.begin(HAL::now);
    heatBedScan.startOrCancel(HeatBedScanMode::Standard);
    uint32_t dispatchAt=0;
    while(heatBedScan.active() && callerElapsedUs<2000000000ULL) {
        Printer::strainGauge.service(HAL::now,Calibration::scanPressure.conversionMode(HAL::now));
        const bool tickDue=int32_t(HAL::now-dispatchAt)>=0;
        if(tickDue) dispatchAt=HAL::now+10;
        handleScanWorkTasks(tickDue);
        callerAdvanceUs(1000);
    }
    const bool timedOut=heatBedScan.active();
    unsigned falseCells=0,validCells=0;
    double maxError=0,maxGap=0,finalFrameError=0;
    for(const auto& event:callerCommits) {
        if(event.missing) continue;
        ++validCells;
        const double error=1000.*event.z/calibration+event.homeUm-event.observation.truth;
        const double gap=event.observation.actual-event.observation.freeSurface;
        maxError=std::max(maxError,std::abs(error)); maxGap=std::max(maxGap,gap);
        finalFrameError=std::max(finalFrameError,std::abs(1000.*event.z/calibration+researchHomeUm-event.observation.truth));
        falseCells+=gap>20;
    }
    if(meshSaved) {
        assert(!timedOut && aborted==ScanAbort::None && completed==1 && validCells==100 && callerSaveCalls==1);
        assert(unpublishedRetreats==100 && callerAccepted>0);
        for(const auto& p:researchPoints) assert(callerSavedGrid[p.x][p.y]==p.z);
    } else assert(!completed && !callerSaveCalls);
    std::printf("{\"status\":\"%s\",\"abort\":%d,\"elapsed_ms\":%.3f,\"motion_ms\":%.3f,\"homing_wait_ms\":%.3f,\"xy_motion_ms\":%.3f,"
        "\"adc\":%u,\"accepted_apertures\":%u,\"moves_down\":%u,\"caps\":%u,\"homes_z\":%u,\"retry_homes\":%u,"
        "\"deferrals\":%u,\"revisits\":%u,\"raw_cells\":%u,\"false_raw_cells\":%u,\"saved\":%d,\"false_saved_cells\":%u,"
        "\"max_error_um\":%.9f,\"max_gap_um\":%.9f,\"final_frame_error_um\":%.9f,\"peak_force_digits\":%.9f,"
        "\"saturations\":%u,\"traverse_crossings\":%u,\"min_traverse_gap_um\":%.9f,\"initial_idle_at_ms\":%.3f,"
        "\"prepared_at_ms\":%.3f,\"saved_at_ms\":%.3f,\"reloaded_at_ms\":%.3f,\"commits\":[",
        timedOut?"harness-timeout":meshSaved?"saved":"aborted",int(aborted),callerElapsedUs/1000.,callerMotionUs/1000.,callerHomingUs/1000.,callerXYUs/1000.,
        researchConversions,callerAccepted,negativeMoves,researchCaps,homedZ,callerRetries,
        callerDeferrals,callerRevisits,validCells,falseCells,meshSaved,meshSaved?falseCells:0,
        maxError,maxGap,finalFrameError,callerPlant.peakForce(),callerSaturations,researchCrossings,researchMinGapUm,
        callerIdleAt,callerPreparedAt,callerSavedAt,callerReloadedAt);
    for(unsigned i=0;i<callerCommits.size();++i) {
        const auto& c=callerCommits[i];const auto& p=c.observation;
        std::printf("%s{\"x\":%d,\"y\":%d,\"z_steps\":%ld,\"missing\":%s,\"commit_ms\":%.3f,\"home_um\":%.9f,"
            "\"measured_ms\":%.3f,\"truth_um\":%.9f,\"actual_um\":%.9f,\"free_surface_um\":%.9f,\"force_digits\":%.9f}",
            i?",":"",c.x,c.y,c.z,c.missing?"true":"false",c.commitMs,c.homeUm,p.time,p.truth,p.actual,p.freeSurface,p.force);
    }
    std::puts("]}");
}
'''


def install_adaptation():
    original_fixture = base.fixture
    original_probe = base.instrument_probe
    original_hbs = base.instrument_hbs
    base.STATE = replace(base.STATE,"static unsigned researchAcceptedApertures = 0, researchChangedApertures = 0;",
                         "static unsigned researchChangedApertures = 0;")
    base.STATE = replace(base.STATE,"static unsigned researchAcceptedWithNextFlight = 0;", "")
    base.STATE = replace(base.STATE,"static bool researchRetried = false, researchPending = false, researchRetreated = false;",
                         "static bool researchPending = false, researchRetreated = false;")
    base.STATE += STATE
    base.PLANT, base.TWI, base.DRIVER = PLANT, TWI, ""

    def probe(source):
        source = original_probe(source)
        return replace(source, "researchPending=true; researchRetreated=false; researchPendingZ=measuredZ_;",
                       "researchPending=true; researchRetreated=false; researchPendingZ=measuredZ_;\n"
                       "            callerPending={callerPlant.timeMs(),callerPlant.actualZ(),callerPlant.freeSurface(),callerPlant.force(),researchTruth()};")

    def hbs(source):
        source = original_hbs(source)
        source = replace(source, "    phase_ = Phase::InitializeGrid;", "    callerIdleAt=callerPlant.timeMs();\n    phase_ = Phase::InitializeGrid;")
        source = replace(source, "void HeatBedScan::retryHomeY() {", "void HeatBedScan::retryHomeY() {\n    ++callerRetries;")
        source = replace(source, "            Calibration::scanProbe.forgetPreviousPoint();\n            phase_ = Phase::ArmPointRetries;",
                         "            Calibration::scanProbe.forgetPreviousPoint();\n            ++callerRevisits;\n            phase_ = Phase::ArmPointRetries;")
        return replace(source, "    BedMesh::recordScanPoint(xIndex_, yIndex_, int16_t(mm), z);", r'''
    const bool missing=z==BedMesh::missingScanPoint;
    callerDeferrals+=missing;
    callerCommits.push_back({xIndex_-2,yIndex_-2,z,callerPlant.timeMs(),researchHomeUm,missing,
                            missing?CallerObservation{}:callerPending});
    BedMesh::recordScanPoint(xIndex_, yIndex_, int16_t(mm), z);''')

    def fixture(source):
        source = original_fixture(source)
        source = '#include "scan-dynamic-plant.h"\nvoid handleScanWorkTasks(bool tickDue);\n' + source
        source = replace(source,"unsigned finalNoiseStart = 0;", "")
        source = replace(source, "COMPENSATION_MESH_MAX_X = 12, COMPENSATION_MESH_MAX_Y = 12",
                         "COMPENSATION_MESH_MAX_X = 13, COMPENSATION_MESH_MAX_Y = 13")
        board=(ROOT/"Repetier/RF1000.h").read_text()
        assert re.search(r"^#define NUM_EXTRUDER 1 ",board,re.M)
        length_x=re.search(r"#else\n#define X_MAX_LENGTH_PRINT (\d+)",board).group(1)
        length_y=re.search(r"^#define Y_MAX_LENGTH (\d+)",board,re.M).group(1)
        source = replace(source, "namespace Printer {", "namespace Printer {\nbool blockAll=false;\n" +
            "struct { bool meshTransferPending() const { return false; } void finishMeshTransfer() { assert(false); } } zOffset;\n" +
            f"float axisLengthMm(uint8_t axis) {{ assert(axis==X_AXIS || axis==Y_AXIS); return axis==X_AXIS ? {length_x} : {length_y}; }}")
        source = replace(source, "namespace EEPROM { bool settingsReady(){return true;} }",
                         "namespace EEPROM { bool settingsReady(){return true;} bool storeManualZOffset(bool) { assert(false); return false; } }")
        source = replace(source,"bool queueRelativeMMCoordinates(float x, float y, float z, float e, float, bool wait, bool endstop) {",
                         "bool queueRelativeMMCoordinates(float x, float y, float z, float e, float feedrate, bool wait, bool endstop) {")
        source = replace(source,"    researchBeforeXY(xyMotor[X_AXIS],xyMotor[Y_AXIS],dx,dy);",
                         "    researchBeforeXY(xyMotor[X_AXIS],xyMotor[Y_AXIS],dx,dy);\n    callerXYWait(x,y,feedrate);")
        source = replace(source, '        if(researchCase=="retry" && homedZ==2) researchHomeUm=20;',
                         "        if(homedZ>1) researchHomeUm=callerHomeShiftUm;")
        source = replace(source, "}\nvoid disableAllSteppersNow()", "    callerHomeWait();\n}\nvoid disableAllSteppersNow()")
        first = source.index("bool moveZ(long distance) {")
        last = source.index("void updateDigitCompensation", first)
        source = source[:first] + MOVE + source[last:]
        first = source.index("char WorkingBedMesh::prepareGrid() {")
        last = source.index("void WorkingBedMesh::report(char) const {}",first)
        source = source[:first] + MESH_IO + source[last:]
        source = replace(source, "    ++loaded;", "    ++loaded; callerReloadedAt=callerPlant.timeMs();")
        first = source.index("bool WorkingBedMesh::saveSector(unsigned int address) {")
        last = source.index("bool WorkingBedMesh::selectSlot(char slot) {",first)
        source = source[:first] + source[last:]
        source = replace(source, '#include "heat-bed-scan-firmware.inc"', '#include "heat-bed-scan-firmware.inc"\n' + DISPATCH)
        return source + DRIVER

    base.instrument_probe, base.instrument_hbs, base.fixture = probe, hbs, fixture


def cases(quick=False):
    scenarios = [("elastic",0),("wave",0),("wave",20000),("relax73",0),
                 ("drift+",0),("drift-",0),("noise",0),("combined",0)]
    if quick: scenarios = [("elastic",0),("wave",20000)]
    rows = [dict(scenario=s,stiffness=k,wave_onset_ms=onset,seed=41,home_wait_ms=0,home_shift_um=0,timed_xy=0)
            for s,onset in scenarios for k in ((65.536,) if quick else (65.536,131.072))]
    if not quick:
        rows += [dict(scenario="wave",stiffness=65.536,wave_onset_ms=onset,seed=41,home_wait_ms=1000,home_shift_um=0,timed_xy=0)
                 for onset in (0,20000)]
    rows += [dict(scenario=s,stiffness=65.536,wave_onset_ms=onset,seed=41,home_wait_ms=0,home_shift_um=0,timed_xy=1)
             for s,onset in ([("wave",20000)] if quick else [("wave",0),("wave",20000),("noise",0)])]
    return rows


def validate_result(row, parameters):
    assert row["status"] != "harness-timeout", row
    if parameters["scenario"] == "elastic":
        assert row["saved"] and row["false_saved_cells"] == 0 and row["max_error_um"] <= 1, row


def main(policy_ids=(0, 1, 2)):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick",action="store_true")
    parser.add_argument("--output-dir",type=Path,required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    install_adaptation()
    faults={0:"None",1:"Canceled"}
    faults.update({int(value):name for name,value in re.findall(
        r"X\((\w+),\s*(\d+),",(ROOT/"Repetier/CalibrationScan.h").read_text())})
    rows = []
    with TemporaryDirectory(prefix="rfx-dynamic-caller-") as temporary:
        path=Path(temporary)
        runtime=(ROOT/"Repetier/RF.cpp").read_text()
        (path/"research-dispatch.inc").write_text(runtime[runtime.index("bool isAnyScanRunning("):runtime.index("void handleStartStandby(")])
        grid=(ROOT/"Repetier/BedMeshGrid.h").read_text()
        interpolation=(ROOT/"Repetier/BedMeshInterpolation.h").read_text()
        storage=(ROOT/"Repetier/BedMeshStorage.h").read_text()
        geometry=interpolation[interpolation.index("inline float WorkingBedMesh::coordinateSteps("):interpolation.index("MeshSpan WorkingBedMesh::span(")]
        preparation=grid[grid.index("char WorkingBedMesh::prepareGrid() {"):grid.index("bool WorkingBedMesh::shiftFits(")]
        preparation=replace(preparation,"    cells_[0][0] = EEPROM_FORMAT;",
                            "    cells_[0][0] = EEPROM_FORMAT;\n    meshPrepared=true; callerPreparedAt=callerPlant.timeMs();")
        admission=storage[storage.index("bool WorkingBedMesh::saveSector("):storage.index("bool WorkingBedMesh::saveSlot(")]
        admission=replace(admission,"    return true;", "    meshSaved=true; ++callerSaveCalls; callerSavedAt=callerPlant.timeMs();\n    return true;")
        (path/"research-mesh-admission.inc").write_text(geometry+preparation+admission)
        binary=base.build(path)
        with (args.output_dir/"caller-results.jsonl").open("w") as output:
            for case_id,parameters in enumerate(cases(args.quick)):
                for policy in policy_ids:
                    p=parameters
                    values=[p["scenario"],p["stiffness"],policy,p["wave_onset_ms"],p["seed"],p["home_wait_ms"],p["home_shift_um"],p["timed_xy"]]
                    run=subprocess.run([str(binary),*map(str,values)],text=True,capture_output=True,timeout=60)
                    if run.returncode: raise RuntimeError(f"{values}: {run.stderr}\n{run.stdout}")
                    row=json.loads(run.stdout.strip().splitlines()[-1])
                    row.update(p,case_id=case_id,policy=base.POLICIES[policy])
                    row["abort_name"]=faults[row["abort"]]
                    for commit in row["commits"]:
                        if commit["missing"]:
                            for key in ("measured_ms","truth_um","actual_um","free_surface_um","force_digits"):
                                commit[key]=None
                            commit.update(error_um=None,gap_um=None)
                        else:
                            commit["error_um"]=1000*commit["z_steps"]/1280+commit["home_um"]-commit["truth_um"]
                            commit["gap_um"]=commit["actual_um"]-commit["free_surface_um"]
                    if row["raw_cells"]==0:
                        for key in ("max_error_um","max_gap_um","final_frame_error_um"): row[key]=None
                    output.write(json.dumps(row,sort_keys=True)+"\n");output.flush();rows.append(row)
                    print(json.dumps({k:v for k,v in row.items() if k!="commits"},sort_keys=True),flush=True)
                    validate_result(row, p)
    inputs=("tools/scan-dynamic-caller.py","tools/scan-scaled-caller.py","tests/scan-dynamic-plant.h",
            "tests/heat-bed-scan.cpp","Repetier/HeatBedScan.cpp","Repetier/ScanProbe.cpp","Repetier/StrainGauge.cpp",
            "Repetier/RF.cpp","Repetier/ScanSettings.cpp","Repetier/RF1000.h","Repetier/BedMeshGrid.h",
            "Repetier/BedMeshInterpolation.h","Repetier/BedMeshStorage.h","Repetier/BedMesh.cpp",
            "Repetier/BedMesh.h","Repetier/BedMeshState.h","Repetier/CalibrationScan.h","Repetier/ScanSettings.h",
            "Repetier/ScanProbe.h","Repetier/ScanApproachBudget.h","Repetier/StrainGauge.h","Repetier/TwiTransfer.h","Repetier/PressureMeasurement.h",
            "Repetier/DiagnosticHistory.h","tests/scan-traverse-plant.h")
    raw=args.output_dir/"caller-results.jsonl"
    manifest=dict(source_commit=os.environ.get("GITHUB_SHA","local-diagnostic"),trials=len(rows),quick=args.quick,
                  compiler_version=subprocess.check_output([os.environ.get("CXX","c++"),"--version"],text=True).splitlines()[0],
                  results_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
                  input_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs},
                  fixed_model=dict(steps_per_mm=1280,surface_um=-499.609375,baseline_digits=500,
                                   aperture_ms=125,polarity=-1,z_step_us=200,start_lift_mm=1,
                                   xy_homing_feedrate_mm_s=60,stiffness_unit="digits/um",false_contact_gap_um=20),
                  scenario_parameters=dict(elastic={},wave=dict(amplitude_digits=12,period_ms=1700),
                      relax73=dict(relaxed_fraction=.5,tau_ms=73),
                      **{"drift+":dict(digits_per_second=4),"drift-":dict(digits_per_second=-4)},
                      noise=dict(amplitude_digits=8,bin_ms=73),
                      combined=dict(relaxed_fraction=.65,tau_ms=137,play_um=1.5,
                                    drift_digits_per_second=1,noise_amplitude_digits=4,noise_bin_ms=37)),
                  limitations=["Uncalibrated SLS/play/noise; rectangular aperture not exact chip filter identification",
                               "Actual HBS/probe/acquisition/dispatcher/mesh preparation/coordinate validation/save admission; mocked sector write and reload I/O",
                               "13x13 host matrix permits real padding of the 20..200 mm raw grid to extracted RF1000 single-extruder extents",
                               "Start lift 1 mm and XY feedrate 60 mm/s are inherited fixture settings, not asserted machine defaults",
                               "Constant-rate Z pulses; XY timing is either zero or distance/requested feedrate without acceleration; optional hold follows every homeAxis invocation, while homing reference jumps are instantaneous",
                               "No thermal, inertia, ISR jitter, actual endstop or physical hardware qualification",
                               "Raw commits before later abort remain evidence, not saved mesh data"])
    (args.output_dir/"caller-summary.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    print(f"Retained {len(rows)} full-caller cases; SHA256 {manifest['results_sha256']}")


if __name__=="__main__":
    main()
