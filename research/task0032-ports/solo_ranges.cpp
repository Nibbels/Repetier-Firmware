// RF2000 Single. Host checks of real factory blocks, coupled validation
// and pure-rate arithmetic. Does not write settings or drive any outputs.
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <initializer_list>
#ifdef NDEBUG
#error Run with assertions enabled
#endif
#define __AVR_ATmega2560__ 1
#define MOTHERBOARD DEVICE_TYPE_RF2000
#define NUM_EXTRUDER 1
#include "BoardConfiguration.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "CaseFan.h"
#include "Eeprom.h"
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "DigitCompensation.h"
#include "ZOffset.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneValidation.h"
#include "PhysicalEClock.h"
#include "PreparedQueuedProfile.h"

using namespace EepromZones;
using F = Field;
struct BlockTest {
    uint8_t id;
    uint8_t data[SlotSize];
    explicit BlockTest(uint8_t block):id(block) {
        assert(FactoryDefaults(1,0)(id,data,length(id)) && valid());
    }
    bool valid() const { return validBlock(id,data,length(id)); }
    template<class T> void set(F field,T v) {
        const unsigned a=address(field);
        const unsigned start=address(id)+PayloadOffset;
        assert(start<=a && a+sizeof(T)<=start+length(id));
        memcpy(data+(a-start),&v,sizeof(T));
    }
    void range(F field,float pivot) {
        using namespace MotionNumericDomain;
        auto good=[&](uint32_t count) {set(field,floatFromBits(count));return valid();};
        uint32_t lo=0,hi=bits(pivot);
        assert(!good(lo)&&good(hi));
        while(hi-lo>1) {
            uint32_t mid=lo+(hi-lo)/2;
            if(good(mid)) hi=mid; else lo=mid;
        }
        const uint32_t lower=hi;
        lo=bits(pivot); hi=bits(float(INFINITY));
        assert(!good(hi)&&good(lo));
        while(hi-lo>1) {
            uint32_t mid=lo+(hi-lo)/2;
            if(good(mid)) lo=mid; else hi=mid;
        }
        assert(!good(lower-1)&&good(lower)&&good(lo)&&!good(hi));
        for(float b:{-1.f,-0.f,float(NAN),float(INFINITY),float(-INFINITY)})
            assert(!good(bits(b)));
        assert(good(bits(pivot)));
        printf("0x%x %.12g..%.12g binary32 %08x..%08x\n",address(field),
               floatFromBits(lower),floatFromBits(lo),lower,lo);
    }
};
// Normalize the float primary count to [2^23,2^24). A power of two
// scales N*inv and cpu/N oppositely. No subnormal intermediates occur
// within 1..INT32_MAX at these stock calibrations. Thus one exponent
// covers every significand, including integer rounding up to 2^31.
void mantissas(float density,float feed,unsigned lo,unsigned hi) {
    const float inv=1.0f/density;
    unsigned lower=0;
    for(unsigned n=1<<23;n<1<<24;++n){
        const float distance=n*inv;
        const float toTicks=16000000.0f/n;
        const unsigned ticks=unsigned(distance*toTicks/feed);
        assert(ticks==lo || ticks==hi);
        lower+=ticks==lo;
    }
    assert(lower==(lo==hi ? 8388608u : 4128333u));
}
int main(){
    static_assert(NUM_EXTRUDER==1 && fixedZMicrosteps==16,"Solo Z");
    static_assert(RF_MICRO_STEPS_XY==32 && RF_MICRO_STEPS_E==32,"stock");
    mantissas(XYAXIS_STEPS_PER_MM/2,MAX_FEEDRATE_X,1400,1400);
    mantissas(XYAXIS_STEPS_PER_MM,MAX_FEEDRATE_X,700,700);
    mantissas(XYAXIS_STEPS_PER_MM*2,MAX_FEEDRATE_X,350,350);
    mantissas(ZAXIS_STEPS_PER_MM,MAX_FEEDRATE_Z,1388,1388);
    for(unsigned mode:{16,32,64}) {
        const float density=EXT0_STEPS_PER_MM*mode/32.0f;
        const auto i=PhysicalEClock::prepareInterval(EXT0_MAX_FEEDRATE,density);
        assert(i==1152/mode);
        mantissas(density,250000.0f/(density*i),64*i-1,64*i);
    }
    BlockTest g(Geometry), e(ECalibration);
    for(unsigned mode=0;mode<256;++mode) {
        g.set(F::F_RF_MICRO_STEPS_XY,uint8_t(mode));
        e.set(F::F_RF_MICRO_STEPS_E,uint8_t(mode));
        assert(g.valid()==(mode>=4&&mode<=6));
        assert(e.valid()==g.valid());
    }
    g.set(F::F_RF_MICRO_STEPS_XY,uint8_t(5));
    e.set(F::F_RF_MICRO_STEPS_E,uint8_t(5));
    g.range(F::F_XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM);
    g.range(F::F_ZAXIS_STEPS_PER_MM,ZAXIS_STEPS_PER_MM);
    for(float a:{6000.f,10000.f,62.f}) {
        printf("E acceleration %.0f ",a);
        e.set(F::F_E0_MAX_ACCELERATION,a);
        e.range(F::F_E0_STEPS_PER_MM,EXT0_STEPS_PER_MM);
    }
    // A geometrically valid calibration alone does not qualify every feed.
    BlockTest tool(Extruder0Motion);
    tool.set(F::F_E0_MAX_START_FEEDRATE,1e-8f);
    tool.set(F::F_E0_MAX_FEEDRATE,1e-8f);
    assert(tool.valid() && !PhysicalEClock::prepareInterval(1e-8f,EXT0_STEPS_PER_MM));
    using namespace PreparedQueuedProfile;
    assert(!prepare(31251,0,62).ceiling);
    for(unsigned n=1;n<=31250;n++){
        assert(prepare(n,0,62).ceiling==n*n);
        for(unsigned scale:{0,1024,1025,20479,20480}){
            const auto s=scale?scale:1024;
            const auto rate=uint64_t(n)*1024/s;
            const auto ticks=(32000000ULL*s+1024*n-1)/(1024*n);
            assert(targetEnergy(n,scale)==rate*rate && reductionRestFloor(n,scale)==ticks);
        }
    }
    unsigned profiles=0;
    for(int amount=30;amount<=100;++amount)
        for(int speed=5;speed<=100;++speed) {
            DigitCompensation dc(1500,4500);
            dc.setFlowProfile({1500,4500,int8_t(amount-100),int8_t(speed-100)});
            int admitted=dc.flowProfile().speedPercent+100;
            assert(admitted>=speed && amount*admitted>=500);
            assert(admitted==speed || amount*(admitted-1)<500);
            volatile char active=1;
            for(int i=0;i<110;++i) dc.observe(5000,active,[]{return true;});
            assert(dc.extrusionFactor()==amount/100.f && dc.feedrateFactor()==admitted/100.f);
            assert(dc.intervalScale()==(admitted==100?0:uint16_t(1024.f/(admitted/100.f))));
            ++profiles;
        }
    printf("DMS profiles %u, mode codes 2*256, rate cases 156250 OK\n",profiles);
}
