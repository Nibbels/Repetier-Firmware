#pragma once
#include "combined.h"
#ifdef TASK44_POWER_STEPS
#include "arithmetic.h"
#endif
#include <assert.h>
#include <string.h>
#include <math.h>

// Host experiment, one owner. Integer bit patterns for binary32 fields.
// The materialized plan stores two entries. Grouped planning needs one word.
// No assumptions about equality of distinct binary32 values.
namespace study {

struct Prepared : Move {
    uint32_t delta[4], distance, fullSpeed, xyzNorm, absE;
    uint16_t advance;
    uint8_t primary, direction, flags, join, task;
};

// Keep one scale snapshot for the lifetime of the ring. A change does
// not reinterpret old moves. Any new mismatch requires a full record.
struct Scale {
    float mmPerStep[4];

    static uint32_t bits(float v) {
        uint32_t u;
        static_assert(sizeof(u) == sizeof(v), "binary32");
        memcpy(&u,&v,sizeof(u));
        return u;
    }
    void derive(const Prepared& m, uint32_t& speedBits, uint32_t& xyzBits, uint32_t& eBits) const {
        float distance;
        memcpy(&distance,&m.distance,sizeof(distance));
#ifdef TASK44_POWER_STEPS
        const float inverseTime = math44::perSteps(float(m.peak),m.steps);
#else
        const float inverseTime = float(m.peak)/m.steps;
#endif
        float sum = 0;
        for (unsigned a = 0; a < 3; ++a) {
            if (!m.delta[a]) continue; // queued geometry sets inactive axes to zero
            const float speed = (float(m.delta[a])*mmPerStep[a])*inverseTime;
            sum += speed*speed;
        }
        speedBits = bits(distance*inverseTime);
        xyzBits = bits(sqrtf(sum));
        eBits = m.delta[3] ? bits((float(m.delta[3])*mmPerStep[3])*inverseTime) : 0;
    }
    bool exact(const Prepared& source) const {
        uint32_t speed, xyz, e;
        derive(source,speed,xyz,e);
        return speed == source.fullSpeed && xyz == source.xyzNorm && e == source.absE;
    }
};

template<uint8_t Words, uint8_t Keys> class CellStore {
    static_assert(Words == 1 || Words == 2, "one gain or two entrances");
    static_assert(Keys > 0 && Keys <= 48, "profile count");
    enum : uint8_t { capacity = 48, keys = Keys, tiny = 254, extended = 255 };
    struct Profile {
        uint32_t fullSpeed, xyzNorm, absE, acceleration;
        uint16_t peak, advance;
        bool operator==(const Profile& b) const {
            return fullSpeed == b.fullSpeed && xyzNorm == b.xyzNorm &&
                   absE == b.absE && acceleration == b.acceleration &&
                   peak == b.peak && advance == b.advance;
        }
    };
    struct First {
        uint32_t word[Words], distance;
        uint16_t lo[4], junction;
        uint8_t primary, direction, flags, join, task, tag;
    };
    struct Extra {
        uint16_t hi[2*Words];
        Profile profile;
    };
    union Cell { First first; Extra extra; };
    static_assert(sizeof(Profile) == 20 && sizeof(First) == 20+4*Words &&
                  sizeof(Extra) == sizeof(First) && sizeof(Cell) == sizeof(First), "cell layout");
    Cell cells[capacity];
    Profile profiles[keys];
    // Map logical ring positions directly to heads, independent of width.
    uint8_t location[capacity], refs[keys] = {}, write = 0, used = 0;

    static uint8_t offset(uint8_t at, uint8_t add = 1) {
        const uint8_t i = at + add;
        return i < capacity ? i : i-capacity;
    }
    const First& first(uint8_t i) const { return cells[location[i]].first; }
    const Extra& extra(uint8_t i) const { return cells[offset(location[i])].extra; }
    const Profile& profile(uint8_t i) const {
        const uint8_t tag = first(i).tag;
        return tag == extended ? extra(i).profile : profiles[tag];
    }
    uint32_t delta(uint8_t i, uint8_t axis) const {
        const First& a = first(i);
        if (a.tag == tiny) return uint8_t(a.lo[axis/2] >> ((axis%2)*8));
        if (a.tag != extended) return a.lo[axis];
        const uint32_t hi = axis < 2*Words ? extra(i).hi[axis] :
                            (axis == 2 ? uint16_t(a.word[0]) : a.word[0] >> 16);
        return (hi << 16) | a.lo[axis];
    }
    // Never evict a live entry. A miss with no free key costs
    // two cells. A full record also holds the high halves of all deltas.
    uint8_t choose(const Profile& p) const {
        uint8_t free = extended;
        for (uint8_t k = 0; k < keys; ++k) {
            if (!refs[k]) free = k;
            else if (p == profiles[k]) return k;
        }
        return free;
    }
public:
    uint8_t occupied() const { return used; }
    bool put(uint8_t i, const Prepared& m, const Scale* scale = nullptr) {
        if (used == capacity || m.primary >= 4 || m.delta[m.primary] != m.steps)
            return false;
        bool wide = false;
        for (uint8_t axis = 0; axis < 4; ++axis) {
            if (m.delta[axis] > m.steps) return false;
            wide |= m.delta[axis] > 65535;
        }
        const Profile p{m.fullSpeed, m.xyzNorm, m.absE, m.acceleration, m.peak, m.advance};
        uint8_t tag = wide ? uint8_t(extended) : choose(p);
        if (Words == 1 && tag == extended && m.steps && m.steps <= 255 &&
            scale && scale->exact(m)) tag = tiny;
        const uint8_t width = tag == extended ? 2 : 1;
        if (width > capacity-used) return false;

        // All failure paths precede writes, including the wrap at cell 47.
        location[i] = write;
        cells[write].first = First{{},m.distance,{},m.junction,m.primary,
                                   m.direction,m.flags,m.join,m.task,tag};
        First& h = cells[write].first;
        if (tag == tiny) {
            // Inline the actual profile. Only cold display geometry needs
            // the stored scale. The planner can read its limits directly.
            h.word[0] = m.acceleration;
            h.lo[0] = uint16_t(m.delta[0] | (m.delta[1] << 8));
            h.lo[1] = uint16_t(m.delta[2] | (m.delta[3] << 8));
            h.lo[2] = m.peak;
            h.lo[3] = m.advance;
        } else {
            for (uint8_t a = 0; a < 4; ++a) h.lo[a] = uint16_t(m.delta[a]);
        }
        if (tag == extended) {
            Cell& tail = cells[offset(write)];
            tail.extra = Extra{{},p};
            for (uint8_t a = 0; a < 2*Words; ++a)
                tail.extra.hi[a] = uint16_t(m.delta[a] >> 16);
            // In the small layout only a one-cell move caches its gain.
            // Two-cell moves retain the exact upper Z and E halves here.
            if (Words == 1)
                cells[write].first.word[0] = (m.delta[2] >> 16) | (m.delta[3] & 0xffff0000UL);
        } else if (tag < keys) {
            if (!refs[tag]) profiles[tag] = p;
            ++refs[tag];
        }
        write = offset(write, width);
        used += width;
        return true;
    }
    void drop(uint8_t i) {
        const uint8_t tag = first(i).tag;
        assert(used && location[i] == offset(write, capacity-used));
        if (tag < keys) {
            assert(refs[tag]);
            --refs[tag];
        }
        used -= tag == extended ? 2 : 1;
    }
    bool single(uint8_t i) const { return first(i).tag != extended; }
    bool cached(uint8_t i) const { return first(i).tag < keys; }
    bool compact(uint8_t i) const { return first(i).tag == tiny; }
    uint32_t& rate(uint8_t b, uint8_t i) {
        assert(b < Words && (Words == 2 || cached(i)));
        return cells[location[i]].first.word[b];
    }
    uint32_t rate(uint8_t b, uint8_t i) const {
        assert(b < Words && (Words == 2 || cached(i)));
        return first(i).word[b];
    }
    // Bound a junction without materializing either complete Move or
    // touching a delta, distance or acceleration field.
    uint16_t peak(uint8_t i) const {
        const First& h = first(i);
        return h.tag == tiny ? h.lo[2] : profile(i).peak;
    }
    uint32_t cap(uint8_t previous, uint8_t current) const {
        return sq(lower(first(current).junction,lower(peak(previous),peak(current))));
    }
    Move get(uint8_t i) const {
        const First& h = first(i);
        if (h.tag == tiny) return {delta(i,h.primary), h.word[0], h.lo[2], h.junction};
        const Profile& p = profile(i);
        return {delta(i,h.primary), p.acceleration, p.peak, h.junction};
    }
    // Full round-trip check at the interface, outside planning.
    Prepared unpack(uint8_t i, const Scale* scale = nullptr) const {
        const First& h = first(i);
        Prepared m;
        static_cast<Move&>(m) = get(i);
        for (uint8_t a = 0; a < 4; ++a) m.delta[a] = delta(i,a);
        m.distance = h.distance;
        if (h.tag == tiny) {
            assert(scale);
            m.advance = h.lo[3];
            scale->derive(m,m.fullSpeed,m.xyzNorm,m.absE);
        } else {
            const Profile& p = profile(i);
            m.fullSpeed = p.fullSpeed;
            m.xyzNorm = p.xyzNorm;
            m.absE = p.absE;
            m.advance = p.advance;
        }
        m.primary = h.primary;
        m.direction = h.direction;
        m.flags = h.flags;
        m.join = h.join;
        m.task = h.task;
        return m;
    }
};

// A ceiling for the model only. The three allowances refer to an active
// PrintLine, two raw (XYZ,E,reciprocal) vectors and legacy queue controls.
// Verify the eventual linked layout, scratch lifetimes and ISR separately.
using PackedRing = Ring<48, CellStore<2,2>>;
constexpr unsigned projectedBytes = sizeof(PackedRing) + 65 + 40 + 5;
static_assert(projectedBytes <= 1565, "exceeds the historical static queue symbol");
} // namespace study
