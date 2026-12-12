// Host-only sustained X refill. Same step grid, one owner, nominal periods.
// "Limit" caps logical occupancy of the same store for a matched comparison.
#include "groups.h"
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

// A brake consumes the actual remaining energy. After the two committed
// exits, no further plan update may be assumed. Only immutable local caps
// and the zero tail are available. This view cannot query a group.
template<uint8_t Width, uint8_t Keys> struct BrakeView {
    const Grouped<Width,Keys>& q;
    uint8_t size() const { return q.size(); }
    Move move(uint8_t i) const { return q.move(i); }
    uint32_t entry(uint8_t i) const {
        if (i <= q.committed()) return q.entry(i);
        if (i == size()) return 0;
        const auto m = move(i);
        return sq(lower(m.junction,lower(m.peak,move(i-1).peak)));
    }
};

struct Stats {
    Result motion;
    GroupWork groups;
    Counts trim, prefix;
    unsigned peakOccupancy = 0, peakAppend = 0, peakBurst = 0, minOccupancy = 48;
    unsigned minClocksPerVisit = UINT32_MAX;
};

template<uint8_t Width = 8, uint8_t Keys = 6>
static Stats run(const char* label, Path path, unsigned limit, unsigned burst = 1,
                 BrakeAudit* audit = nullptr) {
    const unsigned count = audit ? 96 : 2048;
    Ring<48,CellStore<2,Keys>> q; // materialized reference, same storage decisions
    Grouped<Width,Keys> grouped;
    Result parallel;
    BrakeAudit halted;
    const BrakeView<Width,Keys> view{grouped};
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
                const bool ok = q.append(m,locked,s.trim,true,true);
                assert(ok == grouped.append(m,s.groups));
                if (!ok) {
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
        grouped.seal(std::min<unsigned>(2,grouped.size()),s.groups);
        assert(grouped.entry(0) == parallel.e && grouped.entry(1) == q.entry(1));
        if (grouped.size() >= 2) assert(grouped.entry(2) == q.entry(2));
        const auto before = s.motion.ticks;
        steps += q.move(0).steps;
        s.motion.play(q,true,audit);
        parallel.play(view,true,audit ? &halted : nullptr);
        assert(s.motion.e == parallel.e && s.motion.ticks == parallel.ticks);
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
        assert(grouped.consume());
        grouped.seal(std::min<unsigned>(2,grouped.size()),s.groups);
        ++left;
    }
    assert(sent == count && !q.size() && !q.storage().occupied() && !s.motion.e);
    assert(s.trim.visits <= s.prefix.visits && s.prefix.visits <= all.visits);
    if (audit) {
        audit->stop(q,0,s.motion.e);
        halted.stop(view,0,parallel.e);
        assert(audit->cases == steps+1 && halted.cases == audit->cases);
        assert(halted.longest == audit->longest);
        std::printf("PASS no-refill brake %u positions max %u moves\n",halted.cases,halted.longest);
    }
    std::printf("%-7s N%u B%u slots %u..%u visits %u/%u/%u max %u/%u "
                "clk/visit %u top %.2f humps %u ms %.3f\n",label,limit,burst,
                s.minOccupancy,s.peakOccupancy,s.trim.visits,s.prefix.visits,all.visits,
                s.peakAppend,s.peakBurst,s.minClocksPerVisit==UINT32_MAX?0:s.minClocksPerVisit,
                std::sqrt(double(s.motion.top))/152.38,s.motion.humps,s.motion.ticks/16000.);
    assert(s.groups.queries == count);
    // At most Width-1 initial singles, then aligned groups and at
    // most one final single. At most 47 future moves per query.
    if (Width == 8) assert(s.groups.worst <= 12);
    std::printf("  G%u K%u groups %u singles %u total %u worst %u builds %u "
                "recomputed %u projected %zu B\n",
                unsigned(Width),unsigned(Keys),s.groups.groups,s.groups.singles,s.groups.reads(),
                s.groups.worst,s.groups.builds,s.groups.recomputed,sizeof(grouped)+110);
    return s;
}

int main() {
    BrakeAudit audit;
    const auto shortRun = run("brake",Path::Straight,48,1,&audit);
    assert(audit.cases == 1537 && audit.longest == 46 && !shortRun.motion.humps);
    for (Path test : {Path::Uneven, Path::Tiny, Path::Limits, Path::VaryFeed}) {
        BrakeAudit other;
        run("brake",test,48,1,&other);
    }
    unsigned lastVisits = 0;
    uint64_t lastTime = UINT64_MAX;
    for (unsigned n : {24u,32u,36u,40u,44u,48u}) {
        const Stats s = run("X16",Path::Straight,n);
        assert(s.minOccupancy == n && s.peakOccupancy == n && !s.motion.humps);
        assert(s.motion.ticks < lastTime && s.trim.visits > lastVisits);
        assert(s.trim.visits < s.prefix.visits);
        assert(s.groups.reads()+s.groups.builds < s.trim.visits);
        if (n == 48) assert(s.groups.worst == 12 && s.peakAppend == 46);
        lastVisits = s.trim.visits;
        lastTime = s.motion.ticks;
    }
    run<4>("width",Path::Straight,48);
    run<6>("width",Path::Straight,48);
    run<12>("width",Path::Straight,48);
    for (unsigned n : {24u,48u}) {
        run("X16/15",Path::Uneven,n);
        run("X4",Path::Tiny,n);
        const auto mixed = run("feeds",Path::VaryFeed,n);
        assert(mixed.minOccupancy == n);
        if (n == 48) {
            const auto prior = run<8,2>("feeds",Path::VaryFeed,n);
            assert(prior.minOccupancy == 30 && prior.groups.recomputed);
            assert(!mixed.groups.recomputed && mixed.motion.ticks < prior.motion.ticks);
        }
        const auto burst = run("X16",Path::Straight,n,8);
        assert(burst.minOccupancy == n-7 && burst.peakBurst > burst.peakAppend);
    }
    const auto low = run("limits",Path::Limits,24);
    const auto high = run("limits",Path::Limits,48);
    assert(low.motion.ticks == high.motion.ticks && low.trim.visits == high.trim.visits);
}
