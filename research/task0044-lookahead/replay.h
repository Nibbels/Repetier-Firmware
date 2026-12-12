#pragma once
#include "combined.h"
#include "PreparedQueuedProfile.h"
#include <algorithm>
#include <cassert>
#include <cmath>

namespace study {
namespace profile = PreparedQueuedProfile;

// Cut producer input at every possible pulse boundary. Use only the
// current ring and actual energy. Do not fetch a later, longer plan.
struct BrakeAudit {
    unsigned cases = 0, longest = 0;
    template<class Queue>
    void stop(const Queue& q, uint32_t firstLeft, uint32_t e) {
        ++cases;
        unsigned touched = 0;
        for (unsigned i = 0; i < q.size() && e; ++i) {
            const Move& m = q.move(i);
            if (i) assert(e <= q.entry(i));
            ++touched;
            auto lim = profile::prepare<false>(m.peak, 0, m.acceleration);
            lim.exitEnergy = q.entry(i+1);
            for (uint32_t left = i ? m.steps : firstLeft; left && e; --left) {
                const auto g = profile::arm<false>(lim, e, root(e), left, 0, root);
                assert(g.steps == 1 && g.ticks);
                assert(g.energy == (e > lim.drop ? e-lim.drop : 0));
                e = g.energy;
            }
            assert(e <= lim.exitEnergy);
        }
        assert(!e);
        longest = std::max(longest, touched);
    }
};

struct Result {
    uint64_t ticks = 0;
    uint32_t e = 0, top = 0;
    unsigned humps = 0;
    double variation = 0;
    template<class Queue>
    void play(const Queue& q, bool smooth, BrakeAudit* audit = nullptr) {
        const Move& m = q.move(0);
        const uint32_t out = q.entry(1);
        const uint32_t in = e;
        auto lim = profile::prepare<false>(m.peak, 0, m.acceleration);
        lim.exitEnergy = out;
        const uint32_t target = smooth ? peakTarget(m, in, out) : lim.ceiling;
        assert(target >= std::max(in, out) && target <= lim.ceiling);
        uint32_t local = in;
        for (uint32_t left = m.steps; left; --left) {
            if (audit) audit->stop(q, left, e);
            const auto g = profile::arm<false>(lim, e, root(e), left, target, root);
            assert(g.steps == 1 && g.ticks && g.energy <= target);
            assert(g.energy <= e+lim.drop && e <= g.energy+lim.drop);
            variation += std::abs(std::sqrt(double(g.energy))-std::sqrt(double(e)));
            ticks += g.ticks;
            e = g.energy;
            local = std::max(local, e);
        }
        assert(e == out);
        if (local > std::max(in, out)) ++humps;
        top = std::max(top, local);
    }
};

} // namespace study
