// Axis-only identity for the RF2000-X44 libm sqrt and a correctly rounded square.
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cassert>
#include <cstring>

static uint32_t bits(float v) { uint32_t b; memcpy(&b,&v,4); return b; }
static float value(uint32_t b) { float v; memcpy(&v,&b,4); return v; }

// Positive-normal significand path of #2995 sqrt (0x3c0a6 to 0x3c106).
// r24:22 = remainder, r20:18 = trial, r26:r1:r0 = mask, bit 24 is carry.
static uint32_t root(uint32_t raw){
    const int exponent=int((raw >> 23) & 255)-127;
    assert(exponent>=-126 && exponent<=127);
    uint32_t remainder=raw & 0x7fffff;
    if (exponent & 1) remainder=2*(remainder+0x400000);
    uint32_t trial=0xa00000, mask=0x600000;
    while(true){
        if(remainder>trial) {
            remainder-=trial;
            trial|=mask;
        }
        mask>>=1;
        trial^=mask;
        if(mask==1) break;
        remainder*=2;
    }
    for(int i=0;i<2;++i){
        remainder*=2;
        if(remainder>trial) {
            remainder-=trial;
            ++trial;
        }
    }
    return ((uint32_t((exponent>>1)+127)<<23) + (trial-0x800000));
}

int main(){
    // Powers of four alter only the exponent of the normal squared input.
    // 1..2 represents every fractional pattern in all covered binades.
    for(uint32_t x=0x3f800000;x<0x40000000;++x) {
        const float d=value(x), squared=d*d;
        const uint32_t y=root(bits(squared));
        if(y!=x){printf("%08x -> %08x -> %08x\n",x,bits(squared),y); return 1;}
        assert(bits(sqrtf(squared))==x);
    }
    assert(std::isnormal(value(0x20000000)*value(0x20000000)));
    assert(std::isnormal(value(0x5f7fffff)*value(0x5f7fffff)));
    puts("8388608 significands x binary32 model and AVR sqrt path PASS");
}
