"""Task0043: single volatile P, persistent default P and one shared cap.

Owner retired M3909; no volatile S or independent enable mode required.
Private comparison only. Legacy panel zero/wrap and reserved AutoStart byte
are premises; schema, epoch and production integration remain gated.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def single_threshold_header(header, shared):
    replace, section = shared["replace"], shared["section"]
    h = shared["candidate"](header)
    h = replace(h, "public:\n    struct Limits", """public:
    static constexpr int16_t factoryThresholdDigits = 7500;
    static constexpr int16_t maximumThresholdDigits = EMERGENCY_PAUSE_DIGITS_MAX;
    struct Limits""")
    h = replace(h, ": maxMicrometers_(maxMicrometers) {}", ": storedMicrometers_(maxMicrometers) {}")
    h = replace(h, "return {thresholdDigits_, maxMicrometers_};", "return selectedLocked();")
    h = replace(h, "return thresholdDigits_ == limits.thresholdDigits && maxMicrometers_ == limits.maxMicrometers;",
                "const auto selected = selectedLocked();\n        return selected.thresholdDigits == limits.thresholdDigits && selected.maxMicrometers == limits.maxMicrometers;")
    h = replace(h, section(h, "    void setMaxMicrometers(", "    // Publish a coherent saved pair"), "")
    h = replace(h, section(h, "    void activateStoredLimits()", "    bool inLearningRange() const"), """    // Explicit owner boundary, never the temporary Ready/Idle indication.
    void resetSelection() {
        InterruptProtectedBlock lock;
        revokePresetLocked();
        thresholdDigits_ = inheritDefault;
        resetWindow();
    }

""")
    h = replace(h, "        revokePresetLocked();\n        thresholdDigits_ = digits;",
                """        if (digits < 0 || digits > maximumThresholdDigits) return;
        revokePresetLocked();
        thresholdDigits_ = digits;
        resetWindow();""")
    h = replace(h, "        storedMicrometers_ = micrometers;", "        storedMicrometers_ = micrometers;\n        resetWindow();")
    h = replace(h, "const bool apply = exitAdmitted && preset_ == PresetPhase::Prepared;",
                "const bool apply = exitAdmitted && preset_ == PresetPhase::Prepared && digits > 0 && digits <= maximumThresholdDigits;")
    h = replace(h, "        if (apply) thresholdDigits_ = digits;", "        if (apply) { thresholdDigits_ = digits; resetWindow(); }")
    h = replace(h, "    volatile int16_t thresholdDigits_ = 0;\n    volatile int16_t maxMicrometers_;\n    volatile int16_t storedDigits_ = 0;\n    volatile int16_t storedMicrometers_ = 0;\n    bool autoStart_ = false;", """    static constexpr int16_t inheritDefault = -1;
    Limits selectedLocked() const {
        return {thresholdDigits_ == inheritDefault ? storedDigits_ : thresholdDigits_, storedMicrometers_};
    }
    volatile int16_t thresholdDigits_ = inheritDefault;
    volatile int16_t storedDigits_ = factoryThresholdDigits;
    volatile int16_t storedMicrometers_;""")
    return h


def panel_actions(actions, shared):
    # Retain legacy zero/wrap as an explicit comparative premise, NOT a
    # final decision on temporary OFF. Unify the tested positive upper
    # endpoint and preserve +/- step transitions. Never write EEPROM here.
    start = actions.index("namespace {\nconstexpr double modMenuSenseLimit")
    assert start == 0
    return """namespace {
constexpr int16_t modMenuSenseMax = SenseOffsetControl::maximumThresholdDigits;
int16_t senseStep(int16_t digits) {
    return digits >= 2000 ? 250 : digits >= 500 ? 100 : 50;
}
}
void UIDisplay::senseOffsetUpAction() {
    auto& controller = Printer::senseOffsetControl;
    const int16_t digits = controller.limits().thresholdDigits;
    const int16_t step = senseStep(digits);
    controller.setThresholdDigits(digits == modMenuSenseMax ? 0 :
        digits >= modMenuSenseMax - step ? modMenuSenseMax : digits + step);
}
void UIDisplay::senseOffsetDownAction() {
    auto& controller = Printer::senseOffsetControl;
    const int16_t digits = controller.limits().thresholdDigits;
    const int16_t step = senseStep(digits);
    controller.setThresholdDigits(digits == 0 ? modMenuSenseMax :
        digits < step ? 0 : digits - step);
}
"""



def fragments(tests, fw):
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = shared["replace"], shared["section"]
    selection = runpy.run_path(str(tests / "task0043-m3909-selection.py"))
    files = selection["fragments"](tests, fw)
    # Owner retired M3909 completely. Keep only the actual owner wrappers
    # and remove the old command comparison from this successor.
    del files["command.inc"]
    h = single_threshold_header((fw / "SenseOffsetControl.h").read_text(encoding="utf-8"), shared)
    files["SenseOffsetControl.h"] = h
    files["actions.inc"] = panel_actions(files["actions.inc"], shared)
    live = (fw / "EepromZoneLive.cpp").read_text(encoding="utf-8")
    # Exercise actual SenseOffset block decode/encode, not a synthetic
    # decoder. Keep the historical record width in this private comparison.
    # No schema/format migration is selected: the old byte is simply ignored
    # on load, and the fixture's proposed encoder writes reserved zero.
    # CU069 already ignores/canonicalizes the separate Digit Homing byte.
    decode = section(live.split("bool LiveSettings::applyBlock(",1)[1], "    case SenseOffset: {", "    case Pressure: {")
    decode = replace(decode, "        Printer::senseOffsetControl.setMaxMicrometers(limit);Printer::senseOffsetControl.setAutoStart(d.u8(Field::F_RF_MOD_SENSEOFFSET_AUTOSTART));\n", "")
    encode = section(live, "    case SenseOffset: {", "    case Pressure: {")
    encode = replace(encode, "Printer::senseOffsetControl.autoStart()", "0")
    files["standard-decode.inc"] = decode
    files["standard-encode.inc"] = encode
    return files


def fixture(tests, replace):
    # Reuse the independent legacy comparison's actual owner matrix; do not
    # modify that original test or lower its expectations.
    s = (tests / "task0043-m3909-selection.cpp").read_text(encoding="utf-8")
    s = replace(s, 'enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX};', '''#define NUM_EXTRUDER 2
#include "EepromZoneLayout.h"
using EepromZones::Field;
using EepromZones::SenseOffset;
using EepromZones::Pressure;
namespace Printer {
struct Digit {bool z=true;void setDigitZEnabled(bool b){z=b;}bool digitZEnabled()const{return z;}} digitCompensation;
}
struct Record {
    uint16_t p,s;uint8_t oldMode,reserved,digit;
    unsigned modeReads=0,modeWrites=0,reservedReads=0,reservedWrites=0;
    Record(uint16_t p_,uint16_t s_,uint8_t mode_,uint8_t reserved_,uint8_t digit_)
        :p(p_),s(s_),oldMode(mode_),reserved(reserved_),digit(digit_){}
    uint16_t u16(Field f){assert(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS||f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?p:s;}
    uint8_t u8(Field f){
        switch(f){
        case Field::F_RF_MOD_SENSEOFFSET_AUTOSTART:++modeReads;return oldMode;
        case Field::ReservedDigitHoming:++reservedReads;return reserved;
        case Field::F_RF_DIGIT_CMP_STATE:return digit;
        default:assert(false);return 0;
        }
    }
    void u16(Field f,uint16_t v){if(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS)p=v;else{assert(f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);s=v;}}
    void u8(Field f,uint8_t v){
        switch(f){
        case Field::F_RF_MOD_SENSEOFFSET_AUTOSTART:++modeWrites;oldMode=v;break;
        case Field::ReservedDigitHoming:++reservedWrites;reserved=v;break;
        case Field::F_RF_DIGIT_CMP_STATE:digit=v;break;
        default:assert(false);
        }
    }
};
static void decodeDefault(Record& d){switch(SenseOffset){
#include "standard-decode.inc"
default:assert(false);
}}
static void encodeDefault(Record& w){switch(SenseOffset){
#include "standard-encode.inc"
default:assert(false);
}}''')
    # Keep the existing actual-owner fixture declarations and codec adapter,
    # not the retired command-specific matrices. Their original test file
    # remains unchanged as historical independent evidence.
    s = s[:s.index("static void command(")]
    s = replace(s, '#include "command.inc"\n', '')
    s = replace(s, 'static bool isAnyScanRunning(){return scan;}\n', '')
    s = replace(s, "bool automatic=true", "bool oldMode=true")
    s = replace(s, "static void reset(int16_t p=1000", "static void reset(int16_t p=7500")
    s = replace(s, "eeP=p;eeS=s;senseOffsetControl.publishStoredLimits(p,s);senseOffsetControl.setAutoStart(automatic);",
                "eeP=p;eeS=s;Record rec{uint16_t(p),uint16_t(s),uint8_t(oldMode),1,1};decodeDefault(rec);assert(!rec.modeReads&&!rec.reservedReads);")
    s = replace(s, "eq(automatic?p:0,s);", "eq(p,s);")
    return s + '''
static bool finish(int16_t p=1500,bool admitted=true){
    InterruptProtectedBlock lock;
    return senseOffsetControl.finishPresetLocked(admitted,p);
}
static void automatic(){assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset()&&finish());}
static void panelDomain(){
    unsigned n=0;
    for(int p=0;p<=11000;++p){
        const int step=p>=2000?250:p>=500?100:50;
        reset();senseOffsetControl.setThresholdDigits(p);ui.senseOffsetUpAction();
        eq(p==11000?0:(p+step>11000?11000:p+step),180);saved(7500,180);assert(!writes);
        reset();senseOffsetControl.setThresholdDigits(p);ui.senseOffsetDownAction();
        eq(p==0?11000:(p<step?0:p-step),180);saved(7500,180);assert(!writes);n+=2;
    }
    assert(n==22002);
    std::printf("Task0043 single P panel: %u exhaustive +/- cases PASS\\n",n);
}
static void boundaries(){
    unsigned n=0;
    for(bool oldMode:{false,true})for(bool overridden:{false,true})
    for(bool homed:{false,true})for(unsigned axes=0;axes<8;++axes){
        reset(7500,180,oldMode);if(overridden)automatic();
        homingOK=homed;homeAxesAndEnableCompensation(axes&1,axes&2,axes&4);
        eq(overridden&&!(homed&&axes==7)?1500:7500,180);
        assert(cmpEnables==unsigned(homed));saved(7500,180);assert(!writes);++n;
    }
    for(bool goodWait:{false,true})for(bool allowed:{false,true}){
        reset();admitPrintMotion();automatic();assert(printJob.beginCompletion());
        eq(1500,180);waitOK=goodWait;admitted=allowed;printJob.runCompletion(true);
        eq(goodWait&&allowed?7500:1500,180);
        assert(presentations==unsigned(goodWait&&allowed));saved(7500,180);assert(!writes);++n;
    }
    reset();senseOffsetControl.setThresholdDigits(1600);stopPrint();eq(1600,180);assert(!stops);++n;
    admitPrintMotion();stopPrint();eq(7500,180);assert(stops==1&&printJob.stopBraking());++n;
    assert(n==70);
    std::printf("Task0043 single P boundaries: %u actual wrapper cases PASS (physical outcomes supplied)\\n",n);
}
static void standardDefaults(){
    unsigned n=0;
    for(uint8_t old:{uint8_t(0),uint8_t(1)})
    for(int p:{1,1000,7500,8800,10999,11000})
    for(int max:{1,180,300})
    for(uint8_t reserved:{uint8_t(1),uint8_t(2)})
    for(uint8_t digit:{uint8_t(1),uint8_t(2)})
    for(bool overridden:{false,true}){
        reset();if(overridden)automatic();
        Record in{uint16_t(p),uint16_t(max),old,reserved,digit};
        decodeDefault(in);assert(!in.modeReads&&!in.reservedReads);eq(overridden?1500:p,max);
        assert(digitCompensation.digitZEnabled()==(digit==1));
        const auto stored=senseOffsetControl.storedLimits();
        assert(stored.thresholdDigits==p&&stored.maxMicrometers==max);
        Record out{0,0,255,255,0};encodeDefault(out);
        assert(out.modeWrites==1&&out.oldMode==0&&out.p==p&&out.s==max&&out.digit==digit);
        assert(out.reservedWrites==1&&out.reserved==0);
        admitPrintMotion();idleStatus.schedule(UINT32_MAX-200);visitStandby(300);
        assert(printJob.isIdle());admitPrintMotion();eq(overridden?1500:p,max);
        homeAxesAndEnableCompensation(true,true,true);eq(p,max);
        assert(!writes);++n;
    }
    assert(n==288);
    std::printf("Task0043 single P defaults: %u decoder/old-byte/idle/override cases PASS\\n",n);
}
static void editsAndFence(){
    reset();automatic();ui.senseOffsetUpAction();eq(1600,180);saved(7500,180);assert(!writes);
    EEPROM::storeSenseOffsetSettings(2400,200,true,true);eq(1600,200);saved(2400,200);assert(writes==1);
    writeOK=false;EEPROM::storeSenseOffsetSettings(999,99,true,true);eq(1600,200);saved(2400,200);assert(writes==2);
    senseOffsetControl.resetSelection();eq(2400,200);
    senseOffsetControl.setThresholdDigits(0);eq(0,200);senseOffsetControl.resetSelection();eq(2400,200);
    // Exercise invalid values with a genuine override, not just the
    // inherited value: accepting -1 would otherwise be observationally
    // indistinguishable. Reject without losing a prepared proposal.
    for(int selected:{0,1600,11000})for(int p:{-32768,-1,11001,32767}){
        reset(2400,200);senseOffsetControl.setThresholdDigits(selected);
        assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
        senseOffsetControl.setThresholdDigits(p);eq(selected,200);
        assert(finish(1700));eq(1700,200);saved(2400,200);assert(!writes);
    }
    // Same-value/ABA writes revoke both collecting and prepared proposals;
    // a pure read does not. Negative/out-of-domain automatic results fail.
    for(bool late:{false,true})for(unsigned event=0;event<5;++event){
        reset();automatic();assert(senseOffsetControl.beginPreset());
        if(late)assert(senseOffsetControl.preparePreset());
        if(event==0)eq(1500,180);
        if(event==1){ui.senseOffsetUpAction();ui.senseOffsetDownAction();}
        if(event==2)senseOffsetControl.setThresholdDigits(1500);
        if(event==3)EEPROM::storeSenseOffsetSettings(7500,90,false,true);
        if(event==4)senseOffsetControl.resetSelection();
        if(!late)assert(senseOffsetControl.preparePreset()==(event==0));
        assert(finish(1600)==(event==0));
        eq(event==0?1600:event==4?7500:1500,event==3?90:180);
        assert(!finish(1700));assert(interruptsEnabled);
    }
    for(int p:{-32768,-1,0,11001,32767}){
        reset();assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
        assert(!finish(p));eq(7500,180);
    }
    // Actual old numerical observation window must not span selection
    // or cap changes. Nine old samples cannot produce an immediate request.
    for(unsigned event=0;event<3;++event){
        reset(1000);
        for(unsigned i=0;i<9;++i)
            assert(!senseOffsetControl.observe(3000,0,senseOffsetControl.limits()));
        if(event==0)senseOffsetControl.setThresholdDigits(1500);
        if(event==1)EEPROM::storeSenseOffsetSettings(1500,0,true,false);
        if(event==2)EEPROM::storeSenseOffsetSettings(0,90,false,true);
        for(unsigned i=0;i<9;++i)
            assert(!senseOffsetControl.observe(3000,0,senseOffsetControl.limits()));
        assert(senseOffsetControl.observe(3000,0,senseOffsetControl.limits())>0);
    }
    std::puts("Task0043 single P: default/cap publication, failed storage, manual ABA, proposal domain and fresh window PASS");
}
int main(){
    eq(7500,180); // constructor before any supplied decoder
    panelDomain();boundaries();standardDefaults();editsAndFence();
}
'''


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    with TemporaryDirectory(prefix="rfx-task0043-standard-selection-") as temp:
        build = Path(temp)
        # Exercise the actual production owner's positive-domain API before
        # creating the historical comparison overlay in this directory.
        domain = build / "selection-domain"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(fw),
                        str(tests / "task0043-selection-domain.cpp"),
                        "-o", str(domain)], check=True)
        subprocess.run([str(domain)], check=True, timeout=30)
        for name, content in fragments(tests, fw).items():
            (build / name).write_text(content, encoding="utf-8")
        cpp = build / "standard.cpp"
        cpp.write_text(fixture(tests, shared["replace"]), encoding="utf-8")
        exe = build / "standard"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
