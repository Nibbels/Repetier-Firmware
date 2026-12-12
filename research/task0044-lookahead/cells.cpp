// Storage and planner equivalence. Numeric motion experiments live in refill.cpp.
#include "groups.h"
#include <cstdio>
#include <deque>
#include <random>
#ifdef NDEBUG
#error Run the study with assertions
#endif
using namespace study;

static bool identical(const Prepared& a, const Prepared& b) {
    for (unsigned i = 0; i < 4; ++i) if (a.delta[i] != b.delta[i]) return false;
    return a.steps == b.steps && a.junction == b.junction &&
           a.acceleration == b.acceleration && a.peak == b.peak &&
           a.fullSpeed == b.fullSpeed && a.xyzNorm == b.xyzNorm && a.absE == b.absE &&
           a.distance == b.distance && a.advance == b.advance && a.primary == b.primary &&
           a.direction == b.direction && a.flags == b.flags && a.join == b.join &&
           a.task == b.task;
}

// Deliberately opaque binary patterns, including the sign bit. The storage
// test makes no claims about the physical meaning of randomized fields.
static Prepared record(uint32_t steps, uint32_t key) {
    Prepared m{};
    m.steps = m.delta[0] = steps;
    m.acceleration = 152380;
    m.junction = m.peak = 15238;
    m.fullSpeed = 0x42c80000;
    m.xyzNorm = 0x42c80000;
    m.absE = key;
    m.distance = 0x3e000000;
    return m;
}

struct Verify {
    PackedRing q;
    Grouped<8,2> grouped;
    GroupWork counts;
    Ring<48> plain;
    std::deque<Prepared> original;
    Counts optimized, all;
    void check() const {
        grouped.check(plain);
        assert(q.size() == original.size() && q.size() == plain.size());
        for (unsigned i = 0; i < q.size(); ++i) {
            assert(identical(q.storage().unpack(q.position(i)),original[i]));
            assert(identical(grouped.unpack(i),original[i]));
            assert(q.entry(i) == plain.entry(i));
        }
        assert(!q.entry(q.size()) && !plain.entry(plain.size()));
    }
    bool append(const Prepared& m, uint8_t locked = 0) {
        const Counts before = optimized;
        const unsigned used = q.storage().occupied();
        grouped.seal(locked,counts);
        const bool ok = q.append(m,locked,optimized,true,true);
        assert(ok == grouped.append(m,counts));
        if (ok) {
            assert(plain.append(m,locked,all,false));
            original.push_back(m);
            const unsigned width = q.storage().occupied() - used;
            assert(width == 1 || width == 2);
        } else {
            assert(before.visits == optimized.visits && before.mirrors == optimized.mirrors);
            assert(used == q.storage().occupied());
        }
        check();
        return ok;
    }
    void pop() {
        if (!grouped.committed()) grouped.seal(1,counts);
        assert(grouped.consume());
        assert(q.consume(optimized) && plain.consume(all));
        original.pop_front();
        check();
    }
};

static void seams() {
    Verify v;
    auto bad = record(1,0);
    bad.primary = 4;
    assert(!v.append(bad));
    bad.primary = 1;
    assert(!v.append(bad));
    bad.primary = 0;
    bad.delta[3] = 2;
    assert(!v.append(bad));
    for (unsigned i = 0; i < 47; ++i) assert(v.append(record(65535,i%2)));
    // Two live keys. Even a one-bit difference in an opaque field must
    // use two cells. Refusing it must leave the last single cell usable.
    assert(!v.append(record(8,2)));
    assert(!v.append(record(65536,0)));
    v.pop();
    assert(v.append(record(65536,0),2)); // extra cell wraps from 47 to 0
    assert(!v.append(record(1,0),2));
    while (v.q.size()) v.pop();
    assert(v.q.storage().occupied() == 0);
    for (unsigned i = 0; i < 48; ++i) assert(v.append(record(16, 2+i%2)));
    assert(!v.append(record(8,3)));
    while (v.q.size()) v.pop();
    for (unsigned i = 0; i < 24; ++i) assert(v.append(record(0x7fffffffu,i)));
    assert(!v.append(record(1,0)));
    while (v.q.size()) v.pop();
    assert(v.q.storage().occupied() == 0);
}

template<uint8_t Width, uint8_t Keys> static void shortMoves() {
    const Scale scale{{1.f/160,1.f/160,1.f/1280,1.f/280}};
    CellStore<1,2> cells;
    for (unsigned i = 0; i < 2; ++i) assert(cells.put(i,record(8,i)));
    auto m = record(255,0);
    m.delta[1] = 192;
    m.delta[2] = 128;
    m.delta[3] = 64;
    m.advance = 32768;
    scale.derive(m,m.fullSpeed,m.xyzNorm,m.absE);
    assert(cells.put(2,m,&scale) && cells.compact(2));
    assert(identical(cells.unpack(2,&scale),m));
    auto different = m;
    different.xyzNorm ^= 1;
    assert(cells.put(3,different,&scale) && !cells.single(3));
    assert(identical(cells.unpack(3,&scale),different));
    different = m;
    different.delta[0] = different.steps = 256;
    scale.derive(different,different.fullSpeed,different.xyzNorm,different.absE);
    assert(cells.put(4,different,&scale) && !cells.single(4));
    assert(identical(cells.unpack(4,&scale),different));
    auto next = scale;
    next.mmPerStep[3] *= 2;
    assert(cells.put(5,m,&next) && !cells.single(5));
    assert(identical(cells.unpack(5,&next),m));
    for (unsigned i = 0; i < 6; ++i) cells.drop(i);
    assert(!cells.occupied());

    // Distinct profiles on a common X lattice. Exercise the inline
    // path across many group boundaries and partial wrapped groups.
    Grouped<Width,Keys> q(scale);
    Ring<48> plain;
    GroupWork work;
    Counts all;
    std::deque<Prepared> original;
    for (unsigned j = 0; j < 4096; ++j) {
        if (q.size() == 48) {
            q.seal(2,work);
            assert(q.consume() && plain.consume(all));
            original.pop_front();
            q.seal(2,work);
        }
        auto x = record(8+j%13,0);
        x.peak -= j%127;
        x.distance = Scale::bits(x.steps*scale.mmPerStep[0]);
        x.junction = j%103 ? x.peak : 0;
        scale.derive(x,x.fullSpeed,x.xyzNorm,x.absE);
        assert(q.append(x,work) && plain.append(x,q.committed(),all,false));
        original.push_back(x);
        q.check(plain);
        for (unsigned i = 0; i < q.size(); ++i)
            assert(identical(q.unpack(i),original[i]));
    }
    assert(q.size() == 48 && work.recomputed && work.worst <= (Width==8 ? 12 : 15));
    std::printf("PASS 4096 inline X inputs, width %u keys %u max %u reads, %zu B before latch\n",
                unsigned(Width),unsigned(Keys),work.worst,sizeof(q)+110);
}

int main() {
    for (uint32_t n : {1u,2u,8u,16u,127u,254u,255u,256u,65535u,0x7fffffffu})
        for (uint32_t a : {1u,152380u,8421503u,8421504u,8421505u,1023999999u}) {
            const Move m{n,a,31250,31250};
            const uint64_t exact = 2ULL*n*a;
            assert(limitedGain(m) == (exact > 976562500 ? 976562500 : exact));
        }
    seams();
    shortMoves<8,6>();
    shortMoves<8,5>();
    shortMoves<4,5>();
    shortMoves<4,3>();
    Verify v;
    std::mt19937 rng(481565);
    unsigned rejected = 0, locked = 0;
    for (unsigned k = 0; k < 50000; ++k) {
        const uint32_t steps = k%7 ? 1+rng()%1000 : 65536+rng()%2000000;
        Prepared m = record(steps, rng()%4);
        m.primary = rng()%4;
        for (uint8_t a = 0; a < 4; ++a)
            m.delta[a] = a == m.primary ? steps : rng()%steps;
        m.distance = rng();
        m.direction = rng();
        m.flags = rng();
        m.join = rng();
        m.task = rng();
        m.junction = k%29 ? rng()%(maxRate+1) : 0;
        if (k%3 == 0) {
            m.fullSpeed = rng();
            m.xyzNorm = rng();
            m.advance = rng();
            m.acceleration = 1+rng()%1023999999;
            m.peak = 1+rng()%maxRate;
        }
        if (k%11 == 0) locked = v.q.size() < 2 ? v.q.size() : 2;
        while (!v.append(m,locked)) {
            assert(v.q.size() >= 24);
            ++rejected;
            v.pop();
            if (locked) --locked;
        }
        unsigned drain = k%593 ? (rng()%5 ? 0 : rng()%4) : v.q.size();
        while (v.q.size() && drain) {
            v.pop();
            if (locked) --locked;
            --drain;
        }
    }
    while (v.q.size()) v.pop();
    assert(rejected && !v.q.storage().occupied());
    std::printf("PASS cells: 50000 appends, %u full retries, %zu B ring, %u B projected\n",
                rejected,sizeof(PackedRing),projectedBytes);
    std::printf("PASS group entries, %zu B grouped, %zu B projected, max %u reads\n",
                sizeof(Grouped<8,2>),sizeof(Grouped<8,2>)+110,v.counts.worst);
}
