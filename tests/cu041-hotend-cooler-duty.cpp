// Actual cooler owner and cached freshness; GPIO and surrounding latch modeled.
#include "Repetier.h"
#include "HotendCoolers.h"
#include "TemperatureReading.h"
#include "cooler-freshness.inc"
#include <cstdio>

uint32_t clockMs;
bool fault;
Extruder extruder[NUM_EXTRUDER];
static bool levels[70];
static unsigned setupCalls[70];
constexpr int pin0 = EXT0_EXTRUDER_COOLER_PIN;
constexpr int pin1 = NUM_EXTRUDER > 1 ? EXT1_EXTRUDER_COOLER_PIN : -1;
static unsigned frames;
static bool wired(int pin) { return pin >= 0 && (pin == pin0 || pin == pin1); }
void setOutput(int pin) { assert(wired(pin) && pin < 70); ++setupCalls[pin]; }
void writePin(int pin, bool value) {
    assert(wired(pin) && pin < 70 && setupCalls[pin] == 1);
    levels[pin] = value;
}
static void checkPhase(unsigned phase, uint8_t d0, uint8_t d1) {
    for (int pin : {pin0, pin1}) {
        if (pin < 0) continue;
        const unsigned a = pin == pin0 ? d0 : 0;
        const unsigned b = pin == pin1 ? d1 : 0;
        const unsigned duty = a > b ? a : b;
        assert(levels[pin] == (duty == 255 || phase < duty));
    }
}
static void frame(uint8_t d0, uint8_t d1) {
    HotendCoolers::beginPwmFrame();
    for (unsigned phase=0; phase<256; ++phase) {
        HotendCoolers::applyOffEdges(uint8_t(phase));
        checkPhase(phase,d0,d1);
    }
    ++frames;
}
struct ReadingCase {
    float current, target;
    uint32_t age;
    ReadingState state;
    bool warm, full;
};
// Literal boundary oracle independent of production request and freshness.
constexpr ReadingCase cases[] = {
    {49.9f,49.9f,0,ReadingState::Control,false,false},
    {50,0,0,ReadingState::Control,true,false},
    {0,50,0,ReadingState::Control,true,false},
    {51,51,100,ReadingState::Control,true,false},
    {-10,0,101,ReadingState::Control,false,false},
    {50,0,150,ReadingState::Control,true,false},
    {0,50,150,ReadingState::DisplayOnly,true,false},
    {0,0,151,ReadingState::Control,false,true},
    {50,50,151,ReadingState::DisplayOnly,true,true},
    {0,0,0,ReadingState::Invalid,false,true},
    {50,50,0,ReadingState::Invalid,true,true},
};
static void reading(unsigned tool, const ReadingCase& c) {
    auto& t=extruder[tool].tempControl;
    t.pwmIndex=uint8_t(tool); t.currentTemperatureC=c.current; t.targetTemperatureC=c.target;
    controllerReadings[tool]={uint32_t(clockMs-c.age),c.state};
}
static uint8_t expected(const ReadingCase& c, unsigned tool, unsigned tune, uint8_t speed) {
    return c.full ? 255 : (c.warm || tune==tool ? speed : 0);
}
static void setPair(uint8_t a, uint8_t b) {
    HotendCoolers::restoreSpeed(0,a);
    if (NUM_EXTRUDER > 1) HotendCoolers::restoreSpeed(1,b);
    assert(HotendCoolers::speed(0)==a);
    if (NUM_EXTRUDER > 1) assert(HotendCoolers::speed(1)==b);
}
int main() {
    HotendCoolers::initialize();
    for (int p=0; p<70; ++p) {
        assert(setupCalls[p] == unsigned(wired(p)));
        assert(!levels[p]);
    }
    assert(HotendCoolers::speed(0)==255);
    if(NUM_EXTRUDER > 1) assert(HotendCoolers::speed(1)==255);
    clockMs=2000;
    for (unsigned n=0; n<256; ++n) {
        const uint8_t a=uint8_t(n), b=uint8_t(255-n);
        setPair(a,b);
        reading(0,cases[1]);
        if(NUM_EXTRUDER > 1) reading(1,cases[0]);
        HotendCoolers::refresh(255); frame(a,0);
        if(NUM_EXTRUDER > 1) {
            reading(0,cases[0]); reading(1,cases[2]);
            HotendCoolers::refresh(255); frame(0,b);
            reading(0,cases[1]);
            HotendCoolers::refresh(255); frame(a,b);
        }
        reading(0,cases[7]);
        HotendCoolers::refresh(255); frame(255,NUM_EXTRUDER>1?b:0);
        reading(0,cases[0]);
        if(NUM_EXTRUDER > 1) reading(1,cases[0]);
        HotendCoolers::refresh(255); frame(0,0);
    }
    // clockMs=30 crosses uint32 wrap for the old publication timestamp.
    for(uint32_t now : {uint32_t(2000),uint32_t(30)}) {
        clockMs=now;
        for(uint8_t a : {uint8_t(0),uint8_t(1),uint8_t(255)})
        for(uint8_t b : {uint8_t(0),uint8_t(1),uint8_t(255)}) {
            setPair(a,b);
            for(const auto& ca : cases) for(const auto& cb : cases)
                for(unsigned tune : {255u,0u,1u,unsigned(NUM_EXTRUDER)}) {
                    reading(0,ca);
                    if(NUM_EXTRUDER > 1) reading(1,cb);
                    HotendCoolers::refresh(uint8_t(tune));
                    frame(expected(ca,0,tune,a), NUM_EXTRUDER>1?expected(cb,1,tune,b):0);
                }
        }
    }
    // Changes after one frame sample take effect only in the next frame.
    for(unsigned split : {0u,1u,127u,254u}) {
        setPair(1,255); reading(0,cases[1]);
        if(NUM_EXTRUDER > 1) reading(1,cases[1]);
        HotendCoolers::refresh(255); HotendCoolers::beginPwmFrame();
        for(unsigned phase=0;phase<256;++phase) {
            if(phase==split) {
                setPair(0,0); reading(0,cases[7]);
                if(NUM_EXTRUDER > 1) reading(1,cases[0]);
                HotendCoolers::refresh(255);
            }
            HotendCoolers::applyOffEdges(uint8_t(phase));
            checkPhase(phase,1,NUM_EXTRUDER>1?255:0);
        }
        ++frames;
        frame(255,0);
        reading(0,cases[0]); HotendCoolers::refresh(255); frame(0,0);
    }
    // Model latch calling forceFull before any subsequent refresh.
    fault=true; HotendCoolers::forceFull(); frame(255,255);
    setPair(0,0); reading(0,cases[0]);
    if(NUM_EXTRUDER > 1) reading(1,cases[0]);
    HotendCoolers::refresh(255); frame(255,255);
    HotendCoolers::refresh(0); frame(255,255);
    for(bool& value : levels) value=false;
    HotendCoolers::holdPinsHighForReset();
    for(int p=0;p<70;++p) assert(levels[p]==wired(p));
    std::printf("CU041 tools=%u pins=%d/%d frames=%u PASS\n",unsigned(NUM_EXTRUDER),pin0,pin1,frames);
}
