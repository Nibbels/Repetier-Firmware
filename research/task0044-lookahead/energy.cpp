// Second research representation, same signed direction and step scale only.
// Transfer full squared rates instead of re-squaring a truncated rate.
// This is NOT a valid substitution at a primary-axis or scale change.
#include "window.h"
#include "PreparedQueuedProfile.h"
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>
#ifdef NDEBUG
#error Run the study with assertions
#endif

using namespace study;
using Input=std::vector<Move>; // Host harness, never allocated by the planner.
namespace profile=PreparedQueuedProfile;

struct Energy {
    uint32_t entry[capacity];
    // All test windows start and end stationary. Input is a read-only window.
    // Wide oracle inputs are clamped before the narrow sum (2*31250² < 2^31).
    static uint32_t reach(const Move& m,uint32_t from) {
        const uint64_t g=uint64_t(m.steps)*m.acceleration*2;
        const uint32_t cap=sq(m.peak);
        return g>=cap-from ? cap : from+uint32_t(g);
    }
    void solve(const Input& moves) {
        assert(!moves.empty() && moves.size()<=capacity);
        uint32_t next=0;
        for (int i=int(moves.size())-1;i>0;--i) {
            const Move& m=moves[i];
            const uint32_t top=sq(lower(moves[i-1].peak,m.junction));
            const uint32_t brake=reach(m,next);
            next=entry[i]=top<brake ? top : brake;
        }
        entry[0]=0;
        for (unsigned i=1;i<moves.size();++i) {
            const uint32_t accel=reach(moves[i-1],entry[i-1]);
            if (entry[i]>accel) entry[i]=accel;
        }
    }
    // Independent all-pairs min over each boundary cap plus the intervening
    // energy gains. Uses neither the two-pass recurrence nor its saturation.
    void checkSmall(const Window& w) const {
        uint64_t path[capacity+1]={};
        for (unsigned i=0;i<w.size();++i) {
            const auto& m=w.move(i);
            assert(m.steps<=192 && m.acceleration<=400000);
            path[i+1]=path[i]+2ULL*m.steps*m.acceleration;
        }
        for (unsigned i=0;i<w.size();++i) {
            uint64_t best=UINT64_MAX;
            for (unsigned k=0;k<=w.size();++k) {
                uint64_t cap=0;
                if (k && k<w.size()) {
                    cap=w.move(k).junction;
                    if (cap>w.move(k).peak) cap=w.move(k).peak;
                    if (cap>w.move(k-1).peak) cap=w.move(k-1).peak;
                }
                const uint64_t d=path[i]>path[k]?path[i]-path[k]:path[k]-path[i];
                if (cap*cap+d<best) best=cap*cap+d;
            }
            assert(entry[i]==best && entry[i]>=sq(w.rate(i)));
        }
    }
};

struct Trace {
    uint32_t pulses=0;
    uint64_t ticks=0;
};

static Trace run(const Window& w,const Energy& plan,uint32_t brakeAt, bool straight=false) {
    Trace trace;
    uint32_t e=0;
    for (unsigned i=0;i<w.size();++i) {
        const auto& m=w.move(i);
        const uint32_t exit=i+1==w.size()?0:plan.entry[i+1];
        // Keep the conservative full-ceiling horizon, like queuedNextBoundary.
        // Overwrite the stop cap, never the requested velocity or drop.
        auto lim=profile::prepare<false>(m.peak,0,m.acceleration);
        lim.exitEnergy=exit;
        assert(e<=plan.entry[i] && exit<=lim.ceiling);
        for (uint32_t left=m.steps;left;--left) {
            const bool stop=trace.pulses>=brakeAt;
            if (stop && !e) return trace;
            const auto g=profile::arm<false>(lim,e,root(e),left,stop?0:lim.ceiling,root);
            assert(g.steps==1 && g.ticks>0 && g.energy<=lim.ceiling);
            if (stop) assert(g.energy==(e>lim.drop?e-lim.drop:0));
            assert(g.energy+lim.drop>=e && e+lim.drop>=g.energy);
            if (straight) {
                // Check the unsplit path at EVERY pulse, including the
                // earliest maximal braking trajectory after the request.
                const uint32_t step=trace.pulses+1;
                const uint32_t up=step<=brakeAt ? step : brakeAt;
                const uint32_t nonnegative=(2*up>=step) ? 2*up-step : 0;
                const uint32_t limit=192-step;
                assert(g.energy==304760UL*(limit<nonnegative?limit:nonnegative));
            }
            e=g.energy;
            ++trace.pulses;
            trace.ticks+=g.ticks;
        }
        assert(e<=exit);
        if (trace.pulses<=brakeAt) assert(e==exit);
        // Keep actual e across the boundary, also when the brake reduced it.
    }
    assert(!e);
    return trace;
}

int main() {
    Trace baseline[193]={};
    for (unsigned n : {1U,2U,3U,4U,6U,8U,12U,16U,24U}) {
        Work work;
        Window w;
        Input moves(n,Move{192/n,152380,15238,15238});
        Energy p;
        p.solve(moves);
        for (const auto& m : moves) assert(w.append(m,work));
        p.checkSmall(w);
        for (unsigned stop=0;stop<=192;++stop) {
            const Trace t=run(w,p,stop,true);
            if (n==1) baseline[stop]=t;
            assert(t.pulses==baseline[stop].pulses && t.ticks==baseline[stop].ticks);
        }
    }
    assert(baseline[192].pulses==192 && baseline[192].ticks==1136218);
    std::mt19937 rnd(440014);
    unsigned checks=0;
    for (unsigned k=0;k<256;++k) {
        Work work;
        Window w;
        Input moves;
        uint32_t length=0;
        for (unsigned i=0;i<capacity;++i) {
            Move m{uint32_t(1+rnd()%12),uint32_t(1+rnd()%400000),
                   uint16_t(1+rnd()%31250),uint16_t(rnd()%17?rnd()%31251:0)};
            moves.push_back(m);
            length+=m.steps;
        }
        Energy p;
        p.solve(moves);
        for (const auto& m : moves) assert(w.append(m,work));
        p.checkSmall(w);
        for (unsigned stop=0;stop<=length;++stop) {
            const Trace t=run(w,p,stop);
            assert(t.pulses>=stop && t.pulses<=length);
            ++checks;
        }
    }
    std::printf("PASS squared X: 9 splits x 193 stops match unsplit pulses and ticks; "
                "%u mixed stops; %zu entry bytes\n",checks,sizeof(Energy));
}
