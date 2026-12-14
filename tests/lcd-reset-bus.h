#pragma once

// Host LCD pins, clock and observed controller transfers.
using millis_t = uint32_t;
enum { UI_DISPLAY_D4_PIN,UI_DISPLAY_D5_PIN,UI_DISPLAY_D6_PIN,UI_DISPLAY_D7_PIN,UI_DISPLAY_RS_PIN,UI_DISPLAY_ENABLE_PIN };
enum { Input=100, Output=110, Pin=120, Nibble=140, Command=200, Data=500 };
struct Event { unsigned action; uint64_t at; };
static std::vector<Event> bus;
static uint64_t now;
static void emit(unsigned action) { bus.push_back({action,now}); }
namespace Gpio {
template<int Number> struct Pin {
    static void setInput() { emit(Input+Number); }
    static void setOutput() { emit(Output+Number); }
};
}
template<int Number> static void lcdWrite(bool value) { emit(Pin+2*Number+value); }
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
static uint32_t lcdLastWrite;
static uint32_t micros(){ return uint32_t(now) & ~3UL; }
static void lcdWriteByte(unsigned value,unsigned data){
    emit((data?Data:Command)+value);
    lcdLastWrite=micros();
}
static void lcdWriteBlocking(unsigned value,unsigned data){
    HAL::delayMicroseconds(320);
    lcdWriteByte(value,data);
}
static unsigned ui_menu_maintenance;
struct UIDisplay {
    uint8_t menuLevel=0;
    const void* menu[6]{};
    bool moveCharacters_=false;
    millis_t resetStartedAt_=0,lastSwitch=0,lastRefresh=0;
    uint8_t resetPhase_=0,nextRow_=2,transmitColumn_=4,rowsRemaining_=0,confirmationRows_=0;
    bool normalCharacters_=false,bootEyeActive_=false,emergencyPage_=false,rowNeedsFormatting_=false;
    char printCols[21]{};
    unsigned redraws=0,eyeServices=0;
    void refreshPage(){++redraws;rowsRemaining_=4;}
    void serviceDisplay();
    void serviceBootEye(){assert(bootEyeActive_&&!normalCharacters_);++eyeServices;}
    void executeCommandAction(int);
    void pressPlay();
    const char* rowText="";
    void renderNormalRow(uint8_t){std::strcpy(printCols,rowText);}
    void renderEmergencyRow(uint8_t){assert(false);}
    void initializeLCD(bool normal=true);
    void serviceLcdReset();
    void createChar(uint8_t,const uint8_t[]);
    void loadNormalCharacter(uint8_t);
    void loadNormalCharacters();
    static void waitWithEmergencyInput(uint8_t);
};
#include "lcd-reset.inc"
