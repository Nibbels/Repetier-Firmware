// Actual AvrClock arithmetic, simulated Timer0 counter and sticky flag.
// Time increments at register reads are supplied, not linked ISR costs.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <algorithm>

namespace {
struct Hardware {
    uint64_t ticks=0, acknowledged=0, lastCounter=0;
    unsigned counterReads=0, flagReads=0, toFlag=0, toResample=0;
    bool inAtomic=false;
    uint64_t wraps() const { return ticks/256; }
    void advance(unsigned n) { ticks+=n; }
} hw;
struct Atomic {
    bool live=true;
    Atomic(){assert(!hw.inAtomic);hw.inAtomic=true;}
    ~Atomic(){assert(hw.inAtomic);hw.inAtomic=false;}
    explicit operator bool() const {return live;}
    void done(){live=false;}
};
struct Counter {
    operator uint8_t() const {
        assert(hw.inAtomic);
        if(hw.counterReads++) hw.advance(hw.toResample);
        hw.lastCounter=hw.ticks;
        return uint8_t(hw.ticks);
    }
};
struct Flag {
    operator uint8_t() const {
        assert(hw.inAtomic&&hw.counterReads==1);
        ++hw.flagReads;hw.advance(hw.toFlag);
        return hw.wraps()!=hw.acknowledged;
    }
};
Counter TCNT0;
Flag TIFR0;
}
#define ISR(name) void name()
#define TIMER0_OVF_vect clockOverflow
#define TOV0 0
#define _BV(n) (1U<<(n))
#define ATOMIC_RESTORESTATE 0
#define ATOMIC_BLOCK(mode) for(Atomic lock;lock;lock.done())
#include "clock-firmware.inc"

namespace {
void seed(uint64_t acknowledged,unsigned pending,unsigned phase) {
    hw=Hardware{};
    hw.acknowledged=acknowledged;
    hw.ticks=(acknowledged+pending)*256+phase;
    const uint64_t us=acknowledged*1024;
    elapsedMs=uint32_t(us/1000);remainder=uint8_t(us%1000/8);
}
void verifyOverflow(uint64_t acknowledged) {
    seed(acknowledged,0,0);
    for(unsigned i=0;i<250;++i) {
        hw.advance(256);assert(hw.wraps()==hw.acknowledged+1);
        // Simulate the hardware acknowledgment before the real ISR body.
        ++hw.acknowledged;clockOverflow();
        const uint64_t us=hw.acknowledged*1024;
        assert(millis()==uint32_t(us/1000)&&remainder==us%1000/8);
        hw.counterReads=hw.flagReads=0;
        assert(micros()==uint32_t(us));
    }
}
}
int main() {
    const uint64_t origins[]={0,4194200,4294967296000ULL/1024-124};
    uint64_t cases=0,lateRace=0;
    unsigned maxMillisLag=0;
    for(auto origin:origins) {
        verifyOverflow(origin);
        // 125 consecutive serviced counts cover every 8us fraction.
        for(unsigned n=0;n<125;++n)for(unsigned pending:{0U,1U})
        for(unsigned phase=0;phase<256;++phase)for(unsigned toFlag:{0U,1U,2U,7U})
        for(unsigned toResample:{0U,1U,2U,7U}) {
            seed(origin+n,pending,phase);
            const uint64_t start=hw.ticks;
            const bool flag=(start+toFlag)/256!=hw.acknowledged;
            const uint64_t finish=start+toFlag+(flag?toResample:0);
            if(finish/256>hw.acknowledged+1)continue;
            // millis samples serviced overflow time, not the live counter.
            const uint64_t serviced=hw.acknowledged*1024;
            assert(millis()==uint32_t(serviced/1000));
            const unsigned lag=unsigned(start*4-(serviced/1000)*1000);
            assert(lag<3040);maxMillisLag=std::max(maxMillisLag,lag);
            hw.toFlag=toFlag;hw.toResample=toResample;
            const auto time=micros();
            const uint64_t sample=flag?finish:start;
            assert(time==uint32_t(sample*4));
            assert(hw.counterReads==(flag?2U:1U)&&hw.flagReads==1);
            assert(hw.lastCounter==sample&&hw.ticks==finish&&!hw.inAtomic);
            lateRace+=flag&&!pending;
            ++cases;
        }
    }
    assert(maxMillisLag==3036&&lateRace);
    // Two clock reads bracket an interval, including a uint32 micros wrap.
    // The true elapsed time can exceed the difference of floor-timestamps
    // by almost one hardware tick; 4us is a conservative added bound.
    unsigned brackets=0;
    for(uint64_t tick:{0ULL,1073741823ULL,1073741824ULL})
    for(unsigned delta:{0U,1U,2U,125U,256U,100000U})
    for(unsigned startPhase=0;startPhase<4;++startPhase)
    for(unsigned endPhase=0;endPhase<4;++endPhase) {
        if(!delta&&endPhase<startPhase)continue;
        seed(tick/256,0,unsigned(tick%256));const uint32_t first=micros();
        const uint64_t end=tick+delta;
        seed(end/256,0,unsigned(end%256));const uint32_t last=micros();
        const int64_t actual=int64_t(delta)*4+int(endPhase)-int(startPhase);
        assert(actual>=0&&uint64_t(actual)<=uint32_t(last-first)+4ULL);
        assert(uint32_t(last-first)==delta*4U);
        ++brackets;
    }
    // Deliberately violate the prerequisite. TOV0 is a bit, not a count;
    // the actual clock cannot reconstruct the second unserviced wrap.
    seed(125,2,17);const uint64_t actual=hw.ticks*4;
    const auto lost=micros();assert(uint32_t(actual)-uint32_t(lost)==1024);
    std::printf("Task0043 actual clock: cases=%llu resampleRaces=%llu overflowUpdates=750 maxMillisLagUs=%u brackets=%u secondPendingWrapLostUs=1024 PASS\n",
        static_cast<unsigned long long>(cases),static_cast<unsigned long long>(lateRace),maxMillisLag,brackets);
}
