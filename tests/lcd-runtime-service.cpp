// Host replay of the production LCD power-up, cooperative reset and restart wait.
#include <cassert>
#include <cstdint>
#include <vector>

#include "lcd-reset-bus.h"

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
    const uint8_t* const expected[]={character_back,character_degree,character_selected,
        character_unselected,character_temperature,c8,character_ready};
    for(unsigned glyph=0;glyph<7;++glyph){
        expect(Command+0x40+(glyph+1)*8);
        for(unsigned row=0;row<8;++row)expect(Data+expected[glyph][row]);
    }
    assert(i==bus.size());
}

int main() {
    UIDisplay boot;
    boot.initializeLCD(false);
    assert(!polls && !boot.resetPhase_ && !boot.redraws);
    boot.loadNormalCharacters();
    checkBus();
    for(unsigned tick: {1u,997u,7411u}) {
        for(uint64_t start: {123457ULL, 0xfffffff0ULL*1000+999}) {
            UIDisplay panel;
            bus.clear();now=start;
            panel.initializeLCD(true);
            assert(now==start && bus.size()==6);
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
    for(stopAt=1;stopAt<=10;++stopAt) {
        polls=0;now=0;
        try {UIDisplay::waitWithEmergencyInput(10);assert(false);} catch(const Stop&) {
            assert(now==stopAt*10000 && polls==stopAt);
        }
    }
}
