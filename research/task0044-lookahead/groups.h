#pragma once
#include "cells.h"

// Alternative foreground schedule for the same mathematical envelope.
// Only committed exits are materialized. An advance changes ownership
// synchronously in this model. Never traverse the queue from Timer1.
namespace study {

struct GroupWork {
    unsigned queries = 0, singles = 0, groups = 0, builds = 0, worst = 0;
    unsigned reads() const { return singles + groups; }
};

template<uint8_t Width> class Grouped {
    static_assert(Width >= 2 && 48%Width == 0, "aligned groups must divide the ring");
    Cells slots;
    uint32_t fixed[3] = {}; // inherited entry plus exits of at most two moves
    uint8_t head = 0, n = 0, locked = 0;
    static constexpr uint32_t top = uint32_t(maxRate)*maxRate;
    uint8_t index(uint8_t i) const {
        const uint8_t k = head+i;
        return k < 48 ? k : k-48;
    }
    uint32_t cap(uint8_t i) const {
        const Move m = move(i);
        return sq(lower(m.junction,lower(m.peak,move(i-1).peak)));
    }

    // For entrance k the backward function has the form
    // B_k(x) = min(C_k, G_k + x). Composition has exactly the same
    // form. Top is an absorbing bound for nonnegative energies.
    // Reuse bank 0 for each gain, bank 1 for the cap and gain of an
    // aligned group (first two records). No extra arrays or wide sums.
    void extend(uint8_t k, const Move& m, GroupWork& work) {
        const uint64_t wide = gain(m);
        const uint32_t g = wide < top ? uint32_t(wide) : top;
        slots.rate(0,k) = g;
        const uint8_t offset = k%Width;
        // A group missing its start can only be the oldest partial
        // group. Its remaining entries will be read individually.
        if (offset > n) return;
        const uint32_t c = n ? cap(n) : 0;
        ++work.builds;
        if (!offset) {
            slots.rate(1,k) = c;
            return;
        }
        const uint8_t begin = k-offset;
        const uint32_t sum = offset == 1 ? slots.rate(0,begin) : slots.rate(1,begin+1);
        slots.rate(1,begin) = smaller(slots.rate(1,begin),sum+c);
        slots.rate(1,begin+1) = smaller(top,sum+g);
    }

    // Find the next exit, folding the suffix from left to right. The
    // earliest possible future limit is zero. Once accumulated gain
    // covers the current best exit, nothing farther away can lower it.
    // Never consult a summary containing the frozen prefix.
    uint32_t resolve(uint8_t i, uint32_t in, GroupWork& work) const {
        const unsigned before = work.reads();
        ++work.queries;
        const uint32_t g = slots.rate(0,index(i));
        uint32_t best = smaller(top,in+g), distance = 0;
        uint8_t at = i+1;
        while (at < n && distance < best) {
            const uint8_t k = index(at);
            const uint8_t count = n-at;
            if (!(k%Width) && count >= 2) {
                best = smaller(best,distance+slots.rate(1,k));
                distance += slots.rate(1,k+1);
                at += count < Width ? count : Width;
                ++work.groups;
            } else {
                best = smaller(best,distance+cap(at));
                distance += slots.rate(0,k);
                ++at;
                ++work.singles;
            }
        }
        // At entry to the loop distance < best <= top. Each addition
        // is bounded by 2*top. End of known motion always permits zero.
        const uint32_t exit = smaller(best,distance);
        if (work.reads()-before > work.worst) work.worst = work.reads()-before;
        assert(in <= exit+g);
        return exit;
    }
public:
    uint8_t size() const { return n; }
    uint8_t committed() const { return locked; }
    Move move(uint8_t i) const { return slots.get(index(i)); }
    uint32_t entry(uint8_t i) const { assert(i <= locked); return fixed[i]; }

    bool append(const Prepared& m, GroupWork& work) {
        if (n == 48 || !validMove(m)) return false;
        const uint8_t k = index(n);
        if (!slots.put(k,m)) return false;
        extend(k,m,work);
        ++n;
        return true;
    }
    void seal(uint8_t count, GroupWork& work) {
        assert(count <= n && count <= 2 && count >= locked);
        while (locked < count) {
            fixed[locked+1] = resolve(locked,fixed[locked],work);
            ++locked;
        }
    }
    bool consume() {
        if (!locked) return false;
        slots.drop(head);
        head = index(1);
        --n;
        --locked;
        fixed[0] = fixed[1];
        if (locked) fixed[1] = fixed[2];
        return true;
    }

    // Host-only oracle hook for every unsealed boundary. This operation
    // is excluded from work counters and not needed for nominal execution.
    template<class Ref> void check(const Ref& ref) const {
        assert(n == ref.size());
        for (unsigned j = 0; j <= locked; ++j) assert(fixed[j] == ref.entry(j));
        GroupWork dummy;
        uint32_t in = fixed[locked];
        for (uint8_t i = locked; i < n; ++i) {
            in = resolve(i,in,dummy);
            assert(in == ref.entry(i+1));
        }
    }
};
static_assert(sizeof(Grouped<8>) + 65 + 40 + 5 <= 1565, "group model exceeds queue");
} // namespace study
