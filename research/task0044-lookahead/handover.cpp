// Host-only publication schedule. A single foreground writer owns the
// physical records throughout a draft. The consumer sees only this latch.
// No volatile/atomic hardware, clock, ISR or code-generation claim.
#include "groups.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>
#ifdef NDEBUG
#error Run the study with assertions
#endif

namespace {
struct ExitLatch {
    enum Phase : uint8_t { Empty, Draft, Ready };
    uint8_t bytes[4] = {0xaa,0x55,0xaa,0x55};
    Phase phase = Empty;

    // Begin must include the eligibility check and the input snapshot.
    void begin() { assert(phase == Empty); phase = Draft; }
    void write(uint8_t i, uint32_t v) {
        assert(phase != Ready && i < 4);
        bytes[i] = uint8_t(v >> (8*i));
    }
    void invalidate() { phase = Empty; }
    // A single indivisible decision. Splitting the test and store allows
    // invalidation between them. The real target must prove this window.
    bool publish() {
        if (phase != Draft) return false;
        phase = Ready;
        return true;
    }
    // A missed deadline also invalidates an unfinished draft. Caller
    // selects the brake path on false. A legitimate zero is a valid exit.
    bool take(uint32_t& v) {
        const bool ok = phase == Ready;
        if (ok) {
            v = 0;
            for (unsigned i = 0; i < 4; ++i) v |= uint32_t(bytes[i]) << (8*i);
        }
        invalidate();
        return ok;
    }
};

static void fill(ExitLatch& l, uint32_t value) {
    l.begin();
    for (uint8_t j = 0; j < 4; ++j) l.write(j,value);
    assert(l.publish());
}

static void probe(uint32_t candidate, uint32_t next) {
    // All byte boundaries before publication and the boundary after it.
    // Either an invalidating event or a consumer deadline may intervene.
    for (int cut = 0; cut <= 5; ++cut) {
        for (bool deadline : {false,true}) {
            ExitLatch l;
            l.begin();
            uint32_t out = UINT32_MAX;
            for (int i = 0; i <= 5; ++i) {
                if (i == cut) {
                    if (deadline) {
                        assert(l.take(out) == (cut == 5));
                        assert(out == (cut == 5 ? candidate : UINT32_MAX));
                    } else l.invalidate();
                }
                if (i < 4) l.write(i,candidate);
                if (i == 4) assert(l.publish() == (cut == 5));
            }
            assert(!l.take(out));
            // Foreground retries only after it has left the old draft.
            fill(l,next);
            assert(l.take(out) && out == next && !l.take(out));
        }
    }
}
} // namespace

int main() {
    using namespace study;
    Grouped<8> q;
    GroupWork work;
    unsigned scenarios = 0, hazards = 0;
    for (unsigned i = 0; i < 2048; ++i) {
        Prepared m{};
        m.delta[0] = m.steps = i%2 ? 15 : 16;
        m.acceleration = 152380;
        m.peak = 15238;
        m.junction = i%97 ? m.peak : 0;
        assert(q.append(m,work));
        if (q.size() != 48) continue;
        q.seal(2,work);
        const uint32_t old = q.entry(2);
        assert(q.consume());
        q.seal(2,work);
        const uint32_t next = q.entry(2);
        probe(old,next);
        scenarios += 12;
        // A stale successor can now command a nonzero exit at a barrier.
        // Reproduce the broken split check using the actual planned values.
        if (old && !next) {
            ExitLatch broken;
            broken.begin();
            for (uint8_t b = 0; b < 4; ++b) broken.write(b,old);
            const bool wasValid = broken.phase == ExitLatch::Draft;
            broken.invalidate();
            if (wasValid) broken.phase = ExitLatch::Ready;
            uint32_t stale;
            assert(broken.take(stale) && stale == old && stale > next);
            ++hazards;
        }
    }
    assert(hazards && scenarios == 24012);
    static_assert(sizeof(ExitLatch) == 5, "one validity byte and four data bytes");
    static_assert(sizeof(Grouped<8>)+110+sizeof(ExitLatch) <= 1565, "including latch");
    std::printf("PASS %u handover schedules, %u split-check hazards, %zu B latch\n",
                scenarios,hazards,sizeof(ExitLatch));
}
