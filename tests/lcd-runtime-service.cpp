// Host replay of the production LCD power-up, cooperative reset and restart wait.
#include <cassert>
#include <cstdint>
#include <vector>
#include <cstring>

#include "lcd-reset-bus.h"
#include "lcd-normal-glyphs.h"

using std::strlen;
#define UI_ROWS 4
static const uint8_t LCDLineOffsets[] = {0, 0x40, UI_COLS, 0x40 + UI_COLS};
namespace Printer {
bool injectedFault=false,error=false;
bool isUIErrorMessage(){return error;}
struct {
    bool locked = false;
    bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const { return locked; }
} printJob;
}
namespace EEPROM {
bool pending=false;
bool recoveryPending(){return pending;}
}
#include "lcd-display.inc"

static void checkGlyphs(std::size_t i, bool move=false) {
    const auto expect=[&](unsigned action){assert(i<bus.size() && bus[i++].action==action);};
    expect(Command+0x40);
    for(unsigned row=0;row<8;++row)expect(Data+expectedSelectorGlyph[row]);
    for(unsigned glyph=0;glyph<7;++glyph){
        expect(Command+0x40+(glyph+1)*8);
        const int arrow = glyph==0 ? 0 : glyph==2 ? 1 : glyph==3 ? 2 : glyph==5 ? 3 : -1;
        for(unsigned row=0;row<8;++row)
            expect(Data+(move && arrow>=0 ? expectedMoveArrowGlyphs[arrow][row] : expectedNormalGlyphs[glyph][row]));
    }
    assert(i==bus.size());
}

static void checkBus() {
    std::size_t i=0;
    const auto expect=[&](unsigned action){assert(i<bus.size() && bus[i++].action==action);};
    for(unsigned pin=0;pin<6;++pin)expect(Input+pin);
    assert(bus[6].at-bus[0].at>=500000);
    for(unsigned pin=0;pin<6;++pin)expect(Output+pin);
    expect(Pin+2*UI_DISPLAY_RS_PIN); expect(Pin+2*UI_DISPLAY_ENABLE_PIN); expect(Pin+2*UI_DISPLAY_RS_PIN);
    expect(Nibble+3);assert(bus[i].at-bus[i-1].at>=5000);
    expect(Nibble+3);assert(bus[i].at-bus[i-1].at>=150);
    expect(Nibble+3);assert(bus[i].at-bus[i-1].at>=150);
    expect(Nibble+2);assert(bus[i].at-bus[i-1].at>=470);
    expect(Command+0x28);expect(Command+1);assert(bus[i].at-bus[i-1].at>=2320);
    expect(Command+0x06);expect(Command+0x0c);
    checkGlyphs(i);
}

static void terminalBootRestore() {
    // Fault before finishBootEye: serviceDisplay itself must clear the boot
    // tiles and restore CGRAM before attempting any normal/emergency DDRAM.
    UIDisplay panel;
    panel.bootEyeActive_=true;
    bus.clear();
    now=123457;
    Printer::printJob.locked=true;
    panel.serviceDisplay();
    assert(panel.emergencyPage_ && !panel.normalCharacters_ && !panel.bootEyeActive_ && panel.resetPhase_==3);
    assert(bus.size()==1 && bus[0].action==Command+1);
    assert(panel.nextRow_==0 && panel.transmitColumn_==0 && panel.redraws==1);
    for(unsigned slot=0;slot<=7;++slot) {
        const auto before=now;
        const auto transfers=bus.size();
        panel.serviceDisplay();
        assert(now-before<4000 && bus.size()==transfers+9);
        assert(panel.normalCharacters_==(slot==7));
        assert(panel.resetPhase_==(slot==7?0:4+slot));
    }
    checkGlyphs(1);
    assert(panel.redraws==2 && panel.rowsRemaining_==UI_ROWS);
    assert(panel.nextRow_==0 && panel.transmitColumn_==0);
    // The existing fixture traps emergency row formatting; stopping here
    // verifies restoration ordering without claiming emergency text coverage.
    Printer::printJob.locked=false;
}

static void moveBanks() {
    // Mode changes alter the actual visible page, not an unrelated input flag.
    UIDisplay panel;
    panel.normalCharacters_=true;
    panel.menuLevel=1; panel.menu[1]=&ui_menu_maintenance;
    panel.rowText="\010\001\002\003\004\005\006\007";
    panel.refreshPage();
    bus.clear(); now=500000;
    panel.serviceDisplay();
    assert(bus.size()==1 && bus[0].action==Command+1);
    assert(panel.resetPhase_==3 && panel.moveCharacters_);
    for(unsigned slot=0;slot<8;++slot) {
        const auto start=now; const auto transfers=bus.size();
        panel.serviceDisplay();
        assert(now-start<4000 && bus.size()==transfers+9);
    }
    checkGlyphs(1,true);
    assert(panel.normalCharacters_ && !panel.resetPhase_ && panel.rowsRemaining_==4);
    auto start=bus.size();
    for (unsigned byte=0;byte<9;++byte) {
        const auto boundary=now;
        panel.serviceDisplay();
        now+=323;
        panel.serviceDisplay();
        assert(now==boundary+323 && bus.size()==start+byte);
        ++now;
        panel.serviceDisplay();
        assert(now==boundary+324 && bus.size()==start+byte+1);
    }
    assert(bus.size()==start+9 && bus[start].action==Command+128);
    // Text alias0x08 becomes DDRAM0 without truncating the row. CGRAM pixels
    // (including raw8) were compared independently during the bank upload.
    for(unsigned ch=0;ch<8;++ch) assert(bus[start+1+ch].action==Data+ch);
    panel.menuLevel=0;
    panel.refreshPage();
    bus.clear();
    panel.serviceDisplay();
    assert(bus.size()==1 && bus[0].action==Command+1 && !panel.transmitColumn_);
    for(unsigned slot=0;slot<8;++slot) panel.serviceDisplay();
    checkGlyphs(1,false);
    assert(!panel.moveCharacters_ && !panel.resetPhase_);

    // A terminal transition at every boundary of an incomplete Move bank
    // must restart its glyph phase and restore the complete normal bank.
    for(unsigned completed=0;completed<8;++completed) {
        UIDisplay interrupted;
        interrupted.normalCharacters_=true;
        interrupted.menuLevel=1; interrupted.menu[1]=&ui_menu_maintenance;
        interrupted.refreshPage(); bus.clear();
        interrupted.serviceDisplay();
        for(unsigned slot=0;slot<completed;++slot) interrupted.serviceDisplay();
        const auto firstNormal=bus.size();
        Printer::printJob.locked=true;
        for(unsigned slot=0;slot<8;++slot) {
            const auto transfers=bus.size(); const auto before=now;
            interrupted.serviceDisplay();
            assert(now-before<4000 && bus.size()==transfers+9);
        }
        assert(interrupted.emergencyPage_ && !interrupted.moveCharacters_ && !interrupted.resetPhase_);
        checkGlyphs(firstNormal,false);
        Printer::printJob.locked=false;
    }
}

static void bootDisplayPriority() {
    UIDisplay healthy;
    healthy.bootEyeActive_=true;
    healthy.nextRow_=healthy.transmitColumn_=0;
    healthy.refreshPage();
    bus.clear();
    // A routine refresh during startup must neither emit a normal row nor
    // restore normal glyphs. The real animation itself is replayed by boot-eye.
    healthy.serviceDisplay();
    assert(healthy.bootEyeActive_&&!healthy.normalCharacters_&&!healthy.resetPhase_);
    assert(healthy.eyeServices==1 && bus.empty() && healthy.rowsRemaining_==UI_ROWS);
    for(unsigned cause=0;cause<4;++cause) {
        UIDisplay panel;
        panel.bootEyeActive_=true;
        panel.nextRow_=panel.transmitColumn_=0;
        panel.refreshPage();bus.clear();
        Printer::error=cause==0;
        Printer::injectedFault=cause==1;
        EEPROM::pending=cause==2;
        panel.menuLevel=cause==3;
        panel.serviceDisplay();
        assert(!panel.bootEyeActive_&&!panel.normalCharacters_&&panel.resetPhase_==3);
        assert(!panel.eyeServices&&bus.size()==1&&bus[0].action==Command+1);
        for(unsigned slot=0;slot<=7;++slot) {
            const auto before=now;
            panel.serviceDisplay();
            assert(now-before<4000);
            assert(panel.normalCharacters_==(slot==7));
        }
        checkGlyphs(1); // No DDRAM row is emitted before all eight glyphs.
        Printer::error=Printer::injectedFault=EEPROM::pending=false;
    }
}

static void byteSpacing() {
    for(unsigned phase=0;phase<4;++phase) {
        UIDisplay panel;
        panel.normalCharacters_=true;
        panel.nextRow_=panel.transmitColumn_=0;
        panel.refreshPage();
        now=0xffffff00ULL+phase;
        bus.clear();
        lcdWriteByte('z',1);
        const auto previous=now;
        for(unsigned us=0;us<324-phase;++us) {
            now=previous+us;
            panel.serviceDisplay();
            assert(now==previous+us && bus.size()==1 && panel.rowsRemaining_==4);
        }
        ++now;
        panel.serviceDisplay();
        assert(now-previous>=320 && bus.size()==2 && bus.back().action==Command+128);
        assert(panel.transmitColumn_==1 && panel.rowsRemaining_==3);
        // Model one missed Timer0 overflow. A backwards sample cannot
        // masquerade as a long delay just because subtraction is unsigned.
        lcdLastWrite+=1024;
        now+=320;
        panel.serviceDisplay();
        assert(bus.size()==2 && panel.transmitColumn_==1);
        now+=1028;
        panel.serviceDisplay();
        assert(bus.size()==3 && bus.back().action==Data+' ');
    }
}

int main() {
    byteSpacing();
    bus.clear(); now=0;
    UIDisplay boot;
    boot.initializeLCD(false);
    assert(!polls && !boot.resetPhase_ && !boot.redraws);
    boot.loadNormalCharacters();
    checkBus();
    for(unsigned tick: {1u,997u,7411u}) {
        for(uint64_t start: {123457ULL, 0xfffffff0ULL*1000+999}) {
            UIDisplay panel;
            panel.bootEyeActive_=true;
            bus.clear();now=start;
            panel.initializeLCD(true);
            assert(now==start && bus.size()==6 && !panel.bootEyeActive_);
            unsigned visits=0;
            while(panel.resetPhase_) {
                const auto before=now;
                panel.initializeLCD(true);  // repeated requests cannot restart the wait
                panel.serviceLcdReset();
                assert(now-before<4000);
                now+=tick;
                assert(++visits<=600000);
            }
            assert(visits>10 && panel.redraws==1 && panel.nextRow_==0 && !panel.transmitColumn_ && panel.normalCharacters_);
            checkBus();
        }
    }
    terminalBootRestore();
    moveBanks();
    bootDisplayPriority();
    for(stopAt=1;stopAt<=10;++stopAt) {
        polls=0;now=0;
        try {UIDisplay::waitWithEmergencyInput(10);assert(false);} catch(const Stop&) {
            assert(now==stopAt*10000 && polls==stopAt);
        }
    }
}
