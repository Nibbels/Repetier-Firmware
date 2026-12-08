"use strict";
// Pinned baseline characterization; expected old defects are NOT desired new behavior.
const BASE="485720bf6abea2ecd42e1e19aab5feabe1345b26";
const PINS={
  "ZScrewAdjustment.h": "9eed863a45c3e6a0e5847b8da54bbe696bd68501",
  "ZScrewAdjustment.cpp": "58d1355b408d930cf5c7e70e01bd5ab7352a3746",
  "UiFormatting.cpp": "dab140892ef61ec917fcee29954e33ed0aa64482",
  "UiLang.h": "a8862434a843ce1497c9b80cfbf48508ab4ea4b1",
  "Communication.cpp": "a1258649c7a3f5d349ce6bc0197b5df6f003ec36",
  "DecimalDigits.h": "5cfacf51508ea900812f6866569be69de214a85d"
};
function assemble(files) {
  function between(src,first,last) {
    const a=src.indexOf(first), b=src.indexOf(last,a);
    if(a<0||b<=a) throw Error("missing extraction anchor "+first+" / "+last);
    return src.slice(a,b);
  }
  const header=files["ZScrewAdjustment.h"].replace(/^#pragma once\n/,"");
  const decimal=files["DecimalDigits.h"].replace(/^#pragma once\n/,"");
  const screw=files["ZScrewAdjustment.cpp"].slice(files["ZScrewAdjustment.cpp"].indexOf("namespace ZScrewAdjustment {"));
  const ui=files["UiFormatting.cpp"], com=files["Communication.cpp"];
  const lang=files["UiLang.h"].split("\n").filter(x=>/^#define UI_TEXT_(OK|FAIL|O_SCAN_NEEDFIX|UP|DOWN) /.test(x)).join("\n");
  const prelude=String.raw`#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <string>
#include <limits>
#include <algorithm>
using std::isnan; using std::isinf;
#define PSTR(x) (x)
#define PROGMEM
#define FSTRINGPARAM(x) const char* x
#define pgm_read_float(p) (*(p))
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
constexpr int Z_AXIS=2;
static float stepMm=0.001f;
static int32_t mesh=0;
static std::string serial;
namespace HAL {
void serialWriteByte(char c) { serial+=c; }
uint8_t readFlashByte(const char* p) { return uint8_t(*p); }
}
namespace Printer {
struct Offset { int32_t manualMicrometers() const { return 123; } } zOffset;
float mmPerStep(int axis) { assert(axis==Z_AXIS); return stepMm; }
}
long bedMeshHighestZSteps() { return mesh; }
struct Controller {
    float currentTemperatureC=260,heaterCutoffC=260;
    bool fresh=true;
    bool readingFresh() const { return fresh; }
};
Controller heatedBedController;
struct Extruder { Controller tempControl; static Extruder* current; };
Extruder tool; Extruder* Extruder::current=&tool;
class Com {
public:
    static constexpr const char* tNAN="NAN";
    static constexpr const char* tINF="INF";
    static void print(char c) { HAL::serialWriteByte(c); }
    static void print(const char*);
    static void print(int32_t);
    static void printNumber(uint32_t);
    static void printFloat(float,uint8_t,bool=false);
    static void println() { print('\r'); print('\n'); }
    static void printF(const char* text) { print(text); }
    static void printFLN(const char* text) { printF(text); println(); }
    static void printF(const char*,float,uint8_t=2,bool=false);
    static void printFLN(const char*,float,uint8_t=2,bool=false);
    static void printSharpLine();
};
class UIDisplay {
public:
    int col=0;
    char printCols[UI_COLS]={};
    void addInt(int16_t,uint8_t,char=' ');
    void addLong(int32_t,char,char=' ');
    void addFloat(float,char,uint8_t);
    void addStringP(const char*);
    void renderPositionField(char,char);
    std::string field(char c) { col=0; renderPositionField('z',c); return std::string(printCols,col); }
};
`;
  const driver=String.raw`
static bool contains(const char* x) { return serial.find(x)!=std::string::npos; }
static void measure(float step,int32_t h,float bed) {
    stepMm=step; mesh=h;
    heatedBedController.currentTemperatureC=bed;
    tool.tempControl.currentTemperatureC=260;
    tool.tempControl.heaterCutoffC=260;
    serial.clear(); ZScrewAdjustment::calculate();
}
static void exactCase(float correction,int32_t h,float bed,bool high,bool legacyOk) {
    measure(0.125f,h,bed);
    UIDisplay lcd;
    using ZScrewAdjustment::Status;
    assert(std::fabs(ZScrewAdjustment::current().millimetres*1000.f-correction)<0.001f);
    assert(ZScrewAdjustment::current().status==(high?Status::BedTooHigh:Status::Ok));
    assert(contains(" (Bed too high: screw out!)")==high);
    assert(contains(" (Z screw OK)")==legacyOk);
    assert(lcd.field('F')==(high?"Z-Screw too low":"Ok"));
    assert(lcd.field('D')==(correction>0?"Up":"Down"));
    assert(lcd.field('0')==" 123");
    std::printf("c=%g LCD=(%s|%s|%s|%s) hostOK=%d hostHigh=%d\n",
        correction,lcd.field('F').c_str(),lcd.field('s').c_str(),
        lcd.field('S').c_str(),lcd.field('D').c_str(),legacyOk,high);
}
int main() {
    constexpr bool rf2k=MOTHERBOARD!=DEVICE_TYPE_RF1000;
    // h=-500 um, thermal correction = 200 + bed term.
    // h=-250 um, same thermal term; varying bed temperature reaches 40 um.
    exactCase(-251,-4,120.f-49.f/1.5f,false,false);
    exactCase(-250,-4,120.f-50.f/1.5f,false,rf2k);
    exactCase(-249,-4,120.f-51.f/1.5f,false,rf2k);
    exactCase(0,-2,120.f-50.f/1.5f,false,rf2k);
    assert(contains("(- in/CW, bed up)")); // zero misleadingly says turn in
    UIDisplay lcd;
    assert(lcd.field('s')=="0.000" && lcd.field('S')=="0.0");
    exactCase(39,-2,120.f-89.f/1.5f,false,rf2k);
    exactCase(40,-2,60.f,true,false);
    exactCase(41,-2,120.f-91.f/1.5f,true,false);
    exactCase(250,0,120.f-50.f/1.5f,true,false);
    // Actual stock whole-step boundaries on both sides of zero.
    for(int h=-257;h<=-255;++h) {
        measure(1.f/1280.f,h,120.f);
        assert(lcd.field('D')==(h>-256?"Up":"Down"));
        assert(lcd.field('F')=="Ok");
        assert(lcd.field('S')==(h<-256?"-0.0":"0.0"));
        std::printf("stock h=%d LCD=(%s|%s|%s|%s)\n",h,lcd.field('F').c_str(),
            lcd.field('s').c_str(),lcd.field('S').c_str(),lcd.field('D').c_str());
    }
    // A non-stock calibration can round just below a status threshold to the
    // displayed boundary. Do not equate decimal strings to branch predicates.
    measure(.001f,-160,120.f);
    assert(ZScrewAdjustment::current().status==ZScrewAdjustment::Status::Ok);
    assert(lcd.field('s')=="0.040");
    assert(!contains("Bed too high"));
    // Both stale flags independently reset a formerly valid result.
    for(unsigned fresh=0;fresh<3;++fresh) {
        heatedBedController.fresh=bool(fresh&1);
        tool.tempControl.fresh=bool(fresh&2);
        measure(.001f,-100,120.f);
        assert(contains("Temperature unavailable"));
        assert(ZScrewAdjustment::current().status==ZScrewAdjustment::Status::Unmeasured);
        assert(lcd.field('F')=="Fail");
        for(char field:std::string("sSD")) assert(lcd.field(field)=="?");
    }
    std::printf("board %d / %d tools / %d cols: baseline status, real formatters, stale PASS\n",
        MOTHERBOARD,NUM_EXTRUDER,UI_COLS);
}
`;
  const bindings=String.raw`
const char *ui_ok=UI_TEXT_OK,*ui_fail=UI_TEXT_FAIL,*ui_neetfix=UI_TEXT_O_SCAN_NEEDFIX;
const char *ui_up=UI_TEXT_UP,*ui_down=UI_TEXT_DOWN;
`;
  return [prelude,lang,bindings,header,decimal,
    between(com,"void Com::printFLN(FSTRINGPARAM(text), float","} // printFloat")+"} // printFloat\n",
    between(ui,"void UIDisplay::addInt","FSTRINGVALUE(ui_text_on"),
    "void UIDisplay::renderPositionField(char c1,char c2) {\n    switch(c1) {\n"+
      between(ui,"        case 'z': // %z0 : Z Offset","\nvoid UIDisplay::renderExtruderField"),
    screw,driver].join("\n");
}

const cp=require("child_process"), fs=require("fs"), os=require("os"), path=require("path");
const root=cp.execFileSync("git",["rev-parse","--show-toplevel"],{encoding:"utf8"}).trim();
const files={};
for(const [name,sha] of Object.entries(PINS)) {
    const src=cp.execFileSync("git",["show",BASE+":Repetier/"+name],{cwd:root,encoding:"utf8"});
    const got=cp.execFileSync("git",["hash-object","--stdin"],{input:src,encoding:"utf8"}).trim();
    if(got!==sha) throw Error(name+" source pin mismatch");
    files[name]=src;
}
const source=assemble(files);
const dir=fs.mkdtempSync(path.join(os.tmpdir(),"cu027-status-"));
try {
    const cpp=path.join(dir,"replay.cpp"), exe=path.join(dir,"replay");
    fs.writeFileSync(cpp,source);
    for(const [board,tools,cols] of [[1,1,16],[2,2,20],[3,2,20],[2,1,20]]) {
        cp.execFileSync("g++",["-std=c++11","-O1","-Wall","-Wextra","-Werror",
            "-fsanitize=undefined","-fno-sanitize-recover=all","-DMOTHERBOARD="+board,
            "-DNUM_EXTRUDER="+tools,"-DUI_COLS="+cols,cpp,"-o",exe],{stdio:"inherit"});
        cp.execFileSync(exe,[],{stdio:"inherit"});
    }
} finally { fs.rmSync(dir,{recursive:true,force:true}); }
