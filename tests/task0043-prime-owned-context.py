"""Private composition of actual CMP, reference, tool and zeroing owners.

Reuse the prior numerical collector and writer fence. No production edits.
Direct movement, tool calibration, waits, ADC and storage remain fixtures.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def fragments(tests, fw):
    writers = runpy.run_path(str(tests / 'task0043-prime-owned-writers.py'))
    shared = runpy.run_path(str(tests / 'task0043-preset-writers.py'))
    replace, section = shared['replace'], shared['section']
    files = writers['fragments'](tests, fw)
    def read(name):
        return (fw / name).read_text(encoding='utf-8')
    # No extra lifetime state. Reuse the existing sticky phase, at actual
    # context publication sites rather than an after-the-fact value check.
    files['SenseOffsetControl.h'] = replace(files['SenseOffsetControl.h'],
        '    bool beginPreset() {', '    void revokeContextLocked() { assert(!interruptsEnabled); revokePresetLocked(); }\n\n    bool beginPreset() {')
    # Reuse the separately qualified actual pause/thermal owner fragments.
    # Their generated fence must be identical to our existing fence.
    pause_thermal = runpy.run_path(str(tests / 'task0043-pause-thermal-fence.py'))
    owners = pause_thermal['fragments'](tests, fw)
    assert owners.pop('SenseOffsetControl.h') == files['SenseOffsetControl.h']
    assert not files.keys() & owners.keys()
    files.update(owners)
    owner_fixture = (tests / 'task0043-pause-thermal-fence.cpp').read_text(encoding='utf-8')
    # Reuse fixture-only HAL/queue/thermal definitions as well. The
    # collector already supplies the shared clock, IRQ lock and Com.
    owner_fixture = section(owner_fixture, '#include "pause.inc"', '\nusing namespace Printer;')
    owner_fixture = replace(owner_fixture, 'uint32_t timeInMilliseconds(){return 0;}\n', '')
    owner_fixture = replace(owner_fixture, 'struct Com {template<class... T> static void printErrorFLN(T...){}};\n', '')
    files['pause-thermal-owner.inc'] = owner_fixture
    # Reuse the independently qualified deposition-context fragments and
    # event matrix, but keep the actual numerical producer in this fixture.
    dep = runpy.run_path(str(tests / 'task0043-deposition-context.py'))
    deposition = dep['fragments'](tests, fw)
    assert deposition.pop('SenseOffsetControl.h') == files['SenseOffsetControl.h']
    for name in ('profile.inc','reference.inc','multipliers.inc','eposition.inc',
                 'command.inc','ui-edits.inc'):
        assert 'dep-'+name not in files
        files['dep-'+name] = deposition[name]
    dep_fixture = (tests / 'task0043-deposition-context.cpp').read_text(encoding='utf-8')
    helpers = section(dep_fixture, 'static void revokeContext()', 'using namespace Printer;')
    for name in ('profile.inc','reference.inc','command.inc','ui-edits.inc'):
        helpers = replace(helpers, '#include "'+name+'"', '#include "dep-'+name+'"')
    mesh = section(dep_fixture, 'static WorkingBedMesh mesh{};', 'static bool prepared=false')
    events = section(dep_fixture, 'struct Event {', 'static const Event* event=nullptr;')
    files['deposition-owners.inc'] = helpers + mesh + 'namespace DepositionEvents {\nusing namespace Printer;\n' + events + '}\n'
    printer_h = read('Printer.h')
    printer = read('Printer.cpp')
    disable = section(printer_h, '    static inline void disableCMPnow() {', '    static void disableCMPnow(bool wait);')
    disable = replace(disable, '    static inline void disableCMPnow() {', 'void Printer::disableCMPnow() {')
    files['cmp-disable.inc'] = replace(disable, '        zMotion.disableCompensationLocked();', '        senseOffsetControl.revokeContextLocked();\n        zMotion.disableCompensationLocked();')
    files['cmp-enable.inc'] = section(printer, 'void Printer::enableCMPnow(', '\nvoid Printer::admitPrintMotion(')
    files['cmp-wait.inc'] = section(printer, 'void Printer::disableCMPnow(bool wait)', '\n// The thermal caller')
    # Extract the real XY reference flags/operations and homing publication.
    flags = section(printer_h, '    static void setXYHomed(', '    static float feedrate;')
    homed = section(printer_h, '    static INLINE uint8_t isAxisHomed(', '\n    // Decide whether homeAxes')
    home = section(printer_h, '    static INLINE bool areAxisHomed()', '\n    static INLINE uint8_t isAllSwitchedOff()')
    tool = section(printer_h, '    static bool toolHomingRequired()', '    static bool movementUnlocked()')
    unlock = section(printer_h, '    static bool movementUnlocked()', '    static void allowMovement()')
    files['references.inc'] = flags + homed + home + tool + unlock
    extruder = read('Extruder.cpp')
    handoff = section(extruder, 'bool Extruder::selectExtruderById(', '\nvoid Extruder::applyCurrentSettings()')
    files['tool-switch.inc'] = replace(handoff, '        current = &extruder[extruderId];', '        current = &extruder[extruderId];\n        Printer::senseOffsetControl.revokeContextLocked();')
    files['tool-move.inc'] = section(extruder, 'static bool moveToolOffset(', '\nvoid ToolOffsets::adjustSecondary(')
    # The other shipping zeroing owner is the full SenseOffset decoder; its
    # real stored-limit writes already revoke the same fence. Homing enters
    # through disableCMPnow. Only the actual independent UI toggle is added.
    zero = section(read('UiActions.cpp'), '    case UI_ACTION_DIGIT_HOMING: {', '    case UI_ACTION_DIGIT_COMPENSATION:')
    files['zero-action.inc'] = replace(zero, '        Printer::strainGauge.setZeroingEnabled(enabled);',
        '        {\n            InterruptProtectedBlock lock;\n            Printer::senseOffsetControl.revokeContextLocked();\n            Printer::strainGauge.setZeroingEnabled(enabled);\n        }')
    files['zero-store.inc'] = section(read('EepromZoneRuntime.cpp'), 'void EEPROM::storeDigitZeroing(', '\nvoid EEPROM::storeDigitCompensation(')
    cpp = files['collector.cpp']
    cpp = replace(cpp, '~InterruptProtectedBlock(){interruptsEnabled=previous;}', '~InterruptProtectedBlock(){unprotect();}\n    void unprotect(){interruptsEnabled=previous;}')
    cpp = replace(cpp, 'struct Com {static void printFLN(const char*){}};', 'struct Com {template<class... T> static void printFLN(T...){} template<class... T> static void printErrorFLN(T...){}};')
    cpp = replace(cpp, '''struct Tool {uint8_t id;float offsetMM[2];};
Tool extruder[2]={{0,{0,0}},{1,{33.6f,0}}};
struct Extruder {static Tool* current;static bool allHeatersCalibrated(){return true;}};''', '''struct ToolOffsetsFixture {
    float mm[2];
    float operator[](unsigned a)const{return mm[a];}
    int32_t steps(unsigned a)const{return int32_t(mm[a]*1280);}
};
struct Tool {uint8_t id;ToolOffsetsFixture offsetMM;uint8_t advanceL;};
Tool extruder[2]={{0,{{0,0}},0},{1,{{33.6f,0}},100}};
struct Extruder {
    static Tool* current;
    static bool allHeatersCalibrated(){return true;}
    static bool selectExtruderById(uint8_t,bool);
    static void applyCurrentSettings();
};''')
    cpp = replace(cpp, 'struct ExtrusionCompensation {using Units=int32_t;Units rem=77;Units remainderUnits()const{return rem;}void restoreRemainderUnits(Units v){rem=v;}};', '#include "task0043-context-fixture.h"\n#include "ZMotion.h"\n#include "ExtrusionCompensation.h"\nnamespace EepromZones {bool machineSettingsReady(){return true;}}')
    # Actual normalized FlowProfile and logical E owner. The queue result
    # itself is still supplied by the existing producer fixture.
    i = cpp.index('struct DigitCompensation {')
    j = cpp.index('#include "task0043-context-fixture.h"', i)
    cpp = cpp[:i] + '#include "DigitCompensation.h"\n#include "ExtrusionPlanner.h"\n' + cpp[j:]
    cpp = replace(cpp, 'DigitCompensation digitCompensation;', 'DigitCompensation digitCompensation{2000,6100};')
    cpp = replace(cpp, 'struct {float r=0.125f;float stepRemainder()const{return r;}void restoreStepRemainder(float v){r=v;}} extrusionPlanner;', 'ExtrusionPlanner extrusionPlanner;')
    cpp = replace(cpp, 'void setEPositionMM(float e,float rem=0){moveTarget.setMachineMM(E_AXIS,e,rem);}', '#include "dep-eposition.inc"')
    cpp = replace(cpp, 'Printer::moveTarget=draft;', 'Printer::moveTarget=draft;\n        Printer::extrusionPlanner.setLogicalPosition({draft.machineMM(E_AXIS),draft.remainderMM(E_AXIS)});')
    cpp = replace(cpp, 'struct Com {template<class... T>', 'struct Com {static constexpr const char* tSpeedMultiply="speed";static constexpr const char* tFlowMultiply="flow";template<class... T>')
    cpp = replace(cpp, 'ZOffset zOffset;', 'ZOffset zOffset;\nfloat feedrate=20,menuExtrusionFactor=1;\nint feedrateMultiply=100;\n#include "dep-multipliers.inc"')
    cpp = replace(cpp, 'struct {bool compensationEnabled()const{return true;}} zMotion;', 'ZMotion zMotion{1280};')
    cpp = replace(cpp, 'bool areAxisHomed(){return true;} void admitPrintMotion(){printJob.admitPrintMotion();}', '''bool areAxisHomed(); void admitPrintMotion(){printJob.admitPrintMotion();}
void disableCMPnow();void disableCMPnow(bool wait);void enableCMPnow();
static constexpr uint8_t xHomedMask=1,yHomedMask=2,toolHomingShift=2;
static uint8_t xyReferenceFlags=3;
static struct XYFixture {void clearQueuedOvertravel(uint8_t){}} xyMotion;
bool movementUnlocked_=true;
bool blockAll=false;
#include "references.inc"''')
    # The actual references are defined above; declarations use namespace
    # linkage. Avoid a static/non-static mismatch in the extracted header.
    cpp = replace(cpp, 'bool areAxisHomed(); void admitPrintMotion()', 'static inline bool areAxisHomed(); void admitPrintMotion()')
    cpp = replace(cpp, 'void disableCMPnow();void disableCMPnow(bool wait);', 'void disableCMPnow();void disableCMPnow(bool wait);\nstatic inline void setHomed(int8_t,int8_t,int8_t);')
    cpp = replace(cpp, 'static bool isAnyScanRunning(){return false;}', 'static bool scan=false;\nstatic bool isAnyScanRunning(){return scan;}')
    cpp = replace(cpp, 'enum class MotionWait {QueueAndZ};enum class PauseWait {Resume};\nbool waitForMotion(MotionWait,PauseWait){return !Printer::printJob.commandsBlocked();}', '''enum class MotionWait {QueueAndZ,AllOutputs};enum class PauseWait {Resume,Cancel};
static bool toolWaitOK=true;
bool waitForMotion(MotionWait wait,PauseWait){return !Printer::printJob.commandsBlocked()&&(wait!=MotionWait::AllOutputs||toolWaitOK);}
void serviceTemperatureTick(){}''')
    files['collector.cpp'] = cpp
    # Adapt only the private fixture's storage/UIDisplay doubles. Do not
    # alter the existing writer regression or copy a second controller.
    fixture = (tests / 'task0043-prime-owned-writers.inc').read_text(encoding='utf-8')
    fixture = replace(fixture, 'F_RF_MOD_SENSEOFFSET_OFFSET_MAX};', 'F_RF_MOD_SENSEOFFSET_OFFSET_MAX,F_RF_ZERO_DIGIT_STATE};')
    fixture = replace(fixture, 'static Patch word(Field f,int16_t v){return {f,v};}', 'static Patch word(Field f,int16_t v){return {f,v};}\n    static Patch byte(Field f,int16_t v){return {f,v};}')
    fixture = replace(fixture, 'struct UIDisplay {void senseOffsetUpAction();void senseOffsetDownAction();} ui;', '''struct UIDisplay {
    struct ScopedActionExclusion {explicit ScopedActionExclusion(UIDisplay&){} ~ScopedActionExclusion(){}};
    void senseOffsetUpAction();void senseOffsetDownAction();
    void setStatusP(const char*){}void refreshPage(){}
} ui;
static UIDisplay& uid=ui;''')
    # Legacy activation is covered by the original writer replay; omit
    # its unused fixture wrapper from this context-only instantiation.
    i = fixture.index('namespace Printer {void enableSenseOffsetnow();}')
    j = fixture.index('struct WriterEvent {',i)
    fixture = fixture[:i] + fixture[j:]
    # Keep the existing event schema and actual write-site oracle; replace
    # only its event list with this independent context matrix.
    i = fixture.index('static const WriterEvent writerEvents[]={')
    j = fixture.index('static const WriterEvent* writerEvent',i)
    fixture = fixture[:i] + '#include "task0043-prime-owned-pause-thermal.inc"\n#include "task0043-prime-owned-deposition.inc"\n#include "task0043-prime-owned-context.inc"\n' + fixture[j:]
    files['context-writers.inc'] = fixture
    source = files['owned-collector.inc']
    source = replace(source, '#include "task0043-prime-owned-writers.inc"', '#include "context-writers.inc"')
    source = replace(source, '    writes=writerCalls=0;', '    resetContext();\n    writes=writerCalls=0;')
    source = replace(source, 'extrusionCompensation.rem=77;', 'extrusionCompensation.restoreRemainderUnits(77);')
    source = replace(source, 'assert(cases==78&&accepted==9);', 'assert(cases==6*contextCases&&accepted==3*contextControls);')
    source = replace(source, 'Task0043 actual writer/owned collector:', 'Task0043 actual context/owned collector:')
    # Preserve the old context matrix, then exercise the newly composed
    # owners at the same three timings in the same numerical session.
    anchor = 'NUM_EXTRUDER,cases,accepted,SessionDelivery::old,SessionDelivery::equalTimeOld,SessionDelivery::revoked);\n}'
    source = replace(source, anchor, anchor[:-2] + '''
    cases=accepted=0;
    for(bool enabled:{true,false})for(writerWhen=0;writerWhen<3;++writerWhen)for(const auto& event:pauseThermalEvents){
        writerEvent=&event;run(Profile::Normal,Fault::None,0,enabled);
    }
    writerEvent=nullptr;
    assert(cases==6*pauseThermalCases&&accepted==3*pauseThermalControls);
    std::printf("Task0043 pause/thermal owned collector: tools=%d cases=%u accepted=%u revoked=%u recognition-off=%u PASS\\n",
                NUM_EXTRUDER,cases,accepted,cases/2-accepted,cases/2);
}''')
    # Reuse the existing independent expected effects and verify the
    # actual prime-owned setup and successful restoration. This does not
    # change the simulated queue, ADC cadence or rate/aperture premises.
    files['prime.inc'] = replace(files['prime.inc'], '    queueLines(settings);',
        '    assertPrimeSetup(settings.flow);\n    queueLines(settings);')
    # Capture the actual final wait outcome and pre-cleanup state; do not
    # infer settlement from the separate producer/reference acceptance.
    files['prime.inc'] = replace(files['prime.inc'], '    lateRecognitionEvent();',
        '    lateRecognitionEvent();\n    captureDepositionExit(settled);')
    source = replace(source, 'extrusionPlanner.r=0.125f;', 'extrusionPlanner.restoreStepRemainder(0.125f);')
    source = replace(source, 'assert(zOffset.setPersistentOffset({0,-10},50,1280));', 'assert(mesh.publishProfile(original,50));')
    source = replace(source, '    assert(digitCompensation.flowProfile().maxDigits==6100);',
        '    assert(digitCompensation.flowProfile().maxDigits==6100);\n    assertDepositionRestored(f!=Fault::StopWait&&f!=Fault::StopService);')
    anchor = 'NUM_EXTRUDER,cases,accepted,cases/2-accepted,cases/2);\n}'
    source = replace(source, anchor, anchor[:-2] + '''
    cases=accepted=0;
    for(bool enabled:{true,false})for(writerWhen=0;writerWhen<3;++writerWhen)for(const auto& event:DepositionEvents::variants){
        const WriterEvent adapted("deposition",event.act,event.revoke);
        writerEvent=&adapted;run(Profile::Normal,Fault::None,0,enabled);writerEvent=nullptr;
    }
    assert(cases==102&&accepted==27);
    std::printf("Task0043 deposition owned collector: tools=%d cases=%u accepted=%u revoked=%u recognition-off=%u PASS\\n",
                NUM_EXTRUDER,cases,accepted,cases/2-accepted,cases/2);
}''')
    files['owned-collector.inc'] = source
    return files


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / 'Repetier'
    with TemporaryDirectory(prefix='rfx-task0043-owned-context-') as tmp:
        build = Path(tmp)
        for name, content in fragments(tests, fw).items():
            (build / name).write_text(content, encoding='utf-8')
        for tools in (1, 2):
            exe = build / f'context-{tools}'
            subprocess.run([os.environ.get('CXX','c++'), '-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(build),'-I',str(fw),'-I',str(tests),f'-DNUM_EXTRUDER={tools}',str(build/'collector.cpp'),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True,timeout=30)


if __name__ == '__main__':
    main()
