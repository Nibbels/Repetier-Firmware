#pragma once
// Research only. A single foreground owner, no ISR or shared publication.
// All X moves have the SAME rate lattice. A junction limit of 0 is a barrier.
#include <stdint.h>

namespace study {
constexpr uint8_t capacity = 24;
constexpr uint16_t maxRate = 31250;

inline uint32_t sq(uint16_t v) {
#ifdef TASK44_HAL_SQUARE
    // Standalone AVR comparison only. Keep constant squares folded.
    if (!__builtin_constant_p(v)) return ProbeHAL::U16SquaredToU32(v);
#endif
    return uint32_t(v)*v;
}
inline uint16_t lower(uint16_t x, uint16_t y) { return x < y ? x : y; }

// The inputs are below 2^30. At most 15 binary digits, no float or division.
inline uint16_t root(uint32_t x) {
    uint32_t r = 0;
    for (uint32_t bit = uint32_t(1)<<28; bit; bit >>= 2) {
        const uint32_t probe = r + bit;
        r >>= 1;
        if (x >= probe) { x -= probe; r += bit; }
    }
    return uint16_t(r);
}

struct Move {
    uint32_t steps, acceleration;
    uint16_t peak, junction;  // cap at this move's entrance
};

struct Work {
    uint16_t visits = 0, roots = 0; // per append, not cycles or total CPU work
};

// Exact memo for runs of equal gain counted backwards from the zero tail.
// Only use it while no intervening cap has clipped that recurrence.
// At most 23 internal junctions plus the 32-bit key and 8-bit length.
class Ladder {
    uint16_t values[capacity-1];
    uint32_t key = 0;
    uint8_t used = 0;
public:
    uint16_t fromZero(uint8_t depth, uint32_t gain, uint32_t energy, Work& w) {
        if (!depth && gain!=key) { key=gain; used=0; }
        if (depth==used) {
            ++w.roots;
            values[used++]=root(energy);
        }
        return values[depth];
    }
};

class Window {
    struct Slot {
        Move move;
        uint32_t gain; // 2*a*steps, saturated once on insertion
        uint16_t entry;
    } slots[capacity];
    // Rates [0, stable] cannot improve on an append. Last exit is implicit zero.
    uint8_t head = 0, n = 0, stable = 0;

    uint8_t index(uint8_t i) const {
        const uint8_t k = head+i;
        return k < capacity ? k : k-capacity;
    }
    Slot& slot(uint8_t i) { return slots[index(i)]; }
    uint16_t cap(uint8_t i) const {
        const Move& m = move(i);
        return lower(m.junction, lower(m.peak, move(i-1).peak));
    }
    static uint16_t clamp(uint16_t top, uint32_t energy, Work& w) {
        ++w.visits;
        if (sq(top) <= energy) return top;
        ++w.roots;
        return root(energy);
    }
public:
    uint8_t size() const { return n; }
    const Move& move(uint8_t i) const { return slots[index(i)].move; }
    uint16_t rate(uint8_t i) const { return i == n ? 0 : slots[index(i)].entry; }

    // Only append to a feasible plan. The old zero ending always remains
    // feasible. Caller supplies a fresh counter. This is NOT a live queue.
    bool append(const Move& m, Work& w, bool skipStable = true, Ladder* cache = nullptr) {
        if (n == capacity || !m.steps || m.steps > 0x7fffffffUL ||
            !m.acceleration || m.acceleration >= 1024000000UL ||
            !m.peak || m.peak > maxRate || m.junction > maxRate) return false;
        const uint64_t wide = uint64_t(m.steps)*m.acceleration*2;
        const uint32_t ceiling = sq(m.peak);
        slot(n) = {m, wide < ceiling ? uint32_t(wide) : ceiling, 0};
        ++n;
        const uint8_t start = skipStable ? stable : 0;
        for (uint8_t i = n-1; i > start; --i) {
            Slot& s = slot(i);
            const uint32_t energy = sq(rate(i+1))+s.gain;
            const uint16_t limit = cap(i);
            if (cache && s.gain==slot(n-1).gain && energy<sq(limit)) {
                ++w.visits;
                s.entry=cache->fromZero(n-1-i,s.gain,energy,w);
            } else {
                cache=nullptr; // only the contiguous, unclipped tail qualifies
                s.entry=clamp(limit,energy,w);
            }
        }
        // Exclude the inherited entrance. Its continuation is feasible by
        // construction. A changed entrance or limit needs a separate solve.
        for (uint8_t i = start+1; i < n; ++i) {
            Slot& s = slot(i);
            const uint32_t reachable = sq(rate(i-1))+slot(i-1).gain;
            s.entry = clamp(s.entry, reachable, w);
            // Hard cap, or maximal integer rate from an already fixed left
            // neighbour. No equality based on an approximate square root.
            if (skipStable && (s.entry == cap(i) ||
                (stable == i-1 && sq(uint16_t(s.entry+1)) > reachable)))
                stable = i;
        }
        return true;
    }

    // Only for nominal execution through the exact planned handover.
    bool consume() {
        if (!n) return false;
        head = index(1);
        --n;
        if (stable) --stable;
        return true;
    }
};
}
