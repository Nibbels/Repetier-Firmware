#!/usr/bin/env python3
"""Task-private actual PrintPause replay using canonical source extraction.
Only temporary copies of the shared replay are instrumented. No source edits."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
def once(text, old, new):
    assert text.count(old)==1, old
    return text.replace(old,new,1)

cpp=(ROOT/"tests/pause-sense-offset.cpp").read_text()
driver=(ROOT/"Repetier/Drv8711.cpp").read_text()
owner=driver[driver.index("uint8_t configuredCurrent("):driver.index("uint8_t microstepMode(")]
cpp=once(cpp, "namespace Drv8711 { void setExtruderStandby(bool) {} }", r'''
static uint8_t configuredCurrents[5]={110,110,105,90,95};
static bool extruderStandby=false;
static uint8_t registerCurrent[NUM_EXTRUDER]={};
static unsigned currentWrites=0;
uint8_t channelForAxis(uint8_t axis) {return axis+1;}
void writeMotorCurrent(uint8_t channel,uint8_t level) {
    assert(interruptsEnabled && channel>=4 && channel<4+NUM_EXTRUDER);
    registerCurrent[channel-4]=level;
    ++currentWrites;
}
namespace Drv8711 {
''' + owner + "}")

ui=(ROOT/"Repetier/UiSettings.cpp").read_text()
motorCases=ui[ui.index("    case UI_ACTION_CHOOSE_MOTOR_X:"):ui.index("    case UI_ACTION_FLOW_MIN:")]
ids=[line for line in (ROOT/"Repetier/Ui.h").read_text().splitlines() if line.startswith("constexpr int UI_ACTION_CHOOSE_MOTOR_")]
step=next(line for line in ui.splitlines() if line.startswith("#define INCREMENT_MIN_MAX("))
runtime=(ROOT/"Repetier/EepromZoneRuntime.cpp").read_text()
store=runtime[runtime.index("bool EEPROM::storeMotorCurrent("):runtime.index("\n}", runtime.index("bool EEPROM::storeMotorCurrent("))+2]
panel="\n".join(ids+[step])+r'''
namespace EEPROM {
using namespace EepromZones;
static uint8_t committedAxis;
static bool commit=true;
Field at(Field field,uint8_t delta){return static_cast<Field>(address(field)+delta);}
constexpr uint8_t DRV8711_NUM_CHANNELS=5;
bool persist(Patch p) {
    committedAxis=p.pos-address(Field::F_RF_MOTOR_CURRENT);
    return commit;
}
bool storeMotorCurrent(uint8_t,uint8_t);
}
using namespace EEPROM;
'''+store+r'''
void panelCurrent(int action,int8_t increment) {
#define PROGMEM
#define pgm_read_byte(p) (*(p))
    switch(action) {
'''+motorCases+"}\n}\n#undef pgm_read_byte\n#undef PROGMEM\n"
scenario=r'''
void motorCurrentLifecycle() {
    pollDuringMoves=false;
    for (int i=0;i<NUM_EXTRUDER;++i) {
        registerCurrent[i]=configuredCurrents[E_AXIS+i];
        extruder[i].tempControl.targetTemperatureC=200;
    }
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isWarmPause());
    const uint32_t due=clockMs+EXTRUDER_CURRENT_PAUSE_DELAY;
    Printer::pause.serviceStandby(due);
    assert(Printer::pause.isWarmPause() && currentWrites==0);
    clockMs=due+1;
    Printer::pause.serviceStandby(clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    assert(currentWrites==NUM_EXTRUDER);
    for (int i=0;i<NUM_EXTRUDER;++i) {
        assert(registerCurrent[i]==32);
        assert(configuredCurrents[E_AXIS+i]==90+5*i);
    }
    Printer::pause.serviceStandby(clockMs+1);
    assert(currentWrites==NUM_EXTRUDER);
    for(uint8_t tool=0;tool<NUM_EXTRUDER;++tool) {
        const uint8_t axis=E_AXIS+tool;
        const auto before=configuredCurrents[axis];
        panelCurrent(UI_ACTION_CHOOSE_MOTOR_E0+tool,1);
        assert(committedAxis==axis && configuredCurrents[axis]==before+1);
        assert(registerCurrent[tool]==32 && currentWrites==NUM_EXTRUDER);
    }
    const auto normal=configuredCurrents[E_AXIS];
    commit=false;
    panelCurrent(UI_ACTION_CHOOSE_MOTOR_E0,1);
    assert(configuredCurrents[E_AXIS]==normal);
    commit=true;
    if(NUM_EXTRUDER==1) {
        committedAxis=255;
        panelCurrent(UI_ACTION_CHOOSE_MOTOR_E1,1);
        assert(committedAxis==255);
    }
    duringHeatWait=[]() {
        for(int i=0;i<NUM_EXTRUDER;++i)
            assert(registerCurrent[i]==configuredCurrents[E_AXIS+i]);
    };
    assert(Printer::pause.resume());
    duringHeatWait=nullptr;
    assert(Printer::pause.isWarmPause());
    assert(currentWrites==2*NUM_EXTRUDER);
    for(int i=0;i<NUM_EXTRUDER;++i)
        assert(registerCurrent[i]==configuredCurrents[E_AXIS+i]);
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    for(int i=0;i<NUM_EXTRUDER;++i)
        assert(registerCurrent[i]==configuredCurrents[E_AXIS+i]);
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    Printer::pause.serviceStandby(clockMs+EXTRUDER_CURRENT_PAUSE_DELAY+1);
    assert(registerCurrent[0]==32);
    Printer::pause.cancel();
    assert(registerCurrent[0]==configuredCurrents[E_AXIS]);
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    Printer::pause.serviceStandby(clockMs+EXTRUDER_CURRENT_PAUSE_DELAY+1);
    const auto writes=currentWrites;
    { InterruptProtectedBlock lock; Printer::pause.cancelLocked(); }
    assert(registerCurrent[0]==32 && currentWrites==writes);

}
'''
cpp=once(cpp,"int main(int argc, char** argv) {",panel+scenario+"\nint main(int argc, char** argv) {")
cpp=once(cpp,'    if (!std::strcmp(argv[1], "park"))',
         '    if (!std::strcmp(argv[1], "motor-current"))\n        motorCurrentLifecycle();\n    else if (!std::strcmp(argv[1], "park"))')
runner=(ROOT/"tests/pause-sense-offset.py").read_text()
# Retain compilation and real firmware extraction; replace just scenario lists.
runner,n=re.subn(r"for scenario in \([\s\S]*?\):\n            subprocess\.run",
                 'for scenario in ("motor-current",):\n            subprocess.run',runner)
assert n==2
# The ordinary runner owns the separate digit-zero variant; this overlay
# retains its original two stock motor-current cases only.
begin=runner.index("        # The old alternate digit-zero policy remains")
end=runner.index('        subprocess.run([*compile_replay, "-DNUM_EXTRUDER=2"',begin)
runner=runner[:begin]+runner[end:]
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    (work/"Repetier").symlink_to(ROOT/"Repetier",target_is_directory=True)
    (work/"research").symlink_to(ROOT/"research",target_is_directory=True)
    (work/"tests").mkdir()
    (work/"tests/pause-jog-handoff.inc").symlink_to(ROOT/"tests/pause-jog-handoff.inc")
    (work/"tests/scan_settings_variant.py").symlink_to(ROOT/"tests/scan_settings_variant.py")
    (work/"tests/pause-sense-offset.cpp").write_text(cpp)
    script=work/"tests/pause-sense-offset.py"
    script.write_text(runner)
    subprocess.run([sys.executable,str(script)],check=True)
