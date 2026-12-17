#!/usr/bin/env python3
"""Prove the axis division shortcut and check the production interval body."""
from fractions import Fraction
from pathlib import Path
import os
import subprocess
import tempfile


def bound(gap):
    # For every positive normal float, top16 = 128*(127+e)+k, leaving
    # a significand in [(128+k)/128,(129+k)/128). Bound each product
    # over all pairs with the same summed high significand bits.
    hi,lo = [0]*255,[65536]*255
    for a in range(128):
        for b in range(128):
            hi[a+b]=max(hi[a+b],(129+a)*(129+b))
            lo[a+b]=min(lo[a+b],(128+a)*(128+b))
    worst=Fraction()
    for i,numerator in enumerate(hi):
        for j,denominator in enumerate(lo):
            # guard implies eFeed+eInterval-eDistance-eTicks >= shift
            shift=(i+gap-j+127)//128
            ratio=Fraction(numerator << max(0,-shift),denominator << max(0,shift))
            worst=max(worst,ratio)
    return worst


def low(high):
    # Smallest positive normal binary32 in the high-word bin.
    return (128+high%128)*Fraction(2)**(high//128-127-7)


def covers_ticks(bias):
    # N is converted to binary32 before division. Its whole range is
    # [1,2^31]. The quotient decreases with N within each high-word bin.
    # Require even a full-ulp outward error to stay below the NEXT bin.
    clock=16000000
    high=19316
    assert low(high) <= clock < low(high+1)
    for n in range(127*128,158*128+1):
        estimate=high+127*128+bias-n
        assert 0<estimate<(127+24)*128
        if clock*(1+Fraction(1,2**22)) >= low(estimate+1)*low(n):
            return False
    return True


assert covers_ticks(1) and not covers_ticks(-1)
assert 16000000*256 > 2**31 and 16000000 < 2**24
# toTicks in (2^-8,2^24); distance in [2^-118,2^104) keeps the
# numerator in the finite normal range, even before rounding.
assert (9-127)-8 == -126 and (231-127)+24 == 128
# The high-half sums fit unsigned 16-bit arithmetic on AVR.
assert (231+127+24)*128+66 < 65536 and (255+127+31+1)*128 < 65536
# Interval <= 16,000,000 converts exactly. Larger initial intervals
# always fail after max, regardless of which axes are evaluated.
ratio=bound(66)
assert ratio == Fraction(25,32) and bound(0) > 1
# Even allowing one ulp in the numerator product and in a normal
# quotient, the result stays strictly below the current interval.
# A quotient that underflows is <1, versus a 512-tick minimum.
assert ratio*(1+Fraction(1,2**22))**2 < 1

fw=Path(__file__).resolve().parents[1]/'Repetier'
s=(fw/'MotionPlanner.cpp').read_text()
a=s.index('    int32_t limitInterval = ',s.index('bool MotionPlanner::prepareCheckedMove('))
b=s.index('    // Direct/guarded/internal policy',a)
body=s[a:b]
k=s.index('    if (uint32_t(limitInterval) <= UINT16_MAX) {',b)
rate=s[k:s.index('    // Apply before projecting speeds and Advance.',k)]
start=s.index('    const bool floorHost =',s.index('bool MotionPlanner::prepareCheckedMove('))
floor=s[start:s.index(';',start)+1]
assert 'distanceHigh >= 9*128 && distanceHigh < 231*128 && feedHigh >= 128' in body
assert 'distanceHigh + ticksHigh + 66 <= feedHigh + intervalHigh' in body
assert ('uint16_t((bits(float(F_CPU)) >> 16) + 127*128 + 1 - (bits(float(primarySteps)) >> 16))'
        in ' '.join(body.split()))
assert body.count('toTicks = float(F_CPU) / primarySteps;') == 1
cpp=r'''
#include "MotionNumericDomain.h"
#include "PreparedDirectProfile.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <random>
constexpr uint32_t F_CPU = 16000000;
namespace RMath { using std::max; }
struct Move {
    uint8_t mask;
    bool isMoveOfAxis(uint8_t a) const { return (mask & (1<<a))!=0; }
};
namespace Printer {
    float maximum[4];
    float axisMaxFeedrate(uint8_t a) { return maximum[a]; }
}
bool actualFloor(bool ordinaryHost, float feedrate, float distance, uint32_t primarySteps) {
    using namespace MotionNumericDomain;
    struct { float distance; } lookahead{distance};
''' + floor + r'''
    return floorHost;
}
bool actual(Move move, const float axisDistanceMM[4], uint32_t primarySteps,
            int32_t requestedInterval, int32_t& result) {
    using namespace MotionNumericDomain;
''' + body + r'''
    result=limitInterval;
    return true;
}
bool oracle(Move move, const float d[4], float t, int32_t request, int32_t& result) {
    int32_t limit=std::max(request,512);
    for (unsigned a=0;a<4;a++) {
        const float feed=Printer::axisMaxFeedrate(a);
        if (!isfinite(d[a]) || d[a]<0) return false;
        if (!move.isMoveOfAxis(a)) continue;
        if (!(d[a]>0) || !(feed>0) || !isfinite(feed)) return false;
        float product=d[a]*t;
        float interval=product/feed;
        if (!(interval>=0 && interval<2147483648.f)) return false;
        limit=std::max(limit,int32_t(interval));
    }
    result=limit;
    return limit<=int32_t(F_CPU);
}
unsigned ok=0,bad=0;
void check(Move m,const float* d,uint32_t n,int32_t request) {
    int32_t x=0,y=0;
    const float t=float(F_CPU)/n;
    const bool a=actual(m,d,n,request,x);
    const bool b=oracle(m,d,t,request,y);
    assert(a==b && (!a || x==y));
    (a?ok:bad)++;
}
uint16_t emitted(int32_t limitInterval) {
    struct { uint16_t vMax; } stepProfile;
''' + rate + r'''
    return stepProfile.vMax;
}
int main() {
    unsigned corrected=0;
    for(uint32_t d=512;d<=F_CPU;++d) {
        assert(emitted(d)==F_CPU/d);
        if(d<=UINT16_MAX) {
            uint32_t q=PreparedDirectProfile::ceilEnergyPeriod(uint16_t(d));
            assert(q==(2*F_CPU+d-1)/d);
            corrected+=((q>>1)!=F_CPU/d);
        }
    }
    assert(corrected>0);
    printf("rate verified for [512,16000000], %u corrected\n",corrected);
    using MotionNumericDomain::floatFromBits;
    const uint32_t special[]={0,1,0x7fffff,0x800000,0x047fffff,0x04800000,
        0x3f800000,0x737fffff,0x73800000,0x7f7fffff,0x7f800000,0x7fc00001,
        0x80000000,0x80000001,0xbf800000,0xff800000,0xffc00001};
    for (auto raw:special) {
        const float distance=floatFromBits(raw);
        if (!MotionNumericDomain::positive(distance)) continue;
        for(uint32_t n:{1u,2u,9u,16777217u,2147483647u}) {
            const float floor=distance/n;
            for(float feed:{std::nextafter(floor,0.f),floor,std::nextafter(floor,INFINITY),
                             distance,std::nextafter(distance,INFINITY)}) {
                if (!MotionNumericDomain::positive(feed)) continue;
                assert(actualFloor(true,feed,distance,n)==(feed<=floor));
                assert(!actualFloor(false,feed,distance,n));
            }
        }
    }
    for (auto v:special) for (auto w:special)
    for (unsigned m=0;m<16;m++) for(uint32_t n:{1u,9u,2147483647u})
    for(int32_t request:{0,511,512,513,16000000,16000001,2147483647}) {
        float d[]={.012f,.02f,0,.001f};
        for(int i=0;i<4;i++) Printer::maximum[i]=25.f;
        d[1]=floatFromBits(v);Printer::maximum[1]=floatFromBits(w);
        check({uint8_t(m)},d,n,request);
    }
    std::mt19937 gen(1732);
    for (unsigned i=0;i<1000000;i++) {
        float d[4];
        const uint32_t n=1+(gen()%2147483647u);
        int32_t request=gen()%16000001;
        for(int a=0;a<4;a++) {
            Printer::maximum[a]=floatFromBits(gen()&0x7fffffff);
            d[a]=floatFromBits(gen()&0x7fffffff);
            if(i%2==0){
                Printer::maximum[a]=(1+gen()%15000)*.01f;
                d[a]=float(request)*Printer::maximum[a]/(float(F_CPU)/n);
                d[a]=floatFromBits(MotionNumericDomain::bits(d[a])+gen()%7-3);
            }
        }
        check({uint8_t(gen()%16)},d,n,request);
    }
    printf("axis interval %u accepted %u rejected\n",ok,bad);
}
'''
with tempfile.TemporaryDirectory() as work:
    exe=Path(work)/'check'
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                    '-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all',
                    '-I',str(fw),'-x','c++','-','-o',str(exe)],input=cpp,text=True,check=True)
    subprocess.run([str(exe)],check=True)
print('Axis product upper ratio',ratio,'from all 65,025 sums and 3,969 divisor bins')
