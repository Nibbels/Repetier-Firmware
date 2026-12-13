"""Replay actual first-screen/boot completion code on both four-row LCDs.

Peripheral initialization and mesh I/O are controlled service seams. LCD DDRAM,
CGRAM, animation phases and menu admission are independently observed. The real
LCD reset electrical/timing protocol and M117 raw-byte contract retain their
separate lcd-gpio, ui-workflows and serial-protocol replays.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HARNESS = r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <algorithm>
#include <vector>
#define PROGMEM
#define PSTR(x) x
#define UI_ROWS 4
#define LCD_CLEAR 1
#define LCD_SETCGRAMADDR 0x40
using millis_t = uint32_t;
using byte = uint8_t;
#include "Constants.h"
#include "version-firmware.inc"
static const uint8_t LCDLineOffsets[] = {0,0x40,UI_COLS,0x40+UI_COLS};
template<class T> T pgm_read_word(const T* p) { return *p; }
template<class T> uint8_t pgm_read_byte(const T* p) { return uint8_t(*p); }
namespace HAL {
millis_t now = 0;
unsigned delayMs = 0;
millis_t timeInMilliseconds() { return now; }
void delayMilliseconds(unsigned n) { now += n; delayMs += n; }
}
namespace Printer {
bool error = false, injectedFault = false;
bool isUIErrorMessage() { return error; }
struct { bool locked=false; bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const { return locked; } } printJob;
}
namespace EEPROM {
bool pending = false;
bool recoveryPending() { return pending; }
void showRecovery();
}
static uint8_t commissionedBed = 100;
struct TemperatureController {
    static uint8_t commissionedBedCutoff() { return commissionedBed; }
};
struct UIMenuData {};
using UIMenu = const UIMenuData;
UIMenu ui_menu_main{}, otherMenu{};
enum class Fault {None, Error, Block, Terminal, Recovery, Menu, BedCutoff};
static Fault lateFault = Fault::None;
static void inject(Fault);
struct Write { bool cgram; uint8_t address, value; };
std::vector<Write> writes;
uint8_t ddram[128], cgram[64];
uint8_t addr;
bool cg = false, controllerReady = false;
unsigned transfers = 0, clears = 0, refreshes = 0, mainEntries = 0;
void lcdCommand(uint8_t command) {
    assert(controllerReady);
    ++transfers;
    if (command == LCD_CLEAR) {
        memset(ddram, ' ', sizeof ddram); ++clears; addr=0; cg=false;
    } else if (command & 0x80) {
        addr=command & 0x7f; cg=false;
    } else {
        assert(command & 0x40); addr=command & 63; cg=true;
        if (lateFault != Fault::None) { inject(lateFault); lateFault=Fault::None; }
    }
}
void lcdPutChar(uint8_t value) {
    assert(controllerReady);
    ++transfers;
    writes.push_back({cg, addr, value});
    if (cg) { assert(value <= 31 && addr < 64); cgram[addr++]=value; }
    else { assert(addr < 128); ddram[addr++]=value; }
}
class UIDisplay {
public:
    bool normalCharacters_=false, moveCharacters_=false, bootEyeActive_=false;
    uint8_t menuLevel=0, flags=0;
    void* menu[6]{};
    millis_t lastSwitch=0,lastRefresh=0,autoReturnTime_=0;
    static constexpr millis_t menuAutoReturnDelayMs=120000;
    int lastAction=0,lastButtonAction=0,activeAction=0;
    char statusMsg[UI_COLS+1]{};
    const char* messageLine1=nullptr,*messageLine2=nullptr,*messageLine3=nullptr,*messageLine4=nullptr;
    void initialize();
    void beginBootEye(); void serviceBootEye(); void finishBootEye();
    void drawBootEye(uint16_t,uint16_t,bool);
    void createChar(uint8_t,const uint8_t*);
    void loadNormalCharacter(uint8_t slot);
    void loadNormalCharacters();
    void exitmenu() { menuLevel=0; }
    void ui_init_keys() {}
    void initializeLCD(bool normal) {
        assert(!normal && !controllerReady);
        controllerReady=true;
        lcdCommand(LCD_CLEAR); // The real power-up protocol is replayed by lcd-gpio.
    }
    void refreshPage() { ++refreshes; assert(normalCharacters_); }
    void pushMenu(void* selected) {
        assert(normalCharacters_ && selected == &ui_menu_main);
        menuLevel=1; menu[1]=selected; ++mainEntries;
    }
    void printRowP(uint8_t row, const char* s) {
        lcdCommand(128 + LCDLineOffsets[row]);
        for (unsigned i=0;i<UI_COLS;++i) {
            char ch = *s ? *s++ : ' ';
            lcdPutChar(ch);
        }
    }
} uid;
#include "firmware.inc"
#include "lcd-normal-glyphs.h"

static void inject(Fault fault) {
    switch (fault) {
    case Fault::Error: Printer::error=true; break;
    case Fault::Block: Printer::injectedFault=true; break;
    case Fault::Terminal: Printer::printJob.locked=true; break;
    case Fault::Recovery: EEPROM::pending=true; break;
    case Fault::Menu: uid.menuLevel=1; uid.menu[1]=(void*)&otherMenu; break;
    case Fault::BedCutoff: commissionedBed=0; break;
    case Fault::None: break;
    }
}
static void reset() {
    uid=UIDisplay{};
    Printer::error=Printer::injectedFault=Printer::printJob.locked=EEPROM::pending=false;
    controllerReady=false; cg=false; addr=0;
    transfers=clears=refreshes=mainEntries=0;
    HAL::delayMs=0; lateFault=Fault::None;
    commissionedBed=100;
    memset(ddram, 0xee, sizeof ddram); memset(cgram, 0xee, sizeof cgram);
    writes.clear();
}
static uint8_t pixel(unsigned row,unsigned x) { return ddram[LCDLineOffsets[row]+x]; }
static uint8_t expectedCell(unsigned row,unsigned col,unsigned elapsed) {
    // Owner's three-row image oracle, independent of production cell/table code.
    const unsigned left=UI_COLS/2-5, right=UI_COLS/2+4;
    static const int8_t movement[10]={0,1,2,2,1,0,-1,-2,-2,-1};
    const unsigned phase=elapsed%4000;
    const unsigned pupil=UI_COLS/2-1+movement[(phase/50)%10];
    if(row==3) {
        static const char version[]="V 2.04.00";
        return col<sizeof(version)-1 ? version[col] : ' ';
    }
    if(row==0 || row==2) {
        if(col==left) return row==0 ? 1 : 3;
        if(col==right) return row==0 ? 2 : 4;
        return col>left && col<right ? '-' : ' ';
    }
    if(col==left || col==right) return '|';
    if(col==pupil || col==pupil+1)
        return phase>=2800 && phase<3000 ? '-' : 5+col-pupil;
    return ' ';
}
static void expectEye(unsigned elapsed) {
    assert(uid.bootEyeActive_ && !uid.normalCharacters_ && mainEntries==0);
    for(unsigned row=0;row<4;++row)
        for(unsigned col=0;col<UI_COLS;++col)
            assert(pixel(row,col)==expectedCell(row,col,elapsed));
}
static void expectNormalGlyphs() {
    assert(memcmp(cgram,expectedSelectorGlyph,8)==0);
    for(unsigned slot=1;slot<=7;++slot)
        assert(memcmp(cgram+8*slot,expectedNormalGlyphs[slot-1],8)==0);
}
static void expectInitialEye() {
    expectEye(0);
    // Corrected lower frame corners remain an independent pixel contract;
    // the compact iris is two 5x8 cells, leaving the version row untouched.
    static const uint8_t expected[6][8] = {
        {0,0,0,7,4,4,4,4}, {0,0,0,28,4,4,4,4},
        {4,4,4,7,0,0,0,0}, {4,4,4,28,0,0,0,0},
        {0,3,12,27,27,12,3,0}, {0,24,6,27,27,6,24,0}
    };
    for(unsigned slot=1;slot<=6;++slot)
        assert(memcmp(cgram+8*slot,expected[slot-1],8)==0);
    // Checking only the final framebuffer would miss a transient old logo.
    for(const auto& w:writes) if(!w.cgram) {
        bool visible=false;
        for(unsigned row=0;row<4;++row) for(unsigned col=0;col<UI_COLS;++col)
            if(w.address==LCDLineOffsets[row]+col) {
                visible=true; assert(w.value==expectedCell(row,col,0));
            }
        assert(visible);
    }
    assert(clears==1 && HAL::delayMs==0); // No second clear or animation hold.
}
static void expectMain() {
    assert(!uid.bootEyeActive_ && uid.normalCharacters_);
    expectNormalGlyphs();
    assert(mainEntries==1 && uid.menuLevel==1 && uid.menu[1]==&ui_menu_main);
    assert(uid.autoReturnTime_==HAL::now+120000);
    // Completion queues normal rendering; it must not paint a static boot page.
    for(unsigned row=0;row<4;++row) for(unsigned col=0;col<UI_COLS;++col)
        assert(pixel(row,col)==' ');
}
static void animation() {
    for(const millis_t start:{0u,1234u,0xfffffff0u}) {
        reset(); HAL::now=start; uid.initialize(); expectInitialEye();
        auto n=transfers; uid.beginBootEye(); assert(transfers==n && uid.lastSwitch==start);
        HAL::now=start+49; uid.serviceBootEye(); assert(transfers==n);
        // Every phase, repeated cycles and the old 16-bit phase narrowing boundary.
        for(unsigned elapsed=50;elapsed<=80000;elapsed+=50) {
            HAL::now=start+elapsed;
            const auto first=writes.size(); n=transfers;
            uid.serviceBootEye(); expectEye(elapsed);
            assert(transfers-n<=16);
            for(auto i=first;i<writes.size();++i) if(!writes[i].cgram)
                assert(writes[i].address<LCDLineOffsets[3] ||
                       writes[i].address>=LCDLineOffsets[3]+UI_COLS);
            n=transfers; uid.serviceBootEye(); uid.beginBootEye(); assert(transfers==n);
        }
        assert(HAL::delayMs==0 && clears==1);
        uid.finishBootEye(); expectMain(); assert(HAL::delayMs==2 && clears==2);
        n=transfers; const auto refresh=refreshes;
        uid.serviceBootEye(); uid.finishBootEye(); uid.beginBootEye();
        assert(transfers==n && mainEntries==1 && refreshes==refresh);
    }
}
static void priorities() {
    for(Fault f:{Fault::Error,Fault::Block,Fault::Terminal,Fault::Recovery,Fault::Menu}) {
        // An existing alert/menu must be untouched even before the first eye.
        reset(); HAL::now=51; controllerReady=true; lcdCommand(LCD_CLEAR); inject(f);
        auto n=transfers; uid.beginBootEye(); uid.finishBootEye();
        assert(!uid.bootEyeActive_ && transfers==n && mainEntries==0);
        // A newly raised alert replaces the eye, restores CGRAM, never opens main.
        reset(); uid.initialize(); inject(f); uid.serviceBootEye();
        assert(!uid.bootEyeActive_ && uid.normalCharacters_ && !mainEntries && refreshes==1);
        expectNormalGlyphs(); n=transfers;
        uid.serviceBootEye(); uid.finishBootEye(); uid.beginBootEye(); assert(transfers==n);
        // Recheck after glyph writes: an interrupt may latch a terminal/error
        // while the foreground restores normal characters.
        reset(); uid.initialize(); lateFault=f; uid.finishBootEye();
        assert(uid.normalCharacters_ && !uid.bootEyeActive_ && !mainEntries && refreshes==1);
        expectNormalGlyphs();
    }
}

// Actual RF boot sequence, with only external peripheral/service calls stubbed.
enum Stage {Gauge,Runtime,Cmp,Mesh,Recovery,Parking,Derived,Idle};
std::vector<Stage> stages;
static unsigned meshMs=0;
static Fault meshFault=Fault::None;
namespace Printer {
struct { void begin(millis_t) {stages.push_back(Gauge);} } strainGauge;
struct { void restoreDefaultParking() {stages.push_back(Parking);} } pause;
struct { void schedule(millis_t) {stages.push_back(Idle); assert(!mainEntries);} } idleStatus;
void disableCMPnow(bool wait) {assert(wait); stages.push_back(Cmp);}
void updateDerivedParameter() {stages.push_back(Derived);}
}
namespace EepromZones { namespace AvrDevice {
void enableRuntimeServices() {stages.push_back(Runtime);}
}}
namespace EEPROM {
void showRecovery() {
    stages.push_back(Recovery); assert(!mainEntries);
    // The full recovery replay executes this status publisher. Here only
    // its externally visible result is supplied to the real boot completion.
    if(!commissionedBed) std::strcpy(uid.statusMsg,"Bed cutoff unset");
}
}
namespace BedMesh {
void restoreAtStartup(bool boot) {
    assert(boot && uid.bootEyeActive_ && !mainEntries);
    stages.push_back(Mesh);
    const auto start=HAL::now;
    for(unsigned elapsed=50;elapsed<=meshMs;elapsed+=50) {
        HAL::now=start+elapsed; uid.serviceBootEye(); expectEye(elapsed);
    }
    HAL::now=start+meshMs;
    inject(meshFault);
    uid.serviceBootEye();
}
}
#include "rf-firmware.inc"
static void startupCompletion() {
    for(unsigned duration:{0u,1u,49u,50u,3900u,4000u,7050u,70000u})
        for(Fault f:{Fault::None,Fault::Error,Fault::Block,Fault::Terminal,Fault::Recovery,Fault::Menu,Fault::BedCutoff}) {
            reset(); stages.clear(); HAL::now=0xfffffff0u;
            uid.initialize(); expectInitialEye(); meshMs=duration; meshFault=f;
            initRF();
            assert(stages==std::vector<Stage>({Gauge,Runtime,Cmp,Mesh,Recovery,Parking,Derived,Idle}));
            assert(HAL::delayMs==2 && uid.normalCharacters_ && !uid.bootEyeActive_);
            expectNormalGlyphs();
            if(f==Fault::None) expectMain();
            else assert(mainEntries==0 && refreshes==1);
            if(f==Fault::BedCutoff) {
                assert(!std::strcmp(uid.statusMsg,"Bed cutoff unset"));
                assert(!EEPROM::pending && uid.menuLevel==0 && !uid.autoReturnTime_);
            }
        }
    reset(); stages.clear(); HAL::now=3; uid.initialize();
    Printer::printJob.locked=true; initRF();
    assert(stages.empty() && mainEntries==0); // terminal startup never begins normal RF setup
    uid.serviceBootEye(); assert(!uid.bootEyeActive_ && uid.normalCharacters_ && !mainEntries);
}
static void bedCutoffPublication() {
    // A cold zero is not yet a recovery verdict: EEPROM has not published
    // the commissioned value when the first LCD output is initialized.
    reset(); commissionedBed=0; HAL::now=0; uid.initialize(); expectInitialEye();
    HAL::now=50; uid.serviceBootEye(); expectEye(50);
    commissionedBed=100; uid.finishBootEye(); expectMain();

    // Only the final decision gates on the published cutoff. The bed-only
    // status must remain on the normal status page, without a new dialog or
    // confirmation; recoveryPending intentionally covers ordinary alerts only.
    reset(); commissionedBed=0; HAL::now=0; uid.initialize();
    EEPROM::showRecovery(); uid.finishBootEye();
    assert(!uid.bootEyeActive_ && uid.normalCharacters_ && !mainEntries && refreshes==1);
    assert(!std::strcmp(uid.statusMsg,"Bed cutoff unset") && uid.menuLevel==0);
    assert(!EEPROM::pending && !uid.autoReturnTime_);

    reset(); uid.initialize(); lateFault=Fault::BedCutoff; uid.finishBootEye();
    assert(!uid.bootEyeActive_ && uid.normalCharacters_ && !mainEntries && refreshes==1);
    expectNormalGlyphs();
}
int main() {
    animation(); priorities(); startupCompletion(); bedCutoffPublication();
    std::printf("Boot eye %dx4: first-visible image, version, 4800 phases, wrap/reentry, "
                "56 startup/fault paths, bed-only recovery and late-fault precedence PASS\n", UI_COLS);
}
'''


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end] + "\n"


def main():
    firmware = Path(__file__).resolve().parents[1] / "Repetier"
    source = (firmware / "Ui.cpp").read_text()
    rf = (firmware / "RF.cpp").read_text()
    version = re.search(r"^static const char versionString\[\] PROGMEM = UI_VERSION_STRING;", source, re.M)[0]
    for legacy in (r"\bBIGC[0-3]\b", r"\bloadStartupCharacters\b", r'PSTR\("Community Mod"\)',
                   r"const uint8_t c[123479]\[8\]"):
        assert not re.search(legacy, source), "retired boot resource: " + legacy
    glyphs = source[source.index("const uint8_t character_back"):source.index("// LCD command bytes")]
    glyphs = re.sub(r"\bB([01]{5})\b", r"0b\1", glyphs)
    normal = source[source.index("static const uint8_t* const normalGlyphs"):source.index("// The same setup sequence")]
    boot = source[source.index("static const uint8_t bootEyeGlyphs"):source.index("void UIDisplay::printRowP")]
    initialize = function(source, "void UIDisplay::initialize()")
    actual = glyphs + normal + boot + initialize
    boot_rf = function(rf, "static void setupForPrinting()") + function(rf, "void initRF(void)")
    # Mutations change the extracted production code, not expected outcomes.
    assert initialize.count("    beginBootEye();") == 1
    old_logo = actual.replace("    beginBootEye();", '    printRowP(0, PSTR("Renkforce"));\n    beginBootEye();', 1)
    main_push = "        pushMenu((void*)&ui_menu_main);"
    assert actual.count(main_push) == 1
    no_main = actual.replace(main_push, "        refreshPage();", 1)
    bed_guard = " || !TemperatureController::commissionedBedCutoff()"
    assert actual.count(bed_guard) == 1
    missing_bed_guard = actual.replace(bed_guard, "", 1)
    with TemporaryDirectory(prefix="rfx-boot-eye-") as tmp:
        p = Path(tmp)
        (p / "version-firmware.inc").write_text(version)
        (p / "rf-firmware.inc").write_text(boot_rf)
        (p / "test.cpp").write_text(HARNESS)
        for label, code, rejected in (("actual", actual, False),
                                      ("transient-old-logo", old_logo, True),
                                      ("missing-main-entry", no_main, True),
                                      ("bed-only-recovery-hidden", missing_bed_guard, True)):
            (p / "firmware.inc").write_text(code)
            for width in (16,20):
                exe = p / "test"
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++14", "-O2",
                                "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                                "-fno-sanitize-recover=all", f"-DUI_COLS={width}",
                                "-I", str(firmware), "-I", str(firmware.parent / "tests"),
                                str(p / "test.cpp"), "-o", str(exe)], check=True)
                result = subprocess.run([str(exe)], cwd=p, capture_output=True, text=True, timeout=10)
                if rejected:
                    assert result.returncode != 0 and "Assertion" in result.stderr, (label, width, result)
                    print(f"Boot eye {width}x4: {label} mutation rejected")
                else:
                    assert result.returncode == 0, (label, width, result.stdout, result.stderr)
                    print(result.stdout.strip())


if __name__ == "__main__":
    main()
