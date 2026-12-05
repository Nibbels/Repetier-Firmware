// Research only: not included in the production firmware or timing proof.
// Exact high-energy floor root candidate; compile with assertions enabled,
// -std=c++11 -O3 -Wall -Wextra -Werror -fsanitize=undefined.
// Exhaustively checks the complete fast domain, not random-only samples.
#include <stdint.h>
#include <cassert>
#include <cstdio>

namespace ExactEnergyRootResearch {
// ceil(sqrt(i*2^24))-32768, i=64..256. Offset permits final 65536 knot.
static const uint16_t rootKnots[193] = {
    0, 256, 509, 760, 1009, 1256, 1502, 1746, 1988, 2229, 2468, 2705,
    2941, 3175, 3407, 3639, 3868, 4096, 4323, 4549, 4773, 4996, 5217, 5437,
    5656, 5874, 6091, 6306, 6520, 6733, 6945, 7155, 7365, 7573, 7781, 7987,
    8192, 8397, 8600, 8802, 9004, 9204, 9403, 9602, 9799, 9996, 10192, 10387,
    10580, 10774, 10966, 11157, 11348, 11538, 11726, 11915, 12102, 12288, 12474, 12659,
    12844, 13027, 13210, 13392, 13573, 13754, 13934, 14113, 14292, 14470, 14647, 14824,
    15000, 15175, 15350, 15524, 15697, 15870, 16042, 16214, 16384, 16555, 16725, 16894,
    17062, 17231, 17398, 17565, 17731, 17897, 18063, 18227, 18392, 18555, 18718, 18881,
    19043, 19205, 19366, 19527, 19687, 19847, 20006, 20164, 20323, 20480, 20638, 20795,
    20951, 21107, 21262, 21417, 21572, 21726, 21880, 22033, 22186, 22339, 22491, 22642,
    22793, 22944, 23094, 23244, 23394, 23543, 23692, 23840, 23988, 24136, 24283, 24430,
    24576, 24723, 24868, 25014, 25159, 25303, 25448, 25592, 25735, 25878, 26021, 26164,
    26306, 26448, 26589, 26730, 26871, 27012, 27152, 27292, 27431, 27570, 27709, 27848,
    27986, 28124, 28262, 28399, 28536, 28672, 28809, 28945, 29081, 29216, 29351, 29486,
    29621, 29755, 29889, 30023, 30156, 30290, 30423, 30555, 30687, 30820, 30951, 31083,
    31214, 31345, 31476, 31606, 31736, 31866, 31996, 32125, 32254, 32383, 32512, 32640,
    32768
};
static inline uint16_t knot(uint8_t i) {return rootKnots[i];}
static inline uint16_t tryRoot(uint32_t x) {
    const uint8_t h=uint8_t(x>>24),m=uint8_t(x>>16),l=uint8_t(x>>8);
    if(!h || h>=64) return 0;
    uint8_t i,f,shift;
    if(h>=16){i=uint8_t(h<<2)|(m>>6);f=uint8_t(m<<2)|(l>>6);shift=1;}
    else if(h>=4){i=uint8_t(h<<4)|(m>>4);f=uint8_t(m<<4)|(l>>4);shift=2;}
    else{i=uint8_t(h<<6)|(m>>2);f=uint8_t(m<<6)|(l>>2);shift=3;}
    i-=64;
    const uint16_t a=knot(i);
    const uint16_t delta=knot(uint8_t(i+1))-a;
    const uint16_t offset=a+((uint16_t(delta*f)+255U)>>8);
    // floor((32768+offset)/2^shift), no 65536 intermediate.
    uint16_t q=uint16_t(16384U+(offset>>1));
    if(shift==3) q>>=2;
    else if(shift==2) q>>=1;
    const uint32_t sq=uint32_t(q)*q;
    if(sq>x) return q-1;
    if(x-sq>=uint32_t(q)*2+1) return q+1;
    return q;
}
}

int main() {
    using namespace ExactEnergyRootResearch;
    for(uint32_t i=0;i<193;++i) {
        const uint64_t n=uint64_t(i+64)<<24;
        const uint64_t q=uint32_t(knot(uint8_t(i)))+32768;
        assert(q*q>=n && (q-1)*(q-1)<n);
        if(i)assert(knot(uint8_t(i))>knot(uint8_t(i-1)) &&
                    knot(uint8_t(i))-knot(uint8_t(i-1))<=256);
    }
    assert(!tryRoot(0) && !tryRoot((1UL<<24)-1) && !tryRoot(1UL<<30));
    for(uint32_t x=1UL<<24;x<(1UL<<30);++x) {
        const uint32_t q=tryRoot(x);
        assert(q*q<=x && (q+1)*(q+1)>x);
    }
    printf("all 1056964608 fast-domain integer roots PASS\n");
}
