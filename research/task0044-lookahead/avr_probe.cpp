// Standalone ATmega2560 probes. Symbol entry to RET, never firmware or device code.
#include <stdint.h>
#include "hal_arithmetic.h"
#include "groups.h"
#include "arithmetic.h"
#include "FastRoot98.h"
#include <stddef.h>

#define PROBE extern "C" __attribute__((used, externally_visible, noinline, noclone))
using namespace study;
using namespace math44;
#ifndef TASK44_WIDTH
#define TASK44_WIDTH 8
#endif
#ifndef TASK44_KEYS
#define TASK44_KEYS 6
#endif
using Queue44 = Grouped<TASK44_WIDTH,TASK44_KEYS>;
static_assert(sizeof(Prepared)==51, "check probe serialization");
static_assert(sizeof(Queue44)==1233+21*TASK44_KEYS+8*(48/TASK44_WIDTH), "check static projection");

// Preloaded by the runner, as if preparation had already finished.
extern "C" {
    Ratio ratio44 __attribute__((used,externally_visible));
    WideRatio wide44 __attribute__((used,externally_visible));
    Prepared sample44 __attribute__((used,externally_visible));
    uint32_t entry44 __attribute__((used,externally_visible));
    uint32_t exit44 __attribute__((used,externally_visible));
    uint8_t queue44[sizeof(Queue44)] __attribute__((used,externally_visible));
}
inline void* operator new(size_t, void* p) { return p; } // placement only
static Queue44& queue() { return *reinterpret_cast<Queue44*>(queue44); }
PROBE uint32_t reset44() {
    new(queue44) Queue44(Scale{{1.f/160,1.f/160,1.f/1280,1.f/280}});
    return queue().size();
}
PROBE uint32_t append44() {
    GroupWork counters;
    return queue().append(sample44,counters) ? queue().size() : 0;
}
PROBE uint32_t seal44() {
    GroupWork counters;
    queue().seal(2,counters);
    return queue().entry(2);
}
PROBE uint32_t pop44() {
    return queue().consume() ? queue().size() : 0;
}
PROBE uint32_t target44() {
    return peakTarget(sample44,entry44,exit44);
}
PROBE uint32_t validate44() {
    const Scale scale{{1.f/160,1.f/160,1.f/1280,1.f/280}};
    return scale.exact(sample44);
}
PROBE uint32_t squareHAL44(uint32_t x) { return ProbeHAL::U16SquaredToU32(uint16_t(x)); }
PROBE uint32_t squareCpp44(uint32_t x) { return uint32_t(uint16_t(x))*uint16_t(x); }
PROBE uint32_t divideHAL44(uint32_t x) { return ProbeHAL::Div4U2U(x,ratio44.d); }
PROBE uint32_t divideCpp44(uint32_t x) { return x/ratio44.d; }
PROBE uint32_t guarded44(uint32_t x) {
    // d > 0. The shifted remainder is at most 2*d-1. Avoid dropping bit 16.
    const uint16_t d = ratio44.d;
    return d <= 32768u && x <= INT32_MAX ? uint32_t(ProbeHAL::Div4U2U(x,d)) : x/d;
}
PROBE uint32_t gain44() { return limitedGain(sample44); }
PROBE uint32_t rawGain44() {
    const uint64_t g = gain(sample44);
    return g > sq(maxRate) ? sq(maxRate) : uint32_t(g);
}
PROBE uint32_t sqrt44(uint32_t x) { return bits(sqrtf(value(x))); }
PROBE uint32_t upper44(uint32_t x) { return bits(fastGeometryUpperRoot(value(x))); }
PROBE uint32_t inv44(uint32_t x) { return bits(1.f/sqrtf(value(x))); }
PROBE uint32_t upperInv44(uint32_t x) { return bits(1.f/fastGeometryUpperRoot(value(x))); }
PROBE uint32_t quake44(uint32_t x) { return bits(invNewton<1>(value(x))); }
PROBE uint32_t quake244(uint32_t x) { return bits(invNewton<2>(value(x))); }
PROBE uint32_t table44(uint32_t x) { return bits(invTable(value(x))); }
PROBE uint32_t per44(uint32_t x) { return bits(value(x)/float(sample44.steps)); }
PROBE uint32_t shift44(uint32_t x) { return bits(perSteps(value(x),sample44.steps)); }
PROBE uint32_t project44(uint32_t x) {
    // Benchmark only. Ratio supplied separately, callers must prove range.
    return uint32_t((uint64_t(x)*ratio44.n)/ratio44.d);
}
PROBE uint32_t split44(uint32_t x) { return ratio44.split(x); }
PROBE uint32_t prep44() { return ratio44.prepare(); }
PROBE uint32_t fixed44(uint32_t x) { return ratio44.exact(x); }
PROBE uint32_t cached44(uint32_t x) { return ratio44.floor16(x,ratio44.fraction>>16); }
PROBE uint32_t once44(uint32_t x) { return ratio44.once16(x); }
PROBE uint32_t certified44(uint32_t x) { return certified(x,entry44); }
PROBE uint32_t coefficient44() { return wide44.prepare(); }
PROBE uint32_t transfer44(uint32_t x) { return wide44.exact(x,entry44); }
PROBE uint32_t single44(uint32_t x) { return wide44.once(x); }
int main() { return 0; }
