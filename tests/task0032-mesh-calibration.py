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
    source = source.replace('bool blockAll=false, compensation=false;', 'bool blockAll=false; bool& compensation=cmpActive;')
    source = source.replace('struct { bool blocksCalibration() { return false; } } pause;',
        'struct { bool blocksCalibration(){return false;} int32_t parkSteps(uint8_t){return 0;} '
        'void scaleParkSteps(uint8_t,float){ assert(driveDisabled && !cmpActive); } } pause;')
    source = source.replace('++drainCalls;', 'assert(panelExcluded); ++drainCalls;')
    source = source.replace('static void keepAlive(int state)', 'static bool flashScriptActive(){return false;} static void keepAlive(int state)')
    source += r'''
    namespace Drv8711 {
    uint8_t modes[5]={5,5,4,5,5};
    uint8_t microstepMode(uint8_t axis) { return modes[axis]; }
    void setMicrostepMode(uint8_t axis,uint8_t mode) {
        assert(driveDisabled && panelExcluded && !cmpActive); modes[axis]=mode;
    }
    }
    unsigned short drv8711ModeValue_2_MicroSteps(uint8_t mode) { return 1U << mode; }
    #include <algorithm>
    #include <cstdio>
    #include "MotionNumericDomain.h"
    #include "EepromZonePatch.h"
    #define DEFAULT_MANUAL_MM_X 0.1f
    #define DEFAULT_MANUAL_MM_Y 0.1f
    #define DEFAULT_MANUAL_MM_E 0.25f
    #define SCRIPT_RETRACT_MM 1.0f
    #define ACCELERATION_MIN_XY 100
    #define ACCELERATION_MAX_XY 6000
    #define NUM_EXTRUDER 1
    enum { UI_ACTION_MICROSTEPS_XY, UI_ACTION_MICROSTEPS_E };
    struct Extruder { uint8_t id;float stepsPerMM,maxAcceleration;static Extruder* current;
        static void applyCurrentSettings() { assert(!cmpActive); } };
    Extruder extruder[1]={{0,100,1000}};
    Extruder* Extruder::current=extruder;
    namespace Printer {
    struct Manual {uint16_t z=100;uint16_t steps(uint8_t){return z;}
        void setSteps(uint8_t,uint16_t) {assert(driveDisabled && !cmpActive);} } manualMotion;
    PrintLayers layers{100};
    void setStepsPerMm(uint8_t axis,float value) {
        assert(driveDisabled && panelExcluded && !cmpActive);axisStepsPerMM[axis]=value;
    }
    void disableAllSteppersNow() {assert(panelExcluded);driveDisabled=true;cmpActive=false;}
    void updateDerivedParameter() {assert(driveDisabled && panelExcluded && !cmpActive);}
    }
    namespace BedMesh {
    bool invalidateAllStored(void (*progress)()) {return workingMesh.invalidateAllStored(progress);}
    }
    using namespace EepromZones;
    enum class Result {TransportFault,Invalid};
    bool failed=false;unsigned saves=0;
    void progress(){assert(!workingMesh.available() && !cmpActive);}
    void failSettings(Result){failed=true;assert(!workingMesh.available() && !cmpActive);}
    Field at(Field field,uint8_t delta){return static_cast<Field>(EepromZones::address(field)+delta);}
    bool persist(const Patch* edits,uint8_t count){
        assert(count<=4 && patchMask(edits,count)==blockBit(Geometry)
               && !workingMesh.available() && !cmpActive);++saves;return true;
    }
    '''
    runtime = (FW / 'EepromZoneRuntime.cpp').read_text()
    source += section(runtime, 'bool invalidateMeshes() {', 'bool loadFull(')
    source += section(runtime, 'void EEPROM::storeMicrostepConfiguration(', 'void EEPROM::storeCaseLight(')
    ui = (FW / 'UiSettings.cpp').read_text()
    micro = section(ui, 'void UIDisplay::changeMicrostepSetting(', '\n__attribute__((noinline)) void UIDisplay::changeMotionSetting')
    source += '''
    #define INCREMENT_MIN_MAX(a,steps,lo,hi) a=std::min<int>(hi,std::max<int>(lo,a+increment*steps))
    struct MicrostepPanel {
        struct ScopedActionExclusion {
            explicit ScopedActionExclusion(MicrostepPanel&) {assert(!panelExcluded);panelExcluded=true;}
            ~ScopedActionExclusion(){panelExcluded=false;}
        };
    '''
    source += micro.replace('UIDisplay::changeMicrostepSetting', 'edit', 1) + '\n};\n'
    source += r'''
    static void prepare() {
        writeFailure=readFailure=-1;writeProtected=false;failed=false;saves=0;
        driveDisabled=panelExcluded=cmpActive=false;
        Drv8711::modes[X_AXIS]=Drv8711::modes[Y_AXIS]=5;
        Printer::axisStepsPerMM[X_AXIS]=40000.0f;
        Printer::axisStepsPerMM[Y_AXIS]=Printer::axisStepsPerMM[Z_AXIS]=100.0f;
        storeMesh(2,2);
        storeWord(payload+2*(1*3),0);
        storeWord(payload+2*(2*3),32767);
        storeWord(EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH,1);
        workingMesh.restoreAtStartup(nullptr);
        assert(workingMesh.available());
        assert(workingMesh.depthAt(1000,1000)==-1);
        cmpActive=true;
    }
    int main() {
        MicrostepPanel ui;
        // Both resolutions pass the real domain; no added setting restriction.
        assert(MotionNumericDomain::cartesianGeometry(40000,200,0.1f,0));
        assert(MotionNumericDomain::cartesianGeometry(80000,200,0.1f,0));
        assert(MotionNumericDomain::axisResolution(40000,100,6000));
        assert(MotionNumericDomain::axisResolution(80000,100,6000));
        // Same former raw-setter witness, now through the full actual owner.
        prepare();ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::stepsPerMm(X_AXIS)==80000 && saves==1 && !failed);
        assert(!workingMesh.available() && !cmpActive && !panelExcluded);
        assert(!workingMesh.reload());
        // Marker write/readback failure still revokes the live mesh first.
        prepare();writeProtected=true;ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::stepsPerMm(X_AXIS)==80000 && saves==0 && failed);
        assert(!workingMesh.available() && !cmpActive && !panelExcluded);
        // A clamped/no-change UI action preserves the valid existing mesh.
        prepare();Drv8711::modes[X_AXIS]=Drv8711::modes[Y_AXIS]=6;
        ui.edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(Printer::stepsPerMm(X_AXIS)==40000 && saves==0 && !failed);
        assert(workingMesh.available() && cmpActive && !panelExcluded && !driveDisabled);
        puts("Complete UI + EEPROM persistence + actual mesh: XY success/failure/no-change PASS");
    }
    '''
    path = OUT / 'calibration-transaction.cpp'
    path.write_text(source)
    exe = OUT / 'calibration-transaction'
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function',
        '-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all',
        '-I',str(FW),'-I',str(OUT),str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
