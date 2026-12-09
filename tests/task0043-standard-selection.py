"""Always-on SenseOffset selection comparison; research only.

Reuse the exact existing M3909/lifetime test and candidate generation.
No shipping code/schema/default-number change. Keep the legacy command
edit/query/P0 behavior of that *comparison* as a premise, not a decision.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = shared["replace"], shared["section"]
    selection = runpy.run_path(str(tests / "task0043-m3909-selection.py"))
    files = selection["fragments"](tests, fw)
    h = files["SenseOffsetControl.h"]
    # Remove the old gate and its lifetime altogether. The existing overlay
    # still separates explicit per-field compatibility edits from defaults.
    h = replace(h, "int16_t(autoStart_ ? storedDigits_ : 0)", "storedDigits_")
    h = replace(h, section(h, "    void activateStoredLimits() {", "    // Experiment: a setting override"), "")
    h = replace(h, section(h, "    bool disable() {", "    bool inLearningRange() const"), "")
    h = replace(h, "    bool autoStart_ = false;\n", "")
    h = replace(h, ": maxMicrometers_(maxMicrometers) {}", ": maxMicrometers_(maxMicrometers), storedMicrometers_(maxMicrometers) {}")
    h = replace(h, "volatile int16_t storedMicrometers_ = 0;", "volatile int16_t storedMicrometers_;")
    files["SenseOffsetControl.h"] = h
    live = (fw / "EepromZoneLive.cpp").read_text(encoding="utf-8")
    # Exercise actual SenseOffset block decode/encode, not a synthetic
    # decoder. Keep the historical record width in this private comparison.
    # No schema/format migration is selected: the old byte is simply ignored
    # on load, and the fixture's proposed encoder writes reserved zero.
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
    s = replace(s, 'enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX};', '''enum class Field {
    F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX,
    F_RF_MOD_SENSEOFFSET_AUTOSTART,F_RF_ZERO_DIGIT_STATE,F_RF_DIGIT_CMP_STATE
};
namespace Printer {
struct Gauge {bool z=true;void setZeroingEnabled(bool b){z=b;}bool zeroingEnabled()const{return z;}} strainGauge;
struct Digit {bool z=true;void setDigitZEnabled(bool b){z=b;}bool digitZEnabled()const{return z;}} digitCompensation;
}
enum Block { SenseOffset, Pressure };
struct Record {
    uint16_t p,s;uint8_t oldMode,zero,digit;
    unsigned modeReads=0,modeWrites=0;
    Record(uint16_t p_,uint16_t s_,uint8_t mode_,uint8_t zero_,uint8_t digit_)
        :p(p_),s(s_),oldMode(mode_),zero(zero_),digit(digit_){}
    uint16_t u16(Field f){assert(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS||f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?p:s;}
    uint8_t u8(Field f){
        switch(f){
        case Field::F_RF_MOD_SENSEOFFSET_AUTOSTART:++modeReads;return oldMode;
        case Field::F_RF_ZERO_DIGIT_STATE:return zero;
        case Field::F_RF_DIGIT_CMP_STATE:return digit;
        default:assert(false);return 0;
        }
    }
    void u16(Field f,uint16_t v){if(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS)p=v;else{assert(f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);s=v;}}
    void u8(Field f,uint8_t v){
        switch(f){
        case Field::F_RF_MOD_SENSEOFFSET_AUTOSTART:++modeWrites;oldMode=v;break;
        case Field::F_RF_ZERO_DIGIT_STATE:zero=v;break;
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
    s = replace(s, "bool automatic=true", "bool oldMode=true")
    s = replace(s, "eeP=p;eeS=s;senseOffsetControl.publishStoredLimits(p,s);senseOffsetControl.setAutoStart(automatic);",
                "eeP=p;eeS=s;Record rec{uint16_t(p),uint16_t(s),uint8_t(oldMode),1,1};decodeDefault(rec);assert(!rec.modeReads);")
    s = replace(s, "eq(automatic?p:0,s);", "eq(p,s);")
    s = replace(s, "valid&&hp?int16_t(p):automatic?1000:0", "valid&&hp?int16_t(p):1000")
    s = replace(s, "!retire&&pOverride?1600:automatic?1000:0", "!retire&&pOverride?1600:1000")
    s = replace(s, """    // The recognition request is an explicit opt-in in this comparison;
    // whether it overrides persistent AutoStart OFF is an owner decision.
    reset(1000,180,false);autoPreset();eq(1500,180);saved(1000,180);""",
                """    // Both historical mode values give the same inherited selection.
    reset(1000,180,false);eq(1000,180);autoPreset();eq(1500,180);saved(1000,180);""")
    # Explicitly exercise the decoder/encoder, including partial publication
    # while a volatile preset is selected. Defaults stay independent of the
    # pressure-pause settings (neither Pressure block nor setter is called).
    return replace(s, "int main(){domains();boundaries();settings();}", '''static void standardDefaults(){
    unsigned n=0;
    for(uint8_t old:{uint8_t(0),uint8_t(1)})
    for(int p:{1,1000,8800,10999,11000})
    for(int max:{1,180,300})
    for(uint8_t zero:{uint8_t(1),uint8_t(2)})
    for(uint8_t digit:{uint8_t(1),uint8_t(2)})
    for(bool overridden:{false,true}){
        reset(1000,180);
        if(overridden)autoPreset();
        Record in{uint16_t(p),uint16_t(max),old,zero,digit};
        decodeDefault(in);assert(!in.modeReads);
        eq(overridden?1500:p,max);
        assert(strainGauge.zeroingEnabled()==(zero==1));
        assert(digitCompensation.digitZEnabled()==(digit==1));
        const auto stored=senseOffsetControl.storedLimits();
        assert(stored.thresholdDigits==p&&stored.maxMicrometers==max);
        Record out{0,0,255,0,0};
        encodeDefault(out);
        assert(out.modeWrites==1&&out.oldMode==0&&out.p==p&&out.s==max&&out.zero==zero&&out.digit==digit);
        // No real job boundary at an idle gap, and no M3909 needed.
        admitPrintMotion();idleStatus.schedule(UINT32_MAX-200);visitStandby(300);
        assert(printJob.isIdle());admitPrintMotion();eq(overridden?1500:p,max);
        homingOK=true;homeAxesAndEnableCompensation(true,true,true);eq(p,max);
        assert(!writes);++n;
    }
    assert(n==240);
    std::printf("Task0043 standard selection: %u default/old-mode/override/decoder cases PASS (schema and physical outcomes supplied)\\n",n);
}
int main(){domains();boundaries();settings();standardDefaults();}''')


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    with TemporaryDirectory(prefix="rfx-task0043-standard-selection-") as temp:
        build = Path(temp)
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
