// Host-only numerical envelope. Run via task0032-domain.py.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <utility>
#include "BoardConfiguration.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneValidation.h"
#include "PhysicalEClock.h"
#include "PreparedQueuedProfile.h"
#include "CompareDeadline.h"
struct InterruptProtectedBlock { InterruptProtectedBlock(){} };
#include "DigitCompensation.h"

using namespace EepromZones;
using MotionNumericDomain::floatFromBits;
using MotionNumericDomain::bits;
using Range=std::pair<float,float>;
struct Record {
    uint8_t id,n,data[MaxPayload];
    explicit Record(uint8_t block):id(block),n(length(id)){
        assert(FactoryDefaults(1,5)(id,data,n) && ok());
    }
    bool ok() const { return validBlock(id,data,n); }
    void set(Field f,float v){ BlockEncoder(id,data,n).f32(f,v); }
    float get(Field f){ return BlockDecoder(id,data,n).f32(f); }
    void mode(Field f,unsigned m){ BlockEncoder(id,data,n).u8(f,m); }
};

// With all other fields fixed these positive binary32 predicates are
// intervals (each bound uses monotone positive products/sums).
template<class Valid> Range endpoints(float seed,Valid valid){
    assert(valid(seed));
    for(uint32_t raw:{0u,0x80000000u,0x7f800000u,0xff800000u,0x7fc00000u,0xbf800000u})
        assert(!valid(floatFromBits(raw)));
    uint32_t lo=0,hi=bits(seed);
    while(hi-lo>1){auto mid=lo+(hi-lo)/2;(valid(floatFromBits(mid))?hi:lo)=mid;}
    const float lower=floatFromBits(hi);
    lo=bits(seed);hi=0x7f800000u;
    while(hi-lo>1){auto mid=lo+(hi-lo)/2;(valid(floatFromBits(mid))?lo:hi)=mid;}
    assert(!valid(floatFromBits(bits(lower)-1)) && valid(lower));
    assert(!valid(floatFromBits(lo+1)) && valid(floatFromBits(lo)) && valid(seed));
    return {lower,floatFromBits(lo)};
}
Range sweep(Record& r,Field f){
    return endpoints(r.get(f),[&](float v){r.set(f,v);return r.ok();});
}

namespace RMath { using std::max; }
namespace Printer {float limit;float axisMaxFeedrate(uint8_t){return limit;}}
uint16_t nominal(unsigned axis,float mm,float feed,uint32_t primarySteps,int32_t requestedInterval=0){
    using namespace MotionNumericDomain;
    float axisDistanceMM[4]={};
    axisDistanceMM[axis]=primarySteps*mm;
    struct {uint16_t vMax;} stepProfile;
    struct Single {unsigned a;bool isMoveOfAxis(unsigned i){return a==i;}} move{axis};
    Printer::limit=feed;
#include "interval.inc"
    return stepProfile.vMax;
}

// No anchor, correction deadline, delayed programming, sticky flag or retry.
unsigned compares(uint32_t top){
    unsigned count=0;
    for(;;){
        ++count;
        const uint32_t remaining=CompareDeadline::remaining(top,CompareDeadline::firstTop(top,0),false);
        if(!remaining)return count;
        top=remaining-1;
    }
}

float applied(float feed,float s){
    const auto i=PhysicalEClock::prepareInterval(feed,s);
    return i?std::min(feed,250000.0f/(float(i)*s)):0;
}

void sample(const char* axis,unsigned mode,float s,float feed,uint32_t maxN){
    const bool e=axis[0]=='E',xy=!e && axis[0]!='Z';
    const unsigned a=e?3:xy?(axis[0]=='Y'):2;
    const uint32_t interval=e?PhysicalEClock::prepareInterval(feed,s):0;
    const float limit=e?applied(feed,s):feed;
    uint32_t first=0;
    if(e){
        uint32_t hi=bits(feed);
        while(hi-first>1){
            auto mid=first+(hi-first)/2;
            (PhysicalEClock::prepareInterval(floatFromBits(mid),s)?hi:first)=mid;
        }
        first=hi;
    }
    const float mm=1.0f/s;
    assert((!e || interval) && nominal(a,mm,limit,1,F_CPU)==1);
    // Smallest axis setting that allows a one-step nominal floor in
    // this single-axis limiter. This includes the E clock clamp.
    uint32_t below=0,allows=bits(feed);
    auto floorOK=[&](uint32_t raw){
        const auto v=floatFromBits(raw);
        return nominal(a,mm,e?applied(v,s):v,1,F_CPU)!=0;
    };
    while(allows-below>1){
        const auto mid=below+(allows-below)/2;
        (floorOK(mid)?allows:below)=mid;
    }
    assert(!floorOK(below) && floorOK(allows));
    // float(N) cancels in ideal (N*mm)*(clock/N)/limit. Four normal
    // rounding errors at most 2^-24 each. Subtract five units to cover
    // evaluation in double too. Require a witness for this upper bound.
    const double q=F_CPU*double(mm)/limit;
    const unsigned bound=F_CPU/std::max(512u,unsigned(q*(1-5.0/16777216)));
    unsigned f=0,n=0;
    for(uint32_t i=1;i<=maxN && f<bound;++i){
        const unsigned observed=nominal(a,mm,limit,i);
        if(observed>f){f=observed;n=i;}
    }
    assert(n && f && f<=bound && f<=31250);
    // If the rounding envelope straddles a tick, exhaust all 24-bit
    // significands. Scaling float(N) by a power of two scales distance
    // and clock/N oppositely. Every intermediate remains normal.
    if(f<bound)for(uint32_t i=1u<<23;i<1u<<24;++i)
        assert(nominal(a,mm,limit,i)<=f);
    const unsigned reduced=xy?f/20:f;
    assert(PreparedQueuedProfile::targetEnergy(f,xy?20480:0)==reduced*reduced);
    auto cruise=[](unsigned rate){return PreparedDirectProfile::ceilEnergyPeriod(2*rate);};
    std::printf("%s %u %.9g %.9g %.9g %u %.9g %u %.9g %.9g %u %u %u %u %u %.9g %.9g %.9g\n",
        axis,mode,s,feed,1.0/s,f,double(f)/s,reduced,double(reduced)/s,(xy?.025:.5)/s,n,
        cruise(f),compares(cruise(f)),compares(cruise(reduced)),interval,interval?16e6/(64.0*interval+1):0.,floatFromBits(first),floatFromBits(allows));
}

void peak(unsigned a,float feed,float travel){
    const bool e=a==3;
    const unsigned d=e?575:512;
    const unsigned target=F_CPU/d;
    const double center=16e6/((d+1)*double(feed));
    // For XYZ with T>=513 the relative rate cannot exceed "other".
    // For E, I<=8 forces s*feed>=31250, I>=10 forces T>=639.
    const double other=(1.0+1.0/(e?639:d+1))/(1.0-6.0/16777216);
    const auto first=bits(float(center))-8;
    assert(floatFromBits(first)<center*(1.0-6.0/16777216));
    for(uint32_t raw=first;raw<=bits(float(center))+12;raw++){
        const float s=floatFromBits(raw),mm=1.0f/s;
        const unsigned I=e?PhysicalEClock::prepareInterval(feed,s):0;
        if(e && I!=9)continue;
        const float limit=e?applied(feed,s):feed;
        if((16e6*mm/limit)*(1.0-5.0/16777216)>=double(d+1))continue;
        for(uint32_t i=1;i<(1u<<24);i++){
            if(i==uint32_t(travel*s)+1)i=1u<<23; // include every normalized N

            const auto v=nominal(a,mm,limit,i);
            assert(v<=target);
            if(v==target){
                assert(i<=uint32_t(travel*s) && v/double(s)>feed*other);
                Record record(e?ECalibration:Geometry);
                record.set(e?Field::F_E0_STEPS_PER_MM:a==2?Field::F_ZAXIS_STEPS_PER_MM:Field::F_XYAXIS_STEPS_PER_MM,s);
                assert(record.ok());
                std::printf("peak axis %u %.9g %.9g i %u max %u v %.12g I %u\n",a,s,feed,i,unsigned(travel*s),v/double(s),I);
                return;
            }
        }
    }
    assert(false);
}

void factors(){
    peak(0,MAX_FEEDRATE_X,170);peak(2,MAX_FEEDRATE_Z,185);
    peak(3,EXT0_MAX_FEEDRATE,EXTRUDE_MAXLENGTH);peak(3,EEPROM::MaxToolFeedrate,EXTRUDE_MAXLENGTH);
    for(int m=25;m<=500;++m){
        float out=0;
        assert(MotionNumericDomain::scaleFeedrate(6000,m,1,out) && fabs(out-m)<.0001);
    }
    unsigned clamped=0;
    for(int amount=30;amount<=100;++amount)for(int speed=5;speed<=100;++speed){
        DigitCompensation d(0,200);
        d.setFlowProfile({0,200,int8_t(amount-100),int8_t(speed-100)});
        const int effective=std::max(speed,(500+amount-1)/amount);
        clamped+=effective!=speed;
        assert(d.flowProfile().speedPercent==effective-100 && effective*amount>=500);
        const volatile char bed=1;for(int i=0;i<110;++i)d.observe(300,bed,[]{return true;});
        assert(d.extrusionFactor()==amount/100.0f && d.feedrateFactor()==effective/100.0f);
        assert(d.intervalScale()==(effective==100?0:uint16_t(1024.0f/d.feedrateFactor())));
        for(int m=33;m<=300;++m){
            const float flow=(m/100.0f)*d.extrusionFactor();
            assert(flow>=.099f && flow<=3);
        }
    }
    for(unsigned f=1;f<=31250;++f){
        assert(PreparedQueuedProfile::targetEnergy(f,20480)==(f/20)*(f/20));
        assert(PreparedQueuedProfile::reductionRestFloor(f,20480)==(640000000+f-1)/f);
    }
    const auto lim=PreparedQueuedProfile::prepare<false>(1,0,62);
    for(auto scale:{0u,20480u}){
        const auto delay=PreparedQueuedProfile::reductionRestFloor(1,scale);
        const auto slot=PreparedQueuedProfile::arm<false>(lim,0,0,1,0,MotionNumericDomain::floorEnergyRoot,delay);
        assert(slot.steps==1 && slot.ticks==(scale?640000000:32000000));
    }
    std::printf("DMS clamped %u/6816, T1 compares at 16/32/640 M clocks %u %u %u\n",clamped,
        compares(16000000),compares(32000000),compares(640000000));
}

int main(int argc,char** argv){
    assert(argc==2);
    std::printf("%s tools=%d\n",argv[1],NUM_EXTRUDER);
    if(MOTHERBOARD==DEVICE_TYPE_RF1000){
        factors();
        std::puts("OPEN #2946: individually valid 0.00002 feed and 4 -> 2 calibration produce I=3125000704 -> 0");
    }
    std::puts("axis micro S feed min_mm_s f_max max_mm_s f_reduced reduced_mm_s rest_mm_s witness_N top irq irq_reduced I_E E_rises_s E_clock_min_feed N1_min_feed");
    Record acceleration(Acceleration),jerk(Jerk);
    for(unsigned a=0;a<6;++a){
        auto r=sweep(acceleration,shifted(Field::F_X_MAX_ACCEL,4*a));
        assert(r.first==(a%3==2?5:100) && r.second==(a%3==2?100:6000));
    }
    assert(sweep(jerk,Field::F_MAX_XYJERK)==Range(1,33.3f));
    assert(sweep(jerk,Field::F_MAX_ZJERK)==Range(.05f,2));
    for(unsigned a=0;a<3+NUM_EXTRUDER;++a){
        const bool e=a>=3,z=a==2;
        const auto axis=std::array<const char*,5>{{"X","Y","Z","E0","E1"}}[a];
        const unsigned tool=e?a-3:0;
        Record r(e?ECalibration:Geometry),v(e?Extruder0Motion+tool:unsigned(Feedrates));
        const auto sf=e?shifted(Field::F_E0_STEPS_PER_MM,tool*CalibrationStride):z?Field::F_ZAXIS_STEPS_PER_MM:Field::F_XYAXIS_STEPS_PER_MM;
        const auto mf=e?Field::F_RF_MICRO_STEPS_E:Field::F_RF_MICRO_STEPS_XY;
        const auto vf=e?shifted(Field::F_E0_MAX_FEEDRATE,tool*SlotSize):shifted(Field::F_X_MAX_FEEDRATE,4*a);
        const auto start=e?shifted(Field::F_E0_MAX_START_FEEDRATE,tool*SlotSize):shifted(Field::F_X_HOMING_FEEDRATE_PRINT,4*a);
        const auto af=shifted(Field::F_E0_MAX_ACCELERATION,tool*CalibrationStride);
        const auto lengthField=shifted(Field::F_X_LENGTH,4*a);
        const float stock=r.get(sf),feed=v.get(vf),travel=e?EXTRUDE_MAXLENGTH:r.get(lengthField);
        const auto speeds=endpoints(feed,[&](float x){v.set(vf,x);v.set(start,x);return v.ok();});
        assert(bits(speeds.first)==1 && speeds.second==(e?EEPROM::MaxToolFeedrate:feed));
        assert(BlockDecoder(r.id,r.data,r.n).u8(mf)==5 && fixedZMicrosteps==16);
        if(!z)for(unsigned mode=0;mode<256;++mode){r.mode(mf,mode);assert(r.ok()==(mode>=4 && mode<=6));}

        r.mode(mf,5);
        for(unsigned mode=4;mode<=(z?4:6);++mode){
            if(!z)r.mode(mf,mode);
            const float current=z?stock:stock*(1u<<mode)/32;
            r.set(sf,current);assert(r.ok());
            if(e)r.set(af,200);
            const Range range=sweep(r,sf);
            for(float s:{range.first,current,range.second}){
                r.set(sf,s);assert(r.ok());
                const auto bounds=sweep(r,e?af:lengthField);
                const auto n=uint32_t(s*travel);
                std::printf("  %s %u %.9g %s %.9g %.9g\n",axis,1u<<mode,s,e?"accel":"travel",bounds.first,bounds.second);
                sample(axis,1u<<mode,s,feed,n);
                if(e)sample(axis,1u<<mode,s,speeds.second,n);
            }
            if(e){
                r.set(sf,current);r.set(af,6000);
                const auto fixed=sweep(r,sf);
                std::printf("  %s fixed6000 %.9g %.9g\n",axis,fixed.first,fixed.second);
                r.set(sf,4);assert(r.ok() && PhysicalEClock::prepareInterval(.00002f,4)==3125000704u);
                r.set(sf,2);v.set(vf,.00002f);v.set(start,.00002f);
                assert(r.ok() && v.ok() && !PhysicalEClock::prepareInterval(.00002f,2));
            }
        }
    }
}
