#pragma once
#include "window.h"

// Research only. Same primary scale and direction. One sequential owner.
// The tail can grow. Limits on moves already in the ring never change.
// An abort, override or altered entry requires discarding this model.
namespace study {

inline uint32_t smaller(uint32_t x, uint32_t y) { return x < y ? x : y; }

inline bool validMove(const Move& m) {
    return m.steps && m.steps <= 0x7fffffffUL && m.acceleration &&
           m.acceleration < 1024000000UL && m.peak && m.peak <= maxRate &&
           m.junction <= maxRate;
}

inline uint64_t gain(const Move& m) {
    return uint64_t(m.steps) * m.acceleration * 2;
}

// 2 * 255 * 8421504 = 4294967040. Larger factors use the wide reference.
inline uint32_t cappedGain(const Move& m, uint32_t top) {
    if (m.steps <= 255 && m.acceleration <= UINT32_MAX/(2UL*255))
        return smaller(top,(m.acceleration << 1)*uint8_t(m.steps));
    const uint64_t wide = gain(m);
    return wide < top ? uint32_t(wide) : top;
}

inline uint32_t reachable(const Move& m, uint32_t from) {
    // At most twice 31250^2 even before the next junction clamp.
    const uint32_t ceiling = sq(m.peak);
    const uint64_t g = gain(m);
    return from + (g < ceiling ? uint32_t(g) : ceiling);
}

// Test only small humps on continuing moves. Use the continuous upper
// bound, so step quantization can only make us miss an eligible hump.
// Select once at activation. Keep both boundary values and brake priority.
inline uint32_t peakTarget(const Move& m, uint32_t in, uint32_t out) {
    const uint32_t ceiling = sq(m.peak);
    if (!in || !out || m.steps < 2) return ceiling;
    const uint32_t low = smaller(in, out), high = in + out - low;
    // floor((G - difference)/2) <= threshold iff
    // G <= difference + 2*threshold + 1. The RHS is always less
    // than 2^30 for high <= 31250^2. Saturating there is exact.
    const uint32_t bound = (high - low) + 2*(high >> 5) + 1;
    return cappedGain(m,1UL<<30) <= bound ? high : ceiling;
}

struct Counts {
    unsigned visits = 0, mirrors = 0;
};

// Both stores use the same planner, including the frozen boundary and
// publication order. The plain store remains the host reference.
template<uint8_t N> class Plain {
    Move moves[N];
    uint32_t rates[2][N];
public:
    bool put(uint8_t k, const Move& m) { moves[k] = m; return true; }
    void drop(uint8_t) {}
    Move get(uint8_t k) const { return moves[k]; }
    uint32_t& rate(uint8_t b, uint8_t k) { return rates[b][k]; }
    uint32_t rate(uint8_t b, uint8_t k) const { return rates[b][k]; }
};

template<uint8_t N, class Storage = Plain<N>> class Ring {
    static_assert(N >= 2 && N <= 127, "index range");
    Storage slots; // Exit of the last move is implicit zero.
    uint8_t head = 0, n = 0, stable = 0, active = 0;

    uint8_t index(uint8_t i) const {
        const uint8_t k = head + i;
        return k < N ? k : k - N;
    }
    uint32_t cap(uint8_t i) const {
        return sq(lower(move(i).junction, lower(move(i).peak, move(i-1).peak)));
    }

public:
    uint8_t size() const { return n; }
    Move move(uint8_t i) const { return slots.get(index(i)); }
    uint32_t entry(uint8_t i) const { return i == n ? 0 : slots.rate(active, index(i)); }
    const Storage& storage() const { return slots; }
    uint8_t position(uint8_t i) const { return index(i); }

    // 'locked' moves cannot change, including their final exit. This is a
    // permanent commitment, even if a later append requests fewer locks.
    template<class Input> bool append(const Input& m, uint8_t locked, Counts& work, bool reuse = true,
                                      bool trimForward = false) {
        if (n == N || locked > n || !validMove(m)) return false;

        const uint8_t cut = stable > locked ? stable : locked;
        if (!slots.put(index(n), m)) return false;
        const uint8_t next = active ^ 1;
        // The newly introduced entry inherits the previous terminal zero
        // if all old moves were locked (including an empty queue).
        slots.rate(active, index(n)) = 0;
        if (!n) slots.rate(next, head) = 0;
        for (uint8_t i = stable + 1; i <= cut; ++i) {
            slots.rate(next, index(i)) = slots.rate(active, index(i));
            ++work.mirrors;
        }
        uint32_t e = 0;
        uint8_t lastCap = cut;
        for (uint8_t i = n; i > cut; --i) {
            const uint32_t local = cap(i), brake = reachable(move(i), e);
            if (trimForward && lastCap == cut && local <= brake) lastCap = i;
            e = smaller(local, brake);
            slots.rate(next, index(i)) = e;
            ++work.visits;
        }
        uint8_t fixed = cut;
        for (uint8_t i = cut + 1; i <= n; ++i) {
            const uint32_t limit = reachable(move(i-1), slots.rate(next, index(i-1)));
            uint32_t& v = slots.rate(next, index(i));
            const bool intact = v <= limit;
            v = smaller(v, limit);
            ++work.visits;
            // An absolute cap fixes this entry even if the entry before
            // it was still open. Earlier optimal entries can then be kept.
            if (reuse && (v == cap(i) || (fixed == i-1 && v == limit)))
                fixed = i;
            // Beyond the last binding cap the reverse pass is a descending
            // braking ramp. Once a point on it survives the forward clamp,
            // all later points are reachable. A local cap itself may be a
            // valley, so always check the first point AFTER the cap.
            if (trimForward && i > lastCap && intact) break;
        }
        // Mirror only newly fixed entries. No full-size copy on each flip.
        // This is sequential, with no interrupts or stale readers.
        for (uint8_t i = cut + 1; i <= fixed; ++i) {
            slots.rate(active, index(i)) = slots.rate(next, index(i));
            ++work.mirrors;
        }
        stable = fixed;
        ++n;
        active ^= 1;
        return true;
    }

    bool consume(Counts& work) {
        if (!n) return false;
        slots.drop(head);
        head = index(1);
        --n;
        if (stable) --stable;
        else if (n) {
            slots.rate(active ^ 1, head) = slots.rate(active, head);
            ++work.mirrors;
        }
        return true;
    }
};
} // namespace study
