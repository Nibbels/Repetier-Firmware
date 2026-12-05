// Host replay of the production LCD power-up, cooperative reset and restart wait.
#include <cassert>
#include <cstdint>
#include <vector>

using millis_t = uint32_t;
enum { UI_DISPLAY_D4_PIN,UI_DISPLAY_D5_PIN,UI_DISPLAY_D6_PIN,UI_DISPLAY_D7_PIN,UI_DISPLAY_RS_PIN,UI_DISPLAY_ENABLE_PIN };
enum { Input=100, Output=110, Pin=120, Nibble=140, Command=200, Data=500 };
struct Event { unsigned action; uint64_t at; };
static std::vector<Event> bus;
static uint64_t now;
static void emit(unsigned action) { bus.push_back({action,now}); }
#define SET_INPUT(pin) emit(Input+(pin))
#define SET_OUTPUT(pin) emit(Output+(pin))
#define LCD_WRITE(pin,value) emit(Pin+2*(pin)+(value))
#define LOW 0
#define PROGMEM
template<class T> T pgm_read_word(const T* location) {return *location;}
static uint8_t pgm_read_byte(const uint8_t* location){return *location;}
static unsigned polls,stopAt;
struct Stop {};
namespace GCodeInput {
void serviceEmergencyInput() {if(++polls==stopAt)throw Stop{};}
}
namespace HAL {
millis_t timeInMilliseconds(){return uint32_t(now/1000);}
void delayMilliseconds(unsigned dt){now+=1000ULL*dt;}
void delayMicroseconds(unsigned dt){now+=dt;}
}
static void lcdWriteNibble(unsigned nibble){emit(Nibble+nibble);}
static void lcdWriteByte(unsigned value,unsigned data){
    HAL::delayMicroseconds(320);
    emit((data?Data:Command)+value);
}
struct UIDisplay {
    millis_t resetStartedAt_=0,lastSwitch=0,lastRefresh=0;
    uint8_t resetPhase_=0,nextRow_=2,transmitColumn_=4;
    bool normalCharacters_=false;
    unsigned redraws=0;
    void refreshPage(){++redraws;}
    void initializeLCD(bool);
    void serviceLcdReset();
    void createChar(uint8_t,const uint8_t[]);
    void loadNormalCharacter(uint8_t);
    void loadNormalCharacters();
    static void waitWithEmergencyInput(uint8_t);
};
#include "lcd-reset.inc"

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
