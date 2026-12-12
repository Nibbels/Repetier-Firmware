#include "window.h"
#include "PreparedQueuedProfile.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>
#ifdef NDEBUG
#error Run the study with assertions
#endif

using namespace study;
namespace profile=PreparedQueuedProfile;

struct Trace {
    uint32_t pulses=0, joins=0, crossings=0;
    uint64_t ticks=0, lostEnergy=0;
    bool refused=false;
};

// A frozen, executable X suffix. brakeAt counts *consumed* primary steps.
// forceZero models only the current reservation policy on NEW activation.
// It is a negative control with the NEW rates, not a bug in the old planner.
static Trace replay(const Window& w, uint32_t brakeAt, bool forceZero=false) {
    Trace t;
    uint16_t incoming=0;
    for (uint8_t i=0;i<w.size();++i) {
        const auto& m=w.move(i);
        const uint16_t nominal=w.rate(i+1);
        const uint16_t exit=forceZero && t.pulses>=brakeAt ? 0 : nominal;
        const auto lim=profile::prepare<false>(m.peak,exit,m.acceleration);
        uint32_t energy=sq(incoming);
        for (uint32_t left=m.steps;left;--left) {
            const bool braking=t.pulses>=brakeAt;
            if (braking && !energy) return t; // no extra rest-to-rest pulse
            const auto group=profile::arm<false>(lim,energy,root(energy),left,
                                                 braking ? 0 : lim.ceiling,root);
            if (!group.steps) {
                assert(forceZero && braking && energy>uint64_t(lim.drop)*left);
                t.refused=true;
                return t;
            }
            assert(group.steps==1 && group.ticks>0 && group.energy<=lim.ceiling);
            const uint32_t floor=energy>lim.drop ? energy-lim.drop : 0;
            assert(group.energy>=floor && group.energy<=energy+lim.drop);
            if (braking) assert(group.energy==floor);
            energy=group.energy;
            t.ticks+=group.ticks;
            ++t.pulses;
            if (braking && !energy) return t;
        }
        assert(energy<=sq(nominal));
        if (t.pulses<=brakeAt) assert(energy==sq(nominal));
        if (energy) {
            assert(i+1<w.size() && nominal>0);
            incoming=profile::continuationRate(nominal,nominal,root(energy));
            assert(incoming==root(energy));
            const uint32_t loss=energy-sq(incoming);
            assert(loss<=2UL*incoming);
            t.lostEnergy+=loss;
            ++t.joins;
            if (t.pulses>brakeAt) ++t.crossings;
        } else {
            incoming=0;
            if (t.pulses>=brakeAt) return t;
        }
    }
    assert(!incoming);
    return t;
}

static Window straight(unsigned count) {
    Window w;
    Work cost;
    for (unsigned i=0;i<count;++i)
        assert(w.append({192/count,152380,15238,15238},cost));
    return w;
}

struct Stats {
    unsigned cases=0, failures=0, mostCrossings=0, longest=0;
    uint64_t largestLoss=0;
};

static Stats brakes(const Window& w) {
    Stats stats;
    const auto normal=replay(w,UINT32_MAX);
    // Before the first arm, then after each possible already committed pulse.
    // After committing pulse k, the target cannot be changed until k is spent.
    for (uint32_t at=0;at<=normal.pulses;++at) {
        const auto stop=replay(w,at);
        const auto bad=replay(w,at,true);
        assert(!stop.refused && stop.pulses>=at && stop.pulses<=normal.pulses);
        if (!at) assert(!stop.pulses);
        if (!bad.refused) assert(stop.pulses==bad.pulses);
        ++stats.cases;
        stats.failures+=bad.refused;
        stats.mostCrossings=std::max(stats.mostCrossings,stop.crossings);
        stats.longest=std::max(stats.longest,stop.pulses-at);
        stats.largestLoss=std::max(stats.largestLoss,stop.lostEnergy);
    }
    return stats;
}

int main() {
    // Tallest reachable integer rates, including boundaries. Independent
    // reference times from the prepared X study at 48ecaa87.
    const uint32_t expected[]={1136218,1136218,1136228,1136252,1136302,1136290,1136322};
    unsigned k=0;
    for (unsigned n : {1U,2U,3U,4U,6U,8U,12U}) {
        const auto w=straight(n);
        const auto t=replay(w,UINT32_MAX);
        assert(t.pulses==192 && t.ticks==expected[k++] && t.joins==n-1);
        std::printf("%2u segments: %u ticks\n",n,unsigned(t.ticks));
    }
    const auto w=straight(12);
    const uint16_t rates[]={0,2208,3122,3824,4415,4936,5407,4936,4415,3824,3122,2208,0};
    for (unsigned i=0;i<=12;++i) assert(w.rate(i)==rates[i]);
    const auto s=brakes(w);
    assert(s.failures>0 && s.mostCrossings>1);
    std::printf("12x16: %u requests, %u forced-zero refusals, max %u subsequent steps, "
                "%u interior crossings, max cumulative rounding loss %llu (steps/s)^2\n",
                s.cases,s.failures,s.longest,s.mostCrossings,(unsigned long long)s.largestLoss);
    // A brake at the centre still needs multiple guaranteed successors.
    const auto centre=replay(w,96);
    assert(replay(w,96,true).refused);
    std::printf("centre: %u more pulses, %u further nonzero handovers\n",
                centre.pulses-96,centre.crossings);

    // Non-square boundary: (2^2 - 2*1*1) = 2, handed over as floor(sqrt(2)).
    const auto one=profile::arm<false>(profile::prepare<false>(2,2,1),4,2,1,0,root);
    assert(one.steps==1 && one.energy==2 && profile::continuationRate(2,2,one.root)==1);
    assert(!profile::arm<false>(profile::prepare<false>(2,0,1),4,2,1,0,root).steps);

    std::mt19937 rnd(440013);
    unsigned total=0;
    for (unsigned test=0;test<256;++test) {
        Window mixed;
        Work work;
        for (unsigned j=0;j<capacity;++j) {
            const Move move{uint32_t(1+rnd()%12),uint32_t(1+rnd()%300000),
                uint16_t(1+rnd()%12000),uint16_t(rnd()%13 ? 1+rnd()%10000 : 0)};
            assert(mixed.append(move,work));
        }
        total+=brakes(mixed).cases;
    }
    std::printf("PASS %u mixed requests on 256 frozen windows\n",total);
}
