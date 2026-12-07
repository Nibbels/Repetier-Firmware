#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <initializer_list>

#define CELSIUS_EXTRA_BITS 3
#define TEMP_INT_TO_FLOAT(temp) ((float)(temp) / (float)(1 << CELSIUS_EXTRA_BITS))

constexpr float curveTemperatureCelsius(float eighths) {
    return eighths / 8.0f;
}

static uint32_t bits(float f) { uint32_t u; std::memcpy(&u, &f, sizeof u); return u; }
int main() {
    uint32_t count=0;
    for (int32_t i=-32768; i<=32767; ++i) {
        const int16_t tableValue=static_cast<int16_t>(i);
        assert(bits(TEMP_INT_TO_FLOAT(tableValue)) == bits(curveTemperatureCelsius(tableValue)));
        ++count;
        // Binary fractional eighth-degree values, both signs, exact eighths and fractions.
        for (int j=0; j<16; ++j) {
            volatile float interpolated=static_cast<float>(i)+static_cast<float>(j)/16.0f;
            assert(bits(TEMP_INT_TO_FLOAT(interpolated)) == bits(curveTemperatureCelsius(interpolated)));
            ++count;
        }
    }
    uint32_t seed=0x9e3779b9u;
    for (unsigned i=0; i<1000000; ++i) {
        seed ^= seed<<13; seed ^= seed>>17; seed ^= seed<<5;
        float input; std::memcpy(&input, &seed, sizeof input);
        // Avoid signalling NaNs; actual table interpolation is finite.
        if ((seed&0x7f800000u)==0x7f800000u) continue;
        volatile float f=input;
        assert(bits(TEMP_INT_TO_FLOAT(f)) == bits(curveTemperatureCelsius(f)));
        ++count;
    }
    for (uint32_t u : {0u, 0x80000000u, 1u, 0x80000001u, 0x7f7fffffu, 0xff7fffffu}) {
        float f; std::memcpy(&f,&u,sizeof f);
        assert(bits(TEMP_INT_TO_FLOAT(f)) == bits(curveTemperatureCelsius(f)));
        ++count;
    }
    std::printf("CU-049 isolated scale expressions: %u exact float bit comparisons PASS\n", count);
}
