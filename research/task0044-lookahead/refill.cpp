// Host-only sustained X refill. Same step grid, one owner, nominal periods.
// "Limit" caps logical occupancy of the same store for a matched comparison.
#include "cells.h"
#include "replay.h"
#include <cstdio>
#include <cstring>
#ifdef NDEBUG
#error Run the study with assertions
#endif

using namespace study;
enum class Path { Straight, Uneven, Tiny, Limits, VaryFeed };

static uint32_t bits(float v) {
    uint32_t u;
    static_assert(sizeof(u) == sizeof(v), "32-bit float");
    std::memcpy(&u, &v, sizeof(u));
    return u;
}

static Prepared sample(Path path, unsigned i) {
    // Synthetic prepared input. No claim about the distribution of cache
    // hits after binary32 rounding by the actual firmware.
    Prepared m{};
    m.steps = 16;
    if (path == Path::Uneven) m.steps -= i%2;
    if (path == Path::Tiny) m.steps = 4;
    if (path == Path::Limits) m.steps = i%2 ? 8 : 24;
    const unsigned feed = path == Path::VaryFeed ? 100-i%5 : 100;
    m.delta[0] = m.steps;
    m.distance = bits(float(m.steps)/152.38f);
    m.fullSpeed = m.xyzNorm = bits(float(feed));
    m.acceleration = 152380;
    m.peak = feed*15238/100;
    m.junction = m.peak;
    if (path == Path::Limits && !(i%12)) m.junction = i%96 ? 3048 : 0;
    return m;
}

struct Stats {
    Result motion;
    Counts trim, prefix;
    unsigned peakOccupancy = 0, peakAppend = 0, peakBurst = 0, minOccupancy = 48;
    unsigned minClocksPerVisit = UINT32_MAX;
};

static Stats run(const char* label, Path path, unsigned limit, unsigned burst = 1,
                 BrakeAudit* audit = nullptr) {
    const unsigned count = audit ? 96 : 2048;
    PackedRing q;
    Ring<48> prefix, full;
    Counts all;
    Stats s;
    unsigned sent = 0, left = 0, steps = 0;
    while (left < count) {
        const unsigned prior = s.trim.visits;
        if (!(left%burst)) {
            const unsigned locked = left ? std::min<unsigned>(2,q.size()) : 0;
            while (sent < count && q.size() < limit) {
                const auto m = sample(path, sent);
                const unsigned before = s.trim.visits;
                if (!q.append(m,locked,s.trim,true,true)) {
                    assert(q.size() >= 24);
                    break;
                }
                assert(prefix.append(m,locked,s.prefix));
                assert(full.append(m,locked,all,false));
                for (unsigned j = 0; j <= q.size(); ++j) {
                    assert(q.entry(j) == prefix.entry(j));
                    assert(q.entry(j) == full.entry(j));
                }
                s.peakAppend = std::max(s.peakAppend,s.trim.visits-before);
                ++sent;
            }
        }
        assert(q.size() && q.entry(0) == s.motion.e);
        s.peakOccupancy = std::max<unsigned>(s.peakOccupancy,q.size());
        const auto before = s.motion.ticks;
        steps += q.move(0).steps;
        s.motion.play(q,true,audit);
        const unsigned work = s.trim.visits-prior;
        if (left && sent < count) {
            s.minOccupancy = std::min<unsigned>(s.minOccupancy,q.size());
            s.peakBurst = std::max(s.peakBurst,work);
            // Strictly descriptive quotient for a single refill per move.
            // Timer, UART, key lookup and all other costs are still unpaid.
            if (work && burst == 1) s.minClocksPerVisit = std::min<unsigned>(
                s.minClocksPerVisit,(s.motion.ticks-before)/work);
        }
        assert(q.consume(s.trim) && prefix.consume(s.prefix) && full.consume(all));
        ++left;
    }
    assert(sent == count && !q.size() && !q.storage().occupied() && !s.motion.e);
    assert(s.trim.visits <= s.prefix.visits && s.prefix.visits <= all.visits);
    if (audit) {
        audit->stop(q,0,s.motion.e);
        assert(audit->cases == steps+1);
    }
    std::printf("%-7s N%u B%u slots %u..%u visits %u/%u/%u max %u/%u "
                "clk/visit %u top %.2f humps %u ms %.3f\n",label,limit,burst,
                s.minOccupancy,s.peakOccupancy,s.trim.visits,s.prefix.visits,all.visits,
                s.peakAppend,s.peakBurst,s.minClocksPerVisit==UINT32_MAX?0:s.minClocksPerVisit,
                std::sqrt(double(s.motion.top))/152.38,s.motion.humps,s.motion.ticks/16000.);
    return s;
}

int main() {
    BrakeAudit audit;
    const auto shortRun = run("brake",Path::Straight,48,1,&audit);
    assert(audit.cases == 1537 && audit.longest == 46 && !shortRun.motion.humps);
    unsigned lastVisits = 0;
    uint64_t lastTime = UINT64_MAX;
    for (unsigned n : {24u,32u,36u,40u,44u,48u}) {
        const Stats s = run("X16",Path::Straight,n);
        assert(s.minOccupancy == n && s.peakOccupancy == n && !s.motion.humps);
        assert(s.motion.ticks < lastTime && s.trim.visits > lastVisits);
        assert(s.trim.visits < s.prefix.visits);
        lastVisits = s.trim.visits;
        lastTime = s.motion.ticks;
    }
    for (unsigned n : {24u,48u}) {
        run("X16/15",Path::Uneven,n);
        run("X4",Path::Tiny,n);
        const auto mixed = run("feeds",Path::VaryFeed,n);
        assert(mixed.minOccupancy == (n == 24 ? 24 : 30));
        const auto burst = run("X16",Path::Straight,n,8);
        assert(burst.minOccupancy == n-7 && burst.peakBurst > burst.peakAppend);
    }
    const auto low = run("limits",Path::Limits,24);
    const auto high = run("limits",Path::Limits,48);
    assert(low.motion.ticks == high.motion.ticks && low.trim.visits == high.trim.visits);
}
