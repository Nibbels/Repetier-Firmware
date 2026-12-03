#!/usr/bin/env python3
"""Physical-unit landing candidates through the actual HBS caller and ADC.

Research only. Extracts the canonical HBS fixture without changing it. The
linear plant is independent of the probe, with fractional contact positions.
Z/XY/homing are instantaneous; elapsed time measures ADC/caller scheduling,
not printer scan duration. Real StrainGauge acquisition is exercised, but
accepted conversions are asserted free of motion/XY/home changes throughout
their aperture (dynamic physics is a separate test).
The canonical fixture still mocks mesh preparation/thermal transformation.
"""
import csv
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"
TESTS = ROOT / "tests"
POLICIES = ("old", "um12.5", "um25", "fine3", "fine6")


def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


GAUGE_ADAPTER = r'''
#include "StrainGauge.h"
static unsigned researchConversions = 0;
struct ResearchGauge : StrainGauge {
    bool disconnected = false;
    uint32_t latestStart() const {
        Sample sample{}; assert(history(0, sample)); return sample.startedAtMs;
    }
    unsigned conversionsStarted() const { return researchConversions; }
    // Keep the uncalled canonical driver well-formed; research uses real service.
    void service(uint32_t now, int16_t, TriggerMode mode) { StrainGauge::service(now, mode); }
    using StrainGauge::service;
};
'''

STATE = r'''
static std::string researchCase, researchShape;
static int researchPolicy = 0;
static double researchPhaseUm = 0, researchStiffness = 131072;
static double researchHomeUm = 0, researchPeak = 0, researchRepeatPeak = 0, researchTravelUm = 0;
static double researchMinGapUm = 1e9;
static unsigned researchFrame = 0, researchAnchorFrame = 0, researchCaps = 0;
static unsigned researchThermalCaps = 0, researchCrossings = 0;
static unsigned researchFineApproaches = 0, researchFineReleases = 0;
struct ResearchAperture {
    uint32_t startedAtMs, readyAtMs;
    int16_t input;
    bool changed = false, accepted = false;
    ResearchAperture(uint32_t start, uint32_t ready, int16_t value)
        : startedAtMs(start), readyAtMs(ready), input(value) {}
};
static std::vector<ResearchAperture> researchApertures;
static unsigned researchAcceptedApertures = 0, researchChangedApertures = 0;
static unsigned researchAcceptedWithNextFlight = 0;
static void researchWitnessInputChange();
static void researchAcceptAperture(uint32_t startedAtMs);
static bool researchRetried = false, researchPending = false, researchRetreated = false;
static long researchPendingZ = 0;
struct ResearchPoint { int x,y; long z; double truthUm,homeUm; };
static std::vector<ResearchPoint> researchPoints;
static double researchSurface(double x, double y) {
    double z = -500 + researchPhaseUm;
    if (researchShape == "rising") z += 8*(x-4.5) + 10*(y-4.5);
    if (researchShape == "saddle") z += 2*(x-4.5)*(y-4.5);
    return z;
}
'''

PLANT = r'''
static double researchPhysicalZ() {
    return 1000. * Printer::zMotion.scanSteps() / Printer::stepsPerMm(Z_AXIS) + researchHomeUm;
}
static double researchTruth() {
    return researchSurface((Printer::xyMotor[X_AXIS]-100)/100.,
                           (Printer::xyMotor[Y_AXIS]-100)/100.);
}
static void researchObserveLoad() {
    const double load=std::max(0., researchTruth()-researchPhysicalZ()) * researchStiffness / 1000.;
    researchPeak = std::max(researchPeak,load);
    if(!researchPoints.empty() && !meshPrepared) researchRepeatPeak=std::max(researchRepeatPeak,load);
}
static void researchPath(int32_t x, int32_t y, int32_t dx, int32_t dy) {
    if (!dx && !dy) return;
    const double x0=(x-100)/100., y0=(y-100)/100.;
    const double u=dx/100., v=dy/100.;
    const auto surface=[&](double t) { return researchSurface(x0+t*u,y0+t*v); };
    double peak=std::max(surface(0),surface(1));
    if(researchShape=="saddle" && u*v<0) {
        const double t=-((x0-4.5)*v+(y0-4.5)*u)/(2*u*v);
        if(t>0 && t<1) peak=std::max(peak,surface(t));
    }
    const double gap=researchPhysicalZ()-peak;
    researchMinGapUm=std::min(researchMinGapUm,gap);
    researchCrossings += gap <= 0;
}
int16_t probeDigits() {
    researchObserveLoad();
    double raw=500-std::max(0.,researchTruth()-researchPhysicalZ())*researchStiffness/1000.;
    // Unstable unloaded baseline: actual HBS defers then revisits this cell.
    if(researchCase=="defer" && deferredVisits==1 &&
       Printer::xyMotor[X_AXIS]==100 && Printer::xyMotor[Y_AXIS]==200)
        raw += researchConversions%2 ? 100 : -100;
    return int16_t(std::max(-32768.,std::min(32767.,std::round(raw))));
}
// Every physical-state mutation is witnessed during the half-open conversion
// aperture. This is deliberately stronger than comparing endpoint ADC codes:
// a move out and back, or a harmless free-space move, still invalidates it.
static void researchWitnessInputChange() {
    if(researchApertures.empty()) return;
    auto& aperture=researchApertures.back();
    if(uint32_t(HAL::now-aperture.startedAtMs)<uint32_t(aperture.readyAtMs-aperture.startedAtMs)
       && !aperture.changed) {
        aperture.changed=true;
        ++researchChangedApertures;
    }
}
static void researchAcceptAperture(uint32_t startedAtMs) {
    // Free-mode publish may have started the next conversion already. Match
    // the accepted sample, not the current researchInput/active conversion.
    auto aperture=std::find_if(researchApertures.rbegin(),researchApertures.rend(),
        [=](const ResearchAperture& value) { return value.startedAtMs==startedAtMs; });
    assert(aperture!=researchApertures.rend());
    assert(int32_t(HAL::now-aperture->readyAtMs)>=0 && !aperture->changed);
    StrainGauge::Sample sample{};
    assert(Printer::strainGauge.history(0,sample));
    assert(sample.startedAtMs==startedAtMs && sample.rawDigits==aperture->input);
    if(!aperture->accepted) {
        aperture->accepted=true;
        ++researchAcceptedApertures;
        const auto& newest=researchApertures.back();
        researchAcceptedWithNextFlight += newest.startedAtMs!=startedAtMs
            && int32_t(HAL::now-newest.readyAtMs)<0;
    }
}
'''

TWI = r'''
#define I2C_ADDRESS_STRAIN_GAUGE 0x49
static int constrain(uint8_t value,int low,int high) { return std::max(low,std::min(high,int(value))); }
static uint32_t researchReadyAt=0;
static int16_t researchInput=0;
static bool researchChecked=false;
TwiTransfer* TwiTransfer::active_=nullptr;
bool TwiTransfer::write(uint8_t address,const uint8_t* bytes,uint8_t count,uint32_t now) {
    assert(address==I2C_ADDRESS_STRAIN_GAUGE && count==1 && !active_);
    active_=this;
    state_=Printer::strainGauge.disconnected ? State::Error : State::Done;
    if(state_==State::Error) return true;
    if(bytes[0]==0x9c) {
        ++researchConversions;
        researchInput=probeDigits();
        researchReadyAt=now+125;
        assert(researchApertures.empty() || int32_t(now-researchApertures.back().readyAtMs)>=0);
        researchApertures.emplace_back(now,researchReadyAt,researchInput);
        researchChecked=false;
    } else assert(bytes[0]==0x1c);
    return true;
}
bool TwiTransfer::read(uint8_t address,uint8_t count,uint32_t now) {
    assert(address==I2C_ADDRESS_STRAIN_GAUGE && count==3 && !active_);
    active_=this;
    state_=Printer::strainGauge.disconnected ? State::Error : State::Done;
    if(state_==State::Error) return true;
    const bool ready=int32_t(now-researchReadyAt)>=0;
    const uint16_t value=ready && researchChecked ? uint16_t(researchInput) : 0x8000;
    bytes_[0]=value>>8; bytes_[1]=value&255; bytes_[2]=ready ? 0x1c : 0x9c;
    researchChecked=ready;
    return true;
}
void TwiTransfer::service(uint32_t) { if(busy()) active_=nullptr; }
#include "research-gauge.inc"
'''

DRIVER = r'''
int main(int argc,char** argv) {
    assert(argc==7);
    researchCase=argv[1]; researchShape=argv[2];
    Printer::axisStepsPerMM[Z_AXIS]=std::atof(argv[3]);
    researchStiffness=std::atof(argv[4]); researchPhaseUm=std::atof(argv[5]);
    researchPolicy=std::atoi(argv[6]);
    const float calibration=Printer::stepsPerMm(Z_AXIS);
    assert(calibration>0 && researchPolicy>=0 && researchPolicy<=4);
    // Extracted common settings and RF1000 retreat/overtravel limits. The
    // inherited fixture's 1-mm starting lift is explicitly fixture-only.
    scanSettings.fastApproachSteps=short(calibration * heatBedScanUpFastMm);
    scanSettings.slowApproachSteps=short(calibration * heatBedScanUpSlowMm);
    scanSettings.slowRetreatSteps=short(calibration * heatBedScanDownSlowMm);
    scanSettings.fastRetreatSteps=short(calibration * researchRetreatMm);
    scanSettings.maxTravelSteps=short(calibration * researchOvertravelMm);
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
    assert(scanSettings.fastApproachSteps<0 && scanSettings.slowApproachSteps<0);
    Printer::axisStepsPerMM[X_AXIS]=Printer::axisStepsPerMM[Y_AXIS]=5;
    largeGrid=true;
    scanSettings.x.maxPositionSteps=scanSettings.y.maxPositionSteps=1000;
    deferNoise=researchCase=="defer";
    assert(workingMesh.selectSlot(2));
    Printer::strainGauge.begin(HAL::now);
    heatBedScan.startOrCancel(researchCase=="thermal" ? HeatBedScanMode::Pla : HeatBedScanMode::Standard);
    unsigned ticks=0;
    bool timedOut=false;
    while(heatBedScan.active()) {
        if(++ticks>4000000) { timedOut=true; break; }
        Printer::strainGauge.service(HAL::now,Calibration::scanPressure.conversionMode(HAL::now));
        const bool ready=!Calibration::scanSession.aborting() && Calibration::scanPressure.service(HAL::now);
        if(ready || HAL::now%10==0) heatBedScan.tick();
        ++HAL::now;
    }
    assert(researchThermalCaps==0);
    assert(researchAcceptedApertures>0 && researchChangedApertures>0);
    assert(researchAcceptedWithNextFlight>0);
    if(researchCase=="retry") assert(researchRetried);
    if(researchCase=="defer" && meshSaved) assert(deferredVisits==2);
    if(meshSaved) {
        assert(!timedOut && aborted==ScanAbort::None && completed==1 && researchPoints.size()==100);
        assert(unpublishedRetreats==100 && !researchCrossings);
        for(const auto& point:researchPoints) assert(workingMesh.entry(point.x+2,point.y+2)==point.z);
        assert(thermalOffsets==unsigned(researchCase=="thermal"));
    } else assert(!completed);
    std::printf("{\"status\":\"%s\",\"abort\":%d,\"ms\":%u,\"adc\":%u,\"moves\":%u,"
                "\"caps\":%u,\"thermal_caps\":%u,\"homes\":%u,\"fine_approaches\":%u,\"fine_releases\":%u,"
                "\"accepted_apertures\":%u,\"changed_apertures\":%u,\"accepted_with_next_flight\":%u,\"peak\":%.6f,\"repeat_peak\":%.6f,"
                "\"gap_um\":%.6f,\"crossings\":%u,\"travel_um\":%.6f,\"saved\":%d,\"final_home_um\":%.9f,\"samples\":[",
                timedOut ? "timeout" : meshSaved ? "ok" : "abort",int(aborted),HAL::now,researchConversions,
                negativeMoves,researchCaps,researchThermalCaps,homedZ,researchFineApproaches,researchFineReleases,
                researchAcceptedApertures,researchChangedApertures,researchAcceptedWithNextFlight,researchPeak,researchRepeatPeak,
                researchMinGapUm,researchCrossings,researchTravelUm,meshSaved,researchHomeUm);
    for(unsigned i=0;i<researchPoints.size();++i) {
        const auto& p=researchPoints[i];
        std::printf("%s[%d,%d,%ld,%.9f,%.9f]",i?",":"",p.x,p.y,p.z,p.truthUm,p.homeUm);
    }
    std::puts("]}");
}
'''


def instrument_probe(source):
    source = replace(source, "        digits = gauge.correctedDigits(sample);", """        digits = gauge.correctedDigits(sample);
        researchAcceptAperture(sample.startedAtMs);""")
    anchor = """    const int32_t requested = fine ? -int32_t(probeSettings().slowApproachSteps)
                                   : -3L * probeSettings().fastApproachSteps;"""
    source = replace(source, anchor, anchor.replace("const int32_t", "int32_t") + r'''
    if(!fine && meshPrepared) assert(lastProbeZ_==0);
    if(!fine && lastProbeZ_ && researchPolicy) {
        assert(researchAnchorFrame==researchFrame);
        const long landing=researchPolicy<=2
            ? long(std::lround(Printer::stepsPerMm(Z_AXIS)*(researchPolicy==1 ? 0.0125 : 0.025)))
            : -long(probeSettings().slowApproachSteps)*(researchPolicy==3 ? 3 : 6);
        assert(landing>0);
        const long aim=lastProbeZ_-landing;
        if(currentZ>aim) {
            const int32_t capped=RMath::min(requested,int32_t(currentZ-aim));
            assert(capped>0 && capped<=requested);
            if(capped<requested) { ++researchCaps; researchThermalCaps+=meshPrepared; }
            requested=capped;
        }
    }''')
    source = replace(source, "            measuredZ_ = Printer::zMotion.scanSteps();", """            measuredZ_ = Printer::zMotion.scanSteps();
            researchPending=true; researchRetreated=false; researchPendingZ=measuredZ_;""")
    source = replace(source, "        lastProbeZ_ = Printer::zMotion.scanSteps();", """        lastProbeZ_ = Printer::zMotion.scanSteps();
        researchAnchorFrame=researchFrame;""")
    source = replace(source, """    if (!moveZ(RMath::max(-static_cast<long>(step), limit - currentZ)))
        return ProbeProgress::Failed;""", """    if (!moveZ(RMath::max(-static_cast<long>(step), limit - currentZ)))
        return ProbeProgress::Failed;
    researchFineApproaches+=fine;""")
    source = replace(source, "    return moveZ(step) ? ProbeProgress::Pending : ProbeProgress::Failed;", """    const bool completed=moveZ(step);
    if(completed && divisor==8) ++researchFineReleases;
    return completed ? ProbeProgress::Pending : ProbeProgress::Failed;""")
    return replace(source, "        if (result == PressureResult::Stable)\n            return ProbeProgress::Done;", """        if (result == PressureResult::Stable) {
            researchRetreated=true;
            return ProbeProgress::Done;
        }""")


def instrument_hbs(source):
    assert source.count("Calibration::scanProbe.reset();") == 3
    source = source.replace("Calibration::scanProbe.reset();", "Calibration::scanProbe.reset(); researchPending=false;")
    return replace(source, "    BedMesh::recordScanPoint(xIndex_, yIndex_, int16_t(mm), z);", r'''
    if(z!=BedMesh::missingScanPoint) {
        assert(researchPending && researchRetreated && z==researchPendingZ);
        assert(Printer::xyMotor[X_AXIS]==100+100*(xIndex_-2));
        assert(Printer::xyMotor[Y_AXIS]==100+100*(yIndex_-2));
        const short prior=BedMesh::entry(xIndex_,yIndex_);
        assert(prior==0 || prior==BedMesh::missingScanPoint);
        researchPoints.push_back({xIndex_-2,yIndex_-2,z,researchTruth(),researchHomeUm});
        researchPending=false;
    }
    BedMesh::recordScanPoint(xIndex_, yIndex_, int16_t(mm), z);''')


def fixture(source):
    source = "#include <cstdlib>\n" + source
    source = replace(source, '#include "scan-strain-gauge.h"', GAUGE_ADAPTER)
    source = replace(source, "ScanStrainGauge strainGauge;", "ResearchGauge strainGauge;")
    settings = "\n".join(line for line in (FW / "ScanSettings.cpp").read_text().splitlines() if line.startswith("constexpr "))
    board = (FW / "RF1000.h").read_text()
    retreat = re.search(r"^#define HEAT_BED_SCAN_DOWN_FAST_MM (\S+)",board,re.M).group(1)
    overtravel = re.search(r"^#define Z_ENDSTOP_DRIVE_OVER (\S+)",board,re.M).group(1)
    settings += f"\nconstexpr float researchRetreatMm={retreat}, researchOvertravelMm={overtravel};\n"
    source = replace(source, "namespace Printer {", settings + STATE + "\nnamespace Printer {")
    source = replace(source, "    if (y)\n        ++homedXY;", """    if (y) ++homedXY;
    if (x) xyMotor[X_AXIS]=cartesianPlanner.steps[X_AXIS]=0;
    if (y) xyMotor[Y_AXIS]=cartesianPlanner.steps[Y_AXIS]=0;
    if (x || y) researchWitnessInputChange();""")
    source = replace(source, "        ++homedZ;", """        ++homedZ; ++researchFrame;
        if(researchCase=="retry" && homedZ==2) researchHomeUm=20;""")
    source = replace(source, "        zMotion.position = 0;", """        zMotion.position = 0;
        researchWitnessInputChange();""")
    source = replace(source, "bool queueRelativeMMCoordinates(float x, float y, float z, float e, float, bool wait, bool endstop) {", """void researchBeforeXY(int32_t x,int32_t y,int32_t dx,int32_t dy);
bool queueRelativeMMCoordinates(float x, float y, float z, float e, float, bool wait, bool endstop) {""")
    source = replace(source, "    cartesianPlanner.steps[X_AXIS]+=dx;cartesianPlanner.steps[Y_AXIS]+=dy;", """    researchBeforeXY(xyMotor[X_AXIS],xyMotor[Y_AXIS],dx,dy);
    cartesianPlanner.steps[X_AXIS]+=dx;cartesianPlanner.steps[Y_AXIS]+=dy;""")
    source = replace(source, "    xyMotor[X_AXIS]+=dx;xyMotor[Y_AXIS]+=dy;", """    xyMotor[X_AXIS]+=dx;xyMotor[Y_AXIS]+=dy;
    if(dx || dy) researchWitnessInputChange();""")
    source = replace(source, "            assert(zMotion.scanSteps() >= 100);", "            assert(zMotion.scanSteps() >= long(stepsPerMm(Z_AXIS)*scanSettings.startLiftMm));")
    # This canonical assertion is for missing-cell revisits. The later
    # thermal XY positioning follows homing at scan Z=0, before its lift.
    source = replace(source, "        if (++visits > 1)", "        if (++visits > 1 && !meshPrepared)")
    start = source.index("int16_t probeDigits() {")
    end = source.index("\n} // namespace", start)
    source = source[:start] + PLANT + "\nvoid Printer::researchBeforeXY(int32_t x,int32_t y,int32_t dx,int32_t dy) { researchPath(x,y,dx,dy); }\n" + source[end:]
    source = replace(source, "namespace EEPROM { bool settingsReady(){return true;} }", TWI + "\nnamespace EEPROM { bool settingsReady(){return true;} }")
    source = replace(source, "void assertCellNotPublishedBeforeRetreat(long distance);", """void assertCellNotPublishedBeforeRetreat(long distance);
static void researchObserveLoad();""")
    source = replace(source, "    Printer::zMotion.position += distance;\n    return true;", """    Printer::zMotion.position += distance;
    researchWitnessInputChange();
    researchTravelUm+=1000.*std::abs(distance)/Printer::stepsPerMm(Z_AXIS);
    researchObserveLoad();
    // Deterministic caller fault, not a sensor-physics claim: force one
    // actual homing recovery after a partial attempt at the fifth cell.
    if(researchCase=="retry" && !researchRetried && researchPoints.size()==4 && distance<0) {
        researchRetried=true;
        Calibration::scanSession.requestRetryOrAbort(ScanAbort::UnevenBed);
    }
    return true;""")
    source = replace(source, "    acceptedAt = Printer::strainGauge.latestStart();", """    acceptedAt = Printer::strainGauge.latestStart();
    researchAcceptAperture(acceptedAt);""")
    start = source.index("void assertCellNotPublishedBeforeRetreat(long distance) {")
    end = source.index("\n}\n}", start)
    source = source[:start] + r'''void assertCellNotPublishedBeforeRetreat(long distance) {
    if(!researchPending || meshPrepared) return;
    const int x=(Printer::xyMotor[X_AXIS]-100)/100+2;
    const int y=(Printer::xyMotor[Y_AXIS]-100)/100+2;
    assert(x>=2 && x<12 && y>=2 && y<12);
    const short prior=workingMesh.entry(x,y);
    assert(prior==0 || prior==BedMesh::missingScanPoint);
    if(distance==scanSettings.fastRetreatSteps) ++unpublishedRetreats;
''' + source[end:]
    source = replace(source, "    assert(meshPrepared && target == -123);", """    assert(meshPrepared && researchPending && target==researchPendingZ);
    assert(researchThermalCaps==0);
    researchPending=false;""")
    source = replace(source, "int main(int argc, char** argv) {", "int canonicalMain(int argc, char** argv) {")
    source = replace(source, '    std::printf("Heat bed scan replay passed (%s, %u ticks)\\n", argv[1], ticks);',
                     '    std::printf("Heat bed scan replay passed (%s, %u ticks)\\n", argv[1], ticks);\n    return 0;')
    return source + DRIVER


def build(path):
    source = instrument_hbs((FW / "HeatBedScan.cpp").read_text())
    probe = instrument_probe((FW / "ScanProbe.cpp").read_text())
    mesh = (FW / "BedMesh.cpp").read_text()
    storage = (FW / "BedMeshStorage.h").read_text()
    gauge = (FW / "StrainGauge.cpp").read_text()
    (path / "research-gauge.inc").write_text(gauge[gauge.index("namespace {"):])
    (path / "heat-bed-scan-firmware.inc").write_text(source[source.index("static void showHeatingCountdown("):source.index("\nbool heatBedScanRunning(")])
    (path / "scan-pressure-firmware.inc").write_text('#include "ScanProbe.h"\n' + probe[probe.index("namespace Calibration {"):probe.index("void showAbortScanReason(")] + "}\n")
    sections = (("void clearWorking()", "bool invalidateAllStored("),
                ("bool reloadActive()", "short entry("),
                ("short entry(", "char prepareWorking()"),
                ("char prepareWorking()", "ZOffsetResult applyZOffset("))
    (path / "bed-mesh-scan-firmware.inc").write_text(
        mesh[mesh.index("void WorkingBedMesh::clearWorking()"):mesh.index('#include "BedMeshGrid.h"')]
        + storage[storage.index("bool WorkingBedMesh::reload("):storage.index("void WorkingBedMesh::restoreAtStartup(")]
        + storage[storage.index("bool WorkingBedMesh::saveScannedGrid("):storage.index("bool WorkingBedMesh::writeSlotSelection(")]
        + "namespace BedMesh {\n" + "\n".join(mesh[mesh.index(first):mesh.index(last,mesh.index(first))] for first,last in sections) + "\n}\n")
    cpp = path / "scan-scaled-caller.cpp"
    cpp.write_text(fixture((TESTS / "heat-bed-scan.cpp").read_text()))
    exe = path / "scaled-caller"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-I", str(path), "-I", str(FW), "-I", str(TESTS), str(cpp), "-o", str(exe)], check=True)
    return exe


def trial(exe, config, policy):
    run = subprocess.run([str(exe), *map(str, config), str(policy)], capture_output=True, text=True, timeout=30)
    if run.returncode:
        return {"status":"fault", "detail":run.stderr.strip()[-500:]}
    result = json.loads(run.stdout.strip().splitlines()[-1])
    samples = result.pop("samples")
    calibration = config[2]
    errors = [1000*z/calibration + home - truth for _,_,z,truth,home in samples]
    final_frame_errors = [1000*z/calibration + result["final_home_um"] - truth
                          for _,_,z,truth,_ in samples]
    result.update(points=len(samples), error_um=max(map(abs, errors),default=0),
                  min_error_um=min(errors,default=0), max_error_um=max(errors,default=0),
                  final_frame_error_um=max(map(abs,final_frame_errors),default=0),
                  bias_um=sum(errors)/len(errors) if errors else 0,
                  heights=tuple((x,y,z) for x,y,z,_,_ in samples))
    return result


def main():
    quick = sys.argv[1:] == ["--quick"]
    assert not sys.argv[1:] or quick
    configs = [("quiet", shape, calibration, stiffness, phase)
               for shape,calibration,stiffness,phase in itertools.product(
                   ("flat",) if quick else ("flat","rising","saddle"),
                   (1280,) if quick else (640,1280,2560),
                   (131072,) if quick else (32768,131072),
                   (0.390625,) if quick else (0.,0.1953125,0.390625,0.5859375))]
    configs += [(case,"flat",1280,131072,0.390625) for case in ("retry","defer","thermal")]
    columns = ("status","points","ms","adc","moves","caps","thermal_caps","homes","fine_approaches","fine_releases",
               "accepted_apertures","changed_apertures","accepted_with_next_flight",
               "peak","repeat_peak","gap_um","crossings","travel_um","saved","abort","error_um","min_error_um","max_error_um","final_frame_error_um","bias_um","detail")
    out = csv.writer(sys.stdout,lineterminator="\n")
    out.writerow(("case","shape","steps_per_mm","stiffness_digits_per_mm","phase_um","policy",*columns,"gain_ms","same_heights"))
    failures = []
    with TemporaryDirectory(prefix="rfx-scaled-caller-") as temp:
        exe = build(Path(temp))
        for config in configs:
            reference = None
            for policy,name in enumerate(POLICIES):
                result = trial(exe,config,policy)
                if policy == 0: reference = result
                paired = result["status"] == reference["status"] == "ok"
                out.writerow((*config,name,*(result.get(key,"") for key in columns),
                              reference["ms"]-result["ms"] if paired else "",
                              int(reference["heights"]==result["heights"]) if paired else ""))
                if result["status"] != "ok": failures.append((config,name,result))
            sys.stdout.flush()
    # Quiet and lifecycle controls are expected to complete; retain every
    # failed case in CSV before failing CI. Accuracy is measured, not assumed.
    assert not failures, failures[:3]


if __name__ == "__main__":
    main()
