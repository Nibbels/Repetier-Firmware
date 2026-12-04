#include "CompareDeadline.h"
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>

struct Timer {
    unsigned mod, phase, top, lag;
    bool flag, latent;
    uint64_t wall;

    void tick() {
        ++wall;
        flag |= latent;
        latent = false;
        if (phase == top) {
            phase = 0;
            if (lag) latent = true;
            else flag = true;
        } else {
            phase = (phase+1)%mod;
        }
    }
    void advance(unsigned cycles) {
        while (cycles--) tick();
    }
    uint64_t origin() const { return wall-phase; }
    void awaitFlag() {
        while (!flag) tick();
    }
};

// Exhaust every short counter phase, including stale carry, writes below
// the current phase, equality at commit, coalescing, and delayed visibility.
static uint64_t transitions() {
    uint64_t n=0;
    for (unsigned m : {4u,8u,16u})
    for (unsigned phase=0;phase<m;++phase)
    for (unsigned oldTop=0;oldTop<m;++oldTop)
    for (unsigned newTop=0;newTop<m;++newTop)
    for (unsigned lag : {0u,1u})
    for (unsigned carry=0;carry<4;++carry)
    for (unsigned delay : {3u,4u,9u}) {
        Timer t{m,phase,oldTop,lag,bool(carry&1),bool(carry&2),2*m+phase};
        uint64_t entry=t.origin();
        t.top=newTop;
        t.advance(delay);
        bool sample=t.flag;
        t.awaitFlag();
        assert(t.origin()>=entry+(sample?0:newTop+1));
        t.advance(m+1); // permit one or more additional coalescing matches
        assert(t.origin()>=entry+(sample?0:newTop+1));
        ++n;
    }
    return n;
}

static uint32_t rng=0xd320413a;
static unsigned pick(unsigned bound) {
    rng^=rng<<13; rng^=rng>>17; rng^=rng<<5;
    return rng%bound;
}

static uint64_t chains() {
    uint64_t visits=0;
    for (unsigned i=0;i<600;++i) {
        const unsigned phase=pick(65536), step=1+pick(180000);
        Timer t{65536,phase,61000,pick(2),bool(pick(2)),bool(pick(2)),200000+phase};
        uint64_t publication=t.wall;
        t.advance(pick(100));
        uint32_t request=step+t.phase;
        do {
            // A vector can wait long enough to wrap temporary TOP. A new
            // service-only vector preserves the old elapsed deadline.
            t.advance(pick(2)?pick(400):pick(133000));
            uint16_t first=CompareDeadline::firstTop(request,pick(2)?0:1+pick(10000));
            uint16_t clamp=uint16_t(t.phase+128);
            uint16_t actual=std::max(first,clamp);
            t.advance(pick(100)); // includes missed/overdue ceiling and 16-bit wrap
            t.top=actual;
            t.advance(3+pick(12));
            uint32_t left=CompareDeadline::remaining(request,actual,t.flag);
            t.awaitFlag();
            t.advance(10+pick(180)); // hardware IRQ entry/use occurs after reset
            t.flag=false;
            t.top=61000;
            ++visits;
            if (!left) break;
            request=left-1;
        } while (true);
        assert(t.wall>=publication+step+1);
    }
    return visits;
}

int main() {
    // Broken variant: sampling before the last old target can become
    // visible would authorize a physical slot almost immediately.
    Timer stale{65536,0,61000,1,false,true,65536};
    const auto start=stale.wall;
    stale.top=1000;
    assert(!stale.flag && CompareDeadline::remaining(1000,1000,false)==0);
    stale.awaitFlag();
    assert(stale.wall<start+1001);
    assert(CompareDeadline::remaining(1000,1000,true)==1001);
    const auto count=transitions();
    const auto visits=chains();
    std::printf("{\"reducedTimerTransitions\":%llu,\"fullWidthRequestChains\":600,"
                "\"fullWidthVectors\":%llu,\"earlySampleCounterexample\":true}\n",
                static_cast<unsigned long long>(count),static_cast<unsigned long long>(visits));
}
