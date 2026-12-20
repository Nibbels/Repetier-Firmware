#!/usr/bin/env python3
"""Compose actual calibration, persistence and mesh owners at numeric boundaries.

Hardware adapters expose ordering; the current-source owners perform every
calibration change and mesh invalidation. Sanitizers reject invalid conversions.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import runpy

REPO = Path(__file__).resolve().parents[1]
FW = REPO / 'Repetier'

def section(source, start, end):
    begin = source.index(start)
    return source[begin:source.index(end, begin)]

with TemporaryDirectory(prefix='rfx-mesh-calibration-') as directory:
    OUT = Path(directory)
    runpy.run_path(str(REPO / 'tests/bed-mesh.py'))['write_firmware'](OUT, FW)

    source = (REPO / 'tests/bed-mesh.cpp').read_text().split('static void wideGeometry()')[0]
    source = source.replace('bool queueBusy = false', 'bool cmpActive=false, driveDisabled=false, panelExcluded=false;\nbool queueBusy = false', 1)
    source = source.replace('bool injectedFault=false, compensation=false;', 'bool injectedFault=false; bool& compensation=cmpActive;')
    source += r'''
    #include "Drv8711.h"
    #include <algorithm>
    #include <cstdio>
    #include "MotionNumericDomain.h"
    #include "PhysicalEClock.h"
    #include "EepromZonePatch.h"
    #define DEFAULT_MANUAL_MM_E 0.25f
    #define SCRIPT_RETRACT_MM 1.0f
    #define ACCELERATION_MIN_XY 100
    #define ACCELERATION_MAX_XY 6000
    enum { UI_ACTION_MICROSTEPS_XY, UI_ACTION_MICROSTEPS_E };
    namespace Commands {
    enum class MotionWait { AllOutputs };
    enum class PauseWait { Cancel };
    bool waitForMotion(MotionWait, PauseWait) {
        assert(panelExcluded);
        queueBusy=false;
        return true;
    }
    }
    using namespace EepromZones;
    // Internal EEPROM is a durable-byte adapter in this mesh replay;
    // actual Session/Storage are exercised by the tool-motion replay.
    // The external mesh store, UI, codec, patch mask and runtime owner are real.
    uint8_t durable[2][MaxPayload];
    unsigned reads=0,saves=0,driverWrites=0,derivedCalls=0,toolApplies=0;
    bool loaded=true,settingsFaultLatched=false,failed=false,terminalAtCommit=false;
    enum class Result {Ok,TransportFault,Invalid,NeedsRecovery,PublishRejected,AdmissionRejected};
    float storedFeed;
    unsigned clockChecks;
    unsigned groupSlot(uint8_t id){assert(id==Geometry || id==ECalibration);return id==Geometry?0:1;}
    namespace Drv8711 {
    uint8_t modes[5]={5,5,4,5,5};
    MicrostepMode microstepMode(MicrostepGroup group) {
        return static_cast<MicrostepMode>(modes[group==MicrostepGroup::XY?X_AXIS:E_AXIS]);
    }
    void setMicrostepMode(MicrostepGroup group,MicrostepMode mode) {
        assert(driveDisabled && panelExcluded && !cmpActive && !Printer::injectedFault && saves==1);
        assert(validMicrostepMode(modeValue(mode)));
        const uint8_t first=group==MicrostepGroup::XY?X_AXIS:E_AXIS;
        assert(durable[group==MicrostepGroup::XY?0:1][group==MicrostepGroup::XY?4:0]==modeValue(mode));
        modes[first]=modes[first+1]=modeValue(mode);driverWrites+=2;
    }
    }
    struct Extruder { uint8_t id;float stepsPerMM,maxAcceleration,maxFeedrate;static Extruder* current;
        static void applyCurrentSettings() { assert(driveDisabled && panelExcluded && !cmpActive);++toolApplies; } };
    Extruder extruder[1]={{0,100,1000,25}};
    Extruder* Extruder::current=extruder;
    namespace Printer {
    PrintLayers layers{100};
    void setXYStepsPerMm(float value) {
        assert(driveDisabled && panelExcluded && !cmpActive);axisStepsPerMM[X_AXIS]=axisStepsPerMM[Y_AXIS]=value;
    }
    void disableAllSteppersNow() {assert(panelExcluded);driveDisabled=true;cmpActive=false;}
    void updateDerivedParameter() {assert(driveDisabled && panelExcluded && !cmpActive);++derivedCalls;}
    }
    namespace BedMesh {
    bool invalidateAllStored() {return workingMesh.invalidateAllStored();}
    }
    void progress(){assert(!workingMesh.available() && !cmpActive);}
    void failSettings(Result){failed=true;settingsFaultLatched=true;loaded=false;Printer::injectedFault=true;
        assert(!workingMesh.available() && !cmpActive);}
    bool accept(Result r){if(r==Result::Ok)return !settingsFaultLatched;failSettings(r);return false;}
    Field at(Field field,uint8_t delta){return static_cast<Field>(EepromZones::address(field)+delta);}
    bool validBlock(uint8_t id,const uint8_t* data,uint8_t n){
        // Independent expected complete fixture layout. The production
        // validator is separately executed on the real four board profiles.
        assert(n==(id==Geometry?21:9));
        BlockDecoder d(id,data,n);
        if(id==Geometry){
            bool ok=Drv8711::validMicrostepMode(d.u8(static_cast<Field>(0x0827)));
            for(uint8_t axis=0;axis<2;++axis){
                const float steps=d.f32(static_cast<Field>(0x0823));
                const float travel=d.f32(static_cast<Field>(0x082c+4*axis));
                ok &= MotionNumericDomain::cartesianGeometry(steps,travel,0) &&
                    MotionNumericDomain::axisResolution(steps,100,6000);
            }
            return ok && d.good();
        }
        assert(id==ECalibration);
        const float steps=d.f32(static_cast<Field>(0x08c4));
        const float accel=d.f32(static_cast<Field>(0x08c8));
        return Drv8711::validMicrostepMode(d.u8(static_cast<Field>(0x08c3))) &&
            MotionNumericDomain::toolCalibration(steps,accel,0.25f,1.0f) && d.good();
    }
    struct CalibrationSession {
        Result checkToolClock(uint8_t tool,bool changeSteps,float steps){
            assert(tool==0 && changeSteps && panelExcluded && !driveDisabled && !saves);
            ++clockChecks;
            return PhysicalEClock::prepareInterval(storedFeed,steps)?Result::Ok:Result::AdmissionRejected;
        }
        Result read(uint8_t id,uint8_t* data,uint8_t n,uint32_t& alerts){
            assert(panelExcluded && !driveDisabled && n==length(id));
            memcpy(data,durable[groupSlot(id)],n);alerts=0;++reads;
            return validBlock(id,data,n)?Result::Ok:Result::NeedsRecovery;
        }
        template<class Consumer> Result patchAndPublish(const Patch* edits,uint8_t count,Consumer& publish){
            assert(driveDisabled && panelExcluded && !cmpActive && !Printer::injectedFault);
            const uint8_t id=blockOf(edits[0].pos);
            assert(patchMask(edits,count)==blockBit(id));
            assert(count==2);
            if(id==Geometry)assert(!workingMesh.available());
            const uint16_t modePos=id==Geometry?0x0827:0x08c3;
            assert(edits[0].pos==modePos&&edits[0].width==1);
            for(uint8_t i=1;i<count;++i)
                assert(edits[i].pos==(id==Geometry?0x0823:0x08c4)&&edits[i].width==4);
            auto* data=durable[groupSlot(id)];
            for(uint8_t i=0;i<count;++i)
                for(uint8_t b=0;b<edits[i].width;++b)
                    data[edits[i].pos-EepromZones::address(id)-PayloadOffset+b]=uint8_t(edits[i].bits>>(8*b));
            assert(validBlock(id,data,length(id)));++saves;
            if(terminalAtCommit)Printer::injectedFault=true;
            return publish(id,data,length(id),0,edits,count)?Result::Ok:Result::PublishRejected;
        }
    };
    CalibrationSession session(){return {};}
    '''
    runtime = (FW / 'EepromZoneRuntime.cpp').read_text()
    source += section(runtime, 'bool invalidateMeshes() {', 'void reportRecovery()')
    source += section(runtime, 'bool EEPROM::storeMicrostepConfiguration(', 'void EEPROM::storeCaseLight(')
    ui = (FW / 'UiSettings.cpp').read_text()
    micro = section(ui, 'void UIDisplay::changeMicrostepSetting(', '\n__attribute__((noinline)) void UIDisplay::changeMotionSetting')
    source += '''
    #include "UiSettingIncrement.h"
    struct MicrostepPanel {
        struct ScopedActionExclusion {
            explicit ScopedActionExclusion(MicrostepPanel&) {assert(!panelExcluded);panelExcluded=true;}
            ~ScopedActionExclusion(){panelExcluded=false;}
        };
    '''
    source += micro.replace('UIDisplay::changeMicrostepSetting', 'edit', 1) + '\n};\n'
    source += r'''
    static void prepare() {
        writeFailure=readFailure=-1;writeProtected=false;faultOnMeshServiceCall=0;
        loaded=true;failed=settingsFaultLatched=terminalAtCommit=false;
        reads=saves=driverWrites=derivedCalls=toolApplies=0;Printer::injectedFault=false;
        driveDisabled=panelExcluded=cmpActive=false;
        Drv8711::modes[X_AXIS]=Drv8711::modes[Y_AXIS]=Drv8711::modes[E_AXIS]=Drv8711::modes[E_AXIS+1]=5;
        Printer::axisStepsPerMM[X_AXIS]=Printer::axisStepsPerMM[Y_AXIS]=40000.0f;
        Printer::axisStepsPerMM[Z_AXIS]=100.0f;
        extruder[0].stepsPerMM=100;extruder[0].maxAcceleration=1000;
        extruder[0].maxFeedrate=storedFeed=25;clockChecks=0;
        BlockEncoder geometry(Geometry,durable[0],length(Geometry));
        geometry.f32(Field::F_XYAXIS_STEPS_PER_MM,Printer::stepsPerMm(X_AXIS));
        geometry.f32(Field::F_ZAXIS_STEPS_PER_MM,Printer::stepsPerMm(Z_AXIS));
        for(uint8_t axis=0;axis<3;++axis){
            geometry.f32(at(Field::F_X_LENGTH,4*axis),Printer::axisLengthMm(axis));
        }
        geometry.u8(Field::F_RF_MICRO_STEPS_XY,5);assert(geometry.complete());
        BlockEncoder calibration(ECalibration,durable[1],length(ECalibration));
        calibration.u8(Field::F_RF_MICRO_STEPS_E,5);
        calibration.f32(Field::F_E0_STEPS_PER_MM,100);
        calibration.f32(Field::F_E0_MAX_ACCELERATION,1000);assert(calibration.complete());
        std::memset(eeprom,0xff,sizeof eeprom);
        assert(workingMesh.selectSlot(1));
        workingMesh.beginScanGrid();
        workingMesh.recordScanColumn(1,0);
        workingMesh.recordScanColumn(2,32767);
        workingMesh.recordScanPoint(1,1,10,-1);
        workingMesh.recordScanPoint(1,2,20,-7);
        workingMesh.recordScanPoint(2,1,10,-9);
        workingMesh.recordScanPoint(2,2,20,-15);
        assert(!workingMesh.prepareGrid());
        assert(workingMesh.saveScannedGrid());
        workingMesh.restoreAtStartup(false);
        assert(workingMesh.available());
        assert(workingMesh.depthAt(1000,1000)==-1);
        cmpActive=true;
    }
    int main() {
        MicrostepPanel ui;
        // Both resolutions pass the real domain; no added setting restriction.
        assert(MotionNumericDomain::cartesianGeometry(40000,200,0));
        assert(MotionNumericDomain::cartesianGeometry(80000,200,0));
        assert(MotionNumericDomain::axisResolution(40000,100,6000));
        assert(MotionNumericDomain::axisResolution(80000,100,6000));
        // Same former raw-setter witness, now through the full actual owner.
        prepare();ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::stepsPerMm(X_AXIS)==80000 && Printer::stepsPerMm(Y_AXIS)==80000 && Printer::stepsPerMm(Z_AXIS)==100);
        assert(saves==1 && reads==1 && driverWrites==2 && derivedCalls==1 && !failed);
        assert(!clockChecks);
        assert(Drv8711::modes[X_AXIS]==6 && Drv8711::modes[Y_AXIS]==6 && Drv8711::modes[Z_AXIS]==4);
        assert(!workingMesh.available() && !cmpActive && !panelExcluded);
        assert(!workingMesh.reload());
        // Marker write/readback failure still revokes the live mesh first.
        prepare();writeProtected=true;ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        // Durable-first: failed marker readback must precede all driver/live changes.
        assert(Printer::stepsPerMm(X_AXIS)==40000 && Printer::stepsPerMm(Y_AXIS)==40000);
        assert(saves==0 && driverWrites==0 && derivedCalls==0 && failed && Printer::injectedFault && !loaded);
        assert(durable[0][4]==5 && Drv8711::modes[X_AXIS]==5 && Drv8711::modes[Y_AXIS]==5);
        assert(!workingMesh.available() && !cmpActive && !panelExcluded);
        // Cooperative service may latch a terminal fault during marker invalidation.
        prepare();faultOnMeshServiceCall=serviceCalls+1;ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::injectedFault && failed && !loaded && !workingMesh.available() && !cmpActive);
        assert(!saves && !driverWrites && !derivedCalls && Printer::stepsPerMm(X_AXIS)==40000);
        assert(durable[0][4]==5 && Drv8711::modes[X_AXIS]==5);
        // Terminal at verified internal commit: durable new settings, no live publication.
        prepare();terminalAtCommit=true;ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::injectedFault && failed && !loaded && !workingMesh.available() && !cmpActive);
        assert(saves==1 && durable[0][4]==6 && !driverWrites && !derivedCalls);
        assert(Printer::stepsPerMm(X_AXIS)==40000 && Drv8711::modes[X_AXIS]==5);
        // A clamped/no-change UI action preserves the valid existing mesh.
        prepare();Drv8711::modes[X_AXIS]=Drv8711::modes[Y_AXIS]=6;durable[0][4]=6;
        ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::stepsPerMm(X_AXIS)==40000 && saves==0 && reads==0 && driverWrites==0 && !failed);
        assert(workingMesh.available() && cmpActive && !panelExcluded && !driveDisabled);
        // Halving the resolution makes a previously representable E interval
        // overflow. Check the live and durable companion independently.
        assert(PhysicalEClock::prepareInterval(1e-6f,100) && !PhysicalEClock::prepareInterval(1e-6f,50));
        for(unsigned durableOnly=0;durableOnly<2;++durableOnly){
            prepare();
            (durableOnly?storedFeed:extruder[0].maxFeedrate)=1e-6f;
            ui.edit(UI_ACTION_MICROSTEPS_E,-1);
            assert(reads==1 && clockChecks==durableOnly && !failed && loaded);
            assert(!saves && !driverWrites && !toolApplies && !derivedCalls && !driveDisabled);
            assert(workingMesh.available() && cmpActive && !panelExcluded);
            assert(extruder[0].stepsPerMM==100 && durable[1][0]==5 && Drv8711::modes[E_AXIS]==5);
        }
        // E calibration shares no XY geometry/mesh recovery unit.
        prepare();ui.edit(UI_ACTION_MICROSTEPS_E,1);
        assert(clockChecks==1);
        assert(workingMesh.available() && !cmpActive && !failed && saves==1 && driverWrites==2 && toolApplies==1);
        assert(extruder[0].stepsPerMM==200 && durable[1][0]==6 && durable[0][4]==5);
        assert(Drv8711::modes[E_AXIS]==6 && Drv8711::modes[E_AXIS+1]==6 && !derivedCalls);
        assert(Printer::stepsPerMm(X_AXIS)==40000 && workingMesh.reload());
        puts("Actual UI + group persistence owner + external mesh: XY success/marker failure/service fault/terminal commit/no-change, E isolation PASS");
    }
    '''
    path = OUT / 'calibration-transaction.cpp'
    path.write_text(source)
    exe = OUT / 'calibration-transaction'
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function',
        '-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all',
        '-DNUM_EXTRUDER=1','-DMOTHERBOARD=DEVICE_TYPE_RF1000',
        '-I',str(FW),'-I',str(OUT),str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
