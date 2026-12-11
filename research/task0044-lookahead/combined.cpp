// Host-only oracle, rolling replay and work counters. No device I/O.
#include "combined.h"
#include "PreparedQueuedProfile.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>
#ifdef NDEBUG
#error Run the study with assertions
#endif

using namespace study;
using Path = std::vector<Move>;
namespace profile = PreparedQueuedProfile;

// Independent all-pairs solution on a line. Each boundary k restricts
// boundary i by its own cap plus all intervening changes in squared rate.
// Clamp a single arc at maxRate^2 to keep even extreme paths within u64.
template<uint8_t N>
static void oracle(const Ring<N>& q, uint8_t locked, uint32_t inherited) {
    const unsigned n = q.size();
    uint64_t x[N+1] = {}, bound[N+1] = {};
    assert(q.entry(locked) == inherited && !q.entry(n));
    bound[locked] = inherited;
    for (unsigned i = locked; i < n; ++i) {
        const Move& m = q.move(i);
        x[i+1] = x[i] + std::min<uint64_t>(2ULL*m.steps*m.acceleration, sq(maxRate));
        if (i > locked) {
            uint64_t v = std::min({m.junction, m.peak, q.move(i-1).peak});
            bound[i] = v*v;
        }
    }
    for (unsigned i = locked; i <= n; ++i) {
        uint64_t best = bound[i];
        for (unsigned k = locked; k <= n; ++k)
            best = std::min(best, bound[k] + (x[i] > x[k] ? x[i]-x[k] : x[k]-x[i]));
        assert(q.entry(i) == best);
    }
}

template<uint8_t N>
struct Compare {
    Ring<N> fast, full;
    Counts saved, plain;
    unsigned worst = 0;
    void append(const Move& m, uint8_t locked) {
        uint32_t old[N+1];
        for (unsigned i = 0; i <= fast.size(); ++i) old[i] = fast.entry(i);
        const unsigned before = saved.visits;
        assert(fast.append(m, locked, saved));
        assert(full.append(m, locked, plain, false));
        worst = std::max(worst, saved.visits-before);
        assert(fast.size() == full.size() && saved.visits <= plain.visits);
        for (unsigned i = 0; i < fast.size(); ++i) {
            assert(fast.entry(i) == full.entry(i));
            assert(fast.entry(i) >= old[i]);
            if (i <= locked) assert(fast.entry(i) == old[i]);
        }
        oracle(fast, locked, old[locked]);
    }
    void pop() {
        const uint32_t out = fast.entry(1);
        assert(fast.consume(saved) && full.consume(plain));
        assert(fast.entry(0) == out && full.entry(0) == out);
    }
};

template<uint8_t N> static void exercise(std::mt19937& rng) {
    Compare<N> q;
    const Move valid{16, 152380, 15238, 15238};
    assert(!q.fast.consume(q.saved) && !q.fast.append(valid, 1, q.saved));
    for (Move bad : Path{{0,1,1,0},{0x80000000u,1,1,1},{1,0,1,0},
                          {1,1024000000,1,1},{1,1,0,1},{1,1,31251,1},{1,1,1,31251}})
        assert(!q.fast.append(bad, 0, q.saved));
    unsigned locked = 0;
    for (unsigned k = 0; k < 10000; ++k) {
        if (q.fast.size() == N) assert(!q.fast.append(valid, 0, q.saved));
        unsigned remove = k%191 == 0 ? q.fast.size() : (rng()%5 == 0 ? rng()%4 : 0);
        if (q.fast.size() == N && !remove) remove = 1;
        while (remove && q.fast.size()) {
            q.pop();
            if (locked) --locked;
            --remove;
        }
        if (rng()%3 == 0) locked = std::max(locked, unsigned(rng()%(q.fast.size()+1)));
        Move m{uint32_t(1+rng()%48),uint32_t(1+rng()%200000),
               uint16_t(1+rng()%maxRate),uint16_t(rng()%(maxRate+1))};
        if (k%17 == 0) m.junction = 0;
        if (k%113 == 0) m = {0x7fffffffu,1023999999,maxRate,maxRate};
        q.append(m, locked);
    }
}

// Cut producer input at every possible pulse boundary. Use only the
// current ring and actual energy. Do not fetch a later, longer plan.
struct BrakeAudit {
    unsigned cases = 0, longest = 0;
    template<uint8_t N>
    void stop(const Ring<N>& q, uint32_t firstLeft, uint32_t e) {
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
    template<uint8_t N>
    void play(const Ring<N>& q, bool smooth, BrakeAudit* audit = nullptr) {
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

struct Pair {
    Result raw, smooth;
    unsigned visits, brakeSpan;
};

template<uint8_t N> static Pair replay(const char* label, const Path& p) {
    Compare<N> q;
    Result raw, smooth;
    BrakeAudit audit;
    unsigned k = 0;
    while (k < p.size() && k < N) q.append(p[k++], 0);
    while (q.fast.size()) {
        assert(raw.e == q.fast.entry(0) && smooth.e == raw.e);
        raw.play(q.fast, false);
        smooth.play(q.fast, true, &audit);
        q.pop();
        if (k < p.size()) q.append(p[k++], std::min<unsigned>(2, q.fast.size()));
    }
    audit.stop(q.fast, 0, smooth.e); // also after the final pulse
    unsigned expected = 1;
    for (const Move& m : p) expected += m.steps;
    assert(audit.cases == expected && audit.longest <= N);
    assert(!raw.e && !smooth.e && smooth.humps <= raw.humps);
    assert(smooth.variation <= raw.variation+1e-6 && smooth.ticks >= raw.ticks);
    std::printf("%-8s N=%2u visits %5u/%5u worst %3u copies %3u peaks %2u/%2u "
                "TV %6.2f/%6.2f top %6.2f ms %7.3f/%7.3f stops %u span %u\n", label, N,
                q.saved.visits, q.plain.visits, q.worst, q.saved.mirrors,
                raw.humps, smooth.humps, raw.variation/152.38, smooth.variation/152.38,
                std::sqrt(double(smooth.top))/152.38, raw.ticks/16000., smooth.ticks/16000.,
                audit.cases, audit.longest);
    return {raw, smooth, q.saved.visits, audit.longest};
}

static void selection() {
    // All endpoints are feasible. Protect a start, an intended cruise,
    // a large peak at low speed and the threshold on either side.
    const Move small{16, 152380, 15238, 15238};
    const uint32_t cap = sq(small.peak);
    assert(peakTarget(small, 0, 1000000) == cap);
    assert(peakTarget(small, 1000000, 0) == cap);
    assert(peakTarget(small, 1000000, 1000000) == cap);
    assert(peakTarget({1600,152380,15238,15238}, cap-100, cap-100) == cap);
    const uint32_t edge = small.steps*small.acceleration*32;
    assert(peakTarget(small, edge, edge) == edge);
    assert(peakTarget(small, edge-1, edge-1) == cap);
    assert(peakTarget(small, edge-5000, edge) == edge);
    assert(peakTarget(small, edge, edge-5000) == edge);
}

int main() {
    selection();
    std::mt19937 rng(44);
    exercise<3>(rng);
    exercise<24>(rng);
    exercise<25>(rng);
    exercise<52>(rng);
    std::puts("PASS 40000 appends vs full passes and all-pairs oracle");
    Path x(96, Move{16,152380,15238,15238});
    const auto base = replay<24>("X16", x);
    assert(base.raw.humps == 54 && !base.smooth.humps);
    assert(base.smooth.ticks*1000 < base.raw.ticks*1003);
    replay<25>("X16", x);
    replay<28>("X16", x);
    const auto deep = replay<32>("X16", x);
    assert(base.brakeSpan == 22 && deep.brakeSpan == 30);
    assert(deep.smooth.ticks < base.smooth.ticks && deep.visits > base.visits);
    replay<36>("X16", x);
    replay<40>("X16", x);
    replay<48>("X16", x);
    const auto far = replay<52>("X16", x);
    assert(far.smooth.top == sq(15238) && !far.raw.humps);
    for (unsigned i = 0; i < x.size(); ++i) x[i].steps = i%2 ? 15 : 16;
    const auto uneven = replay<24>("X16/15", x);
    assert(uneven.raw.humps && !uneven.smooth.humps);
    replay<32>("X16/15", x);
    for (unsigned i = 0; i < x.size(); ++i) {
        x[i].steps = i%2 ? 8 : 24;
        if (i%12 == 0) x[i].junction = 3048;
        if (i == 48) x[i].junction = 0;
    }
    const auto stops = replay<24>("limits", x);
    const auto more = replay<32>("limits", x);
    assert(stops.raw.humps == 4 && stops.raw.ticks == stops.smooth.ticks);
    assert(stops.smooth.ticks == more.smooth.ticks && stops.visits == more.visits);
}
